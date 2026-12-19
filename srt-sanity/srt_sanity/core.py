"""Offline structural checks for SubRip (.srt) subtitle files."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any

__version__ = "0.1.0"
_TIMECODE = re.compile(r"^(\d{2}):([0-5]\d):([0-5]\d),(\d{3}) --> (\d{2}):([0-5]\d):([0-5]\d),(\d{3})$")
DEFAULT_CPS_LIMIT = 25


@dataclass(frozen=True)
class Cue:
    index: int | None
    start: str | None
    end: str | None
    duration_ms: int | None
    text: str
    start_ms: int | None
    end_ms: int | None
    start_line: int
    end_line: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "start": self.start,
            "end": self.end,
            "duration_ms": self.duration_ms,
            "text": self.text,
        }


def _timestamp_ms(hours: str, minutes: str, seconds: str, millis: str) -> int:
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(millis)


def check_srt(
    text: str,
    *,
    source: str = "<string>",
    check_cps: bool = False,
    cps_limit: int = DEFAULT_CPS_LIMIT,
) -> dict[str, Any]:
    """Parse subtitle blocks and report deterministic structural findings."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if isinstance(cps_limit, bool) or not isinstance(cps_limit, int) or cps_limit <= 0:
        raise ValueError("cps_limit must be a positive integer")
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    findings: list[dict[str, Any]] = []
    cues: list[Cue] = []
    block: list[tuple[int, str]] = []
    expected_index = 1
    last_end_ms: int | None = None
    last_end_line: int | None = None
    last_end_text: str | None = None

    def add(code: str, severity: str, line: int, detail: str, cue_index: int | None = None, **extra: Any) -> None:
        item: dict[str, Any] = {"code": code, "severity": severity, "line": line, "detail": detail}
        if cue_index is not None:
            item["cue_index"] = cue_index
        item.update(extra)
        findings.append(item)

    def parse_block(entries: list[tuple[int, str]]) -> None:
        nonlocal expected_index, last_end_ms, last_end_line, last_end_text
        if not entries:
            return
        first_no, first = entries[0]
        if first.strip().isdigit() and first == first.strip():
            index: int | None = int(first)
            position = 1
        else:
            index = None
            position = 0
            add("missing_index", "error", first_no, "cue is missing its numeric index line")
        if index is not None and index != expected_index:
            add("index_not_sequential", "error", first_no, f"expected cue index {expected_index}, found {index}", index)
        current_expected = expected_index
        expected_index += 1
        if position >= len(entries):
            add("missing_timecode", "error", first_no, "cue has no timecode line", index)
            return
        time_no, time_text = entries[position]
        match = _TIMECODE.fullmatch(time_text)
        if match is None:
            add("malformed_timecode", "error", time_no, "timecode must be HH:MM:SS,mmm --> HH:MM:SS,mmm", index)
            return
        start_part, end_part = time_text.split(" --> ")
        start_ms = _timestamp_ms(*match.groups()[:4])
        end_ms = _timestamp_ms(*match.groups()[4:])
        if end_ms <= start_ms:
            add("end_not_after_start", "error", time_no, "end time must be strictly after start time", index)
        if last_end_ms is not None and start_ms < last_end_ms:
            add("overlapping_cues", "warning", time_no, f"cue starts at {start_part}, before previous cue ends at {last_end_text}", index)
        text_lines = [value for _number, value in entries[position + 1:]]
        cue_text = "\n".join(text_lines).strip("\n")
        if not cue_text.strip():
            add("empty_text", "error", time_no, "cue has no subtitle text", index)
        duration_ms = end_ms - start_ms
        if check_cps and duration_ms > 0:
            characters = sum(len(line) for line in text_lines)
            cps = characters / (duration_ms / 1000.0)
            if cps >= cps_limit:
                add("cps_exceeded", "warning", time_no, f"reading speed {cps:.2f} characters/s is at or above limit {cps_limit}", index, characters=characters, cps=round(cps, 3))
        cues.append(Cue(index, start_part, end_part, duration_ms, cue_text, start_ms, end_ms, time_no, entries[-1][0]))
        last_end_ms = end_ms
        last_end_line = time_no
        last_end_text = end_part

    for number, line in enumerate(lines, start=1):
        if line == "":
            parse_block(block)
            block = []
        else:
            block.append((number, line))
    parse_block(block)
    findings.sort(key=lambda item: (item["line"], item["code"], item.get("cue_index", -1), item["detail"]))
    return {
        "source": source,
        "cues": [cue.to_dict() for cue in cues],
        "findings": findings,
        "summary": {
            "cues": len(cues),
            "total": len(findings),
            "errors": sum(item["severity"] == "error" for item in findings),
            "warnings": sum(item["severity"] == "warning" for item in findings),
            "by_code": {code: sum(item["code"] == code for item in findings) for code in sorted({item["code"] for item in findings})},
        },
    }


def report_json(report: dict[str, Any]) -> str:
    return json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


__all__ = ["Cue", "DEFAULT_CPS_LIMIT", "check_srt", "report_json", "__version__"]
