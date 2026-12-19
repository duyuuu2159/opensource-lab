"""Offline checks for OpenAPI 3.x JSON local references and basic structure."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

HTTP_METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch", "trace"})
_VERSION = re.compile(r"3\.[0-9]+\.[0-9]+")
_ARRAY_INDEX = re.compile(r"0|[1-9][0-9]*")
_PLACEHOLDER = re.compile(r"\{([^{}]+)\}")


class InputError(ValueError):
    """Unreadable or invalid JSON input; diagnostics never echo raw content."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError("non-standard JSON constant")


def _parse_json(text: str) -> Any:
    if not isinstance(text, str):
        raise InputError("input must be UTF-8 text")
    if text.startswith("\ufeff"):
        text = text[1:]
    try:
        return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except InputError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError, OverflowError):
        raise InputError("invalid JSON input") from None


def _unescape_pointer_part(part: str) -> str | None:
    output: list[str] = []
    index = 0
    while index < len(part):
        char = part[index]
        if char != "~":
            output.append(char)
            index += 1
            continue
        if index + 1 >= len(part) or part[index + 1] not in {"0", "1"}:
            return None
        output.append("~" if part[index + 1] == "0" else "/")
        index += 2
    return "".join(output)


def resolve_local_reference(document: Any, reference: str) -> tuple[bool, Any]:
    """Resolve a same-document RFC 6901 fragment; return (found, value)."""
    if reference == "#":
        return True, document
    if not isinstance(reference, str) or not reference.startswith("#/"):
        return False, None
    current = document
    for raw_part in reference[2:].split("/"):
        part = _unescape_pointer_part(raw_part)
        if part is None:
            return False, None
        if isinstance(current, dict):
            if part not in current:
                return False, None
            current = current[part]
        elif isinstance(current, list):
            if _ARRAY_INDEX.fullmatch(part) is None:
                return False, None
            try:
                index = int(part)
            except ValueError:
                return False, None
            if index >= len(current):
                return False, None
            current = current[index]
        else:
            return False, None
    return True, current


def _escape_token(token: object) -> str:
    return str(token).replace("~", "~0").replace("/", "~1")


def _child(path: str, key: object) -> str:
    return path + "/" + _escape_token(key)


def _collect_refs(document: Any, findings: list[dict[str, str]], stats: dict[str, int]) -> None:
    """Walk every node once; references are never expanded during traversal."""
    stack: list[tuple[Any, str]] = [(document, "")]
    while stack:
        node, where = stack.pop()
        if isinstance(node, dict):
            if "$ref" in node:
                stats["refs_total"] += 1
                ref = node["$ref"]
                location = _child(where, "$ref")
                if not isinstance(ref, str) or not ref:
                    findings.append({
                        "code": "invalid_ref",
                        "severity": "error",
                        "path": location,
                        "detail": "$ref must be a non-empty string",
                    })
                elif ref == "#":
                    stats["refs_local_resolved"] += 1
                elif ref.startswith("#"):
                    found, _target = resolve_local_reference(document, ref)
                    if found:
                        stats["refs_local_resolved"] += 1
                    else:
                        findings.append({
                            "code": "broken_ref",
                            "severity": "error",
                            "path": location,
                            "detail": f"local reference not found: {ref}",
                        })
                else:
                    findings.append({
                        "code": "external_ref_not_checked",
                        "severity": "warning",
                        "path": location,
                        "detail": "external reference not checked offline",
                    })
            for key, value in reversed(list(node.items())):
                stack.append((value, _child(where, key)))
        elif isinstance(node, list):
            for index in range(len(node) - 1, -1, -1):
                stack.append((node[index], _child(where, index)))


def _resolve_parameter(document: Any, raw: Any) -> dict[str, Any] | None:
    """Return inline parameter metadata, following at most 16 local refs."""
    current = raw
    seen: set[str] = set()
    while isinstance(current, dict):
        if "$ref" not in current:
            return current
        ref = current["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#") or ref in seen or len(seen) >= 16:
            return None
        seen.add(ref)
        found, current = resolve_local_reference(document, ref)
        if not found:
            return None
    return None


def _collect_path_parameters(document: Any, item: dict[str, Any], operation: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], bool]:
    """Merge path-item and operation parameters, with operation overrides."""
    merged: dict[str, dict[str, Any]] = {}
    unresolved = False
    for source in (item.get("parameters"), operation.get("parameters")):
        if not isinstance(source, list):
            continue
        for raw in source:
            if not isinstance(raw, dict):
                continue
            resolved = _resolve_parameter(document, raw)
            if resolved is None:
                if "$ref" in raw:
                    unresolved = True
                continue
            if resolved.get("in") == "path" and isinstance(resolved.get("name"), str) and resolved["name"]:
                merged[resolved["name"]] = resolved
    return merged, unresolved


