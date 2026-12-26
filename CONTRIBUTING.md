# Contributing

[English](CONTRIBUTING.md) | [简体中文](CONTRIBUTING.zh-CN.md)

Each top-level project is independently packaged and tested. Keep runtime dependencies in the Python standard library unless a project README explicitly documents a change.

## Before a pull request

1. Work in the project's directory and add tests for behavior changes.
2. Run the project tests with `python -B -m unittest discover -s tests -v`.
3. Run the standard-library suites from the repository root with `python -B scripts/test_all.py`.
4. Update the project's English and Chinese READMEs when command behavior or output changes.

Test artifacts and temporary files should stay under `.artifacts/` or the temporary directory configured by the test runner.

All projects are released under MIT; retain the local `LICENSE` file when publishing a project independently.

For kits/ also run **python -B scripts/test_kits.py**. See README for prerequisites.
