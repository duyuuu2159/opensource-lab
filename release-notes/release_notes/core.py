"""Parse commit subjects and render deterministic release notes."""
import json
import re

_COMMIT = re.compile(r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^()]+)\))?(?P<breaking>!)?:\s*(?P<subject>.+)$")
_LABELS = {"feat": "Features", "fix": "Fixes", "docs": "Documentation", "perf": "Performance", "refactor": "Refactoring", "test": "Tests", "chore": "Chores"}
_ORDER = ["feat", "fix", "perf", "docs", "refactor", "test", "chore", "other"]


def _record(subject, commit_hash=""):
    match = _COMMIT.match(subject.strip())
    if match:
        kind = match.group("type").lower()
        return {"type": kind if kind in _LABELS else "other", "scope": match.group("scope"), "breaking": bool(match.group("breaking")), "subject": match.group("subject").strip(), "hash": commit_hash}
    return {"type": "other", "scope": None, "breaking": False, "subject": subject.strip(), "hash": commit_hash}


def parse_input(text):
    stripped = text.lstrip()
    if not stripped:
        return []
    if stripped.startswith("["):
        value = json.loads(text)
        if not isinstance(value, list):
            raise ValueError("JSON input must be an array")
        records = []
        for item in value:
            if not isinstance(item, dict) or not isinstance(item.get("subject"), str):
                raise ValueError("each JSON item requires a string subject")
            commit_hash = item.get("hash", "")
            if not isinstance(commit_hash, str):
                raise ValueError("hash must be a string")
            records.append(_record(item["subject"], commit_hash))
        return records
    return [_record(line) for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def _sections(records):
    groups = {kind: [] for kind in _ORDER}
    for record in records:
        groups[record["type"]].append(record)
    return [{"type": kind, "title": _LABELS.get(kind, "Other"), "commits": groups[kind]} for kind in _ORDER if groups[kind]]


def render_json(records, version=None):
    return {"version": version, "sections": _sections(records)}


def render_markdown(records, version=None):
    title = f"# Release {version}" if version else "# Release Notes"
    lines = [title]
    sections = _sections(records)
    if not sections:
        return title + "\n\nNo changes.\n"
    for section in sections:
        lines.extend(["", f"## {section['title']}"])
        for item in section["commits"]:
            scope = f"**{item['scope']}:** " if item["scope"] else ""
            breaking = "**BREAKING** " if item["breaking"] else ""
            suffix = f" (`{item['hash']}`)" if item["hash"] else ""
            lines.append(f"- {breaking}{scope}{item['subject']}{suffix}")
    return "\n".join(lines) + "\n"
