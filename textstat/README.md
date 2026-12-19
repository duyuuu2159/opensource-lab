# textstat

[English](README.md) | [简体中文](README.zh-CN.md)

Count Unicode text properties without modifying input. Files use UTF-8 with optional BOM; `-` reads standard input.

## Run

```sh
python -B -m textstat README.md --top 20
python -B -m textstat - < notes.txt
```

A word is a contiguous run of Unicode letters, numbers, combining marks, or underscore, normalized with `casefold()`. Han characters are counted by Unicode code point ranges; a contiguous CJK phrase is one word under this rule. `lines` follows Python `splitlines()`, so a final newline does not add an extra line.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.