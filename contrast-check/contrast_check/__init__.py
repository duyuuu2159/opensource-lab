"""Contrast-check: offline WCAG 2.x color contrast calculations."""

from .core import (
    AA_LARGE_THRESHOLD,
    AA_NORMAL_THRESHOLD,
    AAA_LARGE_THRESHOLD,
    AAA_NORMAL_THRESHOLD,
    NEAR_COLOR_RATIO,
    PASS_KEYS,
    UI_NON_TEXT_THRESHOLD,
    ContrastCheckError,
    InvalidColorError,
    PaletteError,
    build_matrix,
    contrast_ratio,
    contrast_report,
    format_color,
    parse_color,
    read_palette,
    relative_luminance,
    render_json,
    wcag_passes,
)

__version__ = "0.1.0"

__all__ = [
    "AA_LARGE_THRESHOLD",
    "AA_NORMAL_THRESHOLD",
    "AAA_LARGE_THRESHOLD",
    "AAA_NORMAL_THRESHOLD",
    "NEAR_COLOR_RATIO",
    "PASS_KEYS",
    "UI_NON_TEXT_THRESHOLD",
    "ContrastCheckError",
    "InvalidColorError",
    "PaletteError",
    "__version__",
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
