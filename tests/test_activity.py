"""Behavioral tests with no dependency on Hermes or on a display."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

from hermes_tiny_tv.events import Activity, TURN_TIMEOUT, allowed_senders
from hermes_tiny_tv.wire import STATES, publish, read


def event(**kw):
    return SimpleNamespace(**dict(dict(
        platform="telegram", sender_id="42", session_id="local", turn_id="t",
        tool_call_id="c", tool_name="web_search", parent_session_id=None,
        completed=True, failed=False, interrupted=False,
    ), **kw))


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.a = Activity([42])

    def test_allowlist_is_explicit(self):
        for bad in ("42", "*", None, 42, [True, 0, None, "00", " 1", "all", "+44"]):
            self.assertFalse(allowed_senders(bad))
        self.assertEqual(allowed_senders(["123", 42]), {"123", "42"})

    def test_incomplete_or_unauthorized(self):
        for payload in (event(platform="cli"), event(platform="discord"), event(sender_id="41"),
                        event(sender_id=None), event(session_id=None), event(turn_id=""),
                        event(parent_session_id="child"), event(sender_id=True)):
            self.assertFalse(self.a.begin(payload, 0))
        self.assertFalse(self.a.tool(event(), 1, started=True))
        self.assertFalse(self.a.end(event(), 2))
        self.assertEqual(self.a.current(2), "standby")

    def test_all_states(self):
        self.a.begin(event(), 0)
        seen = {self.a.current(0)}
        names = dict(patch="coding", web_search="searching", execute_code="coding",
                     clarify="asking", delegate_task="waiting", process="standby",
                     read_file="checking", skill_view="reviewing", todo="drafting",
                     terminal="working", unknown="working")
        for i, (name, state) in enumerate(names.items()):
            call = event(tool_call_id=str(i), tool_name=name)
            self.assertTrue(self.a.tool(call, 1, started=True))
            self.assertEqual(self.a.current(2), state)
            seen.add(self.a.current(2))
            self.assertTrue(self.a.tool(call, 3, started=False))
            self.assertEqual(self.a.current(3), "thinking")
        for failed in (True, False):
            self.a.begin(event(), 10)
            self.a.end(event(completed=not failed, failed=failed), 11)
            seen.add(self.a.current(11))
        self.assertEqual(seen, set(STATES))

    def test_nested_calls_hold_while_active(self):
        self.a.begin(event(), 0)
        self.a.tool(event(), 1, started=True)
        child = event(tool_call_id="child", tool_name="read_file")
        self.a.tool(child, 2, started=True)
        self.assertEqual(self.a.current(2), "checking")
        self.assertFalse(self.a.tool(event(tool_call_id=None), 3, started=False))
        self.assertTrue(self.a.tool(child, 4, started=False))
        self.assertEqual(self.a.current(60), "searching")
        self.assertFalse(self.a.tool(child, 6, started=False))

    def test_overlapping_chats_and_obsolete_results(self):
        self.a.begin(event(), 0)
        self.a.tool(event(), 1, started=True)
        other = event(session_id="other", turn_id="other")
        self.a.begin(other, 2)
        self.a.end(other, 3)
        self.assertEqual(self.a.current(3), "searching")
        replacement = event(turn_id="new")
        self.a.begin(replacement, 4)
        self.assertFalse(self.a.end(event(failed=True), 5))
        self.assertFalse(self.a.tool(event(), 5, started=True))
        self.assertEqual(self.a.current(5), "thinking")
        self.a.end(replacement, 6)
        self.assertEqual(self.a.current(7.99), "done")
        self.assertEqual(self.a.current(8), "standby")

    def test_interruption_and_missing_end(self):
        self.a.begin(event(), 0)
        self.a.end(event(interrupted=True, failed=True), 1)
        self.assertEqual(self.a.current(1), "standby")
        self.a.begin(event(), 2)
        self.assertEqual(self.a.current(2 + TURN_TIMEOUT), "standby")
        self.assertFalse(self.a.end(event(), 3 + TURN_TIMEOUT))


class WireTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "status.json"

    def test_only_public_fields_and_bounded_freshness(self):
        with patch("hermes_tiny_tv.wire.time.time_ns", return_value=1000000000):
            publish(self.path, "searching")
        self.assertEqual(json.loads(self.path.read_text()), dict(v=1, state="searching", updated_ms=1000))
        self.assertEqual(read(self.path, now_ms=13999), "searching")
        self.assertIsNone(read(self.path, now_ms=14000))
        self.assertIsNone(read(self.path, now_ms=-10))
        with patch("hermes_tiny_tv.wire.time.time_ns", return_value=1000000000):
            publish(self.path, "done")
        self.assertEqual(read(self.path, now_ms=3000), "standby")

    def test_no_bad_or_missing_data(self):
        self.assertIsNone(read(self.path))
        for val in [b"", b"broken", b"x"*161, b"\xff", b"[]",
                    b'{"v":true,"state":"done","updated_ms":0}',
                    b'{"v":1,"state":"unknown","updated_ms":0}',
                    b'{"v":1,"state":"working","updated_ms":1,"extra":0}']:
            self.path.write_bytes(val)
            self.assertIsNone(read(self.path, now_ms=5))
        with self.assertRaises(ValueError):
            publish(self.path, "custom")

    def test_failed_replace_preserves_previous_file_and_cleans_temp(self):
        publish(self.path, "thinking")
        with patch("hermes_tiny_tv.wire.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                publish(self.path, "done")
        self.assertEqual(read(self.path), "thinking")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
