"""Offline 240 px status themes. Theme files are data, never Python modules."""

from __future__ import annotations

import json
import stat
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from hermes_tiny_tv.wire import STATES

_COLORS = {
    "standby": "#B8C5D5",
    "thinking": "#FFD579",
    "coding": "#68ECC2",
    "searching": "#81D8FF",
    "working": "#B8EF71",
    "waiting": "#FFBB8A",
    "error": "#FF8585",
    "done": "#7EF1A0",
    "checking": "#A9C5FF",
    "asking": "#FFB4D4",
    "reviewing": "#D8BBFF",
    "drafting": "#FFCC93",
}
_SIDE = 240
_PORTRAIT_SIDE = 188
_GUTTER = (_SIDE - _PORTRAIT_SIDE) // 2
# Keep the bell clear of the top bezel when the display sits below eye level.
_BADGE_TOP = 5
_MAX_BYTES = 16 * 1024 * 1024
_MAX_PIXELS = 16 * 1024 * 1024
# The overflow glyph never goes dark. Reuse its exact mask at every brightness.
PULSE_COLORS = ("#FF6962", "#FF6059", "#FA4D47", "#EB3738", "#D4252D", "#BD1C25", "#B31820")
PULSE_STEP = 0.2


def _file(folder: Path, name: str, limit: int) -> Path | None:
    # Names come exclusively from the built-in allowlist, never from the JSON.
    path = folder / name
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or path.resolve().parent != folder:
        raise ValueError(f"{name} must be a regular file inside the theme folder")
    if info.st_size > limit:
        raise ValueError(f"{name} exceeds the {limit} byte limit")
    return path


def _settings(folder: Path) -> tuple[bool, dict[str, str]]:
    path = _file(folder, "theme.json", 16384)
    config = json.loads(path.read_text(encoding="utf-8-sig")) if path else {}
    if not isinstance(config, dict) or config.keys() - {"captions", "labels"}:
        raise ValueError("theme.json accepts only captions and labels")
    captions = config.get("captions", True)
    labels = config.get("labels", {})
    if not isinstance(captions, bool) or not isinstance(labels, dict):
        raise ValueError("captions must be a boolean and labels must be an object")
    for state, label in labels.items():
        if state not in STATES:
            raise ValueError("Unknown state in theme.json")
        if not isinstance(label, str) or not label.strip() or not label.isprintable() or len(label) > 48:
            raise ValueError(f"Expected one short, nonempty line for {state}")
    return captions, labels


def _load_art(folder: Path, stem: str, side: int) -> Image.Image | None:
    files = [_file(folder, f"{stem}.{ext}", _MAX_BYTES) for ext in ("png", "jpg", "jpeg")]
    paths = [path for path in files if path is not None]
    if not paths:
        return None
    if len(paths) > 1:
        raise ValueError(f"More than one image for {stem}")
    path = paths[0]
    try:
        with Image.open(path, formats=("PNG", "JPEG")) as source:
            if source.width * source.height > _MAX_PIXELS or getattr(source, "n_frames", 1) != 1:
                raise ValueError(f"Expected one static image up to {_MAX_PIXELS} pixels for {stem}")
            image = ImageOps.exif_transpose(source).convert("RGBA")
            scale = side / max(image.size)
            size = tuple(max(1, round(d * scale)) for d in image.size)
            return image.resize(size, Image.Resampling.LANCZOS)
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot decode {path.name} as PNG or JPEG") from exc


