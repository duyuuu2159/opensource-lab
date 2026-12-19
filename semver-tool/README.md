# semver-tool

[English](README.md) | [简体中文](README.zh-CN.md)

A standard-library command-line utility for strict [Semantic Versioning 2.0.0](https://semver.org/). It parses and compares versions, sorts version strings, and increments release components. It performs no network access.

## Requirements

Python 3.10 or later. No runtime third-party dependencies.

## Usage

```sh
python -B -m semver_tool compare 1.2.3-rc.1 1.2.3
python -B -m semver_tool sort 1.2.3 1.2.3-alpha 1.0.0
printf '1.2.3\n1.0.0\n' | python -B -m semver_tool sort
python -B -m semver_tool bump 1.2.3 patch
python -B -m semver_tool bump 2.0.0 minor --prerelease beta.1
```

`compare` prints stable JSON with the original operands and an integer `precedence`: `-1`, `0`, or `1`. `sort` prints ascending versions one per line. Give versions as arguments or pipe newline-delimited values on stdin; build metadata is preserved in output and does not affect sort order. Equal-precedence versions retain their input order.

`bump` increments the selected numeric component, resets lower components, and drops prior prerelease/build metadata. `--prerelease` accepts one or more dot-separated SemVer prerelease identifiers and appends them to the bumped version; a numeric prerelease identifier with leading zeroes is rejected.

Parsing follows SemVer 2.0.0 exactly: three non-negative core numbers without leading zeroes; optional dot-separated ASCII prerelease/build identifiers containing alphanumerics and hyphens; numeric prerelease identifiers cannot contain leading zeroes. Build metadata does not affect precedence. Version fields use arbitrary-precision integers.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

MIT licensed; see `LICENSE`.