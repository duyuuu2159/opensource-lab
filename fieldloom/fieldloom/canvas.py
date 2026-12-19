"""RGB raster canvas plus deterministic PNG and SVG poster exporters."""
from __future__ import annotations

from collections.abc import Sequence
import math
from pathlib import Path
import random
import re
import struct
from xml.sax.saxutils import quoteattr
import zlib

from .color import map_colors, resolve_palette
from .fields import SCALAR_FIELDS, VECTOR_FIELDS, evaluate_field, trace_streamline, validate_field

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def _integer(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer")
    if not low <= value <= high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return value


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite number")
    return number


def _rgb(value):
    if (isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence) or len(value) != 3
            or any(isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= 255 for c in value)):
        raise ValueError("color must contain three integer channels from 0 to 255")
    return tuple(value)


def _background(value):
    if not isinstance(value, str) or _HEX.fullmatch(value) is None:
        raise ValueError("background must be a #RGB or #RRGGBB hex string")
    digits = value[1:]
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return "#" + digits.lower()


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


class Raster:
    """A fixed-size RGB byte canvas; coordinates use top-left origin."""

    def __init__(self, width: int, height: int, fill=(0, 0, 0)):
        self.width = _integer(width, "width", 1, 8192)
        self.height = _integer(height, "height", 1, 8192)
        self._data = bytearray(bytes(_rgb(fill)) * (self.width * self.height))

    def _offset(self, x, y):
        if isinstance(x, bool) or isinstance(y, bool):
            raise TypeError("pixel coordinates must be integers")
        if not (isinstance(x, int) and isinstance(y, int)):
            raise TypeError("pixel coordinates must be integers")
        if not 0 <= x < self.width or not 0 <= y < self.height:
            raise IndexError("pixel coordinate is outside the canvas")
        return (y * self.width + x) * 3

    def get_pixel(self, x, y):
        offset = self._offset(x, y)
        return tuple(self._data[offset:offset + 3])

    def set_pixel(self, x, y, rgb):
        color = _rgb(rgb)
        offset = self._offset(x, y)
        self._data[offset:offset + 3] = bytes(color)

    def fill(self, rgb):
        self._data[:] = bytes(_rgb(rgb)) * (self.width * self.height)

    def rows(self):
        """Yield raw RGB scanlines as bytes."""
        stride = self.width * 3
        for y in range(self.height):
            yield bytes(self._data[y * stride:(y + 1) * stride])


def render_raster(field_spec, *, width: int, height: int, palette="ember", space: str = "srgb",
                  cyclic: bool = False, invert: bool = False, clip=(0.0, 100.0), gamma: float = 1.0) -> Raster:
    """Evaluate a scalar field at pixel centers and map it into an RGB raster."""
    width = _integer(width, "width", 1, 8192)
    height = _integer(height, "height", 1, 8192)
    validate_field(field_spec)
    if field_spec["type"] not in SCALAR_FIELDS:
        raise ValueError("raster rendering requires a scalar field")
    resolve_palette(palette)
    values = []
    for py in range(height):
        y = (py + 0.5) / height
        for px in range(width):
            value = evaluate_field(field_spec, (px + 0.5) / width, y)
            if not math.isfinite(value):
                raise ValueError("field produced a non-finite value")
            values.append(value)
    colors = map_colors(values, palette, space=space, cyclic=cyclic, invert=invert, clip=clip, gamma=gamma)
    raster = Raster(width, height)
    buffer = raster._data
    offset = 0
    for color in colors:
        buffer[offset:offset + 3] = bytes(color)
        offset += 3
    return raster


def encode_png(raster: Raster, *, compress_level: int = 6) -> bytes:
    """Encode an RGB raster as a standards-compliant PNG using zlib and CRC32."""
    if not isinstance(raster, Raster):
        raise TypeError("raster must be a Raster instance")
    compress_level = _integer(compress_level, "compress_level", 0, 9)
    raw = b"".join(b"\x00" + row for row in raster.rows())
    header = struct.pack(">IIBBBBB", raster.width, raster.height, 8, 2, 0, 0, 0)
    return _PNG_SIGNATURE + _chunk(b"IHDR", header) + _chunk(b"IDAT", zlib.compress(raw, compress_level)) + _chunk(b"IEND", b"")


