# pyproject-audit

[English](README.md) | [简体中文](README.zh-CN.md)

`pyproject-audit` statically checks Python project metadata and imports. It reads `pyproject.toml` with Python 3.11+'s standard-library `tomllib`, does not import or execute the audited package, and emits deterministic JSON containing issue codes and field identifiers rather than metadata values.

## Run

```sh
python -B -m pyproject_audit ./some-project
python -B -m pyproject_audit ./workspace --recursive
```

Checks required `[project]` fields (`name`, `version`, `description`, `requires-python`), a root `README.md` and any declared README file, console-script target modules, dynamic metadata, and imports that are not declared in `dependencies` or `optional-dependencies`. Source imports are parsed with `ast`; the tool does not follow dynamic imports and can flag optional imports used outside test directories. It never installs dependencies, imports project code, or prints field values. Recursive search skips `.git`, `.venv`, `build`, `dist`, test directories and symlinked directories.

Exit status: `0` no findings, `1` audit findings, `2` unreadable input, malformed TOML, or invalid root. Dynamic fields are surfaced as audit findings because their values cannot be checked statically.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.11+; runtime uses only the standard library. MIT licensed; see `LICENSE`.
