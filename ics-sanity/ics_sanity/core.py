"""Offline structural checks for iCalendar (RFC 5545) text."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import json
import re
from typing import Any

__version__ = "0.1.0"
_NAME_RE = re.compile(r"[A-Za-z0-9-]+")
_DATE_RE = re.compile(r"([0-9]{4})([0-9]{2})([0-9]{2})")
_DATETIME_RE = re.compile(r"([0-9]{4})([0-9]{2})([0-9]{2})T([0-9]{2})([0-9]{2})([0-9]{2})(Z)?")
_VALID_FREQUENCIES = frozenset({
    "SECONDLY", "MINUTELY", "HOURLY", "DAILY", "WEEKLY", "MONTHLY", "YEARLY",
})
DEFAULT_MAX_LINE_OCTETS = 75


@dataclass
class Property:
    name: str
    params: str
    value: str
    line: int
    raw: str


@dataclass
class Component:
    name: str
    line: int
    parent: "Component | None"
    props: list[Property] = field(default_factory=list)
    children: list["Component"] = field(default_factory=list)
    closed: bool = False


def _finding(code: str, severity: str, line: int, component: str, detail: str, **extra: Any) -> dict[str, Any]:
    result: dict[str, Any] = {
        "code": code,
        "severity": severity,
        "line": line,
        "component": component,
        "detail": detail,
    }
    result.update(extra)
    return result


def _unfold(text: str) -> tuple[list[list[Any]], list[int]]:
    """Return [start_line, logical_text] entries and orphan continuation lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    entries: list[list[Any]] = []
    orphans: list[int] = []
    for number, raw in enumerate(normalized.split("\n"), start=1):
        if raw.startswith((" ", "\t")):
            content = raw[1:]
            if entries:
                entries[-1][1] += content
            else:
                entries.append([number, content])
                orphans.append(number)
        else:
            entries.append([number, raw])
    return entries, orphans


def _split_unquoted(value: str, separator: str) -> list[str]:
    pieces: list[str] = []
    start = 0
    quoted = False
    index = 0
    while index < len(value):
        char = value[index]
        if char == '"':
            quoted = not quoted
        elif char == "\\" and quoted:
            index += 2
            continue
        elif char == separator and not quoted:
            pieces.append(value[start:index])
            start = index + 1
        index += 1
    pieces.append(value[start:])
    return pieces


def _parse_content_line(line: str) -> tuple[str, str, str] | None:
    """Split NAME;PARAMS:VALUE, ignoring colons inside quoted parameters."""
    quoted = False
    index = 0
    colon = -1
    while index < len(line):
        char = line[index]
        if char == '"':
            quoted = not quoted
        elif char == "\\" and quoted:
            index += 2
            continue
        elif char == ":" and not quoted:
            colon = index
            break
        index += 1
    if colon <= 0:
        return None
    head = line[:colon]
    parts = _split_unquoted(head, ";")
    name = parts[0]
    if _NAME_RE.fullmatch(name) is None:
        return None
    return name.upper(), ";".join(parts[1:]), line[colon + 1:]


def _parse_basic_datetime(raw: str) -> tuple[int, date | datetime, bool | None]:
    match = _DATE_RE.fullmatch(raw)
    if match is not None:
        year, month, day = (int(value) for value in match.groups())
        return 0, date(year, month, day), None
    match = _DATETIME_RE.fullmatch(raw)
    if match is None:
        raise ValueError("unsupported basic DATE or DATE-TIME form")
    year, month, day, hour, minute, second = (int(value) for value in match.groups()[:6])
    is_utc = match.group(7) == "Z"
    zone = timezone.utc if is_utc else None
    return 1, datetime(year, month, day, hour, minute, second, tzinfo=zone), is_utc


