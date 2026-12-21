# OpenSourceLab

[English](README.md) | [简体中文](README.zh-CN.md)

An open-source monorepo of 35 independent Python command-line tools. Runtime code uses only the Python standard library. Every project has its own package, documentation, tests, and MIT license.

## Featured: Fieldloom

[Fieldloom](fieldloom/README.md) turns reproducible JSON recipes into RGB PNG artwork and standalone SVG streamline posters. Explore its [gallery](fieldloom/README.md#gallery) and [example recipes](fieldloom/examples/).

## Project guide

Use the [project guide](docs/PROJECTS.md) to choose a tool by job and review the repository-wide regression gate.

## Projects

| Project | Purpose |
|---|---|
| [archive-audit](archive-audit/README.md) | Inspect ZIP/TAR metadata without extracting members. |
| [contrast-check](contrast-check/README.md) | Calculate WCAG color contrast ratios and palette pair matrices. |
| [csv-sanity](csv-sanity/README.md) | Check CSV headers and row widths. |
| [csv-to-jsonl](csv-to-jsonl/README.md) | Convert validated CSV rows to JSON Lines. |
| [cronoscope](cronoscope/README.md) | Validate and explain five-field cron schedules and project next runs offline. |
| [dedupe-scout](dedupe-scout/README.md) | Find duplicate files by SHA-256; never deletes files. |
| [dirindex](dirindex/README.md) | Build deterministic file manifests. |
| [eml-audit](eml-audit/README.md) | Inspect RFC 5322 email headers and attachment metadata without exposing body content. |
| [env-audit](env-audit/README.md) | Compare .env keys without exposing values. |
| [fieldloom](fieldloom/README.md) | Render deterministic procedural field art as RGB PNGs and SVG posters. |
| [glyphguard](glyphguard/README.md) | Screen text and domains for homoglyphs and invisible controls. |
| [gpx-summary](gpx-summary/README.md) | Summarize GPX 1.1 tracks offline: distance, elevation gain/loss, and duration. |
| [hashledger](hashledger/README.md) | Create and verify SHA-256 manifests. |
| [har-lens](har-lens/README.md) | Summarize HAR 1.2 performance without exposing captured secrets. |
| [html-sanity](html-sanity/README.md) | Statically check HTML structure, accessibility basics, and links. |
| [ics-sanity](ics-sanity/README.md) | Audit iCalendar structure, required fields, dates, and RRULE basics offline. |
| [json-diff-cli](json-diff-cli/README.md) | Compare JSON structures with JSON Pointer paths. |
| [json-flatten](json-flatten/README.md) | Flatten JSON leaves to JSON Pointer records. |
| [ini-sanity](ini-sanity/README.md) | Audit INI sections, options, and syntax. |
| [loglens](loglens/README.md) | Summarize JSON Lines logs. |
| [log-redact](log-redact/README.md) | Mask common credentials and tokens in text. |
| [mdlink-audit](mdlink-audit/README.md) | Check local Markdown links without network access. |
| [markdown-toc](markdown-toc/README.md) | Generate a duplicate-safe Markdown table of contents. |
| [netrange](netrange/README.md) | Calculate IPv4/IPv6 CIDR details offline. |
| [openapi-ref](openapi-ref/README.md) | Check local JSON Pointer $ref targets and common OpenAPI 3.x operation issues. |
| [pathlint](pathlint/README.md) | Scan relative paths for cross-platform portability hazards. |
| [pyproject-audit](pyproject-audit/README.md) | Check Python package metadata and entry points. |
| [release-notes](release-notes/README.md) | Render release notes from Conventional Commit subjects. |
| [rename-plan](rename-plan/README.md) | Preview filename changes without modifying files. |
| [semver-tool](semver-tool/README.md) | Parse, compare, sort, and bump SemVer versions. |
| [sqlite-snapshot](sqlite-snapshot/README.md) | Export SQLite schema metadata in read-only mode. |
| [srt-sanity](srt-sanity/README.md) | Validate SubRip subtitle numbering, timecodes, overlaps, and text offline. |
| [textstat](textstat/README.md) | Count Unicode text characteristics. |
| [timebox-report](timebox-report/README.md) | Summarize CSV work intervals by project and date. |
| [urlcanon](urlcanon/README.md) | Normalize URLs and strip tracking parameters offline. |

## Requirements

The full test runner uses Python 3.11 or newer; individual projects declare their own `requires-python` floor. Runtime dependencies are standard-library-only.

## Run the full test suite

From the OpenSourceLab repository root:

```powershell
python -B scripts/test_all.py
```

To run one project's tests, enter that project's directory and run:

```powershell
python -B -m unittest discover -s tests -v
```

Each project README documents its commands, input/output format, and boundaries. GitHub Actions tests Python 3.11 through 3.14 on pushes and pull requests. Read the [contribution guide](CONTRIBUTING.md) before sending a patch.

## Documentation languages

Every project has an English `README.md` and a Simplified Chinese `README.zh-CN.md`. Use the language links at the top of each page. Command names, flags, JSON keys, example values, and exit codes stay the same in both languages.

## License

MIT; see [LICENSE](LICENSE).
