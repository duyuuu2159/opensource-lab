# html-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

Offline static checks for HTML documents using Python's `html.parser`. The tool never executes scripts, fetches links, or modifies input files. It uses only the Python standard library (Python 3.10+).

## Usage

```sh
python -B -m html_sanity page.html
python -B -m html_sanity page.html partial.html
python -B -m html_sanity - < page.html
python -B -m html_sanity < page.html
```

The JSON report has `findings` (each with `file`, `code`, `severity`, `message`, `line`, `column`, and relevant `tag`/`attribute`/`value`/`expected`) and `summary` counts by severity and code. Lines and columns are 1-based from `HTMLParser.getpos()`; columns count source offsets as reported by the parser. Exit status is `0` for a clean document, `1` when findings exist, and `2` for read errors or invalid usage.

## Checks

- **Explicit tag matching**: non-void start/end tags are tracked on a stack. A closing tag without an opening tag, a premature closing tag, or an unclosed opening tag produces `mismatched_tag` / `unclosed_tag`. Void elements (`area base br col embed hr img input link meta param source track wbr`) do not need closing tags. XML-style self-closing syntax is treated as an explicit close. This is deliberately **not** a full HTML5 tree builder: implicit closing rules for `p`, `li`, `td`, `tr`, `option`, and similar elements are not implemented; write explicit closing tags.
- **Duplicate ids**: repeated `id` attribute values are reported with the first position.
- **Duplicate attributes**: repeated attribute names on one tag are reported; the first occurrence is kept for the remaining checks.
- **Image text alternative**: `<img>` without an `alt` attribute produces `img_missing_alt`; an empty `alt=""` is accepted.
- **Document language**: `<html>` must have a non-empty `lang` attribute, otherwise `html_missing_lang`.
- **Heading outline**: jumping down by more than one heading level (for example h1 to h3) emits a `warning` finding `heading_skip`.
- **Links**: an empty `href` gives `empty_href`, a `javascript:` href gives `javascript_href`, and `href="#"` gives `placeholder_href` on `a`/`area` elements. Leading/trailing ASCII whitespace is ignored for these checks.

Raw text inside `script` and `style` is handled as CDATA by `HTMLParser`, so markup-looking text there is not parsed as tags. Findings are sorted deterministically by line, column, code, tag, attribute, and details. Output JSON is ASCII-escaped for stable command-line output.

## Limits

The checker is a lightweight lint for authoring and CI, not an HTML validator or browser parser. It does not check CSS, ARIA completeness, URL reachability, images, or whether text alternatives are meaningful.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

MIT licensed; see `LICENSE`.
