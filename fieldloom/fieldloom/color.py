"""Deterministic color palettes and perceptual-friendly interpolation."""
from __future__ import annotations

from collections.abc import Sequence
import math
import re


class ColorError(ValueError):
    """Invalid palette, color format, or color mapping option."""


PALETTES: dict[str, tuple[str, ...]] = {
    "ember": ("#0b0710", "#4a1530", "#b8323f", "#ff8a3d", "#ffe8a3"),
    "aurora": ("#050816", "#12355b", "#1d8a8a", "#7bd389", "#e8ffd7"),
    "ocean": ("#020b1c", "#0a2f5c", "#1177a8", "#5fd0d8", "#e6ffff"),
    "mono": ("#050505", "#4a4a4a", "#9a9a9a", "#e8e8e8", "#ffffff"),
    "neon": ("#08001a", "#3b0a69", "#d100d1", "#00e5ff", "#eaff8f"),
    "forest": ("#06140c", "#164225", "#2e7d4f", "#87c56b", "#f1f6b2"),
    "sunset": ("#150b33", "#6f1d67", "#d84a67", "#ff9b62", "#ffe6a3"),
    "ice": ("#071426", "#274c77", "#6096ba", "#a3cef1", "#f4fbff"),
    # A few extra curated ramps for surprising recipes.
    "voltage": ("#090b1f", "#3d1e6d", "#c72c7f", "#ff7a59", "#fff275"),
    "lagoon": ("#021b24", "#064c52", "#149b8e", "#83d4b8", "#f7f1d0"),
    "orchid": ("#10051c", "#44206b", "#a23bb5", "#f07ac4", "#ffe4ef"),
}
_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")


def available_palettes() -> list[str]:
    return sorted(PALETTES)


def _parse_hex(text) -> tuple[int, int, int]:
    if not isinstance(text, str) or _HEX.fullmatch(text.strip()) is None:
        raise ColorError("color must be a #RGB or #RRGGBB hex string")
    digits = text.strip()[1:]
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def resolve_palette(value) -> tuple[tuple[int, int, int], ...]:
    """Resolve a palette name or two-or-more hex colors to RGB tuples."""
    if isinstance(value, str):
        if value not in PALETTES:
            raise ColorError(f"unknown palette {value!r}; choose from: " + ", ".join(available_palettes()))
        colors = PALETTES[value]
    elif isinstance(value, (bytes, bytearray)) or not isinstance(value, Sequence):
        raise ColorError("palette must be a palette name or a sequence of hex colors")
    else:
        colors = value
    if len(colors) < 2:
        raise ColorError("a color palette needs at least two colors")
    parsed = tuple(_parse_hex(item) for item in colors)
    return parsed


def _clip_pair(clip) -> tuple[float, float]:
    if isinstance(clip, (str, bytes, bytearray)) or not isinstance(clip, Sequence) or len(clip) != 2:
        raise ValueError("clip must be a pair of percentile values")
    low, high = clip
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (low, high)):
        raise ValueError("clip percentiles must be finite numbers")
    low, high = float(low), float(high)
    if not (math.isfinite(low) and math.isfinite(high) and 0 <= low < high <= 100):
        raise ValueError("clip must satisfy 0 <= low < high <= 100")
    return low, high


def _quantile(ordered: Sequence[float], percentile: float) -> float:
    position = (len(ordered) - 1) * percentile / 100.0
    lo = math.floor(position)
    hi = math.ceil(position)
    weight = position - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * weight


def normalize_values(values, *, invert: bool = False, clip=(0.0, 100.0)) -> list[float]:
    """Robustly normalize finite values using linearly interpolated percentiles."""
    if isinstance(values, (str, bytes, bytearray)):
        raise TypeError("values must be a sequence of numbers")
    low, high = _clip_pair(clip)
    if not isinstance(invert, bool):
        raise TypeError("invert must be a bool")
    numbers = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("field values must be finite numbers")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("field values must be finite numbers")
        numbers.append(number)
    if not numbers:
        return []
    ordered = sorted(numbers)
    lo = _quantile(ordered, low)
    hi = _quantile(ordered, high)
    if hi - lo <= 1e-15:
        normalized = [0.5] * len(numbers)
    else:
        normalized = [min(1.0, max(0.0, (value - lo) / (hi - lo))) for value in numbers]
    return [1.0 - value for value in normalized] if invert else normalized


def _to_linear(channel: int) -> float:
    srgb = channel / 255.0
    if srgb <= 0.04045:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def _from_linear(value: float) -> float:
    if value <= 0.0031308:
        return 12.92 * value
    return 1.055 * (value ** (1.0 / 2.4)) - 0.055


def _mix(first: tuple[int, int, int], second: tuple[int, int, int], amount: float, space: str) -> tuple[int, int, int]:
    if space == "linear":
        channels = (_from_linear(_to_linear(a) * (1 - amount) + _to_linear(b) * amount) for a, b in zip(first, second))
        return tuple(min(255, max(0, int(round(min(1.0, max(0.0, c)) * 255)))) for c in channels)
    return tuple(min(255, max(0, int(round(a * (1 - amount) + b * amount)))) for a, b in zip(first, second))


def map_colors(values, palette, *, space: str = "srgb", cyclic: bool = False, invert: bool = False,
               clip=(0.0, 100.0), gamma: float = 1.0) -> list[tuple[int, int, int]]:
    """Map scalar values through an sRGB or linear-light color ramp."""
    if space not in {"srgb", "linear"}:
        raise ColorError("space must be srgb or linear")
    if not isinstance(cyclic, bool) or not isinstance(invert, bool):
        raise TypeError("cyclic and invert must be bools")
    if isinstance(gamma, bool) or not isinstance(gamma, (int, float)):
        raise ValueError("gamma must be a finite positive number")
    gamma = float(gamma)
    if not math.isfinite(gamma) or gamma <= 0:
        raise ValueError("gamma must be a finite positive number")
    colors = resolve_palette(palette)
    normalized = normalize_values(values, invert=invert, clip=clip)
    result: list[tuple[int, int, int]] = []
    count = len(colors)
    for raw in normalized:
        t = min(1.0, max(0.0, raw)) ** gamma
        if cyclic:
            position = t * count
            index = math.floor(position)
            fraction = position - index
            if index >= count:
                index = count - 1
                fraction = 1.0
        else:
            position = t * (count - 1)
            index = min(count - 2, math.floor(position))
            fraction = position - index
        result.append(_mix(colors[index], colors[(index + 1) % count], fraction, space))
    return result


__all__ = ["ColorError", "PALETTES", "available_palettes", "resolve_palette", "normalize_values", "map_colors"]
