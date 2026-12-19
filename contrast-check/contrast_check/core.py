"""Core color parsing and WCAG 2.x contrast calculations for contrast-check."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple, Union

RGB = Tuple[int, int, int]
ColorInput = Union[str, RGB]

# WCAG 2.x success-criterion thresholds used by the report.
AA_NORMAL_THRESHOLD = 4.5
AA_LARGE_THRESHOLD = 3.0
AAA_NORMAL_THRESHOLD = 7.0
AAA_LARGE_THRESHOLD = 4.5
UI_NON_TEXT_THRESHOLD = 3.0

# Heuristic marker for palette entries that are hard to tell apart.
NEAR_COLOR_RATIO = 1.25

PASS_KEYS = ("aa_normal", "aa_large", "aaa_normal", "aaa_large", "ui_non_text")
_PASS_RULES = (
    ("aa_normal", AA_NORMAL_THRESHOLD),
    ("aa_large", AA_LARGE_THRESHOLD),
    ("aaa_normal", AAA_NORMAL_THRESHOLD),
    ("aaa_large", AAA_LARGE_THRESHOLD),
    ("ui_non_text", UI_NON_TEXT_THRESHOLD),
)

_HEX_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


class ContrastCheckError(ValueError):
    """Base class for input errors reported by the contrast-check CLI."""


class InvalidColorError(ContrastCheckError):
    """A color is not a supported hex string or an RGB triple."""


class PaletteError(ContrastCheckError):
    """A palette file or palette size is unsuitable for a matrix."""


def parse_color(value: str) -> RGB:
    """Parse strictly formatted ``#RGB`` or ``#RRGGBB`` hex color text.

    Hex digits are case-insensitive. Short colors expand by doubling each
    nibble, so ``#aBc`` becomes ``(170, 187, 204)``. Surrounding whitespace,
    optional ``#``, named colors and alpha are not accepted.
    """
    if not isinstance(value, str):
        raise InvalidColorError(
            f"invalid color {value!r}: expected a string in #RGB or #RRGGBB format"
        )
    if _HEX_COLOR.fullmatch(value) is None:
        raise InvalidColorError(
            f"invalid color {value!r}: expected #RGB or #RRGGBB "
            "using hexadecimal digits 0-9 and A-F"
        )
    digits = value[1:]
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    return (
        int(digits[0:2], 16),
        int(digits[2:4], 16),
        int(digits[4:6], 16),
    )


def _coerce_color(color: ColorInput) -> RGB:
    """Return a validated RGB triple from a hex string or three integers."""
    if isinstance(color, str):
        return parse_color(color)
    if isinstance(color, (tuple, list)) and len(color) == 3:
        red, green, blue = color
        if all(type(channel) is int and 0 <= channel <= 255 for channel in color):
            return (red, green, blue)
    raise InvalidColorError(
        f"invalid color {color!r}: expected #RGB, #RRGGBB, or an (r, g, b) "
        "tuple of integers from 0 to 255"
    )


def format_color(color: ColorInput) -> str:
    """Return the canonical lowercase six-digit form, for example #00aaff."""
    red, green, blue = _coerce_color(color)
    return f"#{red:02x}{green:02x}{blue:02x}"


def _linearize_channel(channel: int) -> float:
    """Linearize one 8-bit sRGB channel (WCAG 2.x, IEC 61966-2-1)."""
    srgb = channel / 255.0
    if srgb <= 0.04045:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def relative_luminance(color: ColorInput) -> float:
    """Return relative luminance in [0, 1] for an sRGB color."""
    red, green, blue = _coerce_color(color)
    return (
        0.2126 * _linearize_channel(red)
        + 0.7152 * _linearize_channel(green)
        + 0.0722 * _linearize_channel(blue)
    )


