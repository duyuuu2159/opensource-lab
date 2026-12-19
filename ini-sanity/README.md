# ini-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

`ini-sanity` is a Python 3.10+ standard-library command-line auditor for INI files. It parses UTF-8 input (including a UTF-8 BOM), reports the parsed sections and options as stable JSON, and identifies duplicate sections, duplicate options, empty sections, and no-value options.

## Run

```console
python -m ini_sanity settings.ini
python -m ini_sanity --allow-no-value settings.ini
python -m ini_sanity --case-sensitive settings.ini
python -m ini_sanity --output report.json settings.ini
cat settings.ini | python -m ini_sanity -
```

Exit status is `0` when no findings are present, `1` when the INI is valid but findings were detected, and `2` for input, decoding, parsing, or output errors. The source is opened read-only. Output files are written only after the full input parses, using an atomic replacement; the source path is never used as the output destination.

`--allow-no-value` accepts options without a delimiter. Such options remain visible in the report with a `null` value and do not produce a finding. Without the flag they produce a `no_value` finding. `--case-sensitive` preserves option-name case when checking duplicates and in the report. Section names are case-sensitive.

## JSON format

The report contains a `source` string, a `sections` array in input order, each section's `options` array in input order, and a `findings` array ordered by source line. Option values are parsed by `configparser` with interpolation disabled; no-value options have `value: null`. Finding objects use stable `code`, `line`, `message`, and applicable `section`/`option` fields.

## Development

Run the test suite with:

```console
python -m unittest discover -s tests -v
```

The package has no third-party dependencies.
