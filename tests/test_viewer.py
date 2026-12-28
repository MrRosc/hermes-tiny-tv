"""Run a complete dry run with a simulated ESPD board and clock."""

from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image

from client import espd
from client.__main__ import main
from client.themes import Theme
from client.viewer import DEMO, Source, USB
from hermes_tiny_tv.wire import STATES, publish
from test_espd import Port, ack


def connect(port):
    port.rts = False
    port.dtr = True
    port.open()
    screen = espd.Display(port)
    screen._identify()
    return screen


class LivePort(Port):
    """Acknowledge every image, including unexpected redraws on a frozen test clock."""

    def write(self, wire):
        kind, frame, _ = espd._decode(wire[:-1])
        if kind == 3:
            self.frame_response = ack(frame)
        return super().write(wire)


class ViewerTests(TestCase):
    def test_live_final_is_readable_for_two_seconds_from_first_ack(self):
        # The gateway clock can leave just 200 ms of a valid terminal record.
        # Count changes must redraw the badge without resetting the display timer.
        from hermes_tiny_tv.reader import decode_frame

        theme = Theme()
        for final in ("done", "error"):
            with self.subTest(final=final), patch("client.viewer.time.monotonic") as clock:
                board = LivePort()
                raw = ('{"v":1,"state":"%s","updated_ms":1000}' % final).encode()
                live = [decode_frame(raw, now_ms=2800)]
                source = Source(None, False, receive=lambda: live[0])
                clock.return_value = 5.0
                screen = connect(board)
                output = USB("mock", theme, lambda _: screen)
                self.addCleanup(output.close)
                send = screen.show

                def delayed_ack(data):
                    result = send(data)
                    clock.return_value += 0.075
                    return result

                with patch.object(screen, "show", side_effect=delayed_ack):
                    output.tick(source)
                self.assertEqual(output.last, final)
                live[0] = decode_frame(raw, now_ms=3000)
                self.assertEqual(live[0], ("standby", 0))
                clock.return_value = 5.2
                output.tick(source)
                self.assertEqual(output.last, final)
                self.assertEqual(len(board.written), 2)
                for number, moment, count in ((2, 5.4, 1), (3, 5.6, 10), (4, 5.81, 10), (5, 6.5, 0)):
                    live[0] = ("standby", count)
                    clock.return_value = moment
                    output.tick(source)
                    self.assertEqual((output.last, output.last_pending), (final, count))
                    expected = (theme.pulse_jpegs(final, 24576)[source.level] if count == 10
                                else theme.jpeg(final, 24576, count))
                    self.assertEqual(espd._decode(board.written[-1][:-1]), (3, number, expected))
                clock.return_value = 7.05  # Two seconds after sending, still before ACK + 2s.
                output.tick(source)
                self.assertEqual(output.last, final)
                clock.return_value = 7.08
                output.tick(source)
                self.assertEqual(output.last, "standby")

    def test_new_work_offline_and_disconnect_cancel_the_live_final_hold(self):
        theme = Theme()
        for next_value in (("thinking", 2), ("searching", 0), ("error", 1), None, "disconnect"):
            with self.subTest(next_value=next_value), patch("client.viewer.time.monotonic") as clock:
                board = LivePort()
                output = USB("mock", theme, lambda _: connect(board))
                self.addCleanup(output.close)
                live = [("done", 1)]
                source = Source(None, False, receive=lambda: live[0])
                clock.return_value = 0.0
                output.tick(source)
                self.assertEqual(output.last, "done")
                if next_value == "disconnect":
                    output.close()
                    board = LivePort()
                    live[0] = ("standby", 0)
                else:
                    live[0] = next_value
                clock.return_value = 0.1
                output.tick(source)
                self.assertEqual((output.last, output.last_pending), live[0] or ("standby", 0))

    def test_demo_with_12_packet_roundtrips(self):
        board = Port()
        theme = Theme()
        source = Source(None, True)
        output = USB("mock", theme, lambda _: connect(board))
        self.addCleanup(output.close)
        self.assertCountEqual(DEMO, STATES)
        self.assertEqual(DEMO[-1], "standby")
        with patch("client.viewer.time.monotonic") as clock:
            for i, state in enumerate(DEMO):
                clock.return_value = 1.5 * i
                board.frame_response = ack(i + 1)
                self.assertTrue(output.tick(source))
                kind, number, payload = espd._decode(board.written[-1][:-1])
                self.assertEqual((kind, number), (3, i + 1))
                expected = (theme.pulse_jpegs(state, 24576)[source.level] if source.pending >= 10
                            else theme.jpeg(state, 24576, source.pending))
                self.assertEqual(payload, expected)
                with Image.open(BytesIO(payload)) as decoded:
                    self.assertEqual(decoded.size, (240, 240))
                self.assertTrue(output.tick(source))
            clock.return_value = 18.0
            self.assertFalse(output.tick(source))
        self.assertEqual(len(board.written), 13)  # HELLO + 12 FRAME

    def test_demo_bell_clears_during_standby_and_live_never_fakes_it(self):
        demo = Source(None, True)
        for second, count in ((0, 0), (2, 1), (5, 2), (10, 8), (11, 9),
                              (12, 10), (15, 10), (17, 10), (17.25, 0)):
            state = demo.current(second)
            self.assertEqual(demo.pending, count)
            if second >= 17:
                self.assertEqual(state, "standby")
        self.assertIsNone(demo.current(18))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "status.json"
            source = Source(path, True)
            source.current(0)
            self.assertEqual(source.current(2), "searching")
            self.assertEqual(source.pending, 0)
            publish(path, "standby")
            self.assertEqual(source.current(5), "reviewing")
            self.assertEqual(source.pending, 0)
            publish(path, "standby", 4)
            self.assertEqual(source.current(6), "standby")
            self.assertEqual(source.pending, 4)
            self.assertFalse(source.demo)
            publish(path, "standby")
            self.assertEqual(source.current(7), "standby")
            self.assertEqual(source.pending, 0)

    def test_standby_count_redraws_once_per_change_and_stale_count_expires(self):
        board, theme = Port(), Theme()
        output = USB("mock", theme, lambda _: connect(board))
        self.addCleanup(output.close)
        with TemporaryDirectory() as tmp, patch("client.viewer.time.monotonic", return_value=1), \
                patch("hermes_tiny_tv.wire.time.time_ns", return_value=0) as epoch:
            path = Path(tmp) / "status.json"
            source = Source(path, False)
            counts = [*range(11), 0, 2]
            for i, count in enumerate(counts, start=1):
                publish(path, "standby", count)
                board.frame_response = ack(i)
                self.assertTrue(output.tick(source))
                self.assertTrue(output.tick(source))
                self.assertEqual(len(board.written), i + 1)
                self.assertEqual(len(output.frames), 12)
                packet = espd._decode(board.written[-1][:-1])
                self.assertEqual(packet, (3, i, theme.jpeg("standby", 24576, count)))
            epoch.return_value = 13_000_000_000
            board.frame_response = ack(len(counts) + 1)
            self.assertTrue(output.tick(source))
            self.assertFalse(source.online)
            self.assertEqual(source.pending, 0)
            self.assertEqual(espd._decode(board.written[-1][:-1])[2], theme.jpeg("standby", 24576))

    def test_check_reports_the_largest_of_all_count_variants(self):
        sizes = [120 if i == 6 else 100 + i for i in range(11)]
        with patch.object(Theme, "jpeg", side_effect=lambda s, lim, n: bytes(sizes[n])) as encode, \
                patch.object(Theme, "pulse_jpegs", return_value=(bytes(80), bytes(130))) as pulse:
            with redirect_stdout(StringIO()) as report:
                self.assertEqual(main(["--check"]), 0)
        self.assertEqual([call.args for call in encode.call_args_list],
                         [(s, 24576, n) for s in STATES for n in range(10)])
        self.assertEqual([call.args for call in pulse.call_args_list], [(s, 24576) for s in STATES])
        lines = report.getvalue().splitlines()
        self.assertEqual(len(lines), 12)
        for state, line in zip(STATES, lines):
            self.assertEqual(line.split()[:2], [state, "130"])

    def test_usb_overflow_changes_only_on_pulse_steps_and_stops_immediately(self):
        board, theme = Port(), Theme()
        output = USB("mock", theme, lambda _: connect(board))
        self.addCleanup(output.close)
        with TemporaryDirectory() as tmp, patch("client.viewer.time.monotonic") as clock, \
                patch.object(theme, "pulse_jpegs", wraps=theme.pulse_jpegs) as encode:
            path = Path(tmp) / "status.json"
            source = Source(path, False)
            publish(path, "checking", 9)
            clock.return_value = 0
            output.tick(source)
            clock.return_value = 0.9
            output.tick(source)
            self.assertEqual(len(board.written), 2)
            publish(path, "checking", 21)
            for number, (now, level) in enumerate(((1, 0), (1.2, 1), (2.2, 6), (3.4, 0)), 2):
                clock.return_value = now
                board.frame_response = ack(number)
                output.tick(source)
                self.assertEqual(source.level, level)
                self.assertEqual(espd._decode(board.written[-1][:-1])[2], output.pulse_frames[level])
                clock.return_value = now + 0.03
                output.tick(source)
                self.assertEqual(len(board.written), number + 1)
            encode.assert_called_once_with("checking", 24576)
            publish(path, "checking", 0)
            board.frame_response = ack(6)
            output.tick(source)
            clock.return_value = 4
            output.tick(source)
            self.assertEqual(len(board.written), 7)
            self.assertEqual(espd._decode(board.written[-1][:-1])[2], theme.jpeg("checking", 24576))
            output.close()
            self.assertFalse(output.pulse_frames)

    def test_tk_preview_updates_when_only_the_count_changes(self):
        # The real preview loop with a headless Tk stand-in. A second identical
        # snapshot must not build another PhotoImage.
        tk, images = Mock(), Mock()
        window = tk.Tk.return_value
        with TemporaryDirectory() as tmp, patch.dict("sys.modules", {"tkinter": tk}), \
                patch("PIL.ImageTk", images, create=True):
            path = Path(tmp) / "status.json"
            self.assertEqual(main(["--status", str(path)]), 0)
            for pending in (0, 2, 2, 0):
                publish(path, "standby", pending)
                window.after.call_args.args[1]()
        frames = [call.args[0] for call in images.PhotoImage.call_args_list]
        theme = Theme()
        self.assertEqual(frames, [theme.render("standby", n) for n in (0, 2, 0)])

    def test_tk_pulse_resets_at_nine_and_on_stale_input(self):
        tk, images = Mock(), Mock()
        window = tk.Tk.return_value
        with TemporaryDirectory() as tmp, patch.dict("sys.modules", {"tkinter": tk}), \
                patch("PIL.ImageTk", images, create=True), \
                patch("client.viewer.time.monotonic") as clock:
            path = Path(tmp) / "status.json"
            self.assertEqual(main(["--status", str(path)]), 0)
            for moment, pending in ((0, 9), (1, 9), (2, 10), (3.2, 10), (4, 9), (5, 10), (6, None)):
                if pending is None:
                    path.unlink()
                else:
                    publish(path, "searching", pending)
                clock.return_value = moment
                window.after.call_args.args[1]()
        frames = [call.args[0] for call in images.PhotoImage.call_args_list]
        theme = Theme()
        expected = [theme.render("searching", n, level=i) for n, i in
                    ((9, 0), (10, 0), (10, 6), (9, 0), (10, 0))]
        self.assertEqual(frames, expected + [theme.render("standby")])

    def test_usb_reconnect_picks_up_only_the_current_state(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "status.json"
            source = Source(path, True)
            first, second = Port(), Port()
            ports = iter([first, second])
            output = USB("mock", Theme(), lambda _: connect(next(ports)))
            self.addCleanup(output.close)
            with patch("client.viewer.time.monotonic") as clock:
                clock.return_value = 1
                output.tick(source)
                self.assertEqual(output.last, "thinking")
                publish(path, "searching")
                first.is_open = False
                clock.return_value = 1.2
                with self.assertRaises(OSError):
                    output.tick(source)
                publish(path, "coding", 3)
                clock.return_value = 2
                output.tick(source)
                self.assertFalse(second.written)
                publish(path, "checking", 1)
                clock.return_value = 3
                output.tick(source)
                self.assertEqual(output.last, "checking")
                self.assertEqual(len(second.written), 2)
                self.assertEqual(espd._decode(second.written[-1][:-1])[2],
                                 output.theme.jpeg("checking", 24576, 1))
                path.unlink()
                self.assertEqual(source.current(4), "standby")
                self.assertFalse(source.online)
                self.assertEqual(source.pending, 0)
