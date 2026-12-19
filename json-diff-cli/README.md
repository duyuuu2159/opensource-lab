# json-diff-cli

[English](README.md) | [简体中文](README.zh-CN.md)

Compare JSON values recursively and emit deterministic JSON Pointer paths. Input files are never modified.

## Run

```powershell
python -m json_diff_cli before.json after.json
```

Exit status is `0` for equal documents, `1` when differences are found, and `2` for input errors. Added and removed values use `null` for the absent side; the `change` field distinguishes absence from a JSON null value.

## Test

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
