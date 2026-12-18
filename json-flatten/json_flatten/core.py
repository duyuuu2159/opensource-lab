"""Deterministic JSON flattening with RFC 6901 pointer paths."""
from __future__ import annotations

import json
from typing import Any


def _escape_token(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def flatten(value: Any) -> list[dict[str, Any]]:
    """Return one path/value record per scalar or empty container.

    Object keys are traversed in Unicode code-point order. Arrays retain their
    original order. Empty objects and arrays are leaves so their type and value
    remain distinguishable from absent paths.
    """
    records: list[dict[str, Any]] = []

    def visit(node: Any, path: str) -> None:
        if isinstance(node, dict) and node:
            for key in sorted(node):
                visit(node[key], f"{path}/{_escape_token(key)}")
        elif isinstance(node, list) and node:
            for index, item in enumerate(node):
                visit(item, f"{path}/{index}")
        else:
            records.append({"path": path, "value": node})

    visit(value, "")
    return records


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate object key in JSON input")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant: {value}")


def loads_json(text: str) -> Any:
    """Parse strict JSON and reject duplicate keys and NaN/Infinity."""
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)


def dumps_lines(value: Any) -> str:
    """Serialize flattened records as stable UTF-8-friendly JSON Lines."""
    return "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for record in flatten(value)
    )
