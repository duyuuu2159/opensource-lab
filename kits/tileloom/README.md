<img src="./docs/duyu-cover.webp" width="100%" alt="Stitch charts">

# TileLoom

[简体中文](README.zh-CN.md)　·　**[Try it](#start-here)**　·　[All projects](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.md)

Run the commands below from **kits/tileloom/** in the collection.

Python 3.10+ · Pillow only · MIT

**From a picture to a stack of counted craft charts.** Turn a PNG or JPEG into a cross-stitch pattern, fuse-bead board or mosaic plan. Every occupied square gets a high-contrast letter, so you can put the color printout away and still follow the design. No account, upload or server.

![Low Tide — a sunset lighthouse, material key and first chart rendered from the print book](examples/guide.png)

**Low Tide** · Original 54 × 72 design · 12 colors · 3,568 filled squares · [Source art](examples/low-tide.png) · [Overview](examples/low-tide/overview.svg) · [First sheet](examples/low-tide/chart-001.svg) · [Material list](examples/low-tide/materials.csv)

<a name="start-here"></a>

## Try it

**Without installing:** download the repository and open [examples/low-tide/print.html](examples/low-tide/print.html) locally. The entire chart is inside that file. Use **Find** to isolate a color on screen, **Go to** to jump between sheets, or **Download SVG** to save a sheet. The highlighter does not affect printing or downloads.

**Make your own:** from the repository root in a Python environment:

```sh
python -m pip install .
tileloom examples/low-tide.png --width 54 --colors 12 --tile 27 36 --title "Low Tide" --language en -o out
```

Open `out/print.html`. Generated chart books default to Simplified Chinese; use `--language en` for English. The Chinese materials CSV has localized headers and a UTF-8 BOM for spreadsheet compatibility. Each run needs a **new** output folder. You can also run `python -m tileloom` instead of the console script.

When redirecting output, TileLoom writes the summary and path using the configured stdout encoding. If it cannot represent the text, both lines are written in UTF-8 instead.

| What you want | Command |
|---|---|
| Photograph with softer transitions | `tileloom coast.jpg --width 90 --colors 16 --dither -o coast` |
| Small sprite on one pegboard | `tileloom flower.png --width 29 --height 29 --tile 29 29 --pixelated -o board` |
| Use only materials you own | `tileloom leaf.png --palette 142F46 287979 FFF1CA --paper letter -o leaf` |
| Ink-saving symbol chart, no empty cells | `tileloom badge.png --matte FFFFFF --mono -o badge` |

### Print and assemble

1. Choose the paper used at export (A4 by default), portrait, **actual size / 100%**, no browser headers or footers. Use the browser's PDF printer for a PDF copy.
2. Measure the **20 mm** bar before printing the full project. The chart pitch is 5 mm, not a guarantee of your printer's scaling or your actual material size. The overview is not to scale.
3. Start at the upper left. Edge numbers use **one-based coordinates across the entire design**. Bold rules follow every tenth cell, even across odd-sized boards.
4. Work left to right, then down. Pages do not overlap. A blank square means **skip**, even if a used color is white. The cover counts all materials; individual sheets count their own cells.

### Controls

| Option | Behavior |
|---|---|
| `--width N`, `--height N` | Set one dimension or fit inside both, preserving aspect ratio to the nearest whole cell. Neither set: longest side ≤60, never enlarged. |
| `--colors N` | Maximum learned colors, 1–24, default 12. Less can mean fewer isolated stitches. |
| `--palette RRGGBB …` | Instead of learning colors, assign distinct six-digit RGB values in order. Quote values beginning with #. Unused slots are omitted without changing later letters. |
| `--alpha N` | Skip cells below opacity N (1–255, default 128). At or above the threshold the color becomes opaque. |
| `--matte RRGGBB` | Instead of applying a threshold, composite all sampled cells over a background. |
| `--pixelated` | Nearest neighbor for pixel art instead of box averaging. |
| `--dither` | Serpentine Floyd–Steinberg across the whole grid. Transparent gaps absorb errors. |
| `--tile W H` | Cells per sheet. Default A4: 30 × 40; Letter: 30 × 36. Maximum width 32; maximum heights 40 and 36 respectively. |
| `--paper a4\|letter`, `--mono` | Select paper; omit fills on symbol sheets while keeping the overview in color. |
| `--language zh-CN\|en` | Language of the CLI summary, print book, chart labels and materials list. Defaults to Simplified Chinese. |
| `--title TEXT`, `-o FOLDER` | Printable title up to 32 characters, default Untitled. New directory, default tileloom-out. |

## Python API

```python
from tileloom import convert, paginate, write_bundle

pattern = convert("examples/low-tide.png", width=54, colors=12)
print(pattern.width, pattern.height, pattern.total)  # 54 72 3568
for swatch in pattern.palette:
    print(swatch.symbol, swatch.color, swatch.count)

plan = paginate(pattern, paper="letter", tile=(27, 36))
print(plan.pages[0].counts)
write_bundle(pattern, "letter-copy", title="Low Tide", paper="letter", tile=plan.tile, locale="en")
```

`convert` also accepts a Pillow image. It handles EXIF orientation before fitting, resamples RGBA with premultiplied alpha, then considers only visible cells for the palette. Weighted median cuts and centroid refinement produce representative RGB colors. Automatic codes are ordered by usage, then RGB. Quantization happens **before** pagination, so choosing a different board size cannot change your shopping list.

Every bundle includes the single-file `print.html`, vector `overview.svg` and `chart-NNN.svg` sheets, one RGBA pixel per cell in `preview.png`, `materials.csv` and [pattern.json](examples/low-tide/pattern.json). In `tileloom.pattern/v1`, each row is a string of letters (no I or O); a period is empty. Page `x` and `y` are **zero-based** offsets into those rows. Sheet numbers start at 1. The input file and its metadata are not embedded.

**Scope:** still PNG/JPEG files up to 36 megapixels; maximum 300 cells per side and 256 sheets. Fully transparent results require a lower threshold or a matte. RGB approximations are not brand-specific thread codes, ICC-managed color matches, or estimates of yarn length. Compare real samples before buying.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/draw_tide.py
```

The last command redraws the original example PNG. Use the quick-start command to regenerate its book into a fresh folder. See [CONTRIBUTING.md](CONTRIBUTING.md) for the release and print checks.

Code and example artwork: [MIT](LICENSE).

---

Explore next　·　[LoomLogic](https://github.com/duyuuu2159/duyu-offline/tree/main/apps/loomlogic) — Ribbon puzzle
