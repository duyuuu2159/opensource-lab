# json-diff-cli

[English](README.md) | [简体中文](README.zh-CN.md)

Compare local JSON snapshots by structure. Python 3.10+; standard library only. Inputs are read-only UTF-8 files, with or without a BOM.

## Try it

Run from this directory. The two example responses differ in their timestamp and value:

```sh
python -m json_diff_cli examples/before.json examples/after.json --ignore-path /meta/generatedAt
```

```json
[
  {
    "change": "changed",
    "left": 1,
    "path": "/meta/value",
    "right": 2
  }
]
```

This exits **1** (differences found). Add `--ignore-path /meta/value` for `[]` and exit **0**. Input or argument errors go to stderr with exit **2**. Use `--format text` for a Chinese line-by-line report, e.g. `修改 "/meta/value"：1 → 2`. The default remains machine-readable JSON.

## Ignore volatile values

Repeat `--ignore-path POINTER` to skip a value and its subtree, including additions and removals. Each pointer matches an exact path, not a prefix or glob. Arrays compare by original zero-based index: `/items/0/id` does not affect `/items/1/id`. Escape `~` as `~0` and `/` as `~1`, e.g. `/a~1b~0c` for the key `a/b~c`. Use `/` for an empty key or `--ignore-path=` for the root (both files are still validated).

A whole added, removed or replaced subtree is reported at its parent path. Ignoring a descendant does not redact the parent's value; ignore the parent itself. Missing values use `null` on the absent side; check `change` (`added`, `removed` or `changed`) to distinguish absence from a JSON null. Objects are traversed in sorted key order. Booleans differ from numbers; `1` equals `1.0`. Fractional numbers use Python float semantics, not lexical comparison.

## Python API and tests

```python
from json_diff_cli import diff_json

changes = diff_json({"id": 1, "n": 2}, {"id": 2, "n": 3}, ignore_paths=["/id"])
assert [item["path"] for item in changes] == ["/n"]
```

```sh
python -B -m unittest discover -s tests -v
```

[MIT license](LICENSE).