def write_png(raster: Raster, path, *, compress_level: int = 6) -> Path:
    """Write encoded PNG bytes as a binary file and return its Path."""
    destination = Path(path)
    payload = encode_png(raster, compress_level=compress_level)
    destination.write_bytes(payload)
    return destination


def render_svg_poster(field_spec=None, flow_spec=None, *, width: int = 960, height: int = 640,
                      palette="ember", background: str = "#080b14", streamlines: int = 240,
                      steps: int = 64, step: float = 0.006, opacity: float = 0.55,
                      stroke_width: float = 0.9, seed: int = 0) -> str:
    """Render deterministic vector streamlines as a standalone SVG poster."""
    width = _integer(width, "width", 1, 8192)
    height = _integer(height, "height", 1, 8192)
    streamlines = _integer(streamlines, "streamlines", 1, 5000)
    steps = _integer(steps, "steps", 1, 2000)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    step = _finite(step, "step")
    if step <= 0:
        raise ValueError("step must be greater than zero")
    opacity = _finite(opacity, "opacity")
    if not 0 <= opacity <= 1:
        raise ValueError("opacity must be between 0 and 1")
    stroke_width = _finite(stroke_width, "stroke_width")
    if stroke_width <= 0:
        raise ValueError("stroke_width must be greater than zero")
    background = _background(background)
    colors = resolve_palette(palette)
    if flow_spec is None:
        flow_spec = {"type": "curl_noise", "seed": seed, "scale": 2.5}
    validate_field(flow_spec)
    if flow_spec["type"] not in VECTOR_FIELDS:
        raise ValueError("flow_spec must be a vector field")
    if field_spec is not None:
        validate_field(field_spec)
        if field_spec["type"] not in SCALAR_FIELDS:
            raise ValueError("field_spec must be a scalar field")
    rng = random.Random(seed)
    starts = [(rng.random(), rng.random()) for _ in range(streamlines)]
    if field_spec is not None:
        tonal_values = []
        for u, v in starts:
            value = evaluate_field(field_spec, u, v)
            if not math.isfinite(value):
                raise ValueError("poster field produced a non-finite value")
            tonal_values.append(value)
    else:
        tonal_values = [0.5] if streamlines == 1 else [index / (streamlines - 1) for index in range(streamlines)]
    line_colors = map_colors(tonal_values, palette, space="srgb", cyclic=False, invert=False, clip=(0.0, 100.0), gamma=1.0)
    paths = []
    for (u, v), color in zip(starts, line_colors):
        points = trace_streamline(flow_spec, u, v, steps=steps, step_size=step, bounds=(0.0, 0.0, 1.0, 1.0))
        if len(points) < 2:
            continue
        commands = [f"M{points[0][0] * width:.2f},{points[0][1] * height:.2f}"]
        commands.extend(f"L{x * width:.2f},{y * height:.2f}" for x, y in points[1:])
        hex_color = "#{:02x}{:02x}{:02x}".format(*color)
        paths.append(
            f'<path d="{" ".join(commands)}" fill="none" stroke="{hex_color}" '
            f'stroke-opacity="{opacity:.4f}" stroke-width="{stroke_width:.4f}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )
    width_attr = quoteattr(str(width))
    height_attr = quoteattr(str(height))
    view_box = quoteattr(f"0 0 {width} {height}")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width={width_attr} height={height_attr} viewBox={view_box}>\n'
        f'<rect x="0" y="0" width="100%" height="100%" fill="{background}"/>\n'
        '<g fill="none">\n' + "\n".join(paths) + ("\n" if paths else "") + '</g>\n</svg>\n'
    )


__all__ = ["Raster", "render_raster", "encode_png", "write_png", "render_svg_poster"]
