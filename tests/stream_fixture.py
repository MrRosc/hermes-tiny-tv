"""Synthetic gateway activity for a disposable, offline Hermes test profile."""

from pathlib import Path

EXPECTED = (
    ("standby", 0), ("thinking", 0),
    ("searching", 0), ("searching", 1), ("searching", 9), ("searching", 10), ("searching", 0),
    ("checking", 0), ("reviewing", 0), ("coding", 0), ("working", 0), ("waiting", 0),
    ("asking", 0), ("drafting", 0), ("error", 0), ("thinking", 0), ("done", 0),
)


def run(home: Path, send, record_cron_delivery):
    """Call send(status_path) once for each observed frame. Never contact Telegram."""
    import json
    import os
    import time

    from hermes_sdk import tool, turn
    from hermes_sdk.services import SessionOrigin
    from hermes_sdk.testing import FakeServices, FakeSession, TestHost
    from hermes_tiny_tv.wire import read_frame
    import test_sdk

    home = Path(home).resolve(strict=True)
    index = home / "state" / "rich_sent_index.json"
    if (Path(os.environ["HERMES_HOME"]).resolve() != home
            or index.exists()
            or index.is_symlink() or index.parent.is_symlink()):
        raise RuntimeError("The stream fixture requires a fresh disposable Hermes profile")

    owner = SessionOrigin("telegram", "42", chat_type="dm", user_id="42")
    session = FakeSession("demo", surface="telegram", origin=owner)
    services = FakeServices(profile_home=home, settings={"allowed_senders": ["42"]},
                            process_role="gateway", session=session)
    path = services.data_dir / "status.json"
    position = 0

    def emit():
        nonlocal position
        deadline = time.monotonic() + 3
        while read_frame(path) != EXPECTED[position]:
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Unexpected status at frame {position + 1}")
            time.sleep(0.01)
        send(path)
        position += 1

    def report(mid, title, *, user="42", parts=()):
        record_cron_delivery("telegram", user, "Cronjob Response: " + title + "\nSample",
                             {"message_id": str(mid), "continuation_message_ids": list(parts)})

    def begin(tid):
        ids = dict(session_id="demo", turn_id=tid)
        host.fire_hook(turn.before_start, dict(**ids, platform="telegram", sender_id="42",
                       user_message="Example", conversation_history=[], is_first_turn=False))
        emit()
        return ids

    with TestHost(test_sdk.module.plugin, services=services, plugin_id="hermes-tiny-tv") as host:
        emit()
        report(1, "History")
        host.run_command("/tvbell", "on")
        ids = begin("first")
        for num, name in enumerate(("web_search", "read_file", "skill_view", "write_file",
                                    "terminal", "delegate_task", "clarify", "todo")):
            call = dict(**ids, tool_call_id=str(num), tool_name=name, args={})
            host.fire_hook(tool.started, call)
            emit()
            if name == "web_search":
                report(2, "Foreign", user="88")
                report(3, "Split", parts=("4",))
                emit()
                rows = json.loads(index.read_bytes())
                if not all(rows[f"telegram:42:{n}"]["cron_delivery"] == "Cronjob Response: Split"
                           for n in (3, 4)) or "telegram:88:2" not in rows:
                    raise RuntimeError("Missing synthetic delivery markers")
                session.origin = SessionOrigin("telegram", "88", chat_type="dm", user_id="88")
                host.run_command("/tvseen_all")
                session.origin = owner
                for n in range(5, 13):
                    report(n, f"Digest {n}")
                emit()
                report(13, "Overflow")
                emit()
                host.run_command("/tvseen_all")
                emit()
            host.fire_hook(tool.finished, dict(**call, result="Example"))
        host.fire_hook(turn.end, dict(**ids, failed=True))
        emit()
        ids = begin("second")
        host.fire_hook(turn.end, dict(**ids, completed=True))
        emit()
    if position != len(EXPECTED):
        raise RuntimeError("Incomplete frame sequence")
