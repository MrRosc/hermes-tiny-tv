"""Use a real Hermes SDK checkout. The host supplies disposable profiles."""

import importlib.util
import json
from pathlib import Path
import sys
import time
import unittest

from hermes_tiny_tv.wire import read

ROOT = Path(__file__).resolve().parents[1]
HAS_SDK = importlib.util.find_spec("hermes_sdk") is not None
if HAS_SDK:
    from hermes_sdk import tool, turn
    from hermes_sdk.testing import FakeServices, TestHost

    spec = importlib.util.spec_from_file_location("hermes_plugin_hermes_tiny_tv", ROOT / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)


@unittest.skipUnless(HAS_SDK, "add Hermes Agent v1.1.1 to PYTHONPATH to run SDK checks")
class SDKTests(unittest.TestCase):
    def host(self, senders=("42",), role="gateway"):
        services = FakeServices(settings={"allowed_senders": list(senders)}, process_role=role)
        host = TestHost(module.plugin, services=services, plugin_id="hermes-tiny-tv")
        self.enterContext(host)
        return host, services.data_dir / "status.json"

    def wait_state(self, path, state):
        deadline = time.monotonic() + 2
        while read(path) != state and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(read(path), state)
        record = json.loads(path.read_bytes())
        self.assertEqual(set(record), {"v", "state", "updated_ms"})
        self.assertNotIn("PRIVATE", str(record))

    def begin(self, host, sender="42", tid="PRIVATE-TURN"):
        args = dict(session_id="PRIVATE-SESSION", turn_id=tid, platform="telegram",
                    sender_id=sender, user_message="PRIVATE-INPUT",
                    conversation_history=[{"text":"PRIVATE-HISTORY"}], is_first_turn=False)
        self.assertEqual(host.fire_hook(turn.before_start, args), [None])

    def test_manifest(self):
        import yaml
        manifest = yaml.safe_load((ROOT / "plugin.yaml").read_text(encoding="utf8"))
        self.assertEqual(manifest["name"], "hermes-tiny-tv")
        self.assertEqual(manifest["provides_hooks"], sorted(s.hook.name for s in module.plugin.subscriptions))
        self.assertFalse(module.plugin.tools)
        self.assertFalse(module.plugin.wrappers)

    def test_private_content_and_cleanup(self):
        before = len(module._outputs)
        host, path = self.host()
        self.wait_state(path, "standby")
        self.begin(host)
        self.wait_state(path, "thinking")
        ids = dict(session_id="PRIVATE-SESSION", turn_id="PRIVATE-TURN")
        call = dict(**ids, tool_call_id="PRIVATE-CALL", tool_name="web_search", args={"q":"PRIVATE-ARGS"})
        self.assertEqual(host.fire_hook(tool.started, call), [None])
        self.wait_state(path, "searching")
        self.assertEqual(host.fire_hook(tool.finished, dict(**call, result="PRIVATE-OUTPUT", status="error")), [None])
        self.wait_state(path, "thinking")
        self.assertEqual(host.fire_hook(turn.end, dict(**ids, completed=True)), [None])
        self.wait_state(path, "done")
        self.assertEqual([p.name for p in path.parent.iterdir()], ["status.json"])
        self.doCleanups()
        self.assertEqual(len(module._outputs), before)

    def test_inactive_by_default_and_outside_gateway(self):
        for senders, role in [((), "gateway"), (("42",), "cli"), (("42",), "tui")]:
            host, path = self.host(senders, role)
            self.begin(host)
            self.assertFalse(path.exists())

    def test_gateway_to_simulated_display(self):
        from client import espd
        from client.themes import Theme
        from client.viewer import Source, USB
        from test_espd import Port, ack
        from test_viewer import connect

        board = Port()
        host, path = self.host()
        source, theme = Source(path, False), Theme()
        output = USB("mock", theme, lambda _: connect(board))
        self.addCleanup(output.close)
        seen = []

        def verify(state):
            self.wait_state(path, state)
            board.frame_response = ack(len(seen) + 1)
            self.assertTrue(output.tick(source))
            kind, number, jpeg = espd._decode(board.written[-1][:-1])
            self.assertEqual((kind, number), (3, len(seen) + 1))
            self.assertEqual(jpeg, theme.jpeg(state, 24576))
            seen.append(state)

        verify("standby")
        self.begin(host)
        verify("thinking")
        ids = dict(session_id="PRIVATE-SESSION", turn_id="PRIVATE-TURN")
        for i, (name, state) in enumerate([
            ("web_search", "searching"), ("read_file", "checking"),
            ("skill_view", "reviewing"), ("write_file", "coding"),
            ("terminal", "working"), ("delegate_task", "waiting"),
            ("clarify", "asking"), ("todo", "drafting")
        ]):
            call = dict(**ids, tool_call_id=str(i), tool_name=name, args={})
            host.fire_hook(tool.started, call)
            verify(state)
            host.fire_hook(tool.finished, dict(**call, result="PRIVATE"))
            verify("thinking")
        host.fire_hook(turn.end, dict(**ids, failed=True))
        verify("error")
        self.begin(host, tid="other")
        verify("thinking")
        host.fire_hook(turn.end, dict(ids, turn_id="other", completed=True))
        verify("done")
        self.assertEqual(len(set(seen)), 12)

    def test_untrusted_turn_never_drives_a_display(self):
        host, path = self.host()
        self.wait_state(path, "standby")
        self.begin(host, sender="88")
        ids = dict(session_id="PRIVATE-SESSION", turn_id="PRIVATE-TURN")
        host.fire_hook(tool.started, dict(**ids, tool_call_id="id", tool_name="patch", args={}))
        host.fire_hook(turn.end, dict(**ids, completed=True))
        self.assertEqual(read(path), "standby")
        self.begin(host, tid="authorized")
        self.wait_state(path, "thinking")
        host.fire_hook(turn.end, dict(**ids, completed=True))
        host.fire_hook(turn.end, dict(ids, turn_id="authorized", interrupted=True))
        self.wait_state(path, "standby")

    def test_concurrent_profiles_and_rejected_senders(self):
        a, ap = self.host()
        b, bp = self.host(("99",))
        self.wait_state(ap, "standby")
        self.wait_state(bp, "standby")
        self.begin(a)
        self.begin(b)
        self.wait_state(ap, "thinking")
        self.assertEqual(read(bp), "standby")
        self.begin(b, "99")
        self.wait_state(bp, "thinking")
        a.fire_hook(turn.end, dict(session_id="PRIVATE-SESSION", turn_id="PRIVATE-TURN", failed=True))
        self.wait_state(ap, "error")
        self.assertEqual(read(bp), "thinking")
