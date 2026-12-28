"""Run from the repository root with python -m client --help."""

import argparse
from contextlib import nullcontext
from pathlib import Path
import sys
import time

from hermes_tiny_tv.wire import STATES

from .espd import valid_port
from .remote import DEFAULT_STATUS, SSHFeed
from .themes import PULSE_COLORS, Theme
from .viewer import Source, USB, preview


def main(argv=None):
    parser = argparse.ArgumentParser(description="Hermes Tiny TV viewer for local or remote status.")
    parser.add_argument("--theme", type=Path, help="Directory containing a data-only theme")
    parser.add_argument("--status", help="Local status.json or remote path with --ssh")
    parser.add_argument("--ssh", help="Trusted OpenSSH alias or user@host for a remote gateway")
    parser.add_argument("--demo", action="store_true", help="18 seconds, sample bells only offline")
    parser.add_argument("--grid", action="store_true", help="Preview all twelve frames with sample counts")
    parser.add_argument("--check", action="store_true", help="Check all states, counts and pulse levels offline")
    parser.add_argument("--port", help="Use an explicit ESPD device instead of a window")
    args = parser.parse_args(argv)
    if args.port is not None and not valid_port(args.port):
        parser.error("specify a local serial port such as COM12")
    if args.grid or args.check:
        if args.port or args.status or args.ssh is not None or args.demo or (args.grid and args.check):
            parser.error("--grid and --check are standalone offline modes")
    elif not args.status and args.ssh is None and not args.demo:
        parser.error("choose --demo, --status FILE, --ssh HOST, --grid or --check")
    try:
        theme = Theme(args.theme)
        if args.check:
            for state in STATES:
                static = [len(theme.jpeg(state, 24576, n)) for n in range(10)]
                largest = max(*static, *map(len, theme.pulse_jpegs(state, 24576)))
                print(f"{state:10} {largest:5} / 24576 bytes (largest of {10 + len(PULSE_COLORS)} variants)")
            return 0
        if args.port:
            try:
                import serial  # noqa: F401
            except ImportError:
                parser.error("USB output needs pyserial. See client/requirements.txt.")
        remote = args.ssh is not None
        path = Path(args.status) if args.status and not remote else None
        connection = SSHFeed(args.ssh, args.status or DEFAULT_STATUS) if remote else nullcontext()
        with connection as feed:
            source = Source(path, args.demo, receive=feed.latest if feed else None)
            if not args.port:
                preview(theme, source, args.grid)
                return 0
            return run_usb(USB(args.port, theme), source)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, ImportError) as exc:
        print(f"Hermes Tiny TV: {exc}", file=sys.stderr)
        return 1


def run_usb(output, source):
    error = None
    try:
        while True:
            try:
                if not output.tick(source):
                    return 0
                if output.screen is not None and error:
                    print("USB reconnected", file=sys.stderr)
                    error = None
            except OSError as exc:
                if not source.live:
                    raise
                if error != str(exc):
                    print(f"USB unavailable ({exc}). Retrying the same port.", file=sys.stderr)
                    error = str(exc)
            time.sleep(0.08)
    finally:
        output.close()


if __name__ == "__main__":
    raise SystemExit(main())
