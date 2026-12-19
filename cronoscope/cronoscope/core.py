"""Offline five-field cron parser, explainer, and next-run calculator."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo
import re

DEFAULT_TIMEZONE = "+08:00"
DEFAULT_HORIZON_YEARS = 5
MAX_COUNT = 10000


class CronError(ValueError):
    """Base class for user-facing cronoscope errors."""


class CronSyntaxError(CronError):
    """The expression is not a valid supported five-field cron expression."""


class CronSearchError(CronError):
    """No complete result can be found inside the search window."""


class TimezoneError(CronError):
    """A timezone is not a supported fixed UTC offset."""


@dataclass(frozen=True)
class _FieldSpec:
    name: str
    minimum: int
    maximum: int
    names: dict[str, int]


_MONTH_NAMES = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}
_WEEKDAY_NAMES = {
    "SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6,
}
_WEEKDAY_LABELS = ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")
_FIELD_SPECS = (
    _FieldSpec("minute", 0, 59, {}),
    _FieldSpec("hour", 0, 23, {}),
    _FieldSpec("day_of_month", 1, 31, {}),
    _FieldSpec("month", 1, 12, _MONTH_NAMES),
    # Raw weekday syntax accepts 0..7. Value 7 is canonicalized to Sunday (0).
    _FieldSpec("day_of_week", 0, 7, _WEEKDAY_NAMES),
)
_FULL_VALUES = {
    "minute": tuple(range(0, 60)),
    "hour": tuple(range(0, 24)),
    "day_of_month": tuple(range(1, 32)),
    "month": tuple(range(1, 13)),
    "day_of_week": tuple(range(0, 7)),
}
_UNITS = {
    "minute": "minute",
    "hour": "hour",
    "day_of_month": "day of month",
    "month": "month",
    "day_of_week": "day of week",
}


@dataclass(frozen=True)
class CronField:
    """One parsed field with canonical expanded values."""

    name: str
    source: str
    values: tuple[int, ...]
    starred: bool
    normalized: str


@dataclass(frozen=True)
class CronExpression:
    """A parsed five-field cron expression."""

    source: str
    normalized: str
    minute: CronField
    hour: CronField
    day_of_month: CronField
    month: CronField
    day_of_week: CronField

    @property
    def fields(self) -> tuple[CronField, ...]:
        return (self.minute, self.hour, self.day_of_month, self.month, self.day_of_week)


def _parse_value(token: str, spec: _FieldSpec) -> int:
    key = token.upper()
    if key in spec.names:
        return spec.names[key]
    if not re.fullmatch(r"[0-9]+", key):
        raise CronSyntaxError(
            f"{spec.name}: invalid value {token!r}; expected a number or supported name"
        )
    try:
        value = int(key)
    except ValueError:
        raise CronSyntaxError(f"{spec.name}: invalid number {token!r}") from None
    if value < spec.minimum or value > spec.maximum:
        raise CronSyntaxError(
            f"{spec.name}: value {value} is outside {spec.minimum}..{spec.maximum}"
        )
    return value


def _parse_field(raw: str, spec: _FieldSpec) -> CronField:
    starred = raw.startswith("*")
    if not raw:
        raise CronSyntaxError(f"{spec.name}: field is empty")
    pieces = raw.split(",")
    if any(not piece for piece in pieces):
        raise CronSyntaxError(f"{spec.name}: empty item in comma-separated list")
    expanded: set[int] = set()
    max_step = spec.maximum - spec.minimum
    for piece in pieces:
        slash_parts = piece.split("/")
        if len(slash_parts) > 2:
            raise CronSyntaxError(f"{spec.name}: too many slashes in {piece!r}")
        base = slash_parts[0]
        if not base:
            raise CronSyntaxError(f"{spec.name}: missing base before step in {piece!r}")
        has_step = len(slash_parts) == 2
        if has_step:
            step_text = slash_parts[1]
            if not re.fullmatch(r"[0-9]+", step_text):
                raise CronSyntaxError(f"{spec.name}: invalid step {step_text!r}")
            try:
                step = int(step_text)
            except ValueError:
                raise CronSyntaxError(f"{spec.name}: invalid step {step_text!r}") from None
            if step < 1 or step > max_step:
                raise CronSyntaxError(f"{spec.name}: step must be between 1 and {max_step}")
        else:
            step = 1
        if base == "*":
            start, end = spec.minimum, spec.maximum
        elif "-" in base:
            if base.count("-") != 1:
                raise CronSyntaxError(f"{spec.name}: malformed range {base!r}")
            left, right = base.split("-", 1)
            if not left or not right:
                raise CronSyntaxError(f"{spec.name}: malformed range {base!r}")
            start = _parse_value(left, spec)
            end = _parse_value(right, spec)
            if start > end:
                raise CronSyntaxError(f"{spec.name}: range start {start} exceeds end {end}")
        else:
            start = _parse_value(base, spec)
            # A bare value with a step runs from that value to the field maximum.
            end = spec.maximum if has_step else start
        expanded.update(range(start, end + 1, step))
    if spec.name == "day_of_week":
        values = tuple(sorted({0 if value == 7 else value for value in expanded}))
    else:
        values = tuple(sorted(expanded))
    if starred:
        # Preserve star-leading syntax so normalized expressions keep classic day semantics.
        normalized = raw.upper()
    else:
        normalized = ",".join(str(value) for value in values)
    return CronField(spec.name, raw, values, starred, normalized)


def parse_expression(expression: str) -> CronExpression:
    """Parse a five-field cron expression or raise CronSyntaxError."""
    if not isinstance(expression, str):
        raise CronSyntaxError("expression must be a string")
    source = expression.strip()
    if not source:
        raise CronSyntaxError("expression is empty; expected exactly 5 fields")
    parts = source.split()
    if len(parts) != 5:
        raise CronSyntaxError(f"expected exactly 5 fields, got {len(parts)}")
    parsed_fields = tuple(_parse_field(raw, spec) for raw, spec in zip(parts, _FIELD_SPECS))
    return CronExpression(source, " ".join(field.normalized for field in parsed_fields), *parsed_fields)


def _coerce_expression(expression: str | CronExpression) -> CronExpression:
    if isinstance(expression, CronExpression):
        return expression
    return parse_expression(expression)


def _describe(field: CronField) -> str:
    unit = _UNITS[field.name]
    if field.values == _FULL_VALUES[field.name]:
        return f"every {unit}"
    if field.name == "day_of_week":
        labels = ", ".join(_WEEKDAY_LABELS[value] for value in field.values)
        return f"{unit}: {labels}"
    return f"{unit}: " + ", ".join(str(value) for value in field.values)


def _day_semantics(parsed: CronExpression) -> dict[str, str]:
    if parsed.day_of_month.starred or parsed.day_of_week.starred:
        return {
            "rule": "AND",
            "description": "At least one day field begins with '*': day-of-month and day-of-week conditions are combined with AND.",
        }
    return {
        "rule": "OR",
        "description": "Both day fields are restricted: a matching day-of-month OR a matching day-of-week is sufficient.",
    }


def explain_expression(expression: str | CronExpression) -> dict[str, object]:
    """Return a stable, JSON-ready explanation with expanded values."""
    parsed = _coerce_expression(expression)
    fields = {
        field.name: {
            "source": field.source,
            "normalized": field.normalized,
            "values": list(field.values),
            "starred": field.starred,
            "description": _describe(field),
        }
        for field in parsed.fields
    }
    return {
        "expression": parsed.source,
        "normalized": parsed.normalized,
        "fields": fields,
        "day_semantics": _day_semantics(parsed),
    }


_OFFSET_RE = re.compile(r"^([+-])([0-9]{2}):([0-9]{2})$")
_LOCAL_TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}$")


def parse_fixed_offset(value: str) -> timezone:
    """Parse a fixed UTC offset in [+|-]HH:MM form (-12:00 through +14:00)."""
    if not isinstance(value, str):
        raise TimezoneError("timezone must be a fixed offset string such as +08:00")
    match = _OFFSET_RE.fullmatch(value.strip())
    if match is None:
        raise TimezoneError(f"invalid timezone {value!r}; expected a fixed offset such as +08:00")
    sign, hours_text, minutes_text = match.groups()
    hours, minutes = int(hours_text), int(minutes_text)
    if minutes > 59:
        raise TimezoneError(f"invalid timezone {value!r}; minutes must be between 00 and 59")
    total_minutes = hours * 60 + minutes
    if (sign == "+" and total_minutes > 14 * 60) or (sign == "-" and total_minutes > 12 * 60):
        raise TimezoneError(f"timezone {value!r} is outside -12:00..+14:00")
    if sign == "-":
        total_minutes = -total_minutes
    return timezone(timedelta(minutes=total_minutes))


def format_offset(offset: tzinfo) -> str:
    """Format a fixed-offset tzinfo as [+|-]HH:MM."""
    if not isinstance(offset, tzinfo):
        raise TimezoneError("timezone must be a fixed offset string such as +08:00")
    try:
        delta = datetime(2000, 1, 1, tzinfo=offset).utcoffset()
    except (ValueError, OverflowError):
        raise TimezoneError("timezone does not provide a usable fixed offset") from None
    if delta is None:
        raise TimezoneError("timezone must provide a fixed UTC offset")
    total_seconds = delta.total_seconds()
    if total_seconds % 60 != 0:
        raise TimezoneError("timezone offset must use whole minutes")
    total_minutes = int(total_seconds // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    return f"{sign}{total_minutes // 60:02d}:{total_minutes % 60:02d}"


def _coerce_timezone(value: str | tzinfo) -> tzinfo:
    if isinstance(value, str):
        return parse_fixed_offset(value)
    if isinstance(value, tzinfo):
        format_offset(value)  # Validate that the offset is usable and minute-aligned.
        return value
    raise TimezoneError("timezone must be a fixed offset string such as +08:00")


def _coerce_local_start(start: str | datetime, tz: tzinfo) -> datetime:
    if isinstance(start, str):
        text = start.strip()
        if not text:
            raise CronError("start timestamp is empty; expected YYYY-MM-DDTHH:MM or ISO-8601 with offset")
        is_local_minute = _LOCAL_TIMESTAMP_RE.fullmatch(text) is not None
        if not is_local_minute and text.count("T") != 1:
            raise CronError(f"invalid start timestamp {start!r}; expected YYYY-MM-DDTHH:MM or ISO-8601 with offset")
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            raise CronError(f"invalid start timestamp {start!r}; expected YYYY-MM-DDTHH:MM or ISO-8601 with offset") from None
        if is_local_minute:
            return parsed.replace(tzinfo=tz)
        if parsed.tzinfo is None:
            raise CronError(f"invalid start timestamp {start!r}; explicit timezone offset required")
        return parsed.astimezone(tz)
    if isinstance(start, datetime):
        if start.tzinfo is None:
            return start.replace(tzinfo=tz)
        return start.astimezone(tz)
    raise CronError("start must be an ISO-8601 local timestamp or datetime")


def _validate_count(count: int) -> int:
    if isinstance(count, bool) or not isinstance(count, int):
        raise CronError("count must be a positive integer")
    if count < 1:
        raise CronError("count must be at least 1")
    if count > MAX_COUNT:
        raise CronError(f"count must not exceed {MAX_COUNT}")
    return count


def _add_years(dt: datetime, years: int) -> datetime:
    try:
        return dt.replace(year=dt.year + years)
    except ValueError:
        # Only Feb 29 can fail to exist after shifting the year. Clamp it to Feb 28.
        try:
            return dt.replace(year=dt.year + years, day=28)
        except ValueError:
            raise CronSearchError("search window exceeds the supported calendar year range") from None


def _collect_occurrences(
    parsed: CronExpression,
    first_candidate: datetime,
    limit: datetime,
    count: int,
    tz: tzinfo,
) -> list[datetime]:
    minute_values = parsed.minute.values
    hour_values = parsed.hour.values
    month_values = frozenset(parsed.month.values)
    dom_values = frozenset(parsed.day_of_month.values)
    dow_values = frozenset(parsed.day_of_week.values)
    use_or = not parsed.day_of_month.starred and not parsed.day_of_week.starred
    first_date = first_candidate.date()
    last_date = limit.date()
    current_date = first_date
    results: list[datetime] = []
    while current_date <= last_date:
        if current_date.month in month_values:
            dom_ok = current_date.day in dom_values
            dow_ok = ((current_date.weekday() + 1) % 7) in dow_values
            day_ok = (dom_ok or dow_ok) if use_or else (dom_ok and dow_ok)
            if day_ok:
                for hour in hour_values:
                    if current_date == first_date and hour < first_candidate.hour:
                        continue
                    for minute in minute_values:
                        if current_date == first_date and (hour, minute) < (first_candidate.hour, first_candidate.minute):
                            continue
                        occurrence = datetime(
                            current_date.year, current_date.month, current_date.day, hour, minute, tzinfo=tz
                        )
                        if occurrence > limit:
                            return results
                        results.append(occurrence)
                        if len(results) == count:
                            return results
        current_date += timedelta(days=1)
    return results


def next_schedule(
    expression: str | CronExpression,
    start: str | datetime,
    count: int = 1,
    timezone: str | tzinfo = DEFAULT_TIMEZONE,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
) -> dict[str, object]:
    """Compute upcoming triggers without scheduling or executing anything.

    Returns a mapping whose occurrences are timezone-aware datetime objects in
    the requested fixed offset. Every occurrence is strictly after start.
    """
    parsed = _coerce_expression(expression)
    tz = _coerce_timezone(timezone)
    count = _validate_count(count)
    if isinstance(horizon_years, bool) or not isinstance(horizon_years, int) or not 1 <= horizon_years <= 100:
        raise CronError("horizon_years must be an integer between 1 and 100")
    local_start = _coerce_local_start(start, tz)
    try:
        # Round upward to the first whole minute strictly after the supplied instant.
        first_candidate = local_start.replace(second=0, microsecond=0) + timedelta(minutes=1)
        limit = _add_years(first_candidate, horizon_years)
    except (OverflowError, ValueError):
        raise CronSearchError("start timestamp is outside the supported calendar range") from None
    occurrences = _collect_occurrences(parsed, first_candidate, limit, count, tz)
    if len(occurrences) < count:
        if occurrences:
            raise CronSearchError(
                f"found only {len(occurrences)} occurrence(s) within {horizon_years} years; requested {count}"
            )
        raise CronSearchError(f"no occurrences found within {horizon_years} years")
    return {
        "expression": parsed.source,
        "normalized": parsed.normalized,
        "from": local_start.isoformat(),
        "timezone": format_offset(tz),
        "count": len(occurrences),
        "occurrences": occurrences,
    }


def next_occurrences(
    expression: str | CronExpression,
    start: str | datetime,
    count: int = 1,
    timezone: str | tzinfo = DEFAULT_TIMEZONE,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
) -> list[datetime]:
    """Return timezone-aware upcoming occurrences strictly after start."""
    return next_schedule(expression, start, count, timezone, horizon_years)["occurrences"]  # type: ignore[return-value]


__all__ = [
    "CronError", "CronSyntaxError", "CronSearchError", "TimezoneError",
    "CronField", "CronExpression", "parse_expression", "explain_expression",
    "next_occurrences", "next_schedule", "parse_fixed_offset", "format_offset",
    "DEFAULT_TIMEZONE", "DEFAULT_HORIZON_YEARS", "MAX_COUNT",
]
