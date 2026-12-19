# eml-audit

[English](README.md) | [简体中文](README.zh-CN.md)

An offline, privacy-conscious metadata audit for UTF-8 RFC 5322 `.eml` messages. Runtime code uses only the Python standard library (Python 3.10+). It never executes HTML or scripts, sends no network traffic, never extracts or decodes attachment payload content for output, and never modifies input files.

## Usage

```sh
python -B -m eml_audit message.eml
python -B -m eml_audit - < message.eml
python -B -m eml_audit message.eml --max-attachment-bytes 1048576
```

The default input is stdin (`-`). JSON output includes:

- `headers`: decoded `from`, `to`, `subject`, `date`, and `message_id` values, each capped at 200 characters; missing values are `null`.
- `attachments`: filename (decoded when available), lowercased content type, and decoded payload byte size for each attachment; `oversized` marks payloads above the limit.
- `authentication_results`: the latest `pass`/fail/unknown status per mechanism for `spf`, `dkim`, and `dmarc` from `Authentication-Results` header(s). `unknown` means no recognized status was reported; this is not live authentication.
- `findings`: structured `code`, `severity`, and `detail` items.
- `summary`: finding, warning, error, attachment, and oversized-attachment counts.

## Checks and exit status

Warnings are emitted for missing `From`, `To`, `Subject`, or `Date`; a `From` header with no usable address or multiple distinct addresses; `Reply-To` or `Return-Path` domains differing from the `From` domain(s); and attachments larger than `--max-attachment-bytes` (default 20 MiB decoded size). Domain comparison is case-insensitive. Address parsing and RFC 5322 quirks are handled by Python's standard email package.

Exit status: `0` for a clean report, `1` when any warning or error finding exists, `2` for unreadable input, invalid UTF-8, empty input, malformed/non-message input, or invalid arguments. Errors never dump message bodies.

## Privacy and limits

Attachment metadata includes names, MIME types, and computed decoded sizes; attachment bodies and HTML/text bodies are never emitted. Base64 and quoted-printable sizes are computed without fully decoding the content. MIME containers are walked without decompressing archives or descending into embedded `message/rfc822` attachments. Headers from decoded messages are sanitized to a single line and clipped to 200 characters. A header can still contain sensitive identifiers such as an email address, so treat the JSON as captured metadata. This is a lightweight triage tool, not an RFC validator, spam classifier, malware scanner, or cryptographic signature verifier.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

MIT licensed; see `LICENSE`.
