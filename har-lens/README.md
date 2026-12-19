# har-lens

[English](README.md) | [简体中文](README.zh-CN.md)

An offline, privacy-preserving performance summary for browser HAR 1.2 captures. It uses only the Python standard library, never fetches URLs, and never includes headers, cookies, post bodies, response content, query values, fragments, or credentials in its output.

## Usage

```sh
python -B -m har_lens capture.har
python -B -m har_lens capture.har --top 5 --include-query-names
python -B -m har_lens --slowest 3 - < capture.har
```

`--top N` (alias `--slowest N`) limits the slowest-request list; default 10. `--include-query-names` adds sorted query parameter names to the sanitized URL but never values. Output URLs are reduced to `scheme://host[:port]/path` essentially: the implementation emits `scheme://host/path` without credentials, ports, query values, or fragments, with IPv6 hosts bracketed. Invalid input yields exit code 2 and no partial JSON.

## Summary fields

- `entries`: number of requests
- `methods`: counts by uppercased HTTP method
- `status_categories`: success (2xx), redirect (3xx), client_error (4xx), server_error (5xx), informational (1xx), other
- `hosts`: counts by sanitized hostname
- `duration_ms`: p50 and p95 using linear interpolation between order statistics (Hyndman-Fan type 7); null when there are no entries
- `transfer_size_bytes`: sum of `_transferSize`, falling back to `response.bodySize` if `_transferSize` is absent or null
- `failed_status_count`: status 0 (blocked/failed request) or >= 400
- `top_requests`: slowest first by duration descending, ties by input index; each contains entry index, duration, method, status, transfer size, host, and sanitized URL

HAR input must be valid UTF-8 JSON (optional BOM), with a top-level `log` object, `version` `"1.2"`, array `pages`, array `entries`, and valid request/response fields. Duplicate JSON keys and NaN/Infinity are rejected. No timestamps are interpreted and no network requests are made.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; no runtime dependencies. MIT licensed; see `LICENSE`.
