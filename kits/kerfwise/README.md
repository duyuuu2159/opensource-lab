<img src="./docs/duyu-cover.webp" width="100%" alt="Cut plans">

# Kerfwise

[简体中文](README.zh-CN.md)　·　**[Try a complete two-job workflow](#start-here)**　·　[All projects](https://github.com/duyuuu2159/duyuuu2159/blob/main/PROJECTS.md)

Run the commands below from **kits/kerfwise/** in the collection.

**A cut list you can audit, and a remnant shelf the next job can use.**

Kerfwise is an offline one-dimensional planner for frame makers, wood shops
and profile stock. Supply a finite inventory and a bill of parts. Get exact
left-origin marks, a shared-scale diagram, a printable checklist and the next
inventory. No server, telemetry, spreadsheet or runtime packages.

![A five-bar cut atlas with separate ash and oak profiles](docs/gallery.svg)

[Example order](examples/gallery.json) · [How the proof works](docs/model.md) · [MIT](LICENSE)

<a name="start-here"></a>

## Try a complete two-job workflow

Python ≥3.10. From a checkout, preferably in a fresh virtual environment:

```sh
python -m pip install .
kerfwise plan examples/gallery.json -o out/frames
kerfwise check out/frames --job examples/gallery.json
kerfwise plan examples/gallery-next.json --inventory out/frames/inventory.json -o out/labels
kerfwise check out/labels --job examples/gallery-next.json --inventory out/frames/inventory.json
```

Prefer not to install? `python tools/portable.py` builds a portable application
using the standard library alone. Substitute `python dist/kerfwise.pyz` for
`kerfwise` in the commands above. For a prebuilt wheel, use
`python -m pip install --no-index --no-deps kerfwise-0.1.0-py3-none-any.whl`.

The first order produces **12 pieces from five bars**. Its balance in mm is
`7705.5 = 6575 finished + 38.4 kerf + 60 trims + 592.2 saved + 439.9 scrap`.
The second consumes only the 264.8 mm offcut **R-0001**: two 75 mm labels,
two 3.2 mm kerfs, 108.4 mm retained and **no new stock**.

Open `sheet.html` locally. Tick rows as a temporary checklist or print from
your browser. Checkboxes do not alter the files. Each output path must be a
**new directory**. A failed or undecided order emits no partial cutting plan.

| Artifact | Purpose |
|---|---|
| `job.json` | Normalized merged input, with exact dimensions serialized as strings |
| `plan.json` | Per-profile outcomes and node counts, per-bar marks, balances and total losses |
| `inventory.json` | Unopened stock plus positive retained tails, each with its own label |
| `atlas.svg` | Comparable bar widths, no invented minimum widths for narrow kerfs |
| `sheet.html` | Standalone, script-free English or Chinese workshop sheet |

`check FOLDER` independently reconciles quantities, profiles, marks, blade
clearances, balances and returned stock, then replays the recorded search
and compares all five files byte-for-byte. Supply `--job` and any original
`--inventory` to check external inputs too. Use the **same Kerfwise version**;
this checks consistency, not provenance.

## Write an order

```json
{
  "name": "Label rails",
  "unit": "mm",
  "kerf": "2.4",
  "trim_start": 4,
  "trim_end": 4,
  "save_at": 80,
  "stock": [
    {"id": "A", "profile": "Oak 20x10", "length": 550, "qty": 1, "kind": "remnant"},
    {"id": "B", "profile": "Oak 20x10", "length": 1200, "qty": 3}
  ],
  "parts": [
    {"id": "rail", "profile": "Oak 20x10", "length": "201.25", "qty": 4}
  ]
}
```

- One unit per job: `mm` or `in`. Use decimal strings or plain JSON numbers
  with 1–9 integer digits and up to 6 fractional digits. No exponents, signs,
  conversion or silent rounding. All placement arithmetic uses integer millionths.
- Specify positive lengths and integer quantities (1–10,000 per row); labels
  are 1–64 printable characters, with no exterior whitespace. Stock IDs must
  be unique across merged sources; part IDs must be unique within parts.
- `profile` is an exact, case-sensitive compatibility key. Encode material,
  finish and section together. No substitution across profiles.
- `stock` is optional if supplying inventory. `kind` defaults to `new`;
  `remnant` is already-owned material. `--inventory` **adds** to listed stock,
  so do not list the same material twice.
- `trim_start` and `trim_end` default to zero. Reserve the full end losses
  including any end-preparation kerfs. They apply again to imported remnants.
  `save_at` is inclusive, excludes zero-length tails and does not imply a
  tail will fit every future job.
- The last part needs **no closing cut** only when it reaches the usable end
  exactly. Otherwise reserve the full blade width, even if no tail survives.
  Example: with 20 inches usable and a 0.125-inch kerf, 20 and 19.875 fit,
  while 19.95 does not. Marks are measured from the original left end.

## What “optimal” means

Minimize, in strict order, **new length drawn → total raw length drawn →
bars opened → irreversible loss**. A long remnant can beat a shorter new bar.
This is not a price optimizer. The solver starts with four greedy layouts
then explores a bounded, symmetry-reduced search for each profile.

| Status | Exit | Meaning |
|---|---:|---|
| `optimal` | 0 | All profiles proven optimal under this model |
| `feasible` | 0 | Complete balanced result, not proven best |
| `infeasible` | 3 | A necessary condition failed or search exhausted all placements |
| `undecided` | 4 | No complete layout found before a limit; not a proof of impossibility |

Exit 2 indicates invalid input, arguments or output errors. A rejected
`check` exits 5. Use `--json` for structured solver summaries, `--lang zh`
for Chinese visuals, and `--nodes N` to set a deterministic shared search
budget (0–500,000; default 30,000). Zero disables search, not diagnostics.
Groups with over 90 pieces or 256 matching stock rows use heuristics only.
A job accepts up to 2,000 pieces, 4,096 combined stock rows and 8 MiB per
JSON input. Select a subset of inventory if it outgrows that limit.

```sh
kerfwise plan examples/no-fit.json -o out/problem --json
kerfwise plan examples/search.json -o out/search --nodes 0
kerfwise plan examples/search.json -o out/search
```

These commands deliberately demonstrate exits 3, 4 and 0. The last order
packs three 10-inch bars exactly; none of the greedy starts can finish it.

## Scope and development

Planning aid only, **not** load, construction, machine-operation or safety
advice. Model: straight 1D lengths; no miter geometry, defects, clamp zones,
tolerances or grain constraints. Supply adjusted dimensions, check the stock
and verify clearances independently. Never measure the picture as a template.

See [contributing](CONTRIBUTING.md) for development. Run
`python -m unittest discover -s tests -v` after installation. Tests include
350 independently enumerated small jobs and checks of the generated SVG
geometry. CI also exercises a wheel and portable replay on Windows and Linux.

---

Explore next　·　[OpenSourceLab](https://github.com/duyuuu2159/opensource-lab) — 35 Python CLIs
