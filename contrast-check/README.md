# contrast-check

[English](README.md) | [简体中文](README.zh-CN.md)

An offline WCAG 2.x color contrast checker. It uses only the Python standard library with zero dependencies; it reads local arguments or a palette file, makes no network requests, and writes no files.

## Install and run

Requires Python 3.9+. Run directly from the project directory without installing:

```sh
python -m contrast_check ratio "#1f2937" "#ffffff"
python -m contrast_check matrix "#000000" "#ffffff" "#767676" "#777777"
python -m contrast_check matrix --file colors.txt
```

To install as a local command (this builds a wheel and uses build dependencies), run `python -m pip install .`; then use `contrast-check` in place of `python -m contrast_check`. In an offline environment, test the source directly with `python -m unittest discover -s tests -v`.

## Input and calculations

- Colors accept only `#RGB` or `#RRGGBB` (either letter case). `#aBc` expands to `#aabbcc`; a missing `#`, surrounding spaces, color names, alpha values, and `rgb()` syntax are invalid.
- Divide each sRGB channel by 255; for values at most `0.04045`, divide by `12.92`; otherwise linearize with `((c + 0.055) / 1.055) ** 2.4`.
- Relative luminance is `L = 0.2126*R + 0.7152*G + 0.0722*B`; contrast ratio is `(max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)`, ranging from 1 to 21.
- Every threshold uses `>=` against the **unrounded** ratio. JSON retains full floating-point precision; round only for display if desired. For example, `#777777` against `#ffffff` is 4.4781, below 4.5.
- The algorithm follows the [WCAG 2.1 relative luminance and contrast definitions](https://www.w3.org/TR/WCAG21/#dfn-relative-luminance) and [WCAG 2.2 minimum contrast](https://www.w3.org/TR/WCAG22/#contrast-minimum). This tool does not analyze font size, font weight, antialiasing, alpha compositing, or actual page structure, and does not claim to automatically prove conformance.

| `passes` key | Requirement |
| --- | --- |
| `aa_normal` | ratio >= 4.5 |
| `aa_large` | ratio >= 3 |
| `aaa_normal` | ratio >= 7 |
| `aaa_large` | ratio >= 4.5 |
| `ui_non_text` | ratio >= 3, numeric comparison only |

## Subcommands and stable JSON

### `ratio FG BG`

Calculates the contrast of foreground `FG` on background `BG`. The order changes only the `foreground` / `background` labels in the output; the ratio is the same.

```json
{
  "foreground": "#777777",
  "background": "#ffffff",
  "ratio": 4.478089453577214,
  "passes": {
    "aa_normal": false,
    "aa_large": true,
    "aaa_normal": false,
    "aaa_large": false,
    "ui_non_text": true
  }
}
```

### `matrix COLORS...` and `matrix --file PATH`

Choose exactly one of the two input modes; they cannot be combined. With COLOR arguments, pass one color per argument. `--file` can appear anywhere after the subcommand.

The file is UTF-8 and may include a BOM. Each line contains one color; leading and trailing whitespace is ignored, and blank lines are skipped. **A line whose first non-whitespace character is a semicolon `;` is a comment.** `#` always starts a hexadecimal color and is never a line-comment marker; inline comments are unsupported. For example, `#abc` is a color, `; #abc` is a comment, and `#fff ; primary` is invalid because it has extra text. Comments and blank lines do not count as colors.

Colors are normalized and deduplicated first, then sorted by RGB value (equivalent to sorting lowercase six-digit hexadecimal strings). Each distinct unordered pair is calculated exactly once; the earlier sorted color is `foreground` and the other is `background`. Thus N distinct colors produce exactly `N*(N-1)/2` `pairs`; duplicate colors produce no pair, and this is not a diagonal matrix.

Top-level output fields (fixed order, two-space indentation, ASCII escaping, trailing newline):

- `colors`: deduplicated, sorted array of canonical lowercase `#rrggbb` values; it also determines tie order for highest/lowest combinations.
- `pairs`: array of reports for every unordered pair, with the same fields as the `ratio` output.
- `highest_contrast` / `lowest_contrast`: objects for the highest/lowest contrast pairs; ties select the earliest pair in `pairs`.
- `aa_normal_pass_count`: number of pairs in `pairs` for which `passes.aa_normal` is true (not the number of colors).
- `near_pairs`: full report objects for pairs with `ratio < 1.25`, in `pairs` order.

**Near-color pairs are a heuristic**: contrast measures luminance separation, not hue, saturation, color-vision distinguishability, or actual graphic size. The 1.25 value only filters candidates with low visual luminance difference; it is not a WCAG threshold or an accessibility conclusion. For example, pure black against `#2e2e2e` has a ratio of 1.5464 and is not listed as a near pair, but that does not mean it meets any text standard.

```sh
python -m contrast_check matrix "#000000" "#2e2e2e" "#e4e4e4" "#ffffff"
```

## Errors and exit status

| Exit code | Meaning |
| --- | --- |
| `0` | Success; stdout contains complete JSON |
| `2` | Invalid arguments, color, or palette input; stderr gives the reason and stdout is empty |

Invalid colors; unknown or missing subcommands/arguments; supplying both `--file` and COLORS; unreadable or non-UTF-8 files; invalid lines in a file; and fewer than two distinct colors after deduplication all exit with code 2. CLI diagnostic lines use the format `contrast-check: error: ...`; file-line errors include the path and 1-based line number. When calling core functions directly from Python, input errors raise a `ContrastCheckError` subclass (`InvalidColorError` or `PaletteError`), both of which are subclasses of `ValueError`.

```sh
python -m contrast_check ratio "#12345" "#ffffff"; echo $?  # 2
python -m contrast_check matrix "#AbC" "#aabbcc"; echo $?   # 2, only one color after deduplication
```

## Use as a library

```python
from contrast_check import build_matrix, contrast_report, contrast_ratio

assert contrast_ratio("#000000", "#FFFFFF") == 21.0
assert contrast_report("#777777", "#ffffff")["passes"]["aa_normal"] is False
result = build_matrix(["#000", "#2E2E2E", "#e4e4e4", "#fff"])
assert len(result["pairs"]) == 6
```

`parse_color` returns an integer `(r, g, b)` tuple; `relative_luminance` / `contrast_ratio` also accept RGB tuples in the range 0..255 (booleans are not treated as channels). `wcag_passes` accepts only a ratio; `read_palette` returns a list of tuples; `render_json` returns stable text with a trailing newline.

## Tests and license

Tests are in `tests/` and use the standard-library `unittest`. They cover parsing, luminance, extremes, each threshold boundary, invalid input, matrix deduplication/sorting/symmetry, CLI exit codes and stderr; tests use read-only input and temporary files for palettes.

MIT; see [LICENSE](LICENSE).
