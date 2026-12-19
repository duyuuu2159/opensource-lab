# urlcanon

[English](README.md) | [简体中文](README.zh-CN.md)

Offline URL canonicalization and privacy cleanup. Implemented with the Python standard library, with zero runtime dependencies; makes no network requests, performs no DNS resolution, and reads or writes no files other than explicitly supplied input.

## Installation and use

Python >= 3.9. Run directly from the source tree without installing:

```sh
python -m urlcanon 'HTTPS://Example.COM:443/a?b=2&a=1#top'
```

Or install locally and use the `urlcanon` command (the setuptools build backend is needed only at build time):

```sh
python -m pip install .
urlcanon --version
```

## Canonicalization rules

| Item | Rule |
| --- | --- |
| scheme | Lowercased. Any `[A-Za-z][A-Za-z0-9+.-]*` scheme is accepted. |
| host | Lowercased as text; IPv6 must be bracketed, is validated, then its original interior spelling is preserved and the whole value is lowercased; no IDNA, trailing-dot removal, or DNS is performed. |
| default port | Only `http:80` and `https:443` are omitted; equivalent digit spellings such as `0080` and `0443` also match. Other ports are retained and normalized to decimal (`08443` → `8443`). Scheme case does not affect matching. |
| empty port | An empty port such as in `http://example.com:/` is treated as unspecified and the colon is omitted from output. |
| path | An empty path becomes `/`; letter case, `%HH`, and dot segments within the path remain unchanged, and trailing slashes are not removed. |
| userinfo | Removed from output by default; `had_credentials` is `true`. `--keep-userinfo` preserves it verbatim (including the password). It is `false` when there is no `@`. |
| fragment | Always removed (including an empty fragment `#`); `had_fragment` is `true`. A second `#` inside the fragment is fragment content. |
| query | Sorted stably in ascending order by the decoded key (Python Unicode code-point order); repeated occurrences of the same key keep their original order. Each parameter retains its original spelling; values are not rewritten. |
| empty query fields | `?`, trailing `&`, and empty segments are excluded from `query_count` and `removed_params`; if every field is stripped and none remains, output has no `?`. |

### Tracking parameters

By default, the following keys are removed and recorded in `removed_params`:

