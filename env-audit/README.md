# env-audit

[English](README.md) | [简体中文](README.zh-CN.md)

`env_audit` compares the keys in an actual `.env` file with `.env.example`. It reports missing, extra, and repeated keys, invalid keys, and non-empty lines without `=`. It accepts an `export ` prefix and ignores blank lines and lines whose first non-whitespace character is `#`. Input is UTF-8; a UTF-8 BOM is accepted.

Values are never included in reports, terminal output, or JSON. JSON contains key names and line numbers only. A key uses shell-style identifier syntax: ASCII letter or underscore first, then ASCII letters, digits, or underscores. This is a line-oriented key audit, not a dotenv evaluator: it does **not** perform variable expansion, quote interpretation, escapes, or inline-comment parsing.

## Run

```sh
python -B -m env_audit --example .env.example --env .env
python -B -m env_audit --example .env.example --env .env --json
```

The defaults are `.env.example` and `.env`. Exit status is `0` when keys match, `1` when audit findings exist, and `2` when an input cannot be read or decoded.

Example JSON (values omitted):

```json
{"duplicates":[{"key":"PORT","lines":[2,5]}],"errors":[{"file":"env","kind":"missing_equals","line":7}],"extra":["DEBUG"],"missing":["TOKEN"]}
```

## Tests

```sh
python -B -m unittest discover -s tests -v
```

The test suite uses only Python's standard library and temporary files.
