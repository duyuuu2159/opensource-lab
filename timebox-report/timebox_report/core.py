"""Aggregate time intervals by project and local date."""
import csv
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
import re

_OFFSET = re.compile(r"^([+-])(\d{2}):(\d{2})$")


def parse_fixed_timezone(value):
    match = _OFFSET.fullmatch(value)
    if not match:
        raise ValueError("timezone must use fixed offset ±HH:MM")
    hours, minutes = int(match.group(2)), int(match.group(3))
    if minutes > 59 or hours > 14 or (hours == 14 and minutes != 0):
        raise ValueError("timezone offset is out of range")
    delta = timedelta(hours=hours, minutes=minutes)
    if match.group(1) == "-":
        delta = -delta
    return timezone(delta)


def _parse_iso(value):
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _split_interval(start, end):
    segments = []
    cursor = start
    while cursor.date() < end.date():
        boundary = datetime.combine(cursor.date() + timedelta(days=1), time.min, tzinfo=start.tzinfo)
        seconds = (boundary - cursor).total_seconds()
        if seconds > 0:
            segments.append((cursor.date().isoformat(), seconds))
        cursor = boundary
    seconds = (end - cursor).total_seconds()
    if seconds > 0:
        segments.append((cursor.date().isoformat(), seconds))
    return segments


def build_report(source, default_timezone="+08:00"):
    tz = parse_fixed_timezone(default_timezone) if isinstance(default_timezone, str) else default_timezone
    intervals = []
    seconds_by_day = defaultdict(float)
    invalid = []
    path = Path(source)
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"start", "end", "project"}
        if not reader.fieldnames or not required.issubset({name.strip() for name in reader.fieldnames if name}):
            raise ValueError("CSV header must contain start, end, project")
        for row in reader:
            line = reader.line_num
            try:
                start = _parse_iso(row.get("start") or "")
                end = _parse_iso(row.get("end") or "")
                project = (row.get("project") or "").strip()
                if not project:
                    raise ValueError("empty project")
                start_aware = start.utcoffset() is not None
                end_aware = end.utcoffset() is not None
                if start_aware != end_aware:
                    raise ValueError("start and end must both include timezone offsets or both omit them")
                if not start_aware:
                    start = start.replace(tzinfo=tz)
                    end = end.replace(tzinfo=tz)
                start_local = start.astimezone(tz)
                end_local = end.astimezone(tz)
                if end_local <= start_local:
                    raise ValueError("end must be later than start")
                if (end_local.date() - start_local.date()).days > 36600:
                    raise ValueError("interval exceeds 100 years")
                start_utc, end_utc = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
                intervals.append({"row": line, "start": start_utc, "end": end_utc})
                for day, seconds in _split_interval(start_local, end_local):
                    seconds_by_day[(day, project)] += seconds
            except (ValueError, TypeError, OverflowError) as exc:
                invalid.append({"row": line, "reason": str(exc)})
    overlaps = []
    active = []
    seen = set()
    for item in sorted(intervals, key=lambda record: (record["start"], record["row"])):
        active = [other for other in active if other["end"] > item["start"]]
        for other in active:
            pair = tuple(sorted((other["row"], item["row"])))
            if pair not in seen:
                overlaps.append({"rows": list(pair)})
                seen.add(pair)
        active.append(item)
    daily = [{"date": day, "project": project, "minutes": round(seconds / 60, 2), "hours": round(seconds / 3600, 4)}
             for (day, project), seconds in sorted(seconds_by_day.items())]
    total_seconds = sum(seconds_by_day.values())
    return {"entries": len(intervals), "total_minutes": round(total_seconds / 60, 2), "daily": daily, "invalid_rows": invalid, "overlaps": sorted(overlaps, key=lambda item: item["rows"])}
