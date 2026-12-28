"""Synchronous USB transport for ESPD v2, one outstanding frame per display.

Wire specification: https://github.com/GrenkaGenka/espdisp-web/blob/main/docs/protocol.md
Use on a single client thread. Close and reconnect on communication errors.
"""

from contextlib import suppress
import os
import re
import struct
import time
import zlib


_HELLO, _CAPS, _FRAME, _ACK, _PING, _PONG = 1, 2, 3, 4, 7, 8
_HEADER = struct.Struct("<2sBBHBBHHHHBBHI")
_CAPABILITIES = struct.Struct("<HHxBxxI24s16s")
_RECEIPT = struct.Struct("<HBBI")
_CRC = struct.Struct("<I")
_MAX_FRAME = 255 * 1400  # ESPD_MAX_PAYLOAD
_MAX_REPLY = 256  # Firmware replies are at most 64 bytes plus framing.


def _packet(kind: int, payload: bytes = b"", number: int = 0) -> bytes:
    side, encoding = (240, 1) if kind == _FRAME else (0, 0)
    header = _HEADER.pack(
        b"ED", 2, kind, number, 0, 1, 0, 0, side, side, encoding, 0, 0, len(payload)
    )
    data = header + payload
    data += _CRC.pack(zlib.crc32(data))
    # COBS: each code counts its own byte plus up to 254 nonzero bytes.
    encoded = bytearray([0])
    code = 0
    for byte in data:
        if byte:
            encoded.append(byte)
        if not byte or len(encoded) - code == 255:
            encoded[code] = len(encoded) - code
            code = len(encoded)
            encoded.append(0)
    encoded[code] = len(encoded) - code
    encoded.append(0)
    return bytes(encoded)


def _decode(wire: bytes) -> tuple[int, int, bytes] | None:
    """Decode a delimiter-free packet, ignoring boot messages and corrupt replies."""
    data = bytearray()
    pos = 0
    while pos < len(wire):
        size = wire[pos]
        if size == 0 or pos + size > len(wire):
            return None
        data.extend(wire[pos + 1 : pos + size])
        pos += size
        if size < 255 and pos < len(wire):
            data.append(0)
    if len(data) < _HEADER.size + _CRC.size:
        return None
    magic, version, kind, fid, index, count, *_, length = _HEADER.unpack_from(data)
    if (magic, version, index, count) != (b"ED", 2, 0, 1):
        return None
    if length != len(data) - _HEADER.size - _CRC.size:
        return None
    if _CRC.unpack_from(data, -4)[0] != zlib.crc32(data[:-4]):
        return None
    return kind, fid, bytes(data[_HEADER.size:-4])


class Display:
    def __init__(self, connection):
        self._port = connection
        self._rx = bytearray()
        self._discard = False
        self._fid = 0
        self.max_payload = 0
        self.profile = self.firmware = ""

    def _send(self, packet: bytes) -> None:
        if not self._port.is_open:
            raise OSError("ESPD display is closed")
        if self._port.write(packet) != len(packet):
            raise OSError("Incomplete ESPD USB write")

    def _receive(self, kind: int, timeout: float, matches) -> bytes:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            end = self._rx.find(0)
            if end < 0:
                # Keep discarding an oversized packet until its actual boundary.
                if len(self._rx) > _MAX_REPLY:
                    self._rx.clear()
                    self._discard = True
                self._rx.extend(self._port.read(min(256, self._port.in_waiting or 1)))
                continue
            result = None
            if not self._discard and 0 < end <= _MAX_REPLY:
                result = _decode(self._rx[:end])
            del self._rx[:end + 1]
            self._discard = False
            if result and result[0] == kind and matches(result[1], result[2]):
                return result[2]
        name = {_CAPS: "CAPS", _ACK: "frame ACK", _PONG: "PONG"}[kind]
        raise TimeoutError(f"No matching ESPD v2 {name} from display")

    def _identify(self) -> None:
        for attempt in range(5):
            self._send(_packet(_HELLO))
            try:
                data = self._receive(_CAPS, 0.5, lambda fid, _: fid == 0)
                break
            except TimeoutError:
                if attempt == 4:
                    raise
        if len(data) != _CAPABILITIES.size:
            raise OSError("Invalid ESPD v2 CAPS size")
        w, h, mask, limit, profile, firmware = _CAPABILITIES.unpack(data)
        if (w, h) != (240, 240) or not mask & 2:
            raise OSError(f"Expected JPEG-capable 240x240 display, got {w}x{h}, mask={mask}")
        if not 0 < limit <= _MAX_FRAME:
            raise OSError(f"Invalid ESPD payload limit {limit}")
        self.max_payload = limit
        self.profile = profile.partition(b"\0")[0].decode("ascii", "replace")
        self.firmware = firmware.partition(b"\0")[0].decode("ascii", "replace")

    def show(self, jpeg: bytes) -> bool:
        """Send a 240x240 baseline JPEG from the renderer. Only ACK_OK succeeds."""
        if not isinstance(jpeg, bytes) or not 0 < len(jpeg) <= self.max_payload:
            raise OSError(f"Expected JPEG bytes within display limit {self.max_payload}")
        if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
            raise OSError("Incomplete JPEG frame")
        self._fid = self._fid % 65534 + 1  # 0xffff is an unidentified receive error.
        self._send(_packet(_FRAME, jpeg, self._fid))

        def matches(fid, payload):
            if len(payload) != _RECEIPT.size:
                return False
            ack_id, status, _, _ = _RECEIPT.unpack(payload)
            return fid == ack_id and (fid == self._fid or (fid == 65535 and status == 3))

        data = self._receive(_ACK, 2, matches)
        if data[2]:
            raise OSError(f"ESPD ACK status {data[2]} for frame {self._fid}")
        return True

    def ping(self) -> bool:
        token = os.urandom(4)
        self._send(_packet(_PING, token))
        self._receive(_PONG, 1, lambda fid, data: fid == 0 and data == token)
        return True

    def close(self) -> None:
        if self._port.is_open:
            # Never deassert DTR while RTS is asserted (Espressif reset).
            with suppress(OSError):
                self._port.rts = False
                self._port.dtr = False
            with suppress(OSError):
                self._port.close()


def valid_port(port: str) -> bool:
    return isinstance(port, str) and re.fullmatch(
        r"(?i:COM)[1-9][0-9]*|/dev/(?:tty|cu\.|serial/by-id/)[a-zA-Z0-9._:+-]+", port
    ) is not None


def open_display(port: str) -> Display:
    """Open a named local serial device. No port scanning or URL handlers."""
    if not valid_port(port):
        raise OSError("Specify a serial device such as COM12 or /dev/ttyACM0")
    try:
        from serial import Serial
    except ImportError as exc:
        raise OSError("USB output requires pyserial>=3.5,<4") from exc

    connection = Serial(port=None, baudrate=115200, timeout=0.05, write_timeout=3)
    screen = Display(connection)
    try:
        connection.rts = False
        connection.dtr = True
        connection.port = port
        connection.open()
        screen._identify()
        return screen
    except BaseException:
        screen.close()
        raise
