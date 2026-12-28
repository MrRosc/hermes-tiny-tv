"""In-memory activity arbitration with a separate writer and explicit bell controls."""

from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
import threading
import time

from .bell import Bell
from .wire import FINAL_SECONDS, HEARTBEAT, publish


_TOOL_STATES = {
    "coding": {"patch", "write_file", "execute_code", "apply_patch"},
    "searching": {"search_files", "session_search", "web_search", "web_extract", "browser_exec"},
    "asking": {"clarify"},
    "waiting": {"delegate_task"},
    "standby": {"process", "process_manage"},
    "checking": {"read_file", "vision_analyze"},
    "reviewing": {"skill_view"},
    "drafting": {"todo", "todo_list"},
}
BY_NAME = {name: state for state, tools in _TOOL_STATES.items() for name in tools}
TURN_TIMEOUT = 6 * 3600  # Last resort if the host never emits turn.end.


def _id(value):
    return isinstance(value, str) and 0 < len(value) <= 512 and bool(value.strip())


def _sender(value):
    if type(value) not in (int, str):
        return None
    value = str(value)
    if value.isascii() and value.isdigit() and len(value) <= 20 and not value.startswith("0"):
        return value
    return None


def allowed_senders(raw):
    if not isinstance(raw, (list, tuple)):
        return frozenset()
    return frozenset(key for value in raw if (key := _sender(value)))


@dataclass
class Turn:
    turn_id: str
    changed: float
    calls: dict[str, str] = field(default_factory=dict)

    @property
    def state(self):
        return next(reversed(self.calls.values()), "thinking")


class Activity:
    """Keep only the current authorized turn per session, ordered by last activity."""

    def __init__(self, senders):
        self.senders = allowed_senders(senders)
        self.active: OrderedDict[str, Turn] = OrderedDict()
        self.final = ("standby", 0.0)

    def begin(self, event, now):
        sid, tid = event.session_id, event.turn_id
        if (event.platform != "telegram" or _sender(event.sender_id) not in self.senders
                or not _id(sid) or not _id(tid) or event.parent_session_id):
            return False
        previous = self.active.get(sid)
        if previous and previous.turn_id == tid:
            return False
        self.active[sid] = Turn(tid, now)
        self.active.move_to_end(sid)
        self.final = ("standby", 0.0)
        return True

    def _match(self, event):
        if not _id(event.session_id) or not _id(event.turn_id):
            return None
        turn = self.active.get(event.session_id)
        return turn if turn and turn.turn_id == event.turn_id else None

    def tool(self, event, now, *, started):
        turn = self._match(event)
        if not turn or not _id(event.tool_call_id):
            return False
        if started:
            if event.tool_call_id in turn.calls or not _id(event.tool_name):
                return False
            turn.calls[event.tool_call_id] = BY_NAME.get(event.tool_name, "working")
        elif turn.calls.pop(event.tool_call_id, None) is None:
            return False
        turn.changed = now
        self.active.move_to_end(event.session_id)
        return True

    def end(self, event, now):
        if not self._match(event):
            return False
        del self.active[event.session_id]
        if not self.active:
            state = "standby"
            if not event.interrupted:
                if event.failed is True:
                    state = "error"
                elif event.completed is True:
                    state = "done"
            self.final = (state, now + FINAL_SECONDS)
        return True

    def current(self, now):
        for sid, turn in list(self.active.items()):
            if now - turn.changed >= TURN_TIMEOUT:
                del self.active[sid]
        if self.active:
            return next(reversed(self.active.values())).state
        return self.final[0] if now < self.final[1] else "standby"


class Output:
    """One coalescing writer. Agent event hooks never wait for disk access."""

    def __init__(self, directory: Path, senders, home: Path | None = None):
        self.path = directory / "status.json"
        self.activity = Activity(senders)
        owners = self.activity.senders
        self.bell = (Bell(directory, home, next(iter(owners)))
                     if len(owners) == 1 and home is not None else None)
        self._wake = threading.Condition()
        self.picker = threading.Lock()
        self._closed = False
        self._dirty = True
        self._thread = threading.Thread(target=self._write, daemon=True, name="hermes-tiny-tv")
        self._thread.start()

    def update(self, callback, event, **options):
        with self._wake:
            if not self._closed and callback(self.activity, event, time.monotonic(), **options):
                self._dirty = True
                self._wake.notify()

    def idle_for_picker(self):
        with self._wake:
            return not self._closed and not self.activity.active

    def bell_command(self, action, target=None):
        if self.bell is None:
            return "The TV bell needs exactly one Telegram owner."
        result = self.bell.command(action, target)
        with self._wake:
            self._dirty = True
            self._wake.notify()
        return result

    def _write(self):
        pending = 0
        refresh_at = 0.0
        while True:
            with self._wake:
                now = time.monotonic()
                closing = self._closed
                state = "standby" if closing else self.activity.current(now)
                write = closing or self._dirty or now >= refresh_at
                self._dirty = False
                final_until = self.activity.final[1] if state in ("done", "error") else None
            count = self.bell.refresh() if self.bell and not closing else 0
            try:
                if write or count != pending:
                    publish(self.path, state, count)
                    refresh_at = now + HEARTBEAT
                    pending = count
            except OSError:
                refresh_at = now + 1
            if closing:
                return
            with self._wake:
                next_tick = min(now + 1, refresh_at)
                if final_until is not None:
                    next_tick = min(next_tick, final_until)
                self._wake.wait_for(lambda: self._closed or self._dirty,
                                    timeout=max(0, next_tick - time.monotonic()))
                if final_until is not None and time.monotonic() >= final_until:
                    self._dirty = True

    def close(self):
        with self._wake:
            self._closed = True
            self._wake.notify()
        self._thread.join(timeout=2)
