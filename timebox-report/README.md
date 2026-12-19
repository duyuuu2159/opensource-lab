# timebox-report

[English](README.md) | [简体中文](README.zh-CN.md)

Aggregate CSV time logs by project and local date. Required columns are `start`, `end`, and `project`; timestamps use ISO 8601. Input is read-only, and no network or system timezone database is used.

## Run

```sh
python -B -m timebox_report hours.csv --timezone +08:00
```

Naive start/end pairs use the selected fixed offset (default `+08:00`). A row with only one timezone-aware endpoint is reported invalid. Offset-aware timestamps are converted to the selected offset for date grouping. Intervals crossing midnight are split by date. Overlapping rows are reported and yield exit code `1`; malformed rows also yield `1`; input/header failures yield `2`. Large reports with many intervals use pairwise overlap checks through a sweep-line active set.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.