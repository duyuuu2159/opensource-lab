# Fieldloom architecture

[English](architecture.md) | [简体中文](architecture.zh-CN.md)

Fieldloom turns a JSON recipe into deterministic RGB pixels, SVG paths, or both. This note explains the data flow, numerical choices, and reproducibility guarantees.

## Data flow

1. `recipe.normalize_recipe` applies defaults, rejects unknown keys and non-finite values, and validates the scalar field, vector flow, color mapping, poster, and PNG options.
2. `fields.evaluate_field` samples scalar fields at normalized pixel centers. `fields.flow_vector` and `trace_streamline` integrate vector fields with a midpoint RK2 step while rejecting excursions outside the unit bounds.
3. `color.normalize_values` uses interpolated percentile clipping and maps values into a named or custom ramp. `space=linear` interpolates after sRGB transfer-function decoding; `space=srgb` interpolates channel bytes directly.
4. `canvas.render_raster` writes RGB tuples into `Raster`; `encode_png` emits RGB8 PNG chunks with filter byte zero, zlib IDAT data, and CRC32 checks. `render_svg_poster` emits only a background rectangle and path elements.
5. `fieldloom.__main__` renders all artifacts in memory before creating the output directory. It writes PNG bytes and UTF-8 SVG text only after validation and rendering succeed.

## Determinism

- fBm uses an explicit 64-bit integer mixing function rather than Python's randomized `hash()`.
- SVG streamline starts use a local `random.Random(seed)` instance; global random state is untouched.
- PNG output has no timestamps or ancillary metadata. The same bytes, recipe, options, and Python implementation yield byte-identical output.
- JSON manifests are sorted and use stable indentation; file paths use the output-directory representation passed to the command.

## Safety and limits

Fieldloom performs no network access, does not execute recipe text, and uses no third-party packages. It is a compact generative-art engine rather than a browser, color-management suite, or security boundary. Raster dimensions and field collection sizes are bounded by schema validation; large canvases still consume memory proportional to pixel count.

## Gallery artifacts

The PNG and SVG files under `docs/gallery/` are derived from the five checked-in recipes. Regenerate them with:

```sh
for recipe in aurora-ripples ember-metaballs forest-voronoi neon-currents tide-swirl; do
  python -B -m fieldloom render "examples/$recipe.json" --output docs/gallery
done
```

The five recipes are safe to render repeatedly; each invocation atomically writes the requested PNG/SVG outputs into `docs/gallery/`. The repository README links the generated preview assets.
