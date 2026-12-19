"""Strict JSON recipe loading and validation for Fieldloom."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import json
import math
from pathlib import Path
import re
from typing import Any

from .color import PALETTES, ColorError, resolve_palette
from .fields import SCALAR_FIELDS, VECTOR_FIELDS, validate_field


class RecipeError(ValueError):
    """Raised when a Fieldloom recipe is malformed or invalid."""


_DEFAULT_FIELD = {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "amplitude": 1.0, "frequency": 12.0, "decay": 0.05}]}
_DEFAULT_FLOW = {"type": "curl_noise", "seed": 0, "scale": 2.5}
_DEFAULT_COLOR = {"palette": "ember", "space": "srgb", "cyclic": False, "invert": False, "clip": [2.0, 98.0], "gamma": 1.0}
_DEFAULT_POSTER = {"streamlines": 240, "steps": 64, "step": 0.006, "opacity": 0.55, "stroke_width": 0.9, "background": "#080b14", "seed": 0}
_DEFAULT_PNG = {"compress_level": 6}
TEMPLATES: dict[str, dict[str, Any]] = {
    "ripple": {"field": {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "frequency": 12.0}]}},
    "metaballs": {"field": {"type": "metaballs", "balls": [{"x": 0.38, "y": 0.48, "r": 0.18}, {"x": 0.62, "y": 0.52, "r": 0.18}]}},
    "voronoi": {"field": {"type": "voronoi", "points": [[0.2, 0.25], [0.75, 0.25], [0.4, 0.72], [0.82, 0.78]], "scale": 1.0}},
    "fbm": {"mode": "poster", "field": {"type": "fbm", "seed": 17, "scale": 2.5, "octaves": 4}},
    "festival": {"mode": "both", "field": {"type": "ripple", "sources": [{"x": 0.25, "y": 0.55, "frequency": 10.0, "amplitude": 1.0, "decay": 0.03}, {"x": 0.75, "y": 0.45, "frequency": 13.0, "amplitude": 0.8, "decay": 0.04}]}, "flow": {"type": "curl_noise", "seed": 21, "scale": 2.8}, "color": {"palette": "voltage", "space": "linear"}},
}
_TOP_KEYS = {"name", "width", "height", "mode", "field", "color", "flow", "poster", "png"}
_COLOR_KEYS = {"palette", "space", "cyclic", "invert", "clip", "gamma"}
_POSTER_KEYS = {"streamlines", "steps", "step", "opacity", "stroke_width", "background", "seed"}
_PNG_KEYS = {"compress_level"}
_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\Z")


def _copy_json(value: Any, label: str) -> Any:
    try:
        return json.loads(json.dumps(value, allow_nan=False, ensure_ascii=False))
    except (TypeError, ValueError, OverflowError, RecursionError):
        raise RecipeError(f"{label} must contain only finite JSON values") from None


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RecipeError(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise RecipeError(f"{label} keys must be strings")
    return value


def _unknown(mapping: Mapping[str, Any], allowed: set[str], label: str) -> None:
    extra = set(mapping) - allowed
    if extra:
        raise RecipeError(f"{label} has unknown key(s): " + ", ".join(sorted(extra)))


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RecipeError(f"{label} must be a finite number")
    result = float(value)
    if not math.isfinite(result):
        raise RecipeError(f"{label} must be a finite number")
    return result


def _integer(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RecipeError(f"{label} must be an integer")
    if not minimum <= value <= maximum:
        raise RecipeError(f"{label} must be between {minimum} and {maximum}")
    return value


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise RecipeError(f"{label} must be a boolean")
    return value


def _merged_object(data: Mapping[str, Any], key: str, defaults: dict[str, Any], allowed: set[str]) -> dict[str, Any]:
    supplied = _mapping(data.get(key, {}), key)
    _unknown(supplied, allowed, key)
    value = dict(defaults)
    value.update(_copy_json(supplied, key))
    return value


def normalize_recipe(data: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a recipe and return a fresh JSON-serializable normalized value."""
    data = _mapping(data, "recipe")
    _unknown(data, _TOP_KEYS, "recipe")
    name = data.get("name", "untitled")
    if not isinstance(name, str) or not name.strip():
        raise RecipeError("name must be a non-empty string")
    name = name.strip()
    width = _integer(data.get("width", 960), "width", 1, 8192)
    height = _integer(data.get("height", 640), "height", 1, 8192)
    mode = data.get("mode", "raster")
    if not isinstance(mode, str) or mode not in {"raster", "poster", "both"}:
        raise RecipeError("mode must be raster, poster, or both")

    field_spec = _copy_json(data.get("field", _DEFAULT_FIELD), "field")
    try:
        validate_field(field_spec)
    except (TypeError, ValueError, OverflowError) as exc:
        raise RecipeError(str(exc)) from None
    if field_spec["type"] not in SCALAR_FIELDS:
        raise RecipeError("field must be a scalar field")

    flow_spec = _copy_json(data.get("flow", _DEFAULT_FLOW), "flow")
    try:
        validate_field(flow_spec)
    except (TypeError, ValueError, OverflowError) as exc:
        raise RecipeError(str(exc)) from None
    if flow_spec["type"] not in VECTOR_FIELDS:
        raise RecipeError("flow must be a vector field")

    color = _merged_object(data, "color", _DEFAULT_COLOR, _COLOR_KEYS)
    palette = color["palette"]
    try:
        resolved = resolve_palette(palette)
    except (ColorError, TypeError, ValueError) as exc:
        raise RecipeError(f"color.palette: {exc}") from None
    if isinstance(palette, str):
        if palette not in PALETTES:
            raise RecipeError(f"color.palette: unknown palette {palette!r}")
    else:
        color["palette"] = ["#{:02x}{:02x}{:02x}".format(*rgb) for rgb in resolved]
    if not isinstance(color["space"], str) or color["space"] not in {"srgb", "linear"}:
        raise RecipeError("color.space must be srgb or linear")
    color["cyclic"] = _boolean(color["cyclic"], "color.cyclic")
    color["invert"] = _boolean(color["invert"], "color.invert")
    clip = color["clip"]
    if not isinstance(clip, list) or len(clip) != 2:
        raise RecipeError("color.clip must be a two-item percentile list")
    low, high = (_number(clip[0], "color.clip[0]"), _number(clip[1], "color.clip[1]"))
    if not 0 <= low < high <= 100:
        raise RecipeError("color.clip must satisfy 0 <= low < high <= 100")
    color["clip"] = [low, high]
    color["gamma"] = _number(color["gamma"], "color.gamma")
    if color["gamma"] <= 0:
        raise RecipeError("color.gamma must be greater than zero")

    poster = _merged_object(data, "poster", _DEFAULT_POSTER, _POSTER_KEYS)
    poster["streamlines"] = _integer(poster["streamlines"], "poster.streamlines", 1, 5000)
    poster["steps"] = _integer(poster["steps"], "poster.steps", 1, 2000)
    poster["step"] = _number(poster["step"], "poster.step")
    if not 0 < poster["step"] <= 0.25:
        raise RecipeError("poster.step must be in (0, 0.25]")
    poster["opacity"] = _number(poster["opacity"], "poster.opacity")
    if not 0 <= poster["opacity"] <= 1:
        raise RecipeError("poster.opacity must be between 0 and 1")
    poster["stroke_width"] = _number(poster["stroke_width"], "poster.stroke_width")
    if poster["stroke_width"] <= 0:
        raise RecipeError("poster.stroke_width must be positive")
    poster["seed"] = _integer(poster["seed"], "poster.seed", -(1 << 63), (1 << 63) - 1)
    background = poster["background"]
    if not isinstance(background, str) or _HEX.fullmatch(background) is None:
        raise RecipeError("poster.background must be a #RGB or #RRGGBB hex color")
    digits = background[1:]
    if len(digits) == 3:
        digits = "".join(char * 2 for char in digits)
    poster["background"] = "#" + digits.lower()

    png = _merged_object(data, "png", _DEFAULT_PNG, _PNG_KEYS)
    png["compress_level"] = _integer(png["compress_level"], "png.compress_level", 0, 9)
    return {"name": name, "width": width, "height": height, "mode": mode, "field": field_spec, "color": color, "flow": flow_spec, "poster": poster, "png": png}


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-standard numeric constant")


def load_recipe(path: str | Path) -> dict[str, Any]:
    """Read UTF-8/BOM JSON, reject duplicate keys and validate the recipe."""
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise RecipeError(f"cannot read recipe ({type(exc).__name__})") from None
    try:
        raw = json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise RecipeError(f"invalid JSON at line {exc.lineno}, column {exc.colno}") from None
    except (ValueError, RecursionError):
        raise RecipeError("invalid JSON recipe") from None
    try:
        return normalize_recipe(raw)
    except RecipeError as exc:
        raise RecipeError(str(exc)) from None
    except (TypeError, ValueError, OverflowError) as exc:
        raise RecipeError(str(exc)) from None


def slugify_name(name: str) -> str:
    """Make a portable lowercase ASCII file stem from an artwork name."""
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "artwork"


__all__ = ["RecipeError", "TEMPLATES", "normalize_recipe", "load_recipe", "slugify_name"]
