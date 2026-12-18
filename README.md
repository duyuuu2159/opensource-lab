# OpenSourceLab

A collection of 14 small, independent Python command-line tools. Runtime code uses only Python's standard library. Projects have isolated packages, documentation, tests, and MIT licensing.

| Project | Purpose |
|---|---|
| `csv-sanity` | Check CSV headers and row widths. |
| `dedupe-scout` | Find duplicate files by SHA-256; never deletes files. |
| `dirindex` | Build deterministic file manifests. |
| `env-audit` | Compare `.env` keys without exposing values. |
| `hashledger` | Create and verify SHA-256 manifests. |
| `json-diff-cli` | Compare JSON structures with JSON Pointer paths. |
| `loglens` | Summarize JSON Lines logs. |
| `mdlink-audit` | Check local Markdown links without network access. |
| `netrange` | Calculate IPv4/IPv6 CIDR details offline. |
| `release-notes` | Render release notes from Conventional Commit subjects. |
| `rename-plan` | Preview filename changes without modifying files. |
| `sqlite-snapshot` | Export SQLite schema metadata in read-only mode. |
| `textstat` | Count Unicode text characteristics. |
| `timebox-report` | Summarize CSV work intervals by project and date. |

## Requirements

Python 3.10 or newer. No runtime third-party packages are required.

## Run the full test suite

```powershell
python -B scripts/test_all.py
```

Run one project independently from its directory with `python -B -m unittest discover -s tests -v`. See each project README for command examples. GitHub Actions runs the repository test driver on pushes and pull requests.

## License

MIT; see `LICENSE`.
