"""A small, immutable intermediate format. Each character is exactly one cell."""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from os import PathLike

from PIL import Image, ImageOps

from .quantize import RGB, map_colors, reduce_palette

SYMBOLS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # avoid I / O and digits
MAX_EDGE = 300
MAX_PIXELS = 36_000_000


def _integer(value: int, name: str, maximum: int) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer from 1 to {maximum}")
    return value


def _rgb(code: str) -> RGB:
    if not isinstance(code, str) or not re.fullmatch(r"#?[0-9a-fA-F]{6}", code):
        raise ValueError("use six-digit RGB colors, e.g. #1D4256")
    return tuple(bytes.fromhex(code.lstrip("#")))


@dataclass(frozen=True)
class Swatch:
    symbol: str
    color: str
    count: int

    def __post_init__(self) -> None:
        if len(self.symbol) != 1 or self.symbol not in SYMBOLS:
            raise ValueError("invalid material symbol")
        _integer(self.count, "count", MAX_EDGE**2)
        _rgb(self.color)
        object.__setattr__(self, "color", "#" + self.color.lstrip("#").upper())


@dataclass(frozen=True)
class Pattern:
    rows: tuple[str, ...]
    palette: tuple[Swatch, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "rows", tuple(self.rows))
        object.__setattr__(self, "palette", tuple(self.palette))
        _integer(self.height, "height", MAX_EDGE)
        _integer(self.width, "width", MAX_EDGE)
        if any(not isinstance(row, str) or len(row) != self.width for row in self.rows):
            raise ValueError("each row must be a string of the same width")
        expected = {s.symbol: s.count for s in self.palette}
        if not expected or len(expected) != len(self.palette):
            raise ValueError("need a nonempty palette with unique symbols")
        if len({s.color for s in self.palette}) != len(self.palette):
            raise ValueError("duplicate palette colors")
        actual = Counter("".join(self.rows))
        actual.pop(".", None)
        if expected != dict(actual):
            raise ValueError("symbols or counts do not match the chart")

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)

    @property
    def total(self) -> int:
        return sum(s.count for s in self.palette)

    def preview(self) -> Image.Image:
        """Return one RGBA pixel per cell; blanks have zero opacity."""
        colors = {s.symbol: (*_rgb(s.color), 255) for s in self.palette}
        result = Image.new("RGBA", (self.width, self.height))
        result.putdata([colors.get(c, (0, 0, 0, 0)) for row in self.rows for c in row])
        return result


def _size(size: tuple[int, int], width: int | None, height: int | None) -> tuple[int, int]:
    w, h = size
    if not w or not h or w * h > MAX_PIXELS:
        raise ValueError("image must be nonempty and no larger than 36 megapixels")
    if width is None and height is None:
        width = height = min(60, max(w, h))
    scales = []
    if width is not None:
        scales.append(_integer(width, "width", MAX_EDGE) / w)
    if height is not None:
        scales.append(_integer(height, "height", MAX_EDGE) / h)
    scale = min(scales)
    result = max(1, round(w * scale)), max(1, round(h * scale))
    if max(result) > MAX_EDGE:
        raise ValueError("the other side exceeds 300 cells; set both width and height")
    return result


def _grayscale16(source: Image.Image) -> Image.Image:
    # Pillow's direct I;16 -> RGBA clips everything over 255. Convert the full
    # range instead and preserve the exact transparent sample before rounding.
    plane = source.convert("I")
    transparent = plane.info.pop("transparency", None)
    result = plane.point([(n + 128) // 257 for n in range(65536)], "L")
    if isinstance(transparent, int) and 0 <= transparent < 65536:
        alpha = [255] * 65536
        alpha[transparent] = 0
        result.putalpha(plane.point(alpha, "L"))
    return result.convert("RGBA")


def _prepare(
    image: Image.Image,
    width: int | None,
    height: int | None,
    matte: str | None,
    pixelated: bool,
) -> Image.Image:
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("image is larger than 36 megapixels")
    if getattr(image, "is_animated", False):
        raise ValueError("export a single frame before converting an animation")
    fill = _rgb(matte) if matte is not None else None
    image.load()  # PNG EXIF may appear after decoding.
    upright = ImageOps.exif_transpose(image) if image.getexif().get(274) else image
    size = _size(upright.size, width, height)
    method = Image.Resampling.NEAREST if pixelated else Image.Resampling.BOX
    if upright.mode in ("RGB", "L") and "transparency" not in upright.info:
        return upright.resize(size, method).convert("RGBA")
    if upright.mode.startswith("I;16") or (upright.mode == "I" and image.format == "PNG"):
        rgba = _grayscale16(upright)
    else:
        rgba = upright if upright.mode == "RGBA" else upright.convert("RGBA")
    # Pillow resamples RGBA using premultiplied alpha, avoiding dark halos.
    grid = rgba.resize(size, method)
    if fill is not None:
        return Image.alpha_composite(Image.new("RGBA", size, (*fill, 255)), grid)
    return grid


def convert(
    source: str | PathLike | Image.Image,
    *,
    width: int | None = None,
    height: int | None = None,
    colors: int | None = None,
    palette: Sequence[str] | None = None,
    alpha: int | None = None,
    matte: str | None = None,
    pixelated: bool = False,
    dither: bool = False,
) -> Pattern:
    """Fit an image inside a cell box, quantize, then assign stable letter codes.

    Dimensions omitted together limit the long side to 60 without enlarging.
    Alpha is inclusive; matte instead composites every sampled cell.
    A supplied palette keeps its order, including gaps for unused colors.
    """
    if alpha is not None and matte is not None:
        raise ValueError("choose either alpha or matte")
    threshold = _integer(128 if alpha is None else alpha, "alpha", 255)
    if palette is not None and colors is not None:
        raise ValueError("choose either colors or palette")
    if palette is not None:
        _integer(len(palette), "palette size", len(SYMBOLS))
        fixed = [_rgb(code) for code in palette]
        if len(set(fixed)) != len(fixed):
            raise ValueError("palette colors must be unique")
    else:
        limit = _integer(12 if colors is None else colors, "colors", len(SYMBOLS))

    if isinstance(source, Image.Image):
        grid = _prepare(source, width, height, matte, pixelated)
    else:
        with Image.open(source, formats=("PNG", "JPEG")) as image:
            grid = _prepare(image, width, height, matte, pixelated)
    pixels = grid.get_flattened_data() if hasattr(grid, "get_flattened_data") else grid.getdata()
    samples = [(r, g, b) if a >= threshold else None for r, g, b, a in pixels]
    if all(c is None for c in samples):
        raise ValueError("no visible cells; lower alpha or choose a matte")
    inks = fixed if palette is not None else reduce_palette(samples, limit)
    mapped = map_colors(samples, grid.width, inks, dither)
    counts = Counter(i for i in mapped if i is not None)
    order = (
        sorted(counts) if palette is not None else sorted(counts, key=lambda i: (-counts[i], i))
    )
    labels = {i: SYMBOLS[i if palette is not None else j] for j, i in enumerate(order)}
    materials = tuple(Swatch(labels[i], "#" + bytes(inks[i]).hex(), counts[i]) for i in order)
    flat = "".join("." if i is None else labels[i] for i in mapped)
    rows = tuple(flat[i : i + grid.width] for i in range(0, len(flat), grid.width))
    return Pattern(rows, materials)
