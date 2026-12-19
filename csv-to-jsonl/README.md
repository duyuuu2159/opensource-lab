# csv-to-jsonl

[English](README.md) | [简体中文](README.zh-CN.md)

Convert a UTF-8 CSV file to JSON Lines (one JSON object per data row). The complete CSV is parsed and validated before any output is emitted or the selected destination is replaced.

## Usage

```sh
python -m csv_to_jsonl input.csv
python -m csv_to_jsonl input.csv --delimiter '|'
python -m csv_to_jsonl - --output records.jsonl < input.csv
python -m csv_to_jsonl input.csv --output records.jsonl
```

The first non-empty record is the header. Header names and field order are preserved exactly. Empty or whitespace-only header names, duplicate names, malformed CSV, and rows with a different field count produce a line-numbered error and exit status `2`. Empty physical rows are skipped. A UTF-8 BOM is accepted. CSV values remain strings, as defined by CSV; JSON output preserves Unicode and escapes embedded newlines as JSON string escapes.

`--output` writes atomically and cannot point at the same file as the input. On invalid input, stdout stays empty and an existing output file remains unchanged. Without `--output`, validated JSONL is written to stdout. Input files are never modified.

Python 3.10 or newer; runtime uses only the standard library.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

## License

MIT. See `LICENSE`.
