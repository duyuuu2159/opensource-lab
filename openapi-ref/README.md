# openapi-ref

[English](README.md) | [简体中文](README.zh-CN.md)

An offline, dependency-free checker for OpenAPI 3.x **JSON** documents (YAML is intentionally outside this tool's scope). It scans all `$ref` strings in the document and reports local reference failures plus common structural and operation problems. It never makes network requests and never modifies input files.

## Usage

```sh
python -B -m openapi_ref openapi.json
python -B -m openapi_ref - < openapi.json
```

Output is deterministic JSON with `refs_total`, `refs_local_resolved`, `summary` (`total`, `errors`, `warnings`), and sorted `findings` entries containing `code`, `severity`, `path`, and `detail`.

Exit status is `0` when no findings are reported, `1` when one or more findings exist, and `2` for unreadable input, invalid UTF-8, invalid JSON, duplicate JSON object keys, or non-finite JSON numbers. Diagnostics for input errors are concise JSON on stderr and do not echo input contents.

## Checks

- **Local JSON Pointer references**: every `$ref` string beginning with `#` is resolved against the root document. Fragment pointers use standard RFC 6901 token unescaping (`~1` to `/`, `~0` to `~`; invalid escapes fail). Missing targets or non-string `$ref` values are reported. Pure local traversal of the document structure handles cyclic reference graphs without resolving or expanding referenced values.
- **External references**: `http://`, `https://`, relative file paths, and any other non-local `$ref` strings are reported as warning `external_ref_not_checked`; the tool does not fetch or open them.
- **Document shape**: requires an `openapi` string matching `3.x.y`, an `info` object with non-empty `title` and `version`, and a `paths` object. Also checks `paths` is a mapping.
- **Operations**: recognizes `get`, `put`, `post`, `delete`, `options`, `head`, `patch`, and `trace`. Reports duplicate `operationId` values, operations without a non-empty `responses` object, missing path parameter declarations for `{placeholders}`, path parameters not present in the template, and path parameters not marked `required: true`.

Severity values are `error` and `warning`. The JSON report is stable and ASCII-safe. The tool is a focused structural lint, not a full OpenAPI validator and does not expand `$ref` values for semantic validation.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+, standard library only. MIT licensed; see `LICENSE`.
