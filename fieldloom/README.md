# Fieldloom

[English](README.md) | [简体中文](README.zh-CN.md)

**Fieldloom** is a deterministic, offline generative-art toolkit. A small JSON recipe combines a mathematical field, a color ramp, and an optional vector flow; the same recipe can produce an RGB PNG, a standalone SVG streamline poster, or both.

- Python 3.10+; runtime uses only the Python standard library.
- No network access, browser, graphics library, native extension, or external asset.
- Stable seeds and integer-hashed value noise keep renders reproducible for the same inputs and Python runtime.
- Recipe validation is strict: unknown keys, booleans in numeric fields, invalid field types, and non-finite numbers are rejected before output is written.

## Gallery

Examples below are rendered from the checked-in recipes in [`examples/`](examples/). Raster examples are PNG; poster examples are standalone SVG.

| Recipe | Field and palette | Preview |
|---|---|---|
| [`aurora-ripples`](examples/aurora-ripples.json) | Interfering ripples · aurora | ![Aurora ripple field](docs/gallery/aurora-ripples.png) |
| [`ember-metaballs`](examples/ember-metaballs.json) | Blended metaball cores · ember | ![Ember metaballs](docs/gallery/ember-metaballs.png) |
| [`forest-voronoi`](examples/forest-voronoi.json) | Voronoi distance contours · forest | ![Forest Voronoi](docs/gallery/forest-voronoi.png) |
| [`neon-currents`](examples/neon-currents.json) | Seeded fBm color field + curl-noise streamlines · neon | ![Neon currents](docs/gallery/neon-currents.svg) |
| [`tide-swirl`](examples/tide-swirl.json) | Radial bands + swirl flow · ocean | ![Tide swirl](docs/gallery/tide-swirl.svg) |

All previews are derived artifacts. The JSON recipe is the source of truth; render it again with the command below to reproduce its output.

## Quick start

Run from the Fieldloom project root (`OpenSourceLab/fieldloom`) without installing anything:

```sh
python -B -m fieldloom list
python -B -m fieldloom init my-art.json --template ripple
python -B -m fieldloom validate my-art.json
python -B -m fieldloom render my-art.json --output out
```

The CLI has four subcommands:

- `list` prints available scalar/vector fields, palettes, templates, and modes as JSON.
- `init OUTPUT_JSON [--template NAME] [--force]` writes a formatted starter recipe. Existing files are kept unless `--force` is supplied.
- `validate RECIPE_JSON` validates the complete recipe and prints a concise JSON summary without creating output files.
- `render RECIPE_JSON [--output DIR] [--format auto|png|svg|both]` renders the requested artifact(s) and prints a JSON manifest. `auto` follows recipe mode: `raster` → PNG, `poster` → SVG, `both` → PNG and SVG.

Render overrides include `--scale FLOAT`, `--width N`, `--height N`, `--palette NAME`, `--png-level 0..9`, and `--seed N`. Width and height override the scaled recipe dimensions when provided. All render outputs are prepared before writing so invalid recipes/options do not leave partial image files.

To install an editable command-line entry point, run these commands from the same Fieldloom project root:

```sh
python -m pip install -e .
fieldloom list
fieldloom render examples/aurora-ripples.json --output out
```

## Recipe model

A recipe is JSON with these top-level keys: `name`, `width`, `height`, `mode`, `field`, `color`, `flow`, `poster`, and `png`. Only the name, field, and color selection need to be supplied for a minimal recipe; other settings have validated defaults.

```json
{
  "name": "soft-ripple",
  "width": 960,
  "height": 640,
  "mode": "raster",
  "field": {
    "type": "ripple",
    "sources": [{"x": 0.5, "y": 0.5, "frequency": 12.0}]
  },
  "color": {"palette": "ocean", "space": "linear", "clip": [2, 98]}
}
```

Coordinates use the normalized range `[0,1]` with origin at the top-left. Unspecified members are filled from recipe defaults; field schemas reject unknown field parameters. Recipe-level unknown keys are rejected.

## Fields and palettes

Scalar fields produce values sampled at pixel centers:

- **`metaballs`**: weighted inverse-square influences with a small denominator epsilon.
- **`ripple`**: summed cosine waves with optional exponential distance decay.
- **`fbm`**: deterministic 2-D value noise with explicit integer hashing, smooth interpolation, octave count, gain, and lacunarity; output is normalized to `[0,1]`.
- **`voronoi`**: distance to the nearest site for one point, or `F2 - F1` for two or more sites.
- **`radial`**: concentric cosine bands around a center with phase and decay controls.

Vector fields can drive streamline posters:

- **`swirl`**: Gaussian-decaying circular flow around a center.
- **`curl_noise`**: perpendicular finite-difference gradient of the deterministic fBm potential.

Palettes include `ember`, `aurora`, `ocean`, `mono`, `neon`, `forest`, `sunset`, and `ice` (plus several additional curated ramps). Pass either a named palette or a list of hex color control points. Mapping can interpolate in sRGB or linear light, normalize using interpolated percentile clipping, invert, apply gamma, and loop cyclically.

## Output formats

- **PNG**: RGB8, color type 2, filter byte 0 per scanline, zlib-compressed IDAT and CRC32 chunks. It is emitted by the standard library and contains no timestamps or ancillary metadata.
- **SVG poster**: standalone XML/SVG with a background rectangle and deterministic `<path>` streamlines. Starts use a local seeded PRNG; no scripts, external URLs, raster embeds, or timestamps are included.

Run the same recipe and options in the same Python implementation/version to obtain byte-identical PNG and SVG output. Python does not promise bit-identical floating-point math across all platforms or implementations.

## Limits and intended use

Fieldloom is a compact generative-art and learning tool, not a photo editor, full color-management pipeline, vector graphics editor, or security boundary. Raster rendering retains the sampled scalar grid and RGB pixels in memory; large dimensions can therefore require substantial RAM and time. Maximum canvas dimensions are 8192×8192, and streamline/step counts are bounded by validation. SVG streamlines are simple midpoint-integrated curves clipped to the normalized unit square. There is no GUI, animation timeline, GPU backend, network access, font/text drawing, or PNG alpha channel.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

The integration suite launches the real `python -m fieldloom` CLI in subprocesses, checks PNG chunk CRCs and decompressed scanline dimensions, parses SVG with `xml.etree.ElementTree`, compares repeat renders, and verifies invalid recipes do not create partial outputs.

## License

MIT; see [`LICENSE`](LICENSE).