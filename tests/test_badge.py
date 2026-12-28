"""Report indicator tests using synthetic images only."""

from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops

from client.themes import PULSE_COLORS, STATES, Theme

_BELL = (214, 5, 240, 31)
_DIGIT = (214, 32, 240, 51)
_BELL_CENTER = (227, 17)


class BadgeTests(unittest.TestCase):
    def art(self, image, captions=True):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            image.save(folder / "default.png")
            if not captions:
                (folder / "theme.json").write_text('{"captions": false}', encoding="utf8")
            return Theme(folder)

    def test_gutter_preserves_portrait_and_label_in_every_state(self):
        for theme in (Theme(), self.art(Image.new("RGB", (188, 188), "white"))):
            for state in STATES:
                with self.subTest(state=state):
                    original = theme.render(state)
                    marked = theme.render(state, pending=3)
                    changed = ImageChops.difference(original, marked).getbbox()
                    self.assertIsNotNone(changed)
                    left, top, right, bottom = changed
                    self.assertTrue(214 <= left < right <= 240)
                    self.assertTrue(5 <= top < bottom <= 51)
                    self.assertEqual(original, theme.render(state, pending=0))

    def test_count_changes_but_bell_stays_and_large_counts_saturate(self):
        theme = Theme()
        frames = [theme.render("standby", n) for n in range(1, 11)]
        bells = {frame.crop(_BELL).tobytes() for frame in frames}
        labels = {frame.crop(_DIGIT).tobytes() for frame in frames}
        self.assertEqual(len(bells), 1)
        self.assertEqual(len(labels), 10)
        self.assertEqual(frames[-1], theme.render("standby", 10**10))
        self.assertGreater(frames[0].getpixel(_BELL_CENTER)[0], 220)
        frames[0].putpixel(_BELL_CENTER, (0, 0, 0))
        self.assertNotEqual(frames[0], theme.render("standby", 1))

    def test_full_screen_art_retains_all_four_corners(self):
        art = Image.new("RGB", (240, 240), "white")
        art.paste("red", (0, 0, 30, 30))
        art.paste("green", (210, 0, 240, 30))
        art.paste("blue", (0, 210, 30, 240))
        theme = self.art(art, captions=False)
        frame = theme.render("thinking", 1)
        for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
            self.assertEqual(frame.getpixel((x * 213, 13 + y * 213)), art.getpixel((x * 239, y * 239)))
        self.assertEqual(theme.render("thinking", 0), art)

    def test_only_the_nine_changes_color_and_its_position_is_fixed(self):
        for theme in (Theme(), self.art(Image.new("RGB", (240, 240), "white"), captions=False)):
            normal = theme.render("searching", 9)
            region = _DIGIT
            bbox = normal.crop(region).convert("L").point(lambda v: 255 if v > 20 else 0).getbbox()
            self.assertIsNotNone(bbox)
            self.assertEqual(normal, theme.render("searching", 9, level=6))
            self.assertGreater(normal.crop(region).getextrema()[1][1], 200)
            peaks = []
            for level in range(len(PULSE_COLORS)):
                red = theme.render("searching", 10, level=level)
                self.assertEqual(red, theme.render("searching", 1000, level=level))
                digit = red.crop(region)
                geometry = digit.getchannel("R").point(lambda v: 255 if v > 20 else 0).getbbox()
                self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(bbox, geometry)))
                peaks.append(digit.getextrema()[0][1])
                self.assertGreater(peaks[-1], 2 * digit.getextrema()[1][1])
                red.paste(normal.crop(region), region)
                self.assertEqual(red, normal)
            self.assertEqual(peaks, sorted(peaks, reverse=True))
            self.assertGreater(peaks[0] - peaks[-1], 45)
            self.assertGreater(peaks[-1], 140)

    def test_steady_jpeg_quality_across_all_pulse_frames(self):
        theme = Theme()
        first = theme.pulse_jpegs("standby", 24576)
        limit = max(map(len, first)) - 1
        frames = theme.pulse_jpegs("standby", limit)
        self.assertEqual(len(frames), len(PULSE_COLORS))
        tables = []
        for data in frames:
            self.assertLessEqual(len(data), limit)
            with Image.open(BytesIO(data)) as decoded:
                tables.append(decoded.quantization)
        self.assertTrue(all(t == tables[0] for t in tables))

    def test_invalid_counts_never_render(self):
        theme = Theme()
        for count in (True, False, -1, 1.0, "3", None):
            with self.subTest(count=count), self.assertRaises(ValueError):
                theme.render("done", count)

    def test_jpeg_limit_is_checked_after_adding_the_badge(self):
        texture = Image.frombytes("L", (240, 240), bytes(range(256)) * 225)
        theme = self.art(texture)
        normal = theme.jpeg("working", 24576)
        self.assertEqual(normal, theme.jpeg("working", 24576, 0))
        high = theme.jpeg("working", 24576, pending=10)
        self.assertNotEqual(normal, high)
        lower = theme.jpeg("working", len(high) - 1, 10)
        self.assertLess(len(lower), len(high))
        with Image.open(BytesIO(lower)) as frame:
            self.assertEqual(frame.size, (240, 240))
            self.assertFalse(frame.info.get("progressive"))
            self.assertGreater(frame.getpixel(_BELL_CENTER)[0], 170)
            # Check the red overflow ink after compression, rather than white luminance.
            digit = frame.crop(_DIGIT)
            self.assertGreater(digit.getextrema()[0][1], 200)
            red_excess = ImageChops.subtract(digit.getchannel("R"), digit.getchannel("G"))
            self.assertGreater(red_excess.getextrema()[1], 75)
        with self.assertRaises(ValueError):
            theme.jpeg("working", 100, 10)
