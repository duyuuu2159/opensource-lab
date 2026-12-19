# glyphguard

[English](README.md) | [简体中文](README.zh-CN.md)

An offline, heuristic screen for visually confusable and invisible characters in text, URLs, and domain names. It makes no DNS lookups or HTTP requests and never executes input.

## Install and run

Python 3.10 or newer is required. Runtime code uses only the standard library.

```sh
# Inspect literal text (no shell expansion required; this example uses ASCII escapes via Python)
python -B -m glyphguard "hello world"

# Inspect a UTF-8 text file, or read bytes from standard input
python -B -m glyphguard --file ./message.txt
python -B -m glyphguard --file - < ./message.txt
python -B -m glyphguard - < ./message.txt

# Validate and screen an IDNA hostname or an http(s) URL
python -B -m glyphguard --domain "xn--exmple-cua.com"
python -B -m glyphguard --url "https://xn--exmple-cua.com/path"

# Optional editable installation and console entry point
python -m pip install --editable .
glyphguard "hello world"
```

JSON is the default and only report format. The supported module invocation is `python -B -m glyphguard`; use `python -B -m glyphguard --help` for the full option list.

## Exit status

| Code | Meaning |
|---|---|
| `0` | No findings in the selected input. |
| `1` | At least one finding; the JSON report is on standard output. |
| `2` | Unreadable input, invalid UTF-8, invalid domain/URL, or invalid CLI arguments. A JSON error object is written to standard error when the failure occurs during input processing; argparse prints its own diagnostic for argument errors. |

Mutually exclusive input selectors are positional `TEXT`, `--file PATH`, `--domain NAME`, and `--url URL`. Use `-` or `--file -` for stdin. Output never includes file contents outside the finding token, and only finding fields contain fragments of the input. Invalid UTF-8 and domain/URL diagnostics do not echo the source text.

## Detection rules

- **`homoglyph`**: a small explicit inventory of Cyrillic and Greek letters that resemble Latin letters. Examples: Cyrillic `а е о р с у х і ј` resemble `a e o p c y x i j`; Greek `Α Β Ε Η Ι Κ Μ Ν Ο Ρ Τ Χ` resemble Latin uppercase forms. Uppercase Cyrillic equivalents are also included. This inventory is **not exhaustive**.
- **`mixed_script`**: a word-like token contains Latin letters alongside Cyrillic or Greek letters. Word characters are Unicode letters, numbers, combining marks, or underscore; zero-width format characters inside a token do not split it. Latin+CJK text is not reported by this rule. Pure Cyrillic and pure Greek text are not reported.
- **`zero_width`**: U+200B, U+200C, U+200D, U+2060, and U+FEFF. ZWNJ/ZWJ can be legitimate in some scripts, so review matches in context.
- **`bidi_control`**: U+202A through U+202E and U+2066 through U+2069. These can have legitimate uses in bidirectional text; findings are prompts for review.
- **`fullwidth_ascii`**: U+FF01 through U+FF5E, mapped to the corresponding ASCII character by subtracting U+00FEE0.
- **`non_ascii_digit`**: a non-ASCII Unicode decimal digit (`Nd`). A fullwidth digit is reported by both `fullwidth_ascii` and `non_ascii_digit`; rules intentionally overlap.
- **`punycode`**: ASCII labels beginning `xn--` are decoded locally using the standard-library `idna` codec, and the decoded spelling is included in `decoded` and `explanation`. No network request is made. Invalid Punycode in plain text is reported as suspicious; invalid Punycode in a `--domain` or URL hostname is rejected as invalid input.

## Report schema and positioning

```json
{
  "tool": "glyphguard",
  "version": "1.0.0",
  "source": "text",
  "summary": {
    "characters": 1,
    "lines": 1,
    "findings": 1,
    "suspicious": true,
    "by_code": {
      "bidi_control": 0, "fullwidth_ascii": 0, "homoglyph": 1,
      "mixed_script": 0, "non_ascii_digit": 0, "punycode": 0, "zero_width": 0
    }
  },
  "findings": [
    {
      "code": "homoglyph", "line": 1, "column": 1, "offset": 0,
      "token": "\u0430", "codepoint": "U+0430",
      "explanation": "Cyrillic character ... resembles Latin 'a' ...",
      "decoded": null
    }
  ]
}
```

Each finding has stable fields `code`, `line`, `column`, `offset`, `token`, `codepoint`, `explanation`, and `decoded`. `offset` is 0-based among Unicode code points; `line` and `column` are 1-based and count code points (not bytes, display cells, or grapheme clusters). For a mixed-script finding, `token` is the whole word-like token and `codepoint` is the first Cyrillic/Greek letter encountered. For a character finding, `token` is that one character and `codepoint` identifies it. `decoded` is `null` except for decodable Punycode labels. Reports use ASCII-safe JSON escaping, UTF-8 output, sorted findings, and sorted keys.

LF, CRLF, and lone CR start lines. Tabs count as one column. This scanner does not normalize text (NFC/NFKC), does not expand compatibility variants beyond the explicit rules, and does not flag every mixed-script sentence. It is a **heuristic risk screen**, not proof of malicious intent and not an exhaustive Unicode confusable catalog.

`--domain` validates labels, IDNA/Punycode encoding, label length (1–63), total ASCII length (253), hyphens, whitespace, and control characters. `--url` accepts `http`/`https` URLs with a valid hostname, optional port, path, query, and fragment; it validates without fetching. Internationalized hostnames are validated through the IDNA codec; a carefully crafted label can still violate higher-level IDNA profile policy. Do not treat a clean report as a guarantee of safety.

## Read-only behavior and limits

Files and stdin are read into memory; the tool never writes, edits, renames, or executes them. Very large inputs are processed in memory and are not streamed. Punycode decoding uses Python's built-in codec, whose older Unicode/IDNA 2003 behavior may differ from browser IDNA 2008 or UTS #46. Mixed-script detection covers Latin, Cyrillic, and Greek only. Unlisted confusable letters, font-based spoofing, and non-character code points require separate review.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

The suite has at least 15 unit tests covering both homoglyph families, mixed scripts, zero-width and bidi controls, fullwidth ASCII and non-ASCII digits, local Punycode decoding, clean English and Chinese text, positioning, JSON fields, CLI exit states, malformed inputs, and read-only file handling.

## License

MIT. See `LICENSE`.