def _rrule_findings(prop: Property, component: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    parts = prop.value.strip().split(";")
    rules: dict[str, str] = {}
    for part in parts:
        if not part or "=" not in part:
            findings.append(_finding(
                "invalid_rrule", "error", prop.line, component,
                "RRULE parts must use KEY=VALUE syntax separated by semicolons",
                property="RRULE",
            ))
            continue
        key, value = part.split("=", 1)
        key = key.upper()
        if not key or not value or key in rules:
            findings.append(_finding(
                "invalid_rrule", "error", prop.line, component,
                "RRULE contains an empty or repeated rule part",
                property="RRULE",
            ))
            continue
        rules[key] = value
    if "FREQ" not in rules:
        findings.append(_finding(
            "invalid_rrule", "error", prop.line, component,
            "RRULE requires a FREQ rule part", property="RRULE",
        ))
    elif rules["FREQ"].upper() not in _VALID_FREQUENCIES:
        findings.append(_finding(
            "invalid_rrule", "error", prop.line, component,
            "RRULE FREQ must be SECONDLY, MINUTELY, HOURLY, DAILY, WEEKLY, MONTHLY, or YEARLY",
            property="RRULE",
        ))
    if "COUNT" in rules and "UNTIL" in rules:
        findings.append(_finding(
            "rrule_count_until_conflict", "error", prop.line, component,
            "RRULE must not contain both COUNT and UNTIL", property="RRULE",
        ))
    if "COUNT" in rules:
        count = rules["COUNT"]
        if re.fullmatch(r"[0-9]+", count) is None or int(count) <= 0:
            findings.append(_finding(
                "invalid_rrule_count", "error", prop.line, component,
                "RRULE COUNT must be a positive integer", property="RRULE",
            ))
    return findings


def check_ics(
    text: str,
    *,
    source: str = "<string>",
    max_line_octets: int = DEFAULT_MAX_LINE_OCTETS,
) -> dict[str, Any]:
    """Check iCalendar structure and return a deterministic JSON-ready report."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if isinstance(max_line_octets, bool) or not isinstance(max_line_octets, int) or max_line_octets <= 0:
        raise ValueError("max_line_octets must be a positive integer")
    if text.startswith("\ufeff"):
        text = text[1:]
    entries, orphan_lines = _unfold(text)
    findings: list[dict[str, Any]] = []
    components: list[Component] = []
    stack: list[Component] = []
    root_calendars = 0

    for orphan_line in orphan_lines:
        findings.append(_finding(
            "orphan_continuation", "error", orphan_line, "UNKNOWN",
            "folded continuation has no preceding logical content line",
        ))

    for start_line, logical in entries:
        if not logical.strip():
            continue
        active_name = stack[-1].name if stack else "UNKNOWN"
        if len(logical.encode("utf-8")) > max_line_octets:
            findings.append(_finding(
                "line_too_long", "warning", start_line, active_name,
                f"unfolded logical content line exceeds {max_line_octets} UTF-8 octets",
            ))
        parsed = _parse_content_line(logical)
        if parsed is None:
            findings.append(_finding(
                "malformed_line", "error", start_line, active_name,
                "content line must have NAME[;PARAMS]:VALUE syntax",
            ))
            continue
        name, params, value = parsed

        if name == "BEGIN":
            comp_name = value.strip().upper()
            if not comp_name or _NAME_RE.fullmatch(comp_name) is None:
                findings.append(_finding(
                    "invalid_component_name", "error", start_line, active_name,
                    "BEGIN requires a non-empty alphanumeric or hyphenated component name",
                ))
                continue
            if not stack:
                if comp_name != "VCALENDAR":
                    findings.append(_finding(
                        "invalid_root_component", "error", start_line, comp_name,
                        f"{comp_name} appears at top level; only VCALENDAR is a valid root component",
                    ))
                else:
                    root_calendars += 1
                    if root_calendars > 1:
                        findings.append(_finding(
                            "multiple_calendars", "error", start_line, comp_name,
                            "input contains more than one top-level VCALENDAR component",
                        ))
            elif comp_name == "VCALENDAR":
                findings.append(_finding(
                    "nested_calendar", "error", start_line, active_name,
                    "VCALENDAR must be the single top-level component",
                ))
            parent = stack[-1] if stack else None
            component = Component(comp_name, start_line, parent)
            components.append(component)
            if parent is not None:
                parent.children.append(component)
            stack.append(component)
            continue

        if name == "END":
            target = value.strip().upper()
            if not stack:
                findings.append(_finding(
                    "unmatched_end", "error", start_line, target or "UNKNOWN",
                    f"END:{target or '<empty>'} has no matching open component",
                ))
                continue
            top = stack[-1]
            if target == top.name:
                top.closed = True
                stack.pop()
                continue
            findings.append(_finding(
                "mismatched_end", "error", start_line, top.name,
                f"END:{target or '<empty>'} does not match open {top.name} (opened at line {top.line})",
                expected=top.name,
            ))
            match_index: int | None = None
            for index in range(len(stack) - 1, -1, -1):
                if stack[index].name == target:
                    match_index = index
                    break
            if match_index is not None:
                while len(stack) - 1 > match_index:
                    unclosed = stack.pop()
                    findings.append(_finding(
                        "unclosed_component", "error", unclosed.line, unclosed.name,
                        f"{unclosed.name} was not closed before END:{target} at line {start_line}",
                    ))
                matched = stack.pop()
                matched.closed = True
            continue

        if not stack:
            findings.append(_finding(
                "property_outside_component", "error", start_line, "UNKNOWN",
                f"property {name} appears outside a component",
                property=name,
            ))
            continue
        stack[-1].props.append(Property(name, params, value, start_line, logical))

    while stack:
        unclosed = stack.pop()
        findings.append(_finding(
            "unclosed_component", "error", unclosed.line, unclosed.name,
            f"{unclosed.name} was opened at line {unclosed.line} but never closed",
        ))

    calendars = [component for component in components if component.name == "VCALENDAR" and component.parent is None]
    if not calendars:
        findings.append(_finding(
            "missing_vcalendar", "error", 1, "VCALENDAR",
            "input must contain a top-level BEGIN:VCALENDAR ... END:VCALENDAR component",
        ))

    for calendar in calendars:
        version = next((prop for prop in calendar.props if prop.name == "VERSION"), None)
        if version is None:
            findings.append(_finding(
                "missing_property", "error", calendar.line, "VCALENDAR",
                "VCALENDAR requires VERSION:2.0", property="VERSION",
            ))
        elif version.value.strip() != "2.0":
            findings.append(_finding(
                "invalid_property", "error", version.line, "VCALENDAR",
                "VCALENDAR VERSION must be 2.0", property="VERSION",
            ))
        prodid = next((prop for prop in calendar.props if prop.name == "PRODID"), None)
        if prodid is None:
            findings.append(_finding(
                "missing_property", "error", calendar.line, "VCALENDAR",
                "VCALENDAR requires a non-empty PRODID", property="PRODID",
            ))
        elif not prodid.value.strip():
            findings.append(_finding(
                "invalid_property", "error", prodid.line, "VCALENDAR",
                "VCALENDAR PRODID must not be empty", property="PRODID",
            ))

    events: list[dict[str, Any]] = []
    for component in components:
        if component.name != "VEVENT":
            continue
        direct = component.props
        first = {name: next((prop for prop in direct if prop.name == name), None) for name in ("UID", "DTSTAMP", "DTSTART", "DTEND")}
        for required in ("UID", "DTSTAMP", "DTSTART"):
            prop = first[required]
            if prop is None:
                findings.append(_finding(
                    "missing_property", "error", component.line, "VEVENT",
                    f"VEVENT requires {required}", property=required,
                ))
            elif not prop.value.strip():
                findings.append(_finding(
                    "invalid_property", "error", prop.line, "VEVENT",
                    f"VEVENT {required} must not be empty", property=required,
                ))
        uid_prop, start_prop, end_prop = first["UID"], first["DTSTART"], first["DTEND"]
        events.append({
            "uid": uid_prop.value if uid_prop is not None else None,
            "dtstart": start_prop.value if start_prop is not None else None,
            "dtend": end_prop.value if end_prop is not None else None,
        })
        parsed_start: tuple[int, date | datetime, bool | None] | None = None
        parsed_end: tuple[int, date | datetime, bool | None] | None = None
        if start_prop is not None and start_prop.value.strip():
            try:
                parsed_start = _parse_basic_datetime(start_prop.value.strip())
            except ValueError:
                findings.append(_finding(
                    "invalid_datetime", "error", start_prop.line, "VEVENT",
                    "DTSTART must use YYYYMMDD or YYYYMMDDTHHMMSS[Z] and name a real date and time",
                    property="DTSTART",
                ))
        if end_prop is not None and end_prop.value.strip():
            try:
                parsed_end = _parse_basic_datetime(end_prop.value.strip())
            except ValueError:
                findings.append(_finding(
                    "invalid_datetime", "error", end_prop.line, "VEVENT",
                    "DTEND must use YYYYMMDD or YYYYMMDDTHHMMSS[Z] and name a real date and time",
                    property="DTEND",
                ))
        if parsed_start is not None and parsed_end is not None:
            start_kind, start_value, start_utc = parsed_start
            end_kind, end_value, end_utc = parsed_end
            if start_kind != end_kind:
                findings.append(_finding(
                    "mixed_datetime_types", "error", end_prop.line, "VEVENT",
                    "DTEND cannot compare a DATE value with a DATE-TIME DTSTART",
                    property="DTEND",
                ))
            elif start_kind == 1 and start_utc != end_utc:
                findings.append(_finding(
                    "incomparable_timezone_forms", "error", end_prop.line, "VEVENT",
                    "DTSTART and DTEND mix a UTC Z suffix with a floating DATE-TIME; no timezone database is applied",
                    property="DTEND",
                ))
            elif end_value <= start_value:
                findings.append(_finding(
                    "dtend_not_after_dtstart", "error", end_prop.line, "VEVENT",
                    "DTEND must be later than DTSTART", property="DTEND",
                ))
        for rule in (prop for prop in direct if prop.name == "RRULE"):
            findings.extend(_rrule_findings(rule, "VEVENT"))

    findings.sort(key=lambda item: (
        item["line"], item["code"], item["component"],
        str(item.get("property", "")), item["detail"],
    ))
    counts = Counter(item["code"] for item in findings)
    summary = {
        "total": len(findings),
        "errors": sum(item["severity"] == "error" for item in findings),
        "warnings": sum(item["severity"] == "warning" for item in findings),
        "events": len(events),
        "components": len(components),
        "by_code": dict(sorted(counts.items())),
    }
    return {"source": source, "events": events, "findings": findings, "summary": summary}


def report_json(report: dict[str, Any]) -> str:
    """Serialize a report as deterministic UTF-8 JSON without a trailing newline."""
    return json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)


__all__ = [
    "DEFAULT_MAX_LINE_OCTETS", "Component", "Property",
    "check_ics", "report_json", "__version__",
]
