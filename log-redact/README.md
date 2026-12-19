# log-redact

[English](README.md) | [简体中文](README.zh-CN.md)

Read UTF-8 text or JSON and mask common credential-shaped values without changing the source file. The program never sends content over a network and never prints matched secret values.

## Run

```sh
python -B -m log_redact access.log
cat access.log | python -B -m log_redact -
python -B -m log_redact payload.json --json --output payload.redacted.json
python -B -m log_redact access.log --custom 'ticket=BUG-[0-9]+' --disable jwt
```

Built-in text rules cover PEM private-key blocks, GitHub tokens (`ghp_`, `github_pat_`), AWS access keys, Slack tokens, JWT-shaped strings, and key/value names ending in `password`, `secret`, `token`, `api-key`, `authorization`, and similar forms. JSON mode recursively masks values under sensitive property names and scans other string leaves; object shape and non-string scalar values remain intact.

`--custom NAME=REGEX` adds repeatable regular-expression rules. Empty-match rules and duplicate names are rejected. `--disable RULE` turns off one built-in rule for text and JSON leaves. `--replacement TEXT` changes the marker. In `--output` mode, data is written only after the complete input has been parsed and processed; the input path is left untouched.

This is a lexical redactor, not a parser for shell or dotenv syntax. It does not expand variables, interpret escape sequences, or validate credentials. JSON output is pretty-printed with sorted keys for deterministic reviews.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; runtime code uses only the standard library. MIT licensed; see `LICENSE`.
