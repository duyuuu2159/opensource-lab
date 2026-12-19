# markdown-toc

[English](README.md) | [简体中文](README.zh-CN.md)

Generate a deterministic GitHub-style table of contents from Markdown ATX headings. Fenced code blocks are ignored; Unicode headings and repeated slugs are supported.

## Run

```sh
python -B -m markdown_toc README.md
python -B -m markdown_toc README.md --output README-with-toc.md
python -B -m markdown_toc README.md --replace
```

Default mode prints only the TOC and leaves the source untouched. `--output` writes a complete annotated copy; `--replace` writes the source file. The markers are `<!-- toc:start -->` and `<!-- toc:end -->`; when absent, update mode appends one pair.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; standard library only. Licensed under the repository MIT license.
