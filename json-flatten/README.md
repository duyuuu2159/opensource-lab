# json-flatten

[English](README.md) | [简体中文](README.zh-CN.md)

Flatten JSON documents into deterministic JSON Lines records using [JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901). Each line contains a `path` and `value`.

## Run

```sh
python -B -m json_flatten document.json
cat document.json | python -B -m json_flatten -
json-flatten document.json
```

Object members are traversed by sorted key; array members retain their original order and use zero-based indexes. Pointer tokens escape `~` as `~0` and `/` as `~1`. A root scalar uses the empty path. Empty objects and arrays are emitted as leaf values. Unicode is written directly in UTF-8 JSONL. Input files are opened read-only and UTF-8 BOM is accepted.

Duplicate object keys and non-standard `NaN`/`Infinity` constants are rejected as invalid JSON. Parsing errors, file errors, and invalid UTF-8 return exit status `2`; malformed input produces no partial JSONL output. The tool writes only to standard output and makes no network requests.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; runtime uses only the standard library. Licensed under the MIT license in `LICENSE`.
