"""Offline tests of persistence, local index boundaries and the display snapshot."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hermes_tiny_tv.bell import Bell, MAX_INDEX, MAX_MARKERS
from hermes_tiny_tv.wire import MAX_AGE, publish, read_frame


class BellTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.data = self.home / "plugin-data" / "hermes-tiny-tv"
        self.bell = Bell(self.data, self.home, "42")
        self.index = self.bell.index
        self.index.parent.mkdir()
        self.rows = {}

    def save(self):
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.rows), encoding="utf8")
        tmp.replace(self.index)

    def add(self, number, name="news"):
        self.rows[f"telegram:42:{number}"] = {"cron_delivery": "Cronjob Response: " + name,
                                             "t": "private text"}
        self.save()

    def test_off_never_consults_profile_index(self):
        with patch.object(self.bell, "_markers", side_effect=AssertionError):
            self.bell.refresh()
            self.bell.command("")
            self.bell.command("all")
            self.bell.command("off")
        self.assertFalse(self.data.exists())

    def test_new_profile_and_restart_preserve_count_and_ack(self):
        self.assertIn("Waiting", self.bell.command("on"))
        self.add(100)
        self.assertEqual(self.bell.refresh(), 1)
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 1)
        self.bell.command("on")
        self.assertEqual(self.bell.refresh(), 1)
        self.bell.command("all")
        self.index.unlink()
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 0)
        self.assertIn("unavailable", self.bell.command(""))
        self.index.write_bytes(b"{}")
        self.assertEqual(self.bell.refresh(), 0)
        self.save()
        self.assertEqual(self.bell.refresh(), 0)
        self.add(101)
        self.assertEqual(self.bell.refresh(), 1)
        saved = self.bell.path.read_text()
        for field in ("telegram:", "news", "private text"):
            self.assertNotIn(field, saved)

    def test_unseen_arrival_racing_ack_is_not_cleared(self):
        self.bell.command("on")
        self.add(1)
        self.assertEqual(self.bell.refresh(), 1)
        self.add(2, "other")
        self.bell.command("all")
        self.assertEqual(self.bell.refresh(), 1)
        self.bell.command("all")
        self.bell.command("all")
        self.assertEqual(self.bell.refresh(), 0)

    def test_bad_input_and_storage_failure_do_not_clear(self):
        self.bell.command("on")
        self.add(2)
        self.assertEqual(self.bell.refresh(), 1)
        for bad in (b"{", b"[]", b"\xff", b" " * (MAX_INDEX + 1)):
            self.index.write_bytes(bad)
            self.assertEqual(self.bell.refresh(), 1)
            self.assertIn("unavailable", self.bell.command(""))
        self.save()
        with patch("hermes_tiny_tv.bell.os.replace", side_effect=PermissionError):
            self.assertIn("No change", self.bell.command("all"))
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(list(self.data.glob(".bell-*")), [])

    def test_unrecognized_or_invalid_markers_do_not_count(self):
        self.bell.command("on")
        self.rows = {"telegram:42:" + mid: {"cron_delivery": "Cronjob Response: title"}
                     for mid in ("", "0", "001", "-1", "\u0662", "2:3", "5"*21)}
        self.rows.update({"telegram:42:2": {"cron_delivery": 1}, "telegram:42:3": [],
                          "telegram:42:4": {"cron_delivery": "Cronjob Response:   "},
                          "telegram:42:5": {"t": "Cronjob Response: news"}})
        self.save()
        self.assertEqual(self.bell.refresh(), 0)

    def test_owner_change_and_corrupt_state_require_reset(self):
        self.bell.command("on")
        self.add(123)
        self.assertEqual(self.bell.refresh(), 1)
        other = Bell(self.data, self.home, "79")
        self.assertIn("Reset", other.command("on"))
        self.assertEqual(other.refresh(), 0)
        self.bell.path.write_bytes(b"{}")
        new = Bell(self.data, self.home, "42")
        self.assertIn("Reset", new.command("on"))
        new.command("off")
        self.assertFalse(new.path.exists())
        new.command("on")
        self.assertEqual(new.refresh(), 0)

    def test_large_batches_are_bounded(self):
        self.bell.command("on")
        self.rows = {f"telegram:42:{i+1}": {"cron_delivery": f"Cronjob Response: title {i}"}
                     for i in range(MAX_MARKERS)}
        self.save()
        self.assertEqual(self.bell.refresh(), 10)
        self.assertIn("9+", self.bell.command(""))
        self.bell.command("all")
        del self.rows["telegram:42:1"]
        self.add(MAX_MARKERS + 1)
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(len(json.loads(self.bell.path.read_bytes())["seen"]), MAX_MARKERS)
        self.assertLess(self.bell.path.stat().st_size, 128 * 1024)

    def test_individual_ack_persists_and_never_matches_by_title(self):
        from hermes_tiny_tv.bell import _digest
        self.bell.command("on")
        self.add(1, "same")
        self.add(2, "same")
        self.add(3, "other")
        self.assertEqual(self.bell.refresh(), 2)
        keys = [_digest(f"telegram:42:{i}") for i in (1, 2, 3)]
        self.assertEqual([key for key, _ in self.bell.choices()], keys[::-1])
        self.bell.command("one", keys[0])
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 2)
        self.assertIn("Nothing cleared", self.bell.command("one", keys[0]))
        self.bell.command("one", keys[1])
        self.assertEqual(self.bell.refresh(), 1)
        self.add(4, "same")
        self.assertEqual(self.bell.refresh(), 2)
        self.assertIn("Nothing cleared", self.bell.command("one", keys[1]))
        self.assertEqual(self.bell.refresh(), 2)
        self.assertNotIn(b"same", self.bell.path.read_bytes())

    def test_v1_upgrade_keeps_unbound_alerts_without_guessing(self):
        from hermes_tiny_tv.bell import _digest
        self.add(1)
        self.bell.command("on")
        old_key = _digest("telegram:42:1")
        v1 = dict(v=1, owner=_digest("telegram:42:"), seen=[old_key],
                  pending=[_digest("Cronjob Response: news")])
        self.bell.path.write_text(json.dumps(v1))
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(self.bell.choices(), [])
        self.assertIn("Older alerts", self.bell.command(""))
        self.assertIn("Nothing cleared", self.bell.command("one", old_key))
        self.add(2)
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(len(self.bell.choices()), 1)
        self.bell.command("one", _digest("telegram:42:2"))
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(json.loads(self.bell.path.read_bytes())["v"], 2)
        self.bell.command("all")
        self.assertEqual(Bell(self.data, self.home, "42").refresh(), 0)

    def test_count_underflows_red_nine_only_after_all_extra_titles_are_gone(self):
        self.bell.command("on")
        for n in range(1, 13):
            self.add(n, f"Digest {n}")
        self.assertEqual(self.bell.refresh(), 10)
        items = self.bell.choices()
        self.assertEqual(len(items), 12)
        for i, expected in enumerate((10, 10, 9, 8)):
            self.bell.command("one", items[i][0])
            self.bell = Bell(self.data, self.home, "42")
            self.assertEqual(self.bell.refresh(), expected)

    def test_deferred_messages_are_retried_when_storage_frees_up(self):
        self.bell.command("on")
        self.rows = {f"telegram:42:{i+1}": {"cron_delivery": f"Cronjob Response: name {i}"}
                     for i in range(MAX_MARKERS)}
        self.save()
        self.assertEqual(self.bell.refresh(), 10)
        self.bell = Bell(self.data, self.home, "42")
        self.assertEqual(self.bell.refresh(), 10)
        del self.rows["telegram:42:1"]
        self.add(MAX_MARKERS + 1, "new arrival")
        self.bell.refresh()
        self.assertIn("Queue full", self.bell.command(""))
        self.bell.command("one", self.bell.choices()[0][0])
        self.bell.refresh()
        self.assertIn("new arrival", self.bell.choices()[0][1])
        self.assertNotIn("Queue full", self.bell.command(""))
        self.assertEqual(Bell(self.data, self.home, "42").refresh(), 10)

    def test_invalid_v2_and_atomic_failure_do_not_clear(self):
        self.bell.command("on")
        self.add(21)
        self.bell.refresh()
        key = self.bell.choices()[0][0]
        before = self.bell.path.read_bytes()
        with patch("hermes_tiny_tv.bell.os.replace", side_effect=PermissionError):
            self.assertIn("No change", self.bell.command("one", key))
        self.assertEqual(self.bell.refresh(), 1)
        self.assertEqual(self.bell.path.read_bytes(), before)
        for invalid in ([], {"x": key}, {key: "y"}, {key: None}):
            self.bell.path.write_text(json.dumps(dict(json.loads(before), pending=invalid)))
            self.assertIn("Reset", Bell(self.data, self.home, "42").command("on"))

    def test_pending_survives_final_state_but_expires_with_source(self):
        path = self.home / "status.json"
        publish(path, "done", 33)
        frame = json.loads(path.read_bytes())
        start = frame["updated_ms"]
        self.assertEqual(read_frame(path, now_ms=start), ("done", 10))
        self.assertEqual(read_frame(path, now_ms=start + 2000), ("standby", 10))
        self.assertIsNone(read_frame(path, now_ms=start + MAX_AGE * 1000))
        for bad in (True, -1, 0, 11, 2.0, None, "2"):
            path.write_text(json.dumps(dict(frame, pending=bad)))
            self.assertIsNone(read_frame(path, now_ms=start))
        for version in (1, 3):
            path.write_text(json.dumps(dict(frame, v=version)))
            self.assertIsNone(read_frame(path, now_ms=start))
        publish(path, "standby")
        self.assertEqual(json.loads(path.read_bytes())["v"], 1)
        self.assertEqual(read_frame(path), ("standby", 0))
