"""Exercise private Telegram bell commands on a disposable Hermes profile."""

import json
import time
import unittest

from hermes_tiny_tv.wire import read_frame
import test_sdk

if test_sdk.HAS_SDK:
    from hermes_sdk import tool, turn
    from hermes_sdk.services import SessionOrigin
    from hermes_sdk.testing import FakeServices, FakeSession, TestHost


def report(title):
    return {"cron_delivery": "Cronjob Response: " + title, "ts": int(time.time()),
            "t": "SECRET body", "m": [["SECRET file", "image/png"]]}


@unittest.skipUnless(test_sdk.HAS_SDK, "add Hermes Agent v1.1.1 to PYTHONPATH to run SDK checks")
class BellGatewayTests(unittest.TestCase):
    def setUp(self):
        self.owner = SessionOrigin("telegram", "42", chat_type="dm", user_id="42")
        self.session = FakeSession("session", surface="telegram", origin=self.owner)
        self.services = FakeServices(settings={"allowed_senders": ["42"]},
                                     process_role="gateway", session=self.session)
        self.index = self.services.profile_home / "state" / "rich_sent_index.json"
        self.snapshot = self.services.data_dir / "status.json"
        self.rows = {"telegram:42:100": report("SECRET historical title")}
        self.write_index()
        self.host = self.enterContext(TestHost(test_sdk.module.plugin, services=self.services,
                                               plugin_id="hermes-tiny-tv"))
        self.wait_frame("standby", 0)

    def write_index(self):
        self.index.parent.mkdir(exist_ok=True)
        temp = self.index.with_suffix(".tmp")
        temp.write_text(json.dumps(self.rows), encoding="utf8")
        temp.replace(self.index)

    def wait_frame(self, activity, count):
        deadline = time.monotonic() + 5
        while read_frame(self.snapshot) != (activity, count) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertEqual(read_frame(self.snapshot), (activity, count))
        record = json.loads(self.snapshot.read_bytes())
        expected = {"v", "state", "updated_ms"}
        if count:
            expected.add("pending")
        self.assertEqual(set(record), expected)
        self.assertEqual(record["v"], 2 if count else 1)

    def begin_turn(self):
        self.host.fire_hook(turn.before_start, dict(
            session_id="session", turn_id="turn", platform="telegram", sender_id="42",
            user_message="SECRET input", conversation_history=[], is_first_turn=False))
        self.wait_frame("thinking", 0)

    def test_commands_can_run_while_hermes_is_busy(self):
        policies = {c.name.lstrip("/"): c.busy_policy for c in test_sdk.module.plugin.extensions}
        self.assertEqual(policies, {"tvbell": "dispatch", "tvseen": "dispatch"})

    def test_bell_updates_reach_usb_without_changing_the_active_tool(self):
        from client import espd
        from client.themes import Theme
        from client.viewer import Source, USB
        from test_espd import Port, ack
        from test_viewer import connect

        board, theme = Port(), Theme()
        viewer = USB("mock", theme, lambda _: connect(board))
        self.addCleanup(viewer.close)
        source = Source(self.snapshot, False)

        def check_usb(number, pending):
            self.wait_frame("searching", pending)
            board.frame_response = ack(number)
            self.assertTrue(viewer.tick(source))
            kind, frame_id, image = espd._decode(board.written[-1][:-1])
            self.assertEqual((kind, frame_id), (3, number))
            self.assertEqual(image, theme.jpeg("searching", 24576, pending=pending))

        self.host.run_command("/tvbell", "on")
        self.begin_turn()
        self.host.fire_hook(tool.started, dict(session_id="session", turn_id="turn",
                                              tool_call_id="call", tool_name="web_search", args={}))
        check_usb(1, 0)
        self.rows.update({
            "telegram:42:101": report("SECRET briefing"),
            "telegram:42:102": report("SECRET briefing"),
            "telegram:42:103": report("SECRET digest"),
            "telegram:42:104": {"t": "Cronjob Response: ordinary text", "ts": int(time.time())},
            "telegram:99:105": report("other user"),
            "telegram:-42:106": report("group"),
            "discord:42:107": report("other platform"),
        })
        self.write_index()
        check_usb(2, 2)
        reply = self.host.run_command("/tvbell")
        self.assertNotIn("SECRET", str(reply))
        self.host.run_command("/tvseen")
        check_usb(3, 0)
        self.rows["telegram:42:108"] = report("SECRET briefing")
        self.write_index()
        check_usb(4, 1)
        for path in self.snapshot.parent.iterdir():
            if path.is_file():
                self.assertNotIn(b"SECRET", path.read_bytes())
        self.assertFalse(self.session.injected)
        self.assertEqual(json.loads(self.index.read_bytes()), self.rows)

    def test_untrusted_origins_cannot_enable_the_bell(self):
        for origin in (None, SessionOrigin("telegram", "88", chat_type="dm", user_id="88"),
                       SessionOrigin("telegram", "42", chat_type="dm", user_id="88"),
                       SessionOrigin("telegram", "99", chat_type="dm", user_id="42"),
                       SessionOrigin("telegram", "-42", chat_type="group", user_id="42"),
                       SessionOrigin("discord", "42", chat_type="dm", user_id="42")):
            with self.subTest(origin=origin):
                self.session.origin = origin
                self.host.run_command("/tvbell", "on")
                self.assertEqual(list(self.snapshot.parent.iterdir()), [self.snapshot])

    def test_only_owner_can_clear_or_disable_and_reenable_ignores_history(self):
        self.host.run_command("/tvbell", "on")
        self.rows["telegram:42:101"] = report("first")
        self.write_index()
        self.wait_frame("standby", 1)
        self.session.origin = SessionOrigin("telegram", "88", chat_type="dm", user_id="88")
        self.host.run_command("/tvseen")
        self.host.run_command("/tvbell", "off")
        self.rows["telegram:42:102"] = report("second")
        self.write_index()
        self.wait_frame("standby", 2)
        self.session.origin = self.owner
        self.host.run_command("/tvbell", "off")
        self.wait_frame("standby", 0)
        self.rows["telegram:42:103"] = report("while disabled")
        self.write_index()
        self.host.run_command("/tvbell", "on")
        self.rows["telegram:42:104"] = report("after reactivation")
        self.write_index()
        self.wait_frame("standby", 1)
