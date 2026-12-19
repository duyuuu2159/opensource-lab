# dedupe-scout

[English](README.md) | [简体中文](README.zh-CN.md)

Find identical files by SHA-256 and print a deterministic JSON report. The tool only reads files; it never deletes or moves them.

## Run

```powershell
python -m dedupe_scout C:\data --min-size 1
```

`--min-size` is measured in bytes. Each result includes a hash, file size, and paths relative to the scanned directory.

## Test

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
