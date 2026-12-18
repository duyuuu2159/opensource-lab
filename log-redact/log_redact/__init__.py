"""Read-only text and JSON secret redaction utilities."""
from .core import (
    DEFAULT_REPLACEMENT,
    RULE_NAMES,
    RuleConfigurationError,
    compile_custom_patterns,
    redact_json,
    redact_text,
)

__all__ = [
    "DEFAULT_REPLACEMENT",
    "RULE_NAMES",
    "RuleConfigurationError",
    "compile_custom_patterns",
    "redact_json",
    "redact_text",
]
