# loglens

[English](README.md) | [简体中文](README.zh-CN.md)

A dependency-free Python CLI that summarizes JSON Lines logs by `level`.
It uses only the Python standard library and supports Python 3.10 or newer.

## Run without installing

From this project directory:

```console
python -m loglens path/to/app.jsonl
python -m loglens --level error path/to/app.jsonl
python -m loglens - < path/to/app.jsonl
```

Use `-` as the path to read from standard input. Level matching ignores case.
Valid JSON values without a string `level` field count as `unknown`.
Malformed JSON Lines are skipped and counted in `invalid_json`, including when
a `--level` filter is active. `total` counts valid records selected by the
filter (or all valid records when no filter is set). The output is stable,
indented JSON with sorted keys.

For a missing or unreadable input file, loglens prints an error to stderr and
exits with status 2.

## Test

```console
python -B -m unittest discover -s tests -v
```