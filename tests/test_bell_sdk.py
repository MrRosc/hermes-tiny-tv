"""Exercise private Telegram bell commands on a disposable Hermes profile."""

import json
import time
import unittest
from unittest.mock import patch

from hermes_tiny_tv.wire import read_frame
import test_sdk

if test_sdk.HAS_SDK:
    from hermes_sdk import CommandContext, gateway, tool, turn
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

    def dispatch(self, mid, text="/tvseen", **source):
        origin = dict(platform="telegram", chat_type="dm", chat_id="42", user_id="42")
        origin.update(source)
        event = dict(text=text, message_id="9999", source=origin, reply_to_message_id=mid)
        result, = self.host.fire_hook(gateway.before_dispatch, {"event": event})
        return result

    def acknowledge(self, mid):
        result = self.dispatch(mid)
        self.assertEqual(result["action"], "rewrite")
        command, token = result["text"].split()
        self.assertEqual(command, "/tvseen")
        return self.host.run_command(command, token)

    def start_reports(self, *titles):
        self.host.run_command("tvbell", "on")
        for mid, name in enumerate(titles, 101):
            self.rows[f"telegram:42:{mid}"] = report(name)
        self.write_index()
        self.wait_frame("standby", min(len(set(titles)), 10))

    def test_pre_auth_route_never_acknowledges_or_rewrites_ordinary_text(self):
        self.start_reports("A", "B")
        for text in ("/tvseen_all", "hello /tvseen", "/tvseen wrong", "/tvbell", "hello"):
            self.assertIsNone(self.dispatch(101, text))
        for ref in (None, "", "001", -1, 0, "12:3", "9"*21):
            self.assertIsNone(self.dispatch(ref))
        for bad in ({"user_id": "99"}, {"chat_id": "99"}, {"platform": "discord"},
                    {"chat_type": "group"}, {"user_id": "99", "chat_id": "99"}):
            self.assertIsNone(self.dispatch(101, **bad))
        data = self.snapshot.parent / "bell.json"
        before = data.read_bytes()
        result = self.dispatch("101", "/tvseen@ExampleBot")
        self.assertTrue(result["text"].startswith("/tvseen@ExampleBot ref-"))
        self.assertEqual(before, data.read_bytes())
        self.session.origin = SessionOrigin("telegram", "88", chat_type="dm", user_id="88")
        self.assertIn("only", self.host.run_command("tvseen", result["text"].split()[1]))
        self.assertIn("only", self.host.run_command("tvseen_all"))
        self.assertEqual(before, data.read_bytes())

    def test_reply_then_all_with_new_arrival_and_stale_message(self):
        self.start_reports("A", "B")
        self.assertIn("Nothing cleared", self.acknowledge(100))
        self.assertIn("Nothing cleared", self.acknowledge("999"))
        self.assertIn("acknowledged", self.acknowledge("101"))
        self.wait_frame("standby", 1)
        self.rows["telegram:42:103"] = report("A")
        self.write_index()
        self.wait_frame("standby", 2)
        self.assertIn("Nothing cleared", self.acknowledge(101))
        self.assertIn("without arguments", self.host.run_command("tvseen", "101"))
        self.assertIn("no arguments", self.host.run_command("tvseen_all", "anything"))
        self.assertIn("2", self.host.run_command("tvbell"))
        self.host.run_command("tvseen_all")
        self.wait_frame("standby", 0)

    def test_picker_page_cancel_and_select_by_stable_message(self):
        self.start_reports(*("Digest " + str(n) for n in range(7)))
        for reply in ("cancel", None, "arbitrary", "newer"):
            with patch.object(CommandContext, "ask_choice", return_value=reply):
                self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
        self.assertIn("7", self.host.run_command("tvbell"))
        pages = []

        def pick(ctx, title, options):
            pages.append([c.label for c in options])
            if len(pages) == 1:
                self.assertIn("#107", options[0].label)
                return "older"
            self.assertIn("#102", options[0].label)
            return options[0].value

        with patch.object(CommandContext, "ask_choice", pick):
            self.host.run_command("tvseen")
        self.assertEqual(len(pages), 2)
        self.wait_frame("standby", 6)
        self.assertIn("Nothing cleared", self.acknowledge(102))

    def test_picker_unavailable_single_message_never_auto_clears(self):
        self.start_reports("One")
        self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
        with patch.object(CommandContext, "ask_choice", side_effect=RuntimeError):
            self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
        self.assertIn("1", self.host.run_command("tvbell"))
        self.assertIn("cleared", self.acknowledge(101))
        self.wait_frame("standby", 0)

    def test_picker_does_not_hold_locks_or_clear_newer_named_delivery(self):
        self.start_reports("Same")
        def choose(ctx, title, choices):
            self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
            self.host.run_command("tvseen_all")
            self.wait_frame("standby", 0)
            self.rows["telegram:42:102"] = report("Same")
            self.write_index()
            self.wait_frame("standby", 1)
            return choices[0].value
        with patch.object(CommandContext, "ask_choice", choose):
            self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
        self.assertIn("1", self.host.run_command("tvbell"))
        self.assertIn("cleared", self.acknowledge(102))

    def test_picker_rechecks_owner_and_sanitizes_private_labels(self):
        self.start_reports("SECRET\n\u202etitle" + "x"*100)
        def choose(ctx, title, choices):
            self.assertNotIn("\n", choices[0].label)
            self.assertNotIn("\u202e", choices[0].label)
            self.assertLess(len(choices[0].label), 80)
            self.assertIn("UTC", choices[0].label)
            self.session.origin = SessionOrigin("telegram", "88", chat_type="dm", user_id="88")
            return choices[0].value
        with patch.object(CommandContext, "ask_choice", choose):
            self.assertIn("Nothing cleared", self.host.run_command("tvseen"))
        self.session.origin = self.owner
        self.assertIn("1", self.host.run_command("tvbell"))
        self.assertNotIn(b"SECRET", (self.snapshot.parent / "bell.json").read_bytes())

    def test_commands_can_run_while_hermes_is_busy(self):
        policies = {c.name.lstrip("/"): c.busy_policy for c in test_sdk.module.plugin.extensions}
        self.assertEqual(policies, {"tvbell": "dispatch", "tvseen": "dispatch",
                                    "tvseen_all": "dispatch"})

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
        self.assertIn("Nothing cleared", self.host.run_command("/tvseen"))
        self.acknowledge(103)
        check_usb(3, 1)
        self.host.run_command("/tvseen_all")
        check_usb(4, 0)
        self.rows["telegram:42:108"] = report("SECRET briefing")
        self.write_index()
        check_usb(5, 1)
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
        self.host.run_command("/tvseen_all")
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
