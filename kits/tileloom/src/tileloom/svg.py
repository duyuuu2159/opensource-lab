"""A print-first SVG renderer with global coordinates and counted page keys."""

from collections.abc import Sequence
from html import escape
from itertools import groupby
from unicodedata import east_asian_width

from .layout import CELL, Layout, Page
from .model import Pattern, Swatch, _rgb

INK = "#142F38"
MUTED = "#455F65"
TEAL = "#006856"
WARM = "#E4633F"
PALE = "#EFF3EE"
MONO = "Consolas, 'Liberation Mono', monospace"

_COPY = {
    "zh-CN": {
        "cover_title": "总览与材料",
        "chart_title": "图纸",
        "project_key": "项目总览",
        "sheet": "图纸",
        "paper_note": "实际大小 / 100%  •  关闭缩放 / 每格 5 毫米",
        "check": "核对 20 毫米",
        "materials_all": "材料清单 / 全图",
        "materials_page": "材料清单 / 本页",
        "cells": "格",
        "none": "无需材料。本区留空即可。",
        "across_down": "横向 {cols} 页 × 纵向 {rows} 页",
        "left_right": "从左向右拼接，",
        "top_bottom": "再从上向下拼接。",
        "overview": "图纸总览",
        "one_cell": "一格一符号",
        "dimensions": "尺寸 / 宽 × 高",
        "filled": "实格数量",
        "colors": "颜色数",
        "sheets": "图纸页数",
        "assembly": "拼接顺序",
        "start": "从左上角开始。",
        "global": "按全图坐标对齐。",
        "bold": "粗线标记每十格。",
        "blank": "无字母的格子留空。",
        "overlap": "拼接时不要重叠。",
        "rgb": "RGB 仅供比色参考；采购前请对照实物。",
        "columns": "列",
        "rows": "行",
        "across": "横向",
        "down": "纵向",
    },
    "en": {
        "cover_title": "overview and materials",
        "chart_title": "chart",
        "project_key": "PROJECT KEY",
        "sheet": "SHEET",
        "paper_note": "100%  •  NO FIT   /   5 mm PER CELL",
        "check": "CHECK 20 mm",
        "materials_all": "MATERIALS   /   ALL SHEETS",
        "materials_page": "MATERIALS   /   THIS SHEET",
        "cells": "CELLS",
        "none": "No materials needed. Leave this section blank.",
        "across_down": "{cols} across × {rows} down",
        "left_right": "Numbered left to right,",
        "top_bottom": "then top to bottom.",
        "overview": "Pattern overview",
        "one_cell": "ONE SYMBOL  /  ONE CELL",
        "dimensions": "GRID   /   W × H",
        "filled": "FILLED CELLS",
        "colors": "COLORS",
        "sheets": "CHART SHEETS",
        "assembly": "ASSEMBLY ORDER",
        "start": "Start at top left.",
        "global": "Follow the global labels.",
        "bold": "Bold lines mark tens.",
        "blank": "Skip unmarked squares.",
        "overlap": "Do not overlap sheets.",
        "rgb": "RGB approximations only. Match to physical stock before buying supplies.",
        "columns": "COLUMNS",
        "rows": "ROWS",
        "across": "ACROSS",
        "down": "DOWN",
    },
}


def _copy(locale: str, key: str) -> str:
    try:
        return _COPY[locale][key]
    except KeyError as error:
        raise ValueError("locale must be 'zh-CN' or 'en'") from error


def foreground(code: str) -> str:
    """Pick the higher-contrast of pure white and pure black."""

    def linear(channel: int) -> float:
        v = channel / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, _rgb(code))
    return "#000" if 0.2126 * r + 0.7152 * g + 0.0722 * b >= 0.179 else "#fff"


