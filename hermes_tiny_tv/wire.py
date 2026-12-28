"""One private, expiring snapshot. The receiver never loads data as code."""

import json
import os
from pathlib import Path
import tempfile
import time

from .reader import FINAL_SECONDS, HEARTBEAT, MAX_AGE, MAX_BYTES, STATES, read_frame


def publish(path: Path, state: str, pending: int = 0) -> None:
    if state not in STATES:
        raise ValueError("Unknown display state")
    if type(pending) is not int or pending < 0:
        raise ValueError("Expected a nonnegative integer")
    path.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    record = {"v": 1, "state": state, "updated_ms": time.time_ns() // 1_000_000}
    if pending:
        record.update(v=2, pending=min(pending, 10))
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".hermes-tiny-tv-", delete=False)
    try:
        with tmp:
            tmp.write(json.dumps(record, separators=(",", ":")).encode("ascii") + b"\n")
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def read(path: Path, *, now_ms: int | None = None) -> str | None:
    """Activity-only convenience API."""
    frame = read_frame(path, now_ms=now_ms)
    return frame[0] if frame else None
