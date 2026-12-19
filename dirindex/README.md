# dirindex

[English](README.md) | [简体中文](README.zh-CN.md)

Create a deterministic JSON manifest containing each regular file's relative path, byte size, and SHA-256 digest. It skips `.git`, `__pycache__`, and symlinks.

## Run

```powershell
python -m dirindex C:\project
python -m dirindex C:\project --output manifest.json
```

An output path inside the indexed directory is excluded from its own manifest.

## Test

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
