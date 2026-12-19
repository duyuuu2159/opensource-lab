# release-notes

[English](README.md) | [简体中文](README.zh-CN.md)

Generate deterministic release notes from plain Conventional Commit subjects or a JSON array of `subject`/optional `hash` objects. The program does not run Git, execute input, or use the network.

## Run

```sh
python -B -m release_notes commits.txt --version 1.2.0
python -B -m release_notes commits.json --format json
cat commits.txt | python -B -m release_notes -
```

Recognized types: `feat`, `fix`, `docs`, `perf`, `refactor`, `test`, and `chore`; an unknown type becomes Other. A `!` before the colon marks a breaking change. Other text is preserved as an Other entry.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
