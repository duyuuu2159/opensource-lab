# hashledger

[English](README.md) | [简体中文](README.zh-CN.md)

Create and verify deterministic SHA-256 manifests for regular files. Scanning skips `.git`, symlinks, and Windows junctions; verification rejects path traversal and links. Files are read only, except for the selected manifest output.

## Run

```sh
python -B -m hashledger create ./data --output ./data-manifest.json
python -B -m hashledger verify ./data ./data-manifest.json
```

Manifest paths are relative POSIX paths; each record carries size and SHA-256. The manifest itself is excluded when its output is inside the scanned root. Verification prints `ok`, `changed`, and `missing` counts; any changed or missing file returns exit status `1`, invalid input returns `2`.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
