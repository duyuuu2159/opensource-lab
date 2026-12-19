# mdlink-audit

[English](README.md) | [简体中文](README.zh-CN.md)

A small Python CLI that checks Markdown inline links for missing local files.
It uses only the Python standard library at runtime and makes no network requests.

## Requirements

- Python 3.10 or newer
- No third-party runtime dependencies

## Run

From this directory:

```console
python -m mdlink_audit README.md
python -m mdlink_audit docs/
```

The command accepts one `.md` file or a directory. Directory scans recurse through
all files with a `.md` extension (case-insensitive). It prints a JSON array in
stable source/line/target order. Exit status is `0` when all inspected local targets
exist, `1` when broken local targets are found, and `2` for command-line or input
argument errors (from `argparse`).

An installed console command is exposed as `mdlink-audit` by the project metadata.

## What is checked

The scanner recognizes Markdown inline links `[text](target)` and image links
`![alt](target)`. Relative destinations are resolved from the directory containing
the Markdown file. URL percent escapes are decoded before checking the filesystem.
Query strings and fragments are excluded from file paths. A file URL with an empty
or `localhost` host is treated as a local path.

The checker ignores `http:`, `https:`, `mailto:`, `tel:`, protocol-relative URLs
(`//host/path`), and pure anchors (`#section`). It only checks whether a referenced
local filesystem path exists; it does not fetch pages, validate anchors, check
Markdown rendering, or inspect remote content. Fenced and inline code spans are
ignored.

## JSON fields

Each broken-link record contains:

- `source`: Markdown path relative to the scanned directory (or its parent for a single file)
- `line`: 1-based line where the link starts
- `target`: original destination text, before URL percent-decoding
- `missing_target`: normalized path relative to the scan root

Example:

```json
[
  {
    "line": 3,
    "missing_target": "images/missing.png",
    "source": "guide.md",
    "target": "images/missing.png"
  }
 ]
```

## Tests

```console
python -m unittest discover -s tests -v
```
