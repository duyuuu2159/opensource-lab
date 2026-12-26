"""Write a self-contained print book, flat SVG sheets and data exports."""

import csv
import json
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from .layout import Layout, paginate
from .model import Pattern
from .svg import cover_svg, page_svg


def _json(pattern: Pattern, layout: Layout, title: str, mono: bool) -> dict:
    return {
        "format": "tileloom.pattern/v1",
        "title": title,
        "grid": {"width": pattern.width, "height": pattern.height, "blank": "."},
        "paper": layout.paper,
        "monochrome_sheets": mono,
        "cell_mm": 5,
        "tile": list(layout.tile),
        "pages": [
            {
                "number": p.number,
                "file": p.name,
                "x": p.x,
                "y": p.y,
                "width": p.width,
                "height": p.height,
                "counts": p.counts,
            }
            for p in layout.pages
        ],
        "palette": [
            {"symbol": s.symbol, "hex": s.color, "cells": s.count} for s in pattern.palette
        ],
        "rows": list(pattern.rows),
    }


_STYLE = """
*{box-sizing:border-box}
body{margin:0;color:#142f38;background:#e6ece8;font:16px system-ui,sans-serif}
nav{position:sticky;top:0;z-index:1;display:flex;justify-content:center;align-items:center;
    flex-wrap:wrap;gap:12px;padding:12px;background:#142f38;color:white}
nav strong{margin-right:14px}
button,select{background:#fbfbf6;border:0;border-radius:6px;color:#142f38;padding:.6em .82em;
              font:600 14px system-ui,sans-serif;cursor:pointer}
button:focus-visible,select:focus-visible{outline:3px solid #fa8a5b}
#print{background:#fba576}
p{text-align:center;margin:20px 12px;color:#35545c;font-size:14px}
section{width:min(100%,900px);margin:24px auto 48px;scroll-margin-top:92px}
header{display:flex;align-items:center;justify-content:space-between;padding:6px 12px}
svg{display:block;width:100%;height:auto;box-shadow:0 3px 12px #142f381a}
@media screen{
  .focus .sheet .tiles{opacity:.13}
  .focus .sheet .symbols text{opacity:.24;fill:#142f38}
  .focus .sheet .symbols .selected{opacity:1;fill:#000;stroke:#ffe453;stroke-width:11;paint-order:stroke}
}
@media(max-width:680px){
  nav{gap:6px}nav strong{display:none}section{scroll-margin-top:126px}
  label{font-size:12px}button,select{font-size:12px;padding:.65em}
}
@media print{
  nav,header,p{display:none}body{background:white}
  section{margin:0;overflow:hidden;break-after:page;break-inside:avoid}
  section:last-of-type{break-after:auto}
  svg{box-shadow:none;print-color-adjust:exact;-webkit-print-color-adjust:exact}
}
"""

_SCRIPT = """
const find = document.querySelector('#find');
find.onchange = () => {
  document.body.classList.toggle('focus', !!find.value);
  document.querySelectorAll('.symbols text').forEach(c =>
    c.classList.toggle('selected', c.textContent === find.value));
};
document.querySelector('#jump').onchange = event => {
  document.getElementById(event.target.value).scrollIntoView();
  event.target.selectedIndex = 0;
};
document.querySelector('#print').onclick = () => window.print();
document.querySelectorAll('[data-svg]').forEach(button => {
  button.onclick = () => {
    const svg = button.closest('section').querySelector('svg').cloneNode(true);
    svg.querySelectorAll('.selected').forEach(c => c.removeAttribute('class'));
    const blob = new Blob([new XMLSerializer().serializeToString(svg)], {type:'image/svg+xml'});
    const link = document.createElement('a');
    link.download = button.dataset.svg;
    link.href = URL.createObjectURL(blob);
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
});
"""


