"""Core secret detection and redaction routines."""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

DEFAULT_REPLACEMENT = "[REDACTED]"
RULE_NAMES = ("pem", "github", "aws", "slack", "jwt", "key-value")

_PATTERNS = {
    "github": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    "aws": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "slack": re.compile(r"\bxox(?:b|p|a|r|s)-[A-Za-z0-9-]{10,}\b"),
    "jwt": re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\b"),
}
_PEM = re.compile(r"-----BEGIN ([A-Z0-9 ]*PRIVATE KEY)-----(?:\r?\n)[\s\S]*?-----END \1-----", re.IGNORECASE)
_KEY_VALUE = re.compile(r"""(?im)(?P<key>["']?[A-Za-z_][A-Za-z0-9_.-]*["']?)(?P<sep>\s*[:=]\s*)(?P<value>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\r\n,;]+)""")
_SENSITIVE_SUFFIXES = (
    "password", "passwd", "pwd", "secret", "token", "apikey",
    "authorization", "accesskey", "clientsecret", "privatekey",
)
_CUSTOM_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")


class RuleConfigurationError(ValueError):
    """Raised when custom redaction rules are malformed."""


def is_sensitive_key(key: object) -> bool:
    if not isinstance(key, str):
        return False
    compact = re.sub(r"[^a-z0-9]", "", key.casefold())
    return any(compact.endswith(suffix) for suffix in _SENSITIVE_SUFFIXES)


def compile_custom_patterns(specifications: Iterable[str]) -> list[tuple[str, re.Pattern[str]]]:
    """Compile repeatable NAME=REGEX rules, rejecting empty-match patterns."""
    compiled: list[tuple[str, re.Pattern[str]]] = []
    seen: set[str] = set()
    for specification in specifications:
        name, separator, expression = specification.partition("=")
        folded_name = name.casefold()
        if not separator or not _CUSTOM_NAME.fullmatch(name) or not expression or folded_name in seen:
            raise RuleConfigurationError("custom rules must use unique NAME=REGEX values")
        try:
            pattern = re.compile(expression)
        except re.error:
            raise RuleConfigurationError("custom rule contains an invalid regular expression") from None
        for sample in ("", "x", "sample text"):
            match = pattern.search(sample)
            if match is not None and match.start() == match.end():
                raise RuleConfigurationError("custom rules must not match empty text")
        compiled.append((name, pattern))
        seen.add(folded_name)
    return compiled


def _replace_credential_value(match: re.Match[str], replacement: str) -> str:
    value = match.group("value")
    trimmed = value.rstrip()
    trailing = value[len(trimmed):]
    if len(trimmed) >= 2 and trimmed[0] in ("'", '"') and trimmed[-1] == trimmed[0]:
        masked = trimmed[0] + replacement + trimmed[-1]
    else:
        masked = replacement
    return match.group("key") + match.group("sep") + masked + trailing


def redact_text(text: str, *, disabled_rules: Iterable[str] = (), custom_patterns: Iterable[tuple[str, re.Pattern[str]]] = (), replacement: str = DEFAULT_REPLACEMENT) -> str:
    """Redact recognized secrets from text without exposing match contents."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if not replacement:
        raise ValueError("replacement must not be empty")
    disabled = {name.casefold() for name in disabled_rules}
    if disabled.difference(RULE_NAMES):
        raise RuleConfigurationError("unknown built-in rule")
    result = text
    if "pem" not in disabled:
        result = _PEM.sub(lambda _match: replacement, result)
    for name in ("github", "aws", "slack", "jwt"):
        if name not in disabled:
            result = _PATTERNS[name].sub(lambda _match: replacement, result)
    if "key-value" not in disabled:
        def mask_value(match: re.Match[str]) -> str:
            if not is_sensitive_key(match.group("key")):
                return match.group(0)
            return _replace_credential_value(match, replacement)
        result = _KEY_VALUE.sub(mask_value, result)
    for _name, pattern in custom_patterns:
        result = pattern.sub(lambda _match: replacement, result)
    return result


def redact_json(value: Any, *, disabled_rules: Iterable[str] = (), custom_patterns: Iterable[tuple[str, re.Pattern[str]]] = (), replacement: str = DEFAULT_REPLACEMENT) -> Any:
    """Redact JSON leaf strings and values under sensitive property names."""
    disabled = {name.casefold() for name in disabled_rules}
    custom = tuple(custom_patterns)
    def visit(node: Any) -> Any:
        if isinstance(node, dict):
            cleaned = {}
            for key, child in node.items():
                if "key-value" not in disabled and is_sensitive_key(key):
                    cleaned[key] = replacement
                else:
                    cleaned[key] = visit(child)
            return cleaned
        if isinstance(node, list):
            return [visit(child) for child in node]
        if isinstance(node, str):
            return redact_text(node, disabled_rules=disabled, custom_patterns=custom, replacement=replacement)
        return node
    return visit(value)
