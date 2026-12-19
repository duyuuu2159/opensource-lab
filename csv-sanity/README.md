# csv-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

A small, read-only CSV structure checker. It uses Python's standard library and emits a JSON report; it does not rewrite the input file.

## Requirements

- Python 3.10 or newer
- No runtime or test dependencies outside the Python standard library

## Run

From this directory:

```console
python -m csv_sanity data.csv
python -m csv_sanity --delimiter '\t' data.tsv
```

After installing the package, the equivalent command is `csv-sanity data.csv`. `--delimiter` accepts exactly one character and defaults to a comma.

The first non-empty CSV record is the header. UTF-8 and UTF-8-with-BOM input are supported. Empty physical lines are skipped. Header emptiness is reported for exactly empty header cells; duplicate headers are exact, case-sensitive matches. Data-row counts include non-empty records with an incorrect number of fields.

## JSON report

A clean file produces a report like:

```json
{
  "file": "data.csv",
  "delimiter": ",",
  "has_header": true,
  "data_rows": 2,
  "field_count": 2,
  "empty_header_columns": [],
  "duplicate_headers": [],
  "mismatched_rows": [],
  "issues_found": false
}
```

`empty_header_columns` contains 1-based column numbers. Each item in `duplicate_headers` has the header `name` and its 1-based `columns`. Each item in `mismatched_rows` has `physical_line` (the record's starting physical line), `physical_line_end` (its ending physical line), `expected_fields`, and `actual_fields`. A quoted record spanning multiple physical lines is reported with both endpoints.

An empty file has no header, zero fields, and zero data rows. Blank physical lines do not count as records.

## Exit status

- `0`: no findings
- `1`: one or more empty/duplicate headers or field-count mismatches
- `2`: input/read/UTF-8/CSV parsing error or invalid command-line arguments

Read or decoding errors are written to standard error with the source path and details.

## Tests

```console
python -m unittest discover -s tests -v
```

## License

MIT; see [LICENSE](LICENSE).
