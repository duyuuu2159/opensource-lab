# OpenSourceLab

An open-source monorepo of 22 small, independent Python command-line tools. Runtime code uses only the Python standard library. Every project has its own package, README, tests, and MIT license.

| Project | Purpose |
|---|---|
| `archive-audit` | Inspect ZIP/TAR metadata without extracting members. |
| `csv-sanity` | Check CSV headers and row widths. |
| `csv-to-jsonl` | Convert validated CSV rows to JSON Lines. |
| `dedupe-scout` | Find duplicate files by SHA-256; never deletes files. |
| `dirindex` | Build deterministic file manifests. |
| `env-audit` | Compare `.env` keys without exposing values. |
| `hashledger` | Create and verify SHA-256 manifests. |
| `json-diff-cli` | Compare JSON structures with JSON Pointer paths. |
| `json-flatten` | Flatten JSON leaves to JSON Pointer records. |
| `ini-sanity` | Audit INI sections, options, and syntax. |
| `loglens` | Summarize JSON Lines logs. |
| `log-redact` | Mask common credentials and tokens in text. |
| `mdlink-audit` | Check local Markdown links without network access. |
| `markdown-toc` | Generate a duplicate-safe Markdown table of contents. |
| `netrange` | Calculate IPv4/IPv6 CIDR details offline. |
| `pyproject-audit` | Check Python package metadata and entry points. |
| `release-notes` | Render release notes from Conventional Commit subjects. |
| `rename-plan` | Preview filename changes without modifying files. |
| `semver-tool` | Parse, compare, sort, and bump SemVer versions. |
| `sqlite-snapshot` | Export SQLite schema metadata in read-only mode. |
| `textstat` | Count Unicode text characteristics. |
| `timebox-report` | Summarize CSV work intervals by project and date. |

## Requirements

The full test runner uses Python 3.11 or newer; individual projects declare their own `requires-python` floor. Runtime dependencies are standard-library-only.

## Run the full test suite

```powershell
python -B scripts/test_all.py
```

Run one project independently from its directory with `python -B -m unittest discover -s tests -v`. See each project README for command examples. GitHub Actions tests Python 3.11 through 3.14 on pushes and pull requests. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before sending a patch.

## License

MIT; see `LICENSE`.
