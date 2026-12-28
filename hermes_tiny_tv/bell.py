"""Opt-in Telegram cron markers. Keep all matching and acknowledgement on the gateway."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import tempfile
import threading


# Hermes 1.1.1 keeps up to 1,000 reply-index entries. We only need two fields:
# the entry key and the first-line cron marker. This file format is version-specific.
MAX_MARKERS = 1000
MAX_INDEX = 8 * 1024 * 1024
PREFIX = "Cronjob Response: "
MAX_COUNT = 10  # 9+
_INVALID = (OSError, ValueError, RuntimeError)


def _digest(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _file(path: Path, limit: int):
    """Reject links, unusual files and oversized inputs before parsing."""
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError("Unsupported bell file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _read(path: Path, limit: int) -> dict:
    _file(path, limit)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Not a regular file")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Oversized bell file")
    value = json.loads(data.decode("utf-8"))
    if type(value) is not dict:
        raise ValueError("Invalid bell file")
    return value


def _save(path: Path, value: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent,
                                      prefix=".bell-", delete=False)
    try:
        with tmp:
            json.dump(value, tmp, separators=(",", ":"))
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _tokens(items, maximum):
    if not isinstance(items, list) or len(items) > maximum:
        raise ValueError("Invalid bell state")
    for item in items:
        if (not isinstance(item, str) or len(item) != 64
                or any(ch not in "0123456789abcdef" for ch in item)):
            raise ValueError("Invalid bell state")
    return list(dict.fromkeys(items))


class Bell:
    """A single owner per display. Nothing reads the shared index before explicit opt-in."""

    def __init__(self, data_dir: Path, home: Path, owner: str):
        self.path = data_dir / "bell.json"
        self.index = home / "state" / "rich_sent_index.json"
        self._prefix = "telegram:" + owner + ":"
        self._owner = _digest(self._prefix)
        self._lock = threading.Lock()
        self._enabled = self._blocked = self._unavailable = False
        self._seen: list[str] = []
        self._pending: set[str] = set()
        self._signature = None
        try:
            record = _read(self.path, 128 * 1024)
            if (type(record.get("v")) is not int or record["v"] != 1
                    or record.get("owner") != self._owner):
                raise ValueError("Different bell owner or version")
            self._seen = _tokens(record.get("seen"), MAX_MARKERS)
            self._pending = set(_tokens(record.get("pending"), MAX_COUNT))
            self._enabled = True
        except FileNotFoundError:
            pass
        except _INVALID:
            self._blocked = True

    def _markers(self, *, first=False):
        # A missing index is normal on a new profile. Do not forget existing
        # acknowledgements if an index disappears during a restart.
        try:
            if self.index.parent.resolve() != self.index.parent.absolute():
                raise ValueError("Unexpected directory link")
            signature = _file(self.index, MAX_INDEX)
        except FileNotFoundError:
            if first:
                return {}, None
            raise
        if not first and self._signature == signature:
            return None, signature
        records = _read(self.index, MAX_INDEX)
        if len(records) > MAX_MARKERS:
            raise ValueError("Unknown index size")
        markers = {}
        for key, entry in records.items():
            if not key.startswith(self._prefix) or not isinstance(entry, dict):
                continue
            mid = key[len(self._prefix):]
            title = entry.get("cron_delivery")
            if (not mid.isascii() or not mid.isdecimal() or mid.startswith("0") or len(mid) > 20
                    or not isinstance(title, str) or not title.startswith(PREFIX)
                    or not title[len(PREFIX):].strip() or len(title) > 1024):
                continue
            markers[_digest(key)] = _digest(title)
        return markers, signature

    def _commit(self, seen, pending):
        if not self._enabled or seen != self._seen or pending != self._pending:
            _save(self.path, {"v": 1, "owner": self._owner, "seen": seen,
                              "pending": sorted(pending)})
        self._seen, self._pending = seen, pending

    def refresh(self) -> int:
        with self._lock:
            if not self._enabled:
                return 0
            try:
                markers, signature = self._markers()
                if markers is not None:
                    pending = self._pending.copy()
                    seen = set(self._seen)
                    for key, title in markers.items():
                        if key not in seen and len(pending) < MAX_COUNT:
                            pending.add(title)
                    # Keep recent confirmations across an empty or truncated index.
                    history = [key for key in self._seen if key not in markers]
                    self._commit((history + list(markers))[-MAX_MARKERS:], pending)
                    self._signature = signature
                self._unavailable = False
            except _INVALID:
                # A read error is not an acknowledgement. Keep the last confirmed count.
                self._unavailable = True
            return len(self._pending)

    def command(self, action: str) -> str:
        with self._lock:
            try:
                if action == "off":
                    self.path.unlink(missing_ok=True)
                    self._enabled = self._blocked = self._unavailable = False
                    self._seen.clear()
                    self._pending.clear()
                    self._signature = None
                    return "TV bell off. Local bell data removed."
                if self._blocked:
                    return "Bell settings changed or unreadable. Reset with /tvbell off first."
                if action == "on" and not self._enabled:
                    markers, signature = self._markers(first=True)
                    self._commit(list(markers), set())
                    self._signature = signature
                    self._enabled = True
                    self._unavailable = signature is None
                    return ("TV bell on for new scheduled reports. Use /tvseen to clear."
                            + (" Waiting for a Hermes delivery index." if signature is None else ""))
                if not self._enabled:
                    return "TV bell off. /tvbell on reads the local Hermes reply index for cron markers."
                if action == "seen":
                    # Clear only observed items. New arrivals since the last poll stay pending.
                    self._commit(self._seen, set())
                    return "TV bell cleared."
                count = len(self._pending)
                return (f"TV bell on. Pending report titles: {count if count < 10 else '9+'}."
                        + (" Delivery index unavailable." if self._unavailable else "")
                        + " /tvseen clears the bell. /tvbell off disables it.")
            except _INVALID:
                return "Bell storage unavailable. No change saved."
