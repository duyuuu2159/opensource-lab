# archive-audit

[English](README.md) | [简体中文](README.zh-CN.md)

Read-only ZIP, TAR, and TAR.GZ metadata auditor. It lists member paths, types, uncompressed size, compressed size when the format exposes it, and a compression ratio. It never extracts or executes archive members.

## Run

```sh
python -B -m archive_audit archive.zip
python -B -m archive_audit archive.tar.gz --max-ratio 100
```

Exit status is `0` for a clean report, `1` when any member is suspicious, and `2` for a missing, unsupported, or corrupt archive. Suspicious flags include absolute paths, `..` traversal, Windows drive paths, ZIP symlinks, TAR symlinks/hardlinks, suspicious link targets, and compression ratios above `--max-ratio` (default `100`). TAR members are uncompressed at the member level, so their ratio is reported as `1.0`; the outer gzip stream is not assigned to individual members.

JSON output is stable and contains no member data. Archive paths are inspected with the standard-library `zipfile` and `tarfile` modules only.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+ with no runtime third-party dependencies. MIT licensed; see `LICENSE`.