def contrast_ratio(foreground: ColorInput, background: ColorInput) -> float:
    """Return the unrounded WCAG contrast ratio, in the range [1, 21]."""
    first = relative_luminance(foreground)
    second = relative_luminance(background)
    lighter = max(first, second)
    darker = min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def wcag_passes(ratio: float) -> Dict[str, bool]:
    """Compare an unrounded ratio with the five inclusive WCAG thresholds."""
    return {name: ratio >= threshold for name, threshold in _PASS_RULES}


def contrast_report(foreground: ColorInput, background: ColorInput) -> Dict[str, Any]:
    """Build the stable JSON-ready report for one foreground/background pair."""
    fg = _coerce_color(foreground)
    bg = _coerce_color(background)
    ratio = contrast_ratio(fg, bg)
    return {
        "foreground": format_color(fg),
        "background": format_color(bg),
        "ratio": ratio,
        "passes": wcag_passes(ratio),
    }


def read_palette(path: Union[str, Path]) -> List[RGB]:
    """Read a UTF-8 palette file without modifying it.

    Each non-blank line holds one color. Outer whitespace is ignored. Lines
    whose first non-whitespace character is ``;`` are comments. A leading
    ``#`` always belongs to a hex color, and inline comments are not parsed.
    Invalid lines raise PaletteError with the file name and 1-based line number.
    """
    palette_path = Path(path)
    try:
        text = palette_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PaletteError(
            f"{palette_path}: palette file is not valid UTF-8 "
            f"(byte {exc.start}: {exc.reason})"
        ) from exc
    except OSError as exc:
        raise PaletteError(f"cannot read palette {palette_path}: {exc}") from exc

    colors: List[RGB] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith(";"):
            continue
        try:
            colors.append(parse_color(line))
        except InvalidColorError as exc:
            raise PaletteError(f"{palette_path}:{line_number}: {exc}") from exc
    return colors


def build_matrix(colors: Iterable[ColorInput]) -> Dict[str, Any]:
    """Evaluate every unordered pair of distinct colors in a palette.

    Colors are normalized and deduplicated, then sorted by their RGB channels
    (equivalent to canonical hex order). Each pair appears once, with the
    earlier color in sorted order recorded as foreground. Ties for the highest
    or lowest ratio go to the first matching pair in that deterministic order.
    """
    if isinstance(colors, (str, bytes, bytearray)):
        raise TypeError("colors must be an iterable of colors, not a single string or bytes value")

    palette = sorted({_coerce_color(color) for color in colors})
    if len(palette) < 2:
        raise PaletteError(
            f"at least two distinct colors are required for a matrix; got {len(palette)}"
        )

    pairs: List[Dict[str, Any]] = []
    for index, first in enumerate(palette):
        for second in palette[index + 1:]:
            pairs.append(contrast_report(first, second))

    highest = max(pairs, key=lambda pair: pair["ratio"])
    lowest = min(pairs, key=lambda pair: pair["ratio"])
    near_pairs = [pair for pair in pairs if pair["ratio"] < NEAR_COLOR_RATIO]
    aa_normal_pass_count = sum(1 for pair in pairs if pair["passes"]["aa_normal"])

    return {
        "colors": [format_color(color) for color in palette],
        "pairs": pairs,
        "highest_contrast": highest,
        "lowest_contrast": lowest,
        "aa_normal_pass_count": aa_normal_pass_count,
        "near_pairs": near_pairs,
    }


def render_json(payload: Any) -> str:
    """Serialize JSON deterministically with two-space indentation and newline."""
    return json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False) + "\n"


__all__ = [
    "AA_LARGE_THRESHOLD",
    "AA_NORMAL_THRESHOLD",
    "AAA_LARGE_THRESHOLD",
    "AAA_NORMAL_THRESHOLD",
    "ColorInput",
    "ContrastCheckError",
    "InvalidColorError",
    "NEAR_COLOR_RATIO",
    "PASS_KEYS",
    "PaletteError",
    "RGB",
    "UI_NON_TEXT_THRESHOLD",
    "build_matrix",
    "contrast_ratio",
    "contrast_report",
    "format_color",
    "parse_color",
    "read_palette",
    "relative_luminance",
    "render_json",
    "wcag_passes",
]