class Canvas:
    def __init__(self, layout: Layout, label: str, locale: str):
        self.w, self.h = layout.width, layout.height
        font_family = (
            "Arial, Helvetica, sans-serif"
            if locale == "en"
            else "Microsoft YaHei, Noto Sans CJK SC, sans-serif"
        )
        self.parts = [
            (
                '<svg xmlns="http://www.w3.org/2000/svg" '
                f'width="{self.w / 10:g}mm" height="{self.h / 10:g}mm" '
                f'viewBox="0 0 {self.w} {self.h}" role="img" '
                f'font-family="{font_family}">'
            ),
            f"<title>{escape(label)}</title>",
        ]
        self.rect(0, 0, self.w, self.h, "white")

    def text(
        self,
        x,
        y,
        content,
        size=32,
        color=INK,
        *,
        anchor="start",
        weight=500,
        mono=False,
        tracking=0,
    ):
        family = f' font-family="{MONO}"' if mono else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{tracking}"'
            f"{family}>{escape(str(content))}</text>"
        )

    def rect(self, x, y, w, h, fill, extra=""):
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{extra}/>'
        )

    def line(self, x1, y1, x2, y2, stroke=INK, weight=2):
        self.parts.append(
            f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{stroke}" stroke-width="{weight}"/>'
        )

    def close(self):
        return "\n".join(self.parts) + "\n</svg>\n"


