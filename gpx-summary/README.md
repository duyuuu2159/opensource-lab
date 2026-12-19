# gpx-summary

[English](README.md) | [简体中文](README.zh-CN.md)

Offline summary of GPX 1.1 track points. Uses only the Python standard library and never performs network requests or opens referenced documents.

## Usage

```sh
python -B -m gpx_summary track.gpx
python -B -m gpx_summary - < track.gpx
```

The tool validates the XML and reads `trk`, `trkseg`, and `trkpt` elements. It accepts the GPX 1.1 namespace and unnamespaced GPX fixtures; GPX 1.0 is rejected. DOCTYPE and ENTITY declarations are rejected.

## Report fields

- Counts of tracks, segments, all track points, valid-coordinate points, invalid coordinates, invalid times, and points without usable elevation.
- `distance_meters`: sum of great-circle Haversine distances between consecutive valid-coordinate points **within each segment**. The Earth radius is 6371008.8 m. Distances are not added across segment, track, or invalid-point boundaries.
- `ascent_m` / `descent_m`: sum of positive and negative elevation differences between consecutive valid-coordinate points with usable elevation within each segment; missing or non-finite elevation is skipped and counted.
- `duration_seconds`: max minus min of valid UTC/offset-aware `time` values across the whole document; `0.0` when fewer than two valid timestamps exist. Naive timestamps and non-ISO strings are rejected as invalid times.
- `warnings`: non-fatal notices for skipped invalid coordinates. Valid GPX with no track element returns exit code `2`.

Exit status: `0` on a successfully analyzed GPX track, `2` for unreadable files, invalid XML or GPX, missing tracks, or CLI misuse. Output is stable JSON.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; MIT licensed, see `LICENSE`.