def _check_operation_parameters(document: Any, path_name: str, path_where: str, method: str, item: dict[str, Any], operation: dict[str, Any], findings: list[dict[str, str]]) -> None:
    placeholders = set(_PLACEHOLDER.findall(path_name))
    declared, unresolved = _collect_path_parameters(document, item, operation)
    location = _child(path_where, method)
    if not unresolved:
        for name in sorted(placeholders - set(declared)):
            findings.append({
                "code": "missing_path_parameter",
                "severity": "error",
                "path": location,
                "detail": f"path placeholder {{{name}}} has no path parameter declaration",
            })
        for name in sorted(set(declared) - placeholders):
            findings.append({
                "code": "unused_path_parameter",
                "severity": "warning",
                "path": location,
                "detail": f"path parameter {name!r} is not used in the path template",
            })
    for name in sorted(declared):
        if declared[name].get("required") is not True:
            findings.append({
                "code": "path_parameter_not_required",
                "severity": "warning",
                "path": location,
                "detail": f"path parameter {name!r} should declare required: true",
            })


def _check_structure(document: Any, findings: list[dict[str, str]]) -> None:
    if not isinstance(document, dict):
        findings.append({
            "code": "invalid_root",
            "severity": "error",
            "path": "",
            "detail": "OpenAPI document root must be a JSON object",
        })
        return
    version = document.get("openapi")
    if not isinstance(version, str) or _VERSION.fullmatch(version) is None:
        findings.append({
            "code": "missing_or_invalid_openapi_version",
            "severity": "error",
            "path": "/openapi",
            "detail": "openapi must be a 3.x.y version string",
        })
    info = document.get("info")
    if not isinstance(info, dict):
        info = {}
    for field in ("title", "version"):
        value = info.get(field)
        if not isinstance(value, str) or not value.strip():
            findings.append({
                "code": f"missing_info_{field}",
                "severity": "error",
                "path": f"/info/{field}",
                "detail": f"info.{field} must be a non-empty string",
            })
    paths = document.get("paths")
    if not isinstance(paths, dict):
        findings.append({
            "code": "invalid_paths",
            "severity": "error",
            "path": "/paths",
            "detail": "paths must be a JSON object",
        })
        return
    operation_ids: dict[str, list[str]] = {}
    for path_name, item in paths.items():
        path_where = _child("/paths", path_name)
        if not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if not isinstance(method, str) or method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            operation_where = _child(path_where, method)
            operation_id = operation.get("operationId")
            if isinstance(operation_id, str) and operation_id:
                operation_ids.setdefault(operation_id, []).append(operation_where)
            responses = operation.get("responses")
            if not isinstance(responses, dict) or not responses:
                findings.append({
                    "code": "missing_responses",
                    "severity": "error",
                    "path": operation_where,
                    "detail": "operation must declare a non-empty responses object",
                })
            _check_operation_parameters(document, str(path_name), path_where, str(method), item, operation, findings)
    for operation_id, positions in sorted(operation_ids.items()):
        if len(positions) > 1:
            for where in positions:
                findings.append({
                    "code": "duplicate_operation_id",
                    "severity": "error",
                    "path": where,
                    "detail": f"operationId {operation_id!r} is duplicated ({len(positions)} occurrences)",
                })


def check_document(document: Any) -> dict[str, Any]:
    """Check one parsed OpenAPI JSON value without network or file access."""
    findings: list[dict[str, str]] = []
    stats = {"refs_total": 0, "refs_local_resolved": 0}
    _collect_refs(document, findings, stats)
    _check_structure(document, findings)
    findings.sort(key=lambda entry: (entry["path"], entry["code"], entry["severity"], entry["detail"]))
    errors = sum(entry["severity"] == "error" for entry in findings)
    warnings = sum(entry["severity"] == "warning" for entry in findings)
    return {
        "refs_total": stats["refs_total"],
        "refs_local_resolved": stats["refs_local_resolved"],
        "summary": {"total": len(findings), "errors": errors, "warnings": warnings},
        "findings": findings,
    }


def check_text(text: str) -> dict[str, Any]:
    """Parse one JSON document and return its report, raising InputError if invalid."""
    return check_document(_parse_json(text))


def _serialize(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=True, sort_keys=True, indent=2) + "\n"


def _write(stream: Any, text: str) -> None:
    binary = getattr(stream, "buffer", None)
    if binary is not None:
        binary.write(text.encode("utf-8"))
        binary.flush()
    else:
        stream.write(text)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openapi-ref", description="Offline checks for OpenAPI 3.x JSON local references and common operation issues.")
    parser.add_argument("source", nargs="?", default="-", help="OpenAPI JSON file path, or - to read stdin")
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        if args.source == "-":
            stream = sys.stdin
            buffer = getattr(stream, "buffer", None)
            raw = buffer.read() if buffer is not None else stream.read()
            text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
        else:
            text = Path(args.source).read_bytes().decode("utf-8-sig")
        report = check_text(text)
    except InputError as exc:
        _write(sys.stderr, _serialize({"error": str(exc)}))
        return 2
    except (OSError, UnicodeError):
        _write(sys.stderr, _serialize({"error": "cannot read input as UTF-8 JSON"}))
        return 2
    _write(sys.stdout, _serialize(report))
    return 1 if report["findings"] else 0


__all__ = ["HTTP_METHODS", "InputError", "check_document", "check_text", "main", "resolve_local_reference"]