def _head(c: Canvas, title: str, folio: str, mono: bool = False):
    for index, color in enumerate((TEAL, WARM, INK, TEAL)):
        if index == 1:
            c.rect(166, 103, 28, 28, INK if mono else color, ' transform="rotate(45 180 117)"')
        else:
            c.rect(126 + index % 2 * 36, 107 + index // 2 * 36, 30, 30, INK if mono else color)
    c.text(222, 163, "TileLoom", 60, weight=800, tracking=-2)
    units = sum(2 if east_asian_width(ch) in "WF" else 1 for ch in title)
    c.text(535, 159, title, min(46, 1090 // max(1, units)), weight=600)
    c.text(c.w - 125, 156, folio, 32, INK if mono else TEAL, weight=700, mono=True, anchor="end")
    c.line(125, 202, c.w - 125, 202, weight=4)


def _foot(c: Canvas, layout: Layout, locale: str):
    y = c.h - 176
    c.line(125, y, c.w - 125, y, weight=3)
    c.text(
        125,
        y + 54,
        f"{layout.paper.upper()}   /   {_copy(locale, 'paper_note')}",
        29,
        MUTED,
        weight=700,
        tracking=1,
    )
    x = c.w - 325
    c.text(x - 35, y + 54, _copy(locale, "check"), 29, MUTED, weight=700, anchor="end")
    c.line(x, y + 43, x + 200, y + 43, weight=3)
    for i in range(5):
        length = 14 if i in (0, 4) else 8
        c.line(x + 50 * i, y + 43 - length, x + 50 * i, y + 43 + length, weight=3)


def _key(
    c: Canvas,
    swatches: Sequence[Swatch],
    counts: dict[str, int],
    *,
    locale: str,
    cover=False,
    mono=False,
):
    start = c.h - (827 if cover else 560)
    # Leave room above the RGB note even when all six rows are occupied.
    step = (80 if len(counts) > 20 else 92) if cover else 52
    heading = _copy(locale, "materials_all" if cover else "materials_page")
    c.text(125, start + 22, heading, 29, INK if mono else TEAL, weight=700, tracking=2)
    c.text(
        c.w - 125,
        start + 22,
        f"{sum(counts.values()):,} {_copy(locale, 'cells')}",
        30,
        INK,
        weight=700,
        anchor="end",
    )
    c.line(125, start + 37, c.w - 125, start + 37, "#9AAEAF")
    span = (c.w - 250) // 4
    for i, s in enumerate(s for s in swatches if s.symbol in counts):
        x, y = 125 + i % 4 * span, start + 49 + i // 4 * step
        size = 65 if cover else 42
        c.rect(
            x, y, size, size, "white" if mono else s.color, ' stroke="#53676C" stroke-width="1.3"'
        )
        c.text(
            x + size // 2,
            y + size // 2 + (14 if cover else 11),
            s.symbol,
            41 if cover else 31,
            "#000" if mono else foreground(s.color),
            weight=700,
            anchor="middle",
            mono=True,
        )
        base = y + (45 if cover else 32)
        c.text(x + size + 17, base, s.color, 34 if cover else 31, MUTED, mono=True)
        c.text(
            x + span - 45,
            base,
            f"{counts[s.symbol]:,}",
            36 if cover else 32,
            INK,
            weight=700,
            anchor="end",
            mono=True,
        )
    if not counts:
        c.text(125, start + 104, _copy(locale, "none"), 36, MUTED)


def _fills(c: Canvas, rows: tuple[str, ...], colors: dict[str, str], x, y, pitch):
    # One rectangle per same-colour run, not per cell. No raster or external assets.
    c.parts.append('<g shape-rendering="crispEdges" class="tiles">')
    for j, row in enumerate(rows):
        i = 0
        for key, run in groupby(row):
            n = sum(1 for _ in run)
            if key != ".":
                c.rect(x + pitch * i, y + pitch * j, pitch * n, pitch, colors[key])
            i += n
    c.parts.append("</g>")


def _map(c: Canvas, layout: Layout, x: int, y: int, w: int, h: int, locale: str):
    # Tiny board map with row-major page IDs. For many pages use the manifest.
    if layout.cols <= 8 and layout.rows <= 7:
        unit = min(w // layout.cols, h // layout.rows, 125)
        for i in range(len(layout.pages)):
            xx = x + (i % layout.cols) * unit
            yy = y + (i // layout.cols) * unit
            c.rect(xx, yy, unit - 4, unit - 4, PALE)
            c.text(
                xx + unit // 2,
                yy + unit // 2 + 10,
                i + 1,
                min(36, unit // 2),
                INK,
                weight=700,
                mono=True,
                anchor="middle",
            )
    else:
        map_label = _copy(locale, "across_down").format(cols=layout.cols, rows=layout.rows)
        c.text(x, y + 42, map_label, 38, weight=600)
        c.text(x, y + 106, _copy(locale, "left_right"), 34, MUTED)
        c.text(x, y + 154, _copy(locale, "top_bottom"), 34, MUTED)


def cover_svg(pattern: Pattern, layout: Layout, title: str, locale: str = "zh-CN") -> str:
    c = Canvas(layout, f"{title} — {_copy(locale, 'cover_title')}", locale)
    _head(c, title, _copy(locale, "project_key"))
    c.text(125, 313, _copy(locale, "overview"), 74, weight=700, tracking=-2)
    c.text(
        c.w - 125, 304, _copy(locale, "one_cell"), 30, TEAL, anchor="end", weight=700, tracking=2
    )
    x, y, w, h = 125, 369, c.w - 876, c.h - 1300
    c.rect(x, y, w, h, "#F4F4EC")
    unit = min((w - 70) // pattern.width, (h - 70) // pattern.height)
    left, top = x + (w - unit * pattern.width) // 2, y + (h - unit * pattern.height) // 2
    _fills(c, pattern.rows, {s.symbol: s.color for s in pattern.palette}, left, top, unit)
    side = x + w + 60
    for i, (label, value) in enumerate(
        (
            (_copy(locale, "dimensions"), f"{pattern.width} × {pattern.height}"),
            (_copy(locale, "filled"), f"{pattern.total:,}"),
            (_copy(locale, "colors"), str(len(pattern.palette))),
            (_copy(locale, "sheets"), str(len(layout.pages))),
        )
    ):
        yy = y + i * 182
        c.text(side, yy + 31, label, 29, TEAL, weight=700, tracking=2)
        c.text(side, yy + 123, value, 80, weight=700, tracking=-2)
        c.line(side, yy + 149, c.w - 125, yy + 149, "#BED0CB")
    c.text(side, y + 790, _copy(locale, "assembly"), 29, TEAL, weight=700, tracking=2)
    _map(c, layout, side, y + 828, 546, h - 1150, locale)
    bottom = y + h
    c.text(side, bottom - 244, _copy(locale, "start"), 42, weight=700)
    for i, line in enumerate(
        (
            _copy(locale, "global"),
            _copy(locale, "bold"),
            _copy(locale, "blank"),
            _copy(locale, "overlap"),
        )
    ):
        c.text(side, bottom - 176 + i * 52, line, 36, MUTED)
    _key(
        c,
        pattern.palette,
        {s.symbol: s.count for s in pattern.palette},
        cover=True,
        locale=locale,
    )
    c.text(
        125,
        c.h - 236,
        _copy(locale, "rgb"),
        32,
        MUTED,
    )
    _foot(c, layout, locale)
    return c.close()


def _ticks(offset: int, count: int):
    # Reserve at least three cells between a page edge label and a multiple of five.
    yield 0
    for i in range(3, count - 3):
        if (offset + i + 1) % 5 == 0:
            yield i
    if count > 3:
        yield count - 1


def _grid(c: Canvas, page: Page, x: int, y: int):
    w, h = CELL * page.width, CELL * page.height
    for axis, size, offset in (("x", page.width, page.x), ("y", page.height, page.y)):
        for i in range(size + 1):
            step = i * CELL
            major = (i + offset) % 10 == 0 or i in (0, size)
            line = (
                (x + step, y, x + step, y + h) if axis == "x" else (x, y + step, x + w, y + step)
            )
            # A pale halo keeps the ten-cell guides visible on dark backgrounds.
            if major:
                c.line(*line, "#FFFFFF", 8)
            c.line(*line, INK if major else "#87989C", 3.6 if major else 1.3)
        for i in _ticks(offset, size):
            value = i + offset + 1
            pos = i * CELL + CELL // 2
            if axis == "x":
                for yy in (y - 20, y + h + 41):
                    c.text(x + pos, yy, value, 30, weight=700, mono=True, anchor="middle")
            else:
                for xx, anchor in ((x - 19, "end"), (x + w + 19, "start")):
                    c.text(xx, y + pos + 10, value, 30, weight=700, mono=True, anchor=anchor)


def page_svg(
    pattern: Pattern,
    layout: Layout,
    page: Page,
    title: str,
    mono: bool,
    locale: str = "zh-CN",
) -> str:
    n = page.number
    chart_label = (
        f"图纸 {n}/{len(layout.pages)}"
        if locale == "zh-CN"
        else f"chart {n} of {len(layout.pages)}"
    )
    c = Canvas(layout, f"{title} — {chart_label}", locale)
    _head(c, title, f"{_copy(locale, 'sheet')} {n:02d} / {len(layout.pages):02d}", mono)
    c.text(
        125,
        251,
        f"{_copy(locale, 'columns')}  {page.x + 1}–{page.x + page.width}     /     "
        f"{_copy(locale, 'rows')}  {page.y + 1}–{page.y + page.height}",
        31,
        weight=700,
        tracking=1,
    )
    row, col = divmod(n - 1, layout.cols)
    c.text(
        c.w - 125,
        251,
        f"{_copy(locale, 'across')} {col + 1}/{layout.cols}    "
        f"{_copy(locale, 'down')} {row + 1}/{layout.rows}",
        29,
        MUTED,
        weight=700,
        anchor="end",
        tracking=1,
    )
    x = (c.w - page.width * CELL) // 2
    y = 332 + (c.h - 970 - page.height * CELL) // 2
    colors = {s.symbol: s.color for s in pattern.palette}
    if not mono:
        _fills(c, page.rows, colors, x, y, CELL)
    _grid(c, page, x, y)
    fg = {key: "#000" if mono else foreground(code) for key, code in colors.items()}
    c.parts.append(
        f'<g class="symbols" text-anchor="middle" font-family="{MONO}" '
        'font-weight="700" font-size="32">'
    )
    for j, line in enumerate(page.rows):
        for i, symbol in enumerate(line):
            if symbol != ".":
                c.parts.append(
                    f'<text x="{x + CELL * i + 25}" y="{y + CELL * j + 36}" '
                    f'fill="{fg[symbol]}">{symbol}</text>'
                )
    c.parts.append("</g>")
    _key(c, pattern.palette, page.counts, mono=mono, locale=locale)
    _foot(c, layout, locale)
    return c.close()
