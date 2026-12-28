"""ESPD v2 transport tests. No real port is opened and no pyserial is needed."""

from itertools import count
import struct
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

from client import espd


def reply(kind, payload, fid=0):
    """Independent COBS encoder for short board replies."""
    header = struct.pack("<2sBBHBB12xI", b"ED", 2, kind, fid, 0, 1, len(payload))
    raw = header + payload
    raw += struct.pack("<I", zlib.crc32(raw))
    return b"".join(bytes([1 + len(s)]) + s for s in raw.split(b"\0")) + b"\0"


def ack(fid, status=0, *, header_id=None):
    data = struct.pack("<HBBI", fid, status, 3, 12345)
    return reply(4, data, fid if header_id is None else header_id)


def caps(width=240, height=240, mask=2, limit=24576):
    return struct.pack(
        "<HHBBBBI24s16s", width, height, 3, mask, 3, 0, limit,
        b"st7789_240x240", b"espdisp 0.8"
    )


class Port:
    def __init__(self):
        self.is_open = False
        self.inbox = bytearray()
        self.written = []
        self.caps = caps()
        self.frame_response = ack(1)
        self.echo = True

    def open(self):
        self.is_open = True
        self.lines = (self.rts, self.dtr)

    def write(self, wire):
        self.written.append(wire)
        kind, _, payload = espd._decode(wire[:-1])
        if kind == 1 and self.caps is not None:
            self.inbox.extend(reply(2, self.caps))
        elif kind == 3:
            self.inbox.extend(self.frame_response)
        elif kind == 7:
            self.inbox.extend(reply(8, b"stale"))
            if self.echo:
                self.inbox.extend(reply(8, payload))
        return len(wire)

    @property
    def in_waiting(self):
        return min(len(self.inbox), 13)

    def read(self, n):
        buf = bytes(self.inbox[:n])
        del self.inbox[:n]
        return buf

    def close(self):
        self.is_open = False


class USBTests(unittest.TestCase):
    frame = b"\xff\xd8" + b"\x12" * 254 + b"\x00\xff\xd9"

    def setUp(self):
        self.port = Port()
        fake = SimpleNamespace(Serial=lambda **kw: self.port)
        self.enterContext(patch.dict(sys.modules, {"serial": fake}))

    def test_control_lines_and_capabilities(self):
        display = espd.open_display("COM12")
        self.assertEqual(self.port.lines, (False, True))
        self.assertEqual(self.port.port, "COM12")
        self.assertEqual(display.profile, "st7789_240x240")
        self.assertEqual(display.firmware, "espdisp 0.8")
        self.assertEqual(display.max_payload, 24576)
        self.assertEqual(self.port.written[0], reply(1, b""))
        self.assertTrue(display.ping())
        display.close()
        display.close()
        self.assertFalse(self.port.is_open or self.port.rts or self.port.dtr)
        with self.assertRaises(OSError):
            display.ping()

    def test_full_screen_jpeg_wire(self):
        wire = espd._packet(3, b"\xff\xd8\xff\xd9", number=1)
        self.assertEqual(wire.hex(), "06454402030101020101010102f002f0020101010204010109ffd8ffd9b1570bd300")
        for n in (0, 1, 253, 254, 255, 508, 509, 24576):
            data = b"x" * n
            wire = espd._packet(3, data, number=17)
            self.assertNotIn(0, wire[:-1])
            self.assertEqual(espd._decode(wire[:-1]), (3, 17, data))

    def test_noise_stale_and_mismatched_acks_are_ignored(self):
        self.port.inbox.extend(b"boot\0" + b"x" * 5000 + ack(1, 1))
        display = espd.open_display("/dev/ttyACM0")
        damaged = bytearray(ack(1, 1))
        damaged[-2] ^= 1
        self.port.frame_response = (
            bytes(damaged) + reply(5, bytes(32)) + reply(4, b"short", 1)
            + ack(1, 1, header_id=99) + ack(99, 1) + ack(1)
        )
        self.assertTrue(display.show(self.frame))
        self.port.frame_response = ack(1) + ack(2, 2)
        with self.assertRaisesRegex(OSError, "ACK status 2"):
            display.show(self.frame)

    def test_board_error(self):
        for fid, status in ((1, 1), (1, 2), (1, 3), (65535, 3)):
            with self.subTest(fid=fid, status=status):
                display = espd.open_display("COM12")
                self.port.frame_response = ack(fid, status)
                with self.assertRaisesRegex(OSError, f"ACK status {status}"):
                    display.show(self.frame)
                display.close()

    def test_missing_response_and_stale_ping(self):
        display = espd.open_display("COM12")
        self.port.frame_response = ack(42)
        self.port.echo = False
        with patch.object(espd.time, "monotonic", side_effect=count(step=0.05)):
            with self.assertRaisesRegex(TimeoutError, "frame ACK"):
                display.show(self.frame)
            with self.assertRaisesRegex(TimeoutError, "PONG"):
                display.ping()

    def test_no_hello_response_closes(self):
        self.port.caps = None
        with patch.object(espd.time, "monotonic", side_effect=count(step=0.1)):
            with self.assertRaisesRegex(TimeoutError, "CAPS"):
                espd.open_display("COM12")
        self.assertEqual(len(self.port.written), 5)
        self.assertFalse(self.port.is_open)

    def test_reject_bad_caps(self):
        for data in (b"", caps(320), caps(height=320), caps(mask=1), caps(limit=0),
                     caps(limit=0xFFFFFFFF)):
            self.port.caps = data
            with self.assertRaises(OSError):
                espd.open_display("COM12")
            self.assertFalse(self.port.is_open)

    def test_reject_before_write_and_report_short_write(self):
        display = espd.open_display("COM12")
        for frame in (b"", b"junk", b"\xff\xd8" + bytes(24576) + b"\xff\xd9"):
            with self.assertRaises(OSError):
                display.show(frame)
        self.assertEqual(len(self.port.written), 1)
        with patch.object(self.port, "write", return_value=0):
            with self.assertRaisesRegex(OSError, "Incomplete"):
                display.show(self.frame)

    def test_local_port_only_and_optional_dependency(self):
        for port in ("", "socket://localhost:1111", "COM0", "../file", "/dev/null"):
            with self.assertRaisesRegex(OSError, "serial device"):
                espd.open_display(port)
        self.assertFalse(self.port.written)
        with patch.dict(sys.modules, {"serial": None}):
            with self.assertRaisesRegex(OSError, "pyserial"):
                espd.open_display("COM12")
