# srt-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

Offline structural lint for UTF-8 SubRip (`.srt`) subtitle files, using only the Python standard library. It never modifies input, renders media, or uses the network.

## Usage

```sh
python -B -m srt_sanity subtitles.srt
python -B -m srt_sanity --check-cps --cps-limit 25 subtitles.srt
python -B -m srt_sanity - < subtitles.srt
```

Input is UTF-8 with optional BOM. CRLF, LF and CR line endings are accepted. Blocks are separated by a blank line: first line numeric cue index, second line `HH:MM:SS,mmm --> HH:MM:SS,mmm`, remaining lines subtitle text.

## Checks and JSON

Report contains `source`, parsed `cues` (`index`, `start`, `end`, `duration_ms`, `text`), `findings`, and `summary` counts. Findings include `code`, `severity`, `line`, optional `cue_index`, and `detail`.

- `missing_index`, `index_not_sequential` (expected 1, 2, 3, ...), `missing_timecode`, `malformed_timecode`, `end_not_after_start`.
- `overlapping_cues`: warning when a cue starts before the previous cue ends.
- `empty_text`: cue contains no non-whitespace subtitle text.
- With `--check-cps`, `cps_exceeded` is a warning when `characters / (duration_ms / 1000)` is at or above `--cps-limit` (default 25). `characters` counts Unicode code points in text lines, excluding newline separators; the value is a heuristic, not a layout or reading-comfort judgement.

Exit status: `0` when no findings, `1` when one or more findings exist, `2` for unreadable input, invalid UTF-8, invalid options, or standard input used for non-UTF-8 data. Output is deterministic JSON with UTF-8 text and a trailing newline.

## Limitations

This is a syntax/structure checker, not a full SubRip/SSA renderer. It does not validate font tags, HTML-like markup, styling, BOM in the middle of a cue, or audio synchronization. Cue indexes are expected to count upward starting from 1; gaps and duplicates are reported.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+, MIT licensed; see `LICENSE`.