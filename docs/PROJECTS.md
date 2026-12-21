# OpenSourceLab project guide

OpenSourceLab is a single repository containing **35 offline-first Python CLIs**. Each tool has its own `pyproject.toml`, bilingual README, deterministic output contract, and tests.

## Pick a tool by job

- **Data and formats:** `csv-sanity`, `csv-to-jsonl`, `json-diff-cli`, `json-flatten`, `sqlite-snapshot`.
- **Quality, release, and security:** `archive-audit`, `env-audit`, `glyphguard`, `hashledger`, `log-redact`, `pyproject-audit`, `release-notes`, `semver-tool`.
- **Web and content:** `contrast-check`, `html-sanity`, `markdown-toc`, `mdlink-audit`, `openapi-ref`, `srt-sanity`, `textstat`.
- **Time, network, and tracks:** `cronoscope`, `gpx-summary`, `ics-sanity`, `netrange`, `timebox-report`, `urlcanon`.
- **Files and engineering:** `dedupe-scout`, `dirindex`, `eml-audit`, `fieldloom`, `har-lens`, `ini-sanity`, `loglens`, `pathlint`, `rename-plan`.

The [Simplified Chinese guide](PROJECTS.zh-CN.md) contains the complete linked catalog, practical pipelines, and the merge quality bar.

## Regression gate

```powershell
python -B scripts/test_all.py
```

All tools are standard-library-only at runtime. New CLIs should ship with bilingual docs, stable error codes, and a real-input example.
