"""Opt-in Telegram cron markers. Keep all matching and acknowledgement on the gateway."""

from __future__ import annotations

from datetime import datetime, timezone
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
MAX_COUNT = 10  # Wire and display limit only.
MAX_STORE = 256 * 1024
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
        self._pending: dict[str, str] = {}  # Scoped message digest -> title digest
        self._legacy: set[str] = set()  # v1 had no reliable message-to-title binding.
        self._full = False
        self._signature = None
        try:
            record = _read(self.path, MAX_STORE)
            if (type(record.get("v")) is not int or record["v"] not in (1, 2)
                    or record.get("owner") != self._owner):
                raise ValueError("Different bell owner or version")
            self._seen = _tokens(record.get("seen"), MAX_MARKERS)
            if record["v"] == 1:
                self._legacy = set(_tokens(record.get("pending"), MAX_COUNT))
            else:
                items = record.get("pending")
                if not isinstance(items, dict):
                    raise ValueError("Invalid pending messages")
                _tokens(list(items), MAX_MARKERS)
                _tokens(list(items.values()), MAX_MARKERS)
                self._pending = items
                self._legacy = set(_tokens(record.get("legacy"), MAX_COUNT))
            self._enabled = True
        except FileNotFoundError:
            pass
        except _INVALID:
            self._blocked = True

    def _markers(self, *, first=False, labels=None):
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
        if not first and labels is None and self._signature == signature and not self._full:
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
            token = _digest(key)
            markers[token] = _digest(title)
            if labels is not None and self._pending.get(token) == markers[token]:
                # Only the authorized picker needs transient display names.
                clean = " ".join("".join(c if c.isprintable() else " "
                                         for c in title[len(PREFIX):]).split())
                stamp = entry.get("ts")
                when = ""
                if type(stamp) is int and 0 < stamp < 4_102_444_800:
                    when = datetime.fromtimestamp(stamp, timezone.utc).strftime("%m-%d %H:%M UTC ")
                labels.append((int(mid), token, when + (clean[:36] or "Report")))
        return markers, signature

    def _commit(self, seen, pending, *, legacy=None):
        if legacy is None:
            legacy = self._legacy
        if (not self._enabled or seen != self._seen or pending != self._pending
                or legacy != self._legacy):
            _save(self.path, {"v": 2, "owner": self._owner, "seen": seen,
                              "pending": pending, "legacy": sorted(legacy)})
        self._seen, self._pending, self._legacy = seen, pending, legacy

    def _count(self):
        return len(self._legacy.union(self._pending.values()))

    def refresh(self) -> int:
        with self._lock:
            if not self._enabled:
                return 0
            try:
                markers, signature = self._markers()
                if markers is not None:
                    pending = self._pending.copy()
                    seen = set(self._seen)
                    deferred = set()
                    for key, title in markers.items():
                        if key in seen or key in pending:
                            continue
                        if len(pending) >= MAX_MARKERS:
                            deferred.add(key)
                        else:
                            pending[key] = title
                    # Never mark a deferred notification as acknowledged. Retry
                    # while it remains in the index, even if the file is unchanged.
                    history = [key for key in self._seen if key not in markers]
                    history.extend(key for key in markers if key not in deferred)
                    self._commit(history[-MAX_MARKERS:], pending)
                    self._signature = signature
                    self._full = bool(deferred)
                self._unavailable = False
            except _INVALID:
                self._unavailable = True
            return min(self._count(), MAX_COUNT)

    def choices(self):
        """Snapshot a menu for the owner's DM. Never hold the lock while asking."""
        with self._lock:
            if not self._enabled or not self._pending:
                return []
            labels = []
            try:
                self._markers(labels=labels)
            except _INVALID:
                return []
            return [(key, f"{title} (#{mid})")
                    for mid, key, title in sorted(labels, reverse=True)]

    def command(self, action: str, target: str | None = None) -> str:
        with self._lock:
            try:
                if action == "off":
                    self.path.unlink(missing_ok=True)
                    self._enabled = self._blocked = self._unavailable = self._full = False
                    self._seen.clear()
                    self._pending.clear()
                    self._legacy.clear()
                    self._signature = None
                    return "TV bell off. Local bell data removed."
                if self._blocked:
                    return "Bell settings changed or unreadable. Reset with /tvbell off first."
                if action == "on" and not self._enabled:
                    markers, signature = self._markers(first=True)
                    self._commit(list(markers), {})
                    self._signature = signature
                    self._enabled = True
                    self._unavailable = signature is None
                    return ("TV bell on for new scheduled reports. Tap /tvseen to choose one."
                            + (" Waiting for a Hermes delivery index." if signature is None else ""))
                if not self._enabled:
                    return "TV bell off. /tvbell on reads the local Hermes reply index for cron markers."
                if action == "all":
                    # Do not refresh here. Later arrivals must remain pending.
                    self._commit(self._seen, {}, legacy=set())
                    return "All tracked TV notifications cleared."
                if action == "one":
                    if target not in self._pending:
                        return "That message is not pending. Nothing cleared."
                    pending = self._pending.copy()
                    del pending[target]
                    self._commit(self._seen, pending)
                    if self._count() == 0:
                        return "Report acknowledged. TV bell cleared."
                    return f"Message acknowledged. Pending titles: {self._count()}."
                count = self._count()
                status = f"TV bell on. Pending report titles: {count if count < 10 else '9+'}."
                if len(self._pending) > len(set(self._pending.values())):
                    status += f" Pending messages: {len(self._pending)}."
                if self._unavailable:
                    status += " Delivery index unavailable."
                if self._full:
                    status += " Queue full. More messages may appear after clearing."
                if self._legacy:
                    status += " Older alerts lack message IDs. Review all before /tvseen_all."
                return status + " /tvseen selects one. /tvseen_all clears all. /tvbell off disables alerts."
            except _INVALID:
                return "Bell storage unavailable. No change saved."
