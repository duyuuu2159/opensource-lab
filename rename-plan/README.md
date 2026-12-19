# rename-plan

[English](README.md) | [简体中文](README.zh-CN.md)

Preview filename changes for direct files in one directory. The program never performs renames and reports collisions before you act on a plan.

## Run

```powershell
python -m rename_plan C:\data --prefix archived- --suffix -old
```

Prefix and suffix are applied to the full filename, including its extension. Existing targets are checked with case-insensitive comparison, and a colliding plan exits with status `1`.

## Test

```powershell
python -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
