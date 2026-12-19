# cronoscope

[English](README.md) | [简体中文](README.zh-CN.md)

An offline, standard-library five-field cron expression validator, explainer, and next-run projector. It never schedules or executes commands and makes no network requests.

## Usage

```sh
python -B -m cronoscope validate "*/15 9-17 * * MON-FRI"
python -B -m cronoscope explain "0 0 1 JAN *"
python -B -m cronoscope next "0 9 * * *" --from 2025-01-01T10:00 --count 3 --timezone +08:00
```

`next` treats `--from` as a local wall-clock minute in the fixed offset passed to `--timezone` (default `+08:00`). Results are strictly after that minute and are returned in the requested fixed offset. Fixed offsets range from `-12:00` through `+14:00`; IANA timezone names and DST rules are outside this tool's scope.

## Cron dialect and limits

Fields are `minute hour day-of-month month day-of-week`. Numeric domains are 0-59, 0-23, 1-31, 1-12 and 0-7. Supported syntax is `*`, lists, ranges, steps (`*/n`, `a-b/n`, `a/n`), month names `JAN`-`DEC`, and weekday names `SUN`-`SAT` (case-insensitive). Weekday `7` canonicalizes to `0` (Sunday). Ranges must not wrap; steps must be from 1 through the field's max-min.

When both day-of-month and day-of-week are restricted (neither starts with `*`), classic OR semantics apply: either matching selects the day. Otherwise both fields must match. This matches the traditional Vixie cron behavior; other implementations can differ. Projection searches a bounded horizon (default five years) and returns an error when too few occurrences fall inside it. It does not enumerate large ranges eagerly.

## Exit status

`0` success, `2` invalid cron syntax, timezone, timestamp, count, search horizon, or CLI arguments. Diagnostics are written to stderr; successful JSON goes to stdout.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

Python 3.10+; no runtime dependencies. MIT licensed; see `LICENSE`.
