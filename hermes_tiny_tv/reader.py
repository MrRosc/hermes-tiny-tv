"""Read-only snapshot decoder shared by the local viewer and the SSH reader."""

import json
import os
from pathlib import Path
import stat
import time

STATES = (
    "standby", "thinking", "coding", "searching", "working", "waiting",
    "error", "done", "checking", "asking", "reviewing", "drafting",
)
HEARTBEAT = 4
MAX_AGE = 13
FINAL_SECONDS = 2
MAX_BYTES = 160


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field")
    return obj


def _record(payload: bytes, now_ms: int | None):
    if len(payload) > MAX_BYTES:
        return None
    try:
        data = json.loads(payload.decode("ascii"), object_pairs_hook=_unique)
    except ValueError:
        return None
    if not isinstance(data, dict) or type(data.get("v")) is not int:
        return None
    fields = {"v", "state", "updated_ms"}
    if data["v"] == 2:
        fields.add("pending")
        pending = data.get("pending")
        if type(pending) is not int or not 1 <= pending <= 10:
            return None
    elif data["v"] != 1:
        return None
    if set(data) != fields or data["state"] not in STATES:
        return None
    if type(data["updated_ms"]) is not int:
        return None
    if now_ms is None:
        now_ms = time.time_ns() // 1_000_000
    age = now_ms - data["updated_ms"]
    if not -1000 <= age < MAX_AGE * 1000:
        return None
    if data["state"] in {"done", "error"} and age >= FINAL_SECONDS * 1000:
        data["state"] = "standby"
    return data


def _bytes(path: Path) -> bytes:
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            return b""
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(path, flags | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                return b""
            return stream.read(MAX_BYTES + 1)
    except OSError:
        return b""


def decode_frame(payload: bytes, *, now_ms: int | None = None) -> tuple[str, int] | None:
    record = _record(payload, now_ms)
    return (record["state"], record.get("pending", 0)) if record else None


def read_frame(path: Path, *, now_ms: int | None = None) -> tuple[str, int] | None:
    return decode_frame(_bytes(path), now_ms=now_ms)


def status_line(path: Path) -> bytes:
    """Serialize only validated fields. Never send the original file contents."""
    record = _record(_bytes(path), None)
    if record is None:
        return b"-\n"
    return json.dumps(record, separators=(",", ":")).encode("ascii") + b"\n"


def serve(path: Path) -> None:
    """Write only changes and heartbeats. The SSH client owns the connection."""
    import sys

    previous = None
    deadline = 0.0
    try:
        while True:
            now = time.monotonic()
            line = status_line(path)
            if line != previous or now >= deadline:
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
                previous, deadline = line, now + HEARTBEAT
            time.sleep(0.2)
    except BrokenPipeError:
        return