def _html_head(pattern: Pattern, layout: Layout, title: str, locale: str) -> str:
    w, h = layout.width / 10, layout.height / 10
    zh = locale == "zh-CN"
    overview = "总览" if zh else "Overview"
    sheet = "图纸" if zh else "Sheet"
    sheets = "".join(
        f'<option value="p{p.number}">{sheet} {p.number}</option>' for p in layout.pages
    )
    inks = "".join(
        f'<option value="{s.symbol}">{s.symbol} · {s.color}</option>' for s in pattern.palette
    )
    nav = {
        "zh-CN": (
            "图纸工具",
            "跳转",
            "按色查找",
            "全部符号",
            "打印全部",
            "页码…",
            "纵向打印 · 实际大小 / 100% · 关闭页眉页脚 · 核对 20 毫米校准尺。",
            "查找仅在屏幕上高亮；打印及下载的 SVG 仍包含全部符号。",
        ),
        "en": (
            "Chart tools",
            "Go to",
            "Find",
            "All symbols",
            "Print all",
            "Page…",
            (
                "Portrait · Actual size / 100% · Disable headers and footers · "
                "Check the 20 mm ruler."
            ),
            (
                "Find highlights one symbol on screen only. Printing and SVG downloads "
                "include all symbols."
            ),
        ),
    }[locale]
    aria, jump, find, all_symbols, print_all, placeholder, print_note, focus_note = nav
    return f"""<!doctype html>
<html lang="{locale}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} — TileLoom</title>
<style>{_STYLE}
@page {{ size: {w:g}mm {h:g}mm; margin: 0 }}
@media print {{
  section {{ width:{w:g}mm;height:{h - 0.5:g}mm }}
  svg {{ width:{w:g}mm;height:{h:g}mm }}
}}
</style></head><body>
<nav aria-label="{aria}"><strong>TileLoom</strong>
<label>{jump} <select id="jump"><option disabled selected>{placeholder}</option><option value="p0">{overview}</option>{sheets}</select></label>
<label>{find} <select id="find"><option value="">{all_symbols}</option>{inks}</select></label>
<button id="print">{print_all}</button></nav>
<p>{layout.paper.upper()} · {print_note}
<br>{focus_note}</p>
"""


def _write(pattern: Pattern, layout: Layout, folder: Path, title: str, mono: bool, locale: str):
    pattern.preview().save(folder / "preview.png", "PNG")
    csv_encoding = "utf-8-sig" if locale == "zh-CN" else "utf-8"
    with (folder / "materials.csv").open("w", newline="", encoding=csv_encoding) as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            ["符号", "RGB 色值", "格数"] if locale == "zh-CN" else ["symbol", "hex", "cells"]
        )
        writer.writerows((s.symbol, s.color, s.count) for s in pattern.palette)
    data = json.dumps(_json(pattern, layout, title, mono), ensure_ascii=False, indent=2)
    (folder / "pattern.json").write_text(data + "\n", encoding="utf-8", newline="\n")
    with (folder / "print.html").open("w", encoding="utf-8", newline="\n") as out:
        out.write(_html_head(pattern, layout, title, locale))
        for i, page in enumerate((None, *layout.pages)):
            if page is None:
                svg, name, label = cover_svg(pattern, layout, title, locale), "overview.svg", (
                    "图纸总览" if locale == "zh-CN" else "Overview"
                )
            else:
                svg = page_svg(pattern, layout, page, title, mono, locale)
                label = (
                    f"图纸 {i} / {len(layout.pages)}"
                    if locale == "zh-CN"
                    else f"Sheet {i} of {len(layout.pages)}"
                )
                name = page.name
            (folder / name).write_text(svg, encoding="utf-8", newline="\n")
            css = "sheet" if page else "overview"
            out.write(
                f'<section id="p{i}" class="{css}"><header><b>{label}</b>'
                f'<button data-svg="{name}">Download SVG</button></header>\n{svg}</section>\n'
            )
        out.write(f"<script>{_SCRIPT}</script></body></html>\n")


def write_bundle(
    pattern: Pattern,
    destination: str | Path,
    *,
    title: str = "Untitled",
    paper: str = "a4",
    tile: tuple[int, int] | None = None,
    mono: bool = False,
    locale: str = "zh-CN",
) -> Layout:
    """Publish a complete chart in Chinese (or English) to a new directory."""
    if not title.strip() or len(title) > 32 or not title.isprintable():
        raise ValueError("title must contain 1–32 printable characters")
    if locale not in ("zh-CN", "en"):
        raise ValueError("locale must be 'zh-CN' or 'en'")
    layout = paginate(pattern, paper, tile)
    target = Path(destination)
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"output already exists: {target}; choose a new folder")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".tileloom-", dir=target.parent) as stage:
        folder = Path(stage) / "output"
        folder.mkdir()
        _write(pattern, layout, folder, title.strip(), mono, locale)
        folder.rename(target)
    return layout
