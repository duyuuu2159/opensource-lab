# Contributing to TileLoom

Keep the runtime small (Python and Pillow). Changes to the chart model should add an invariant test; changes to print geometry should include a visual proof. Run all commands from the repository root using a fresh virtual environment.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python -m pip wheel --no-deps . -w dist
```

Check the wheel in a second, clean environment. Install the exact wheel filename and run `python -I -m unittest discover -s tests -v`. Isolation prevents a local source directory or PYTHONPATH from masking packaging errors.

## Print review

1. Recreate the example with the README command into a new folder. Confirm 54 × 72 cells, 12 colors, 3,568 filled cells, four 27 × 36 sheets and a cover.
2. Open just the generated print.html with networking unavailable. Select a symbol, switch sheets and download an SVG. The SVG must still contain the full sheet. Check narrow and wide windows.
3. Print to PDF with the matching paper, portrait, no headers or footers and 100% scale. Check five A4 pages, 5 mm square pitch and the 20 mm ruler. Verify dark cells have white letters, light cells have black letters and the odd-width board's ten-cell guides stay globally aligned.
4. Repeat for Letter, a full 24-color chart, a ragged final sheet and the ink-saving mode. Screen-only highlights should never reach a PDF.

## Data invariants

Rows must be rectangular. Every symbol except a period must map to exactly one material, and the total in the key must match the sum of all sheets. Each input cell belongs to exactly one page. Preserve the distinction between one-based printed coordinates and zero-based JSON offsets. Do not add source paths, image bytes or embedded image metadata to a chart.

The original art generator is `examples/draw_tide.py`. Include only art you made or have permission to redistribute under the project license.
