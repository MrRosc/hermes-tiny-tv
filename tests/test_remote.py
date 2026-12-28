"""Loopback transport checks. No SSH server, credentials or real display."""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import time
import unittest
from unittest.mock import patch

from client.__main__ import main
from client.remote import DEFAULT_STATUS, SSHFeed, parse_line
from client.viewer import Source
from hermes_tiny_tv.reader import decode_frame, status_line
from hermes_tiny_tv.wire import publish


class RemoteTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder).resolve() / "plugin-data/hermes-tiny-tv/status.json"

    def test_reject_bad_and_partial_lines(self):
        publish(self.path, "thinking", 9)
        frame = status_line(self.path)
        self.assertEqual(decode_frame(parse_line(frame)), ("thinking", 9))
        self.assertIsNone(decode_frame(parse_line(b"-\n")))
        for wrong in (b"", b"banner\n", frame[:-1], frame + frame, b"x"*161 + b"\n",
                      b'{"password":"SECRET"}\n'):
            with self.subTest(line=wrong), self.assertRaises(ValueError):
                parse_line(wrong)

    def test_disconnect_restarts_at_current_snapshot(self):
        # Use the production reader and thread with a local Python process only.
        if sys.platform == "win32":
            reference = "~/plugin-data/hermes-tiny-tv/status.json"
            self.enterContext(patch.dict("os.environ", USERPROFILE=str(self.path.parents[2])))
        else:
            reference = str(self.path)
        feed = SSHFeed("example", reference)
        feed.command = [sys.executable, "-I", "-B", "-S", "-"]
        source = Source(None, False, receive=feed.latest)

        def expect(state, count, online):
            deadline = time.monotonic() + 7
            while time.monotonic() < deadline:
                if (source.current(time.monotonic()), source.pending, source.online) == (state, count, online):
                    return
                time.sleep(0.03)
            self.fail(f"Missing frame {state} {count} online={online}")

        publish(self.path, "coding", 2)
        with redirect_stderr(StringIO()), feed:
            expect("coding", 2, True)
            publish(self.path, "coding", 10)
            expect("coding", 10, True)
            with feed._lock:
                first = feed._child
                first.kill()
            expect("standby", 0, False)
            publish(self.path, "working", 1)
            expect("working", 1, True)
            self.assertIsNot(feed._child, first)
            self.path.write_bytes(b"{}")
            expect("standby", 0, False)
            publish(self.path, "standby", 2)
            expect("standby", 2, True)
        self.assertFalse(feed._thread.is_alive())
        self.assertIsNone(feed.latest())

    def test_remote_demo_cannot_invent_alerts(self):
        remote = Source(None, True, receive=lambda: None)
        remote.current(0)
        self.assertEqual(remote.current(13), "drafting")
        self.assertEqual(remote.pending, 0)
        self.assertEqual(remote.current(18), "standby")
        remote.receive = lambda: ("standby", 10)
        self.assertEqual(remote.current(19), "standby")
        self.assertEqual(remote.pending, 10)

    def test_cli_defaults_and_cleanup(self):
        for extra, path in (([], DEFAULT_STATUS), (["--status", "/srv/" + DEFAULT_STATUS[2:]],
                                                   "/srv/" + DEFAULT_STATUS[2:])):
            with patch("client.__main__.SSHFeed") as feed, patch("client.__main__.preview") as show:
                self.assertEqual(main(["--ssh", "dev-box", *extra]), 0)
                feed.assert_called_once_with("dev-box", path)
                self.assertTrue(show.call_args.args[1].live)
                feed.return_value.__exit__.assert_called_once()

    def test_offline_modes_never_connect(self):
        with redirect_stderr(StringIO()), patch("client.__main__.SSHFeed") as feed:
            for mode in ("--check", "--grid"):
                with self.assertRaises(SystemExit):
                    main(["--ssh", "dev-box", mode])
            feed.assert_not_called()