@lru_cache(maxsize=32)
def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _compose(state: str, image: Image.Image | None, label: str | None) -> Image.Image:
    frame = Image.new("RGB", (_SIDE, _SIDE), "black")
    if image is not None:
        center_y = 96 if label else 120
        frame.paste(image, (120 - image.width // 2, center_y - image.height // 2), image)
    if label:
        draw = ImageDraw.Draw(frame)
        center_y = 213 if image is not None else 120
        color = "white" if image is not None else _COLORS[state]
        # Ink bounds keep descenders, accents and font bearings inside the caption area.
        for size in range(32, 13, -1):
            font = _font(size)
            left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
            if 0 < right - left <= 212 and 0 < bottom - top <= 30:
                x = 120 - (left + right) // 2
                y = center_y - (top + bottom) // 2
                draw.text((x, y), label, font=font, fill=color)
                break
        else:
            raise ValueError(f"Caption does not fit the screen for {state}")
    return frame


@lru_cache(maxsize=9 + len(PULSE_COLORS))
def _badge(count: int, level: int) -> Image.Image:
    """Render a 26-pixel-wide bell and count at 4x, independent of emoji fonts."""
    tile = Image.new("RGB", (_GUTTER * 4, 184), "black")
    draw = ImageDraw.Draw(tile)
    gold = "#FFC547"
    draw.ellipse((44, 12, 59, 27), fill=gold)  # Handle
    draw.ellipse((41, 78, 62, 99), fill="#FFB432")  # Clapper
    draw.ellipse((24, 21, 79, 76), fill=gold)
    draw.polygon([(24, 49), (79, 49), (81, 63), (89, 75), (14, 75), (22, 63)], fill=gold)
    draw.arc((31, 28, 72, 69), 184, 253, fill="#FFF1AA", width=6)
    draw.rounded_rectangle((12, 71, 91, 82), radius=6, fill="#FFD974")

    # Fit the ink rather than a font's line box, including on machines using
    # Pillow's fallback font. Keep the count centered beneath the bell.
    mask = Image.new("L", (192, 104))
    ImageDraw.Draw(mask).text((0, 0), str(min(count, 9)), fill=255, font=_font(80))
    mask = mask.crop(mask.getbbox())
    mask.thumbnail((86, 54), Image.Resampling.LANCZOS)
    ink = PULSE_COLORS[level] if count >= 10 else "#FFF6DC"
    tile.paste(ink, ((tile.width - mask.width) // 2, 146 - mask.height // 2), mask)
    return tile.resize((_GUTTER, 46), Image.Resampling.LANCZOS)


class Theme:
    """Load and validate a complete theme before replacing the currently active one."""

    def __init__(self, folder: Path | None = None):
        captions, labels, art = True, {}, {}
        if folder is not None:
            folder = Path(folder).resolve()
            if not folder.is_dir():
                raise ValueError("Theme folder does not exist")
            captions, labels = _settings(folder)
            for stem in ("default", *STATES):
                image = _load_art(folder, stem, _PORTRAIT_SIDE if captions else _SIDE)
                if image is not None:
                    art[stem] = image
            if not art and not labels:
                raise ValueError("Theme has no recognized images or labels")
        self._captions = captions
        self._frames = {}
        for state in STATES:
            image = art.get(state, art.get("default"))
            if image is None and not captions:
                raise ValueError(f"Missing {state} image with captions disabled")
            label = labels.get(state, state.upper()) if captions else None
            self._frames[state] = _compose(state, image, label)

    def render(self, state: str, pending: int = 0, *, level: int = 0) -> Image.Image:
        """Return an independent RGB frame for a preview or display adapter."""
        if state not in STATES:
            raise ValueError("Unknown display state")
        if type(pending) is not int or pending < 0:
            raise ValueError("Pending reports must be a nonnegative integer")
        if type(level) is not int or not 0 <= level < len(PULSE_COLORS):
            raise ValueError("Invalid pulse level")
        base = self._frames[state]
        if not pending:
            return base.copy()
        if self._captions:
            frame = base.copy()
        else:
            # Reserve the right edge without cropping a full-screen theme.
            side = _SIDE - _GUTTER
            frame = Image.new("RGB", base.size, "black")
            frame.paste(base.resize((side, side), Image.Resampling.LANCZOS), (0, _GUTTER // 2))
        badge = _badge(min(pending, 10), level if pending >= 10 else 0)
        frame.paste(badge, (_SIDE - _GUTTER, _BADGE_TOP))
        return frame

    def jpeg(self, state: str, limit: int, pending: int = 0) -> bytes:
        """Choose the highest baseline JPEG quality that fits the USB payload."""
        if type(limit) is not int or limit <= 0:
            raise ValueError("Payload limit must be a positive integer")
        return self._encode(state, limit, [self.render(state, pending)])[0]

    def pulse_jpegs(self, state: str, limit: int) -> tuple[bytes, ...]:
        """Use one JPEG quality throughout the pulse so the artwork never flickers."""
        if type(limit) is not int or limit <= 0:
            raise ValueError("Payload limit must be a positive integer")
        frames = [self.render(state, 10, level=i) for i in range(len(PULSE_COLORS))]
        return self._encode(state, limit, frames)

    @staticmethod
    def _encode(state, limit, frames):
        for quality in (92, 82, 68, 48, 28):
            result = []
            for frame in frames:
                data = BytesIO()
                frame.save(data, "JPEG", quality=quality, progressive=False, optimize=True)
                if data.tell() > limit:
                    break
                result.append(data.getvalue())
            else:
                return tuple(result)
        raise ValueError(f"No JPEG for {state} fits in {limit} bytes")
