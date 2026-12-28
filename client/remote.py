"""Optional viewer-side transport over one existing OpenSSH connection."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import threading
import time

from hermes_tiny_tv import reader

STATUS = "plugin-data/hermes-tiny-tv/status.json"
DEFAULT_STATUS = "~/.hermes/" + STATUS


def ssh_command(target: str) -> list[str]:
    """Use a trusted SSH host alias. Credentials and ports stay in OpenSSH."""
    name = r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}"
    if not isinstance(target, str) or not re.fullmatch(rf"(?:{name}@)?{name}", target):
        raise ValueError("Expected an SSH alias or user@host. Set ports and keys in SSH config.")
    exe = "ssh"
    if os.name == "nt":
        exe = str(Path(os.environ["SystemRoot"]) / "System32" / "OpenSSH" / "ssh.exe")
    return [exe, "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes", "-o", "ForwardX11=no",
            "-o", "UpdateHostKeys=no", "-o", "PermitLocalCommand=no", "-o", "ControlPath=none",
            "-o", "ConnectTimeout=7", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2",
            target, "python3 -I -B -S -"]


def reader_script(status: str) -> bytes:
    """The path is a Python string literal on stdin. The remote command is constant."""
    if (not isinstance(status, str) or not status.startswith(("/", "~/"))
            or not status.endswith("/" + STATUS) or ".." in PurePosixPath(status).parts
            or not status.isprintable() or "\\" in status or len(status) > 2048):
        raise ValueError("Use an absolute or ~/ path ending in /" + STATUS)
    code = Path(reader.__file__).read_text(encoding="utf-8")
    return (code + "\nserve(Path(" + ascii(status) + ").expanduser())\n").encode("utf-8")


def parse_line(line: bytes) -> bytes:
    """Read one bounded record or a marker indicating an offline gateway."""
    if line == b"-\n":
        return b""
    if (not line.endswith(b"\n") or len(line) > reader.MAX_BYTES + 1
            or reader.decode_frame(line[:-1]) is None):
        raise ValueError("Invalid or expired SSH snapshot")
    return line[:-1]


class SSHFeed:
    """Receive on a background thread. Never create a local copy of the profile."""

    def __init__(self, target: str, status: str = DEFAULT_STATUS):
        self.command = ssh_command(target)
        self.program = reader_script(status)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._child = None
        self._deadline = 0.0
        self._payload = b""
        self._thread = threading.Thread(target=self._run, daemon=True, name="tv-ssh")

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        with self._lock:
            self._cancel()
        self._thread.join(timeout=3)

    def _cancel(self):
        self._payload = b""
        if self._child is not None and self._child.poll() is None:
            try:
                self._child.kill()
            except OSError:
                pass

    def latest(self) -> tuple[str, int] | None:
        with self._lock:
            if self._child is not None and time.monotonic() >= self._deadline:
                self._cancel()
            payload = self._payload
        return reader.decode_frame(payload) if payload else None

    def _receive(self):
        child = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, creationflags=getattr(
                                     subprocess, "CREATE_NO_WINDOW", 0))
        with child:
            try:
                with self._lock:
                    self._child = child
                    self._deadline = time.monotonic() + reader.MAX_AGE
                    if self._stop.is_set():
                        return
                child.stdin.write(self.program)
                child.stdin.close()
                while not self._stop.is_set():
                    line = child.stdout.readline(reader.MAX_BYTES + 2)
                    if not line:
                        break
                    payload = parse_line(line)
                    with self._lock:
                        if self._stop.is_set():
                            return
                        self._payload = payload
                        self._deadline = time.monotonic() + reader.MAX_AGE
            finally:
                with self._lock:
                    self._cancel()
                    self._child = None

    def _run(self):
        wait = 1
        warned = False
        while not self._stop.is_set():
            start = time.monotonic()
            try:
                self._receive()
            except (OSError, ValueError):
                pass
            if self._stop.is_set():
                break
            if time.monotonic() - start > reader.MAX_AGE:
                wait, warned = 1, False
            if not warned:
                print("SSH offline. Check host trust, key access, Python and clocks. Retrying.",
                      file=sys.stderr)
                warned = True
            self._stop.wait(wait)
            wait = min(30, wait * 2)
