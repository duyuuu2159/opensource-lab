# ics-sanity

[English](README.md) | [简体中文](README.zh-CN.md)

Offline structural lint for iCalendar (RFC 5545) `.ics` documents. Built with only the Python standard library (3.10+), it never fetches URLs, expands recurrence rules, or modifies input files.

## Usage

```sh
python -B -m ics_sanity calendar.ics
python -B -m ics_sanity - < calendar.ics
python -B -m ics_sanity calendar.ics --max-line-octets 75
```

The default input is stdin (`-`). Output is deterministic UTF-8 JSON with top-level `source`, `events`, `findings`, and `summary`. Exit status: `0` clean, `1` findings exist, `2` unreadable/undecodable input or invalid options.

## Checks

- **Unfolding**: CRLF, LF, and lone CR are recognized. A physical line starting with one space or tab continues the preceding logical line; that leading whitespace is removed and the remainder is appended before checks. Orphan continuation lines are reported as `orphan_continuation`.
- **Content lines**: each logical line must use `NAME[;PARAMS]:VALUE`; a missing colon or invalid name is `malformed_line`. Quoted parameter values may contain colons and semicolons.
- **Components**: BEGIN/END are paired with a stack. Reports `mismatched_end`, `unmatched_end`, `unclosed_component`, `invalid_root_component`, `nested_calendar`, and `multiple_calendars`. `VCALENDAR` must be the single top-level wrapper.
- **Calendar properties**: `VERSION` must be exactly `2.0` and `PRODID` must be present and non-empty (reported as `missing_property` or `invalid_property`).
- **VEVENT fields**: each VEVENT needs non-empty `UID`, `DTSTAMP`, and `DTSTART`. The event summary in the report includes raw `uid`, `dtstart`, and `dtend` values (or null).
- **Dates and times**: `DTSTART` and `DTEND` accept basic `YYYYMMDD` or `YYYYMMDDTHHMMSS[Z]` forms and are validated as real calendar dates/times. If both are present, `DTEND` must be later than `DTSTART` (`dtend_not_after_dtstart`). Mixing DATE with DATE-TIME yields `mixed_datetime_types`; mixing UTC `Z` with floating DATE-TIME yields `incomparable_timezone_forms`. No timezone database is consulted.
- **RRULE basics**: each `RRULE` requires `FREQ` in SECONDLY/MINUTELY/HOURLY/DAILY/WEEKLY/MONTHLY/YEARLY. `COUNT` and `UNTIL` are mutually exclusive; `COUNT` must be a positive integer. Violations produce `invalid_rrule`, `rrule_count_until_conflict`, or `invalid_rrule_count`. Rules are not expanded.
- **Line length**: an unfolded logical content line longer than `--max-line-octets` (default 75 UTF-8 bytes) emits a `line_too_long` warning.

## Report schema

`findings` entries include `code`, `severity` (`error` or `warning`), `line` (1-based physical start line after unfolding), `component`, `detail`, and relevant extra fields such as `property` or `expected`. `summary` includes `total`, `errors`, `warnings`, `events`, `components`, and `by_code`. Findings are sorted by line, code, component, property, and detail.

## Scope and limitations

This is a focused structure checker, not a complete RFC 5545 validator. It does not validate DTSTAMP values or TZID/VTIMEZONE rules, does not resolve timezone IDs, does not parse every property parameter, and does not expand recurrence rules or recurrence exceptions. Unknown component/property names are preserved rather than rejected. The report may include event dates and UIDs as metadata; do not process untrusted calendars without considering the sensitivity of those fields.

## Tests

```sh
python -B -m unittest discover -s tests -v
```

MIT licensed; see `LICENSE`.
