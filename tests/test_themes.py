"""Temporary test fixtures only. No USB device, user theme or connection required."""

import json
import stat
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from client.themes import STATES, Theme


class ThemeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def config(self, obj):
        (self.folder / "theme.json").write_text(json.dumps(obj), encoding="utf-8")

    def test_text_only_baseline_jpegs(self):
        self.assertEqual(STATES, tuple(
            "standby thinking coding searching working waiting error done checking "
            "asking reviewing drafting".split()
        ))
        theme = Theme()
        outputs = set()
        for state in STATES:
            with self.subTest(state=state):
                frame = theme.render(state)
                self.assertEqual(frame.mode, "RGB")
                x0, y0, x1, y1 = frame.getbbox()
                self.assertTrue(14 <= x0 < x1 <= 226)
                self.assertTrue(105 <= y0 < y1 <= 135)
                payload = theme.jpeg(state, 24576)
                self.assertLessEqual(len(payload), 24576)
                self.assertIn(b"\xff\xc0", payload)
                with Image.open(BytesIO(payload)) as decoded:
                    self.assertEqual(decoded.format, "JPEG")
                    self.assertFalse(decoded.info.get("progressive"))
                    self.assertEqual(decoded.size, (240, 240))
                outputs.add(payload)
        self.assertEqual(len(outputs), 12)

    def test_default_and_override_keep_proportions_and_caption_gap(self):
        Image.new("RGB", (200, 100), "red").save(self.folder / "default.png")
        Image.new("RGB", (100, 200), "green").save(self.folder / "searching.jpeg")
        self.config({"labels": {"searching": "LOOKING"}})
        theme = Theme(self.folder)
        default = theme.render("thinking")
        override = theme.render("searching")
        self.assertEqual(default.crop((0, 0, 240, 198)).getbbox(), (26, 49, 214, 143))
        self.assertEqual(override.crop((0, 0, 240, 198)).getbbox(), (73, 2, 167, 190))
        self.assertIsNone(override.crop((0, 190, 240, 198)).getbbox())
        self.assertIsNotNone(override.crop((0, 198, 240, 228)).getbbox())
        self.assertIsNone(override.crop((0, 228, 240, 240)).getbbox())
        self.config({})
        self.assertNotEqual(override.tobytes(), Theme(self.folder).render("searching").tobytes())

    def test_alpha_and_full_screen_without_captions(self):
        image = Image.new("RGBA", (240, 240), (255, 255, 255, 0))
        image.putpixel((12, 239), (255, 0, 0, 255))
        image.save(self.folder / "default.png")
        self.config({"captions": False})
        theme = Theme(self.folder)
        frame = theme.render("done")
        self.assertEqual(frame.getbbox(), (12, 239, 13, 240))
        frame.putpixel((12, 239), (0, 0, 0))
        self.assertEqual(theme.render("done").getbbox(), (12, 239, 13, 240))

    def test_partial_theme_does_not_create_blank_frames(self):
        Image.new("RGB", (80, 80), "red").save(self.folder / "done.jpg")
        self.assertEqual(Theme(self.folder).render("waiting").tobytes(),
                         Theme().render("waiting").tobytes())
        self.config({"captions": False})
        with self.assertRaises(ValueError):
            Theme(self.folder)

    def test_adapt_quality_and_reject_impossible_payload(self):
        texture = Image.frombytes("L", (240, 240), bytes(range(256)) * 225)
        texture.save(self.folder / "default.png")
        theme = Theme(self.folder)
        high = theme.jpeg("working", 24576)
        lower = theme.jpeg("working", len(high) - 1)
        self.assertLess(len(lower), len(high))
        for invalid in (0, -1, 1, True, "2048"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                theme.jpeg("coding", invalid)
        with self.assertRaises(ValueError):
            theme.render("../anything")

    def test_reject_bad_config(self):
        Image.new("RGB", (4, 4)).save(self.folder / "default.png")
        for invalid in ([], {"captions": "False"}, {"labels": []}, {"labels": {"error": 1}},
                        {"labels": {"missing": "X"}}, {"labels": {"done": "a\nb"}},
                        {"labels": {"done": "W" * 47}}, {"script": "other.py"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.config(invalid)
                Theme(self.folder)

    def test_reject_missing_malformed_or_oversized_art(self):
        with self.assertRaises(ValueError):
            Theme(self.folder)
        path = self.folder / "default.png"
        path.write_bytes(b"not an image")
        with self.assertRaises(ValueError):
            Theme(self.folder)
        Image.new("RGB", (6, 6)).save(path)
        with patch("client.themes._MAX_PIXELS", 35), self.assertRaises(ValueError):
            Theme(self.folder)
        with patch("client.themes._MAX_BYTES", 10), self.assertRaises(ValueError):
            Theme(self.folder)
        Image.new("RGB", (6, 6)).save(self.folder / "default.jpg")
        with self.assertRaises(ValueError):
            Theme(self.folder)

    def test_reject_nonregular_files(self):
        (self.folder / "default.png").mkdir()
        with self.assertRaises(ValueError):
            Theme(self.folder)

    def test_reject_external_link(self):
        nested = self.folder / "theme"
        nested.mkdir()
        target = self.folder / "outside.png"
        Image.new("RGB", (10, 10), "white").save(target)
        entry = nested / "default.png"
        try:
            entry.symlink_to(target)
        except OSError:
            # Windows may restrict creating symlinks. Simulate the same lstat result.
            lstat = Path.lstat

            def link_info(path):
                if path == entry:
                    return SimpleNamespace(st_mode=stat.S_IFLNK, st_size=target.stat().st_size)
                return lstat(path)

            with patch.object(Path, "lstat", link_info), self.assertRaisesRegex(ValueError, "regular"):
                Theme(nested)
        else:
            with self.assertRaisesRegex(ValueError, "regular"):
                Theme(nested)
