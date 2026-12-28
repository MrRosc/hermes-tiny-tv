"""Exercise the SSH reader locally with a disposable profile and no network."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from client.remote import reader_script, ssh_command
from hermes_tiny_tv.wire import MAX_AGE, MAX_BYTES


STATUS = "plugin-data/hermes-tiny-tv/status.json"


class SSHSourceTests(unittest.TestCase):
    def test_command_pins_the_interpreter_and_disables_forwarding(self):
        for target in ("viewer@lab.example", "dev-box"):
            with self.subTest(target=target):
                cmd = ssh_command(target)
                self.assertEqual(cmd[-2:], [target, "python3 -I -B -S -"])
                self.assertIn("-T", cmd)
                options = [part.removeprefix("-o") for part in cmd]
                for flag in ("BatchMode=yes", "StrictHostKeyChecking=yes",
                             "ForwardAgent=no", "ClearAllForwardings=yes"):
                    self.assertIn(flag, options)

    def test_rejects_ssh_options_and_shell_syntax(self):
        for target in ("", " ", "-V", "-oProxyCommand=x", "host -p 123", "user@",
                       "@host", "host\nother", "host;exit", "u@$(echo host)", "host|other"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                ssh_command(target)

    def test_reader_is_limited_to_the_plugin_status_path(self):
        for prefix in ("~/.hermes/", "/srv/hermes/"):
            script = reader_script(prefix + STATUS)
            self.assertIsInstance(script, bytes)
            compile(script, "<reader>", "exec")
        for path in ("", STATUS, "/tmp/status.json", "/home/user/../" + STATUS,
                     "~/profile\n/" + STATUS, "~/profile\x00/" + STATUS,
                     "~/" + STATUS + ".bak", "/srv/plugin-data/hermes-tiny-tv/bell.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                reader_script(path)

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.home / STATUS
        self.path.parent.mkdir(parents=True)

    def first_line(self):
        # Run the exact stdin program with a private home. A timed read works on
        # Windows, where select() does not support subprocess pipes.
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        with tempfile.TemporaryFile() as program, ThreadPoolExecutor(max_workers=1) as pool:
            program.write(reader_script("~/" + STATUS))
            program.seek(0)
            with subprocess.Popen([sys.executable, "-I", "-B", "-S", "-"], env=env,
                                  cwd=self.home, stdin=program, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as child:
                try:
                    line = pool.submit(child.stdout.readline, MAX_BYTES + 2).result(timeout=5)
                    self.assertTrue(line.endswith(b"\n"), "Missing or overlong status line")
                    return line.replace(b"\r\n", b"\n")
                finally:
                    if child.poll() is None:
                        child.kill()
                    child.wait(timeout=5)

    def test_preserves_original_timestamp_and_capped_count(self):
        for extras in ({"v": 1}, {"v": 2, "pending": 10}):
            with self.subTest(version=extras["v"]):
                sample = dict(extras, state="searching", updated_ms=time.time_ns() // 1_000_000 - 3000)
                original = (json.dumps(sample) + "\n").encode("ascii")
                self.path.write_bytes(original)
                self.assertEqual(json.loads(self.first_line()), sample)
                self.assertEqual(self.path.read_bytes(), original)

    def test_never_forwards_extra_fields_invalid_counts_or_stale_data(self):
        self.assertEqual(self.first_line(), b"-\n")
        now = time.time_ns() // 1_000_000
        record = dict(v=2, state="checking", pending=1, updated_ms=now)
        for overrides in ({"text": "PRIVATE"}, {"state": "PRIVATE"}, {"pending": True},
                          {"pending": 11}, {"updated_ms": now - (MAX_AGE + 1) * 1000}):
            with self.subTest(change=overrides):
                self.path.write_text(json.dumps(dict(record, **overrides)), encoding="ascii")
                self.assertEqual(self.first_line(), b"-\n")
        self.path.write_bytes(b"PRIVATE" * MAX_BYTES)
        self.assertEqual(self.first_line(), b"-\n")

    def test_duplicate_fields_cannot_hide_a_private_value(self):
        now = time.time_ns() // 1_000_000
        self.path.write_text('{"v":1,"state":"PRIVATE","state":"thinking","updated_ms":'
                             + str(now) + '}', encoding="ascii")
        self.assertEqual(self.first_line(), b"-\n")
