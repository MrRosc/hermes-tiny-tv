"""Synthetic custom artwork beside the lowered report indicator."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from client.themes import Theme


class ArtBoundsTests(unittest.TestCase):
    def test_custom_images_keep_proportions_and_clear_the_bell(self):
        cases = (
            ("thinking", "default.png", (513, 37)),
            ("searching", "searching.jpg", (27, 451)),
            ("checking", "checking.png", (317, 295)),
        )
        tile = (214, 5, 240, 51)
        reference = Theme()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for _, filename, size in cases:
                art = Image.new("RGBA", size, (0, 255, 0, 160))
                if filename.endswith(".jpg"):
                    art = art.convert("RGB")
                art.save(folder / filename)

            for captions in (True, False):
                config = json.dumps({"captions": captions})
                (folder / "theme.json").write_text(config, encoding="utf-8")
                theme = Theme(folder)
                side = 188 if captions else 214
                for state, _, size in cases:
                    for count in (9, 10):
                        with self.subTest(state=state, captions=captions, count=count):
                            frame = theme.render(state, count)
                            bell = frame.crop(tile)
                            self.assertIsNotNone(bell.getbbox())
                            self.assertEqual(bell, reference.render(state, count).crop(tile))
                            # Only the artwork has more green than red. Ignore faint resize halos.
                            green = ImageChops.subtract(frame.getchannel("G"), frame.getchannel("R"))
                            bounds = green.point(lambda v: 255 if v > 80 else 0).getbbox()
                            self.assertIsNotNone(bounds)
                            left, top, right, bottom = bounds
                            self.assertLessEqual(right, 214)
                            for actual, source in zip((right - left, bottom - top), size):
                                self.assertAlmostEqual(actual, side * source / max(size), delta=1)
                            if captions:
                                self.assertLessEqual(bottom, 190)
                                self.assertEqual(frame.crop((0, 198, 240, 240)),
                                                 theme.render(state).crop((0, 198, 240, 240)))