- Prefix `utm_` (lowercase; matches `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `utm_id`, and any other `utm_*` key);
- Exact keys `fbclid`, `gclid`, `mc_eid`, `mc_cid`, and `ref`.

`--keep-tracking` disables the default stripping above. `--strip PARAM` additionally strips the specified key and may be repeated. `--keep PARAM` is an exception list, may be repeated, and has highest priority: it overrides `--strip`, the default tracking list, and any combination with `--keep-tracking`.

Keys are decoded before comparison: `%75tm_source` and `utm_source` are the same key; `ref=` matches `ref`; and `a`'s value in `?a=1%26ref%3D2` does not count as a separate key. Matching is case-sensitive, so `Ref` and `UTM_Source` do not match the default list (use `--strip` when needed); `+` decodes to a space. **The same matching rule applies to values supplied to `--strip`/`--keep`**, so write a key containing a space as `--strip 'my param'`, not `%20`.

## Output

Normal mode outputs a JSON array with one object per input, even for a single input. Field order is fixed. Invalid input produces no output. Compact, ASCII-escaped (non-ASCII characters are written as `\uXXXX`), one object per line:

```json
[
{"input_index":0,"normalized_url":"https://example.com/a?a=1&b=2","removed_params":["utm_source"],"had_credentials":false,"had_fragment":true,"changed":true,"query_count":2}
]
```

| Field | Type | Meaning |
| --- | --- | --- |
| `input_index` | int | Input index, starting at 0; for `--batch`, this is the input record index; for `--file`, it is the line number minus one. |
| `normalized_url` | string | Canonicalized URL without a fragment. |
| `removed_params` | string[] | Stripped parameter keys (decoded), in their order of appearance in the original query; repeated keys are listed each time. Keys only, never values; removed userinfo is never reported. |
| `had_credentials` | bool | Whether the input authority contained `@`. This remains `true` with `--keep-userinfo`. |
| `had_fragment` | bool | Whether the input contained `#` (including an empty fragment). |
| `changed` | bool | Whether `normalized_url !=` the original input string (character-by-character comparison, including whether a fragment was present). |
| `query_count` | int | Number of retained query parameters in the output URL (counted by occurrence). |

A single result object can be used directly as one `--batch` input line.

## Input modes

Choose exactly one of the three modes; combining modes or choosing none exits with status 2.

```sh
# 1. Positional arguments: one or more URLs; a URL starting with '-' cannot be used as a positional argument, so use --file/stdin or separate it with --
python -m urlcanon 'https://EXAMPLE.com:443/?b=2&utm_source=x&a=1#f' 'http://Example.org'

# 2. File: UTF-8, one URL per line; trailing LF or CRLF is removed and all other characters are kept as-is; the file is opened read-only and is not modified
python -m urlcanon --file urls.txt --strip session --keep ref

# 3. stdin: one URL per line ('-' positional argument or --file -)
printf 'https://a.example/x?utm_campaign=c\nhttps://b.example/\n' | python -m urlcanon -
```

Note: in normal mode, `--file -` still reads plain-text URLs line by line, not JSON. An empty line is an invalid URL (exit status 2). The final line is processed even if the file has no trailing newline.

### `--batch`: line-delimited JSON (JSON Lines, stdin `-` or `--file PATH`)

- Each line is one UTF-8 JSON object with the fixed shape `{"url": "<absolute URL>"}`. Only this field is accepted; extra or missing fields, a non-object, a non-string `url`, or non-JSON text are invalid.
- Lines are newline-delimited; JSON cannot span lines. Empty lines are invalid. A CRLF line ending is removed before parsing.
- Each line is normalized in input order; `input_index` is the zero-based line index (line number minus one). Empty input produces empty output and exit status 0.
- Each normal-mode output object can be reused as an input line by retaining only the `url` field (the example below uses the Python standard library to extract the field and does not depend on jq):

```sh
python -m urlcanon --batch - <<'EOF'
{"url":"https://EXAMPLE.com:443/p?b=2&a=1&utm_source=x#frag"}
{"url":"https://example.com/clean"}
EOF
```

Output is one result object per line (no enclosing array), with the same fields as normal mode.

## Options summary

| Option | Description |
| --- | --- |
| `--keep-userinfo` | Preserve userinfo. |
| `--keep-tracking` | Keep default tracking parameters (`utm_*`, `fbclid`, `gclid`, `mc_eid`, `mc_cid`, `ref`). |
| `--strip PARAM` | Strip an additional key; repeatable. |
| `--keep PARAM` | Keep an exception key; repeatable and highest priority. |
| `--file PATH` | Read a file line by line; `-` means stdin. |
| `--batch` | Treat input lines as JSON records rather than plain URLs; requires `-` or `--file`. |
| `-` | As a standalone positional argument, read URLs from stdin, one per line. |
| `--version` / `-h` | Version / help; exit status 0. |
| `--` | End of options; all following positional arguments are treated as URLs. |

## Invalid input and exit codes

| Exit code | Meaning |
| --- | --- |
| 0 | All inputs succeeded and results were written to stdout. |
| 2 | Invalid URL, invalid JSON record, empty/invalid option value, or input-mode usage error. |
| 1 | Operating-system I/O failure (file open/read/write failure, etc.). |

The entire batch is atomic: if any input is invalid, exit status is 2 and stdout receives zero bytes. Errors report only the line/index and reason, never echo the URL (to avoid logging credentials). Earlier valid inputs do not produce partial JSON.

The following are invalid: an empty string; no scheme; a scheme not matching `[A-Za-z][A-Za-z0-9+.-]*`; no `//` (such as `mailto:` or `http:example.com`); empty host; a second unencoded `@` in userinfo (split at the last `@`; preceding `@` characters are treated as userinfo); illegal host characters or `%`; non-numeric port or port greater than 65535; missing closing bracket, invalid address, or invalid zone in IPv6; a `%` not followed by two hexadecimal digits in path/query/fragment/userinfo; whitespace, ASCII control characters, DEL, non-ASCII whitespace (including full-width spaces), or any of `< > " { } | \ ^` and backtick in the URL. Non-ASCII letters and similar Unicode characters are allowed in path/query/fragment and are escaped in output.

Not checked: whether scheme and host semantics match, whether a domain exists or is public, path traversal, or the host length limit.

## Use as a library

```python
from urlcanon import InvalidURLError, normalize_url, normalize_urls, result_to_json

result = normalize_url('https://user:pw@EXAMPLE.com:443/p?b=2&utm_source=x&a=1#top', input_index=0)
# {'input_index': 0, 'normalized_url': 'https://example.com/p?a=1&b=2', 'removed_params': ['utm_source'],
#  'had_credentials': True, 'had_fragment': True, 'changed': True, 'query_count': 2}
line = result_to_json(result)

results = normalize_urls(urls, keep_tracking=True, strip=['session'], keep=['ref'])
```

`normalize_url(url, *, keep_userinfo=False, keep_tracking=False, strip=(), keep=(), input_index=0)`; `normalize_urls(urls, ...)` assigns indexes in order and raises `InvalidURLError` (a `ValueError` subclass) if any input is invalid, without returning a partial result. `canonicalize_url` is an alias for `normalize_url`.

## Tests

```sh
python -m unittest discover -s tests -v
```

Tests make no network requests and install nothing. CLI tests create input files in a temporary directory and verify read-only use (content, size, and mtime remain unchanged).

## License

MIT; see [LICENSE](LICENSE).