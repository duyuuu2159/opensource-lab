"""pathlint: read-only portability linting for directory relative paths."""

from .core import (
    CASE_COLLISION,
    CODE_ORDER,
    COMPONENT_TOO_LONG,
    EMPTY_COMPONENT,
    INVALID_CHARACTER,
    RESERVED_DEVICE_NAME,
    TRAILING_SPACE_OR_DOT,
    Finding,
    ScanError,
    ScanReport,
    find_case_collisions,
    lint_relative_path,
    scan,
)

__version__ = "0.1.0"

__all__ = [
    "CASE_COLLISION",
    "CODE_ORDER",
    "COMPONENT_TOO_LONG",
    "EMPTY_COMPONENT",
    "Finding",
    "INVALID_CHARACTER",
    "RESERVED_DEVICE_NAME",
    "ScanError",
    "ScanReport",
    "TRAILING_SPACE_OR_DOT",
    "__version__",
    "find_case_collisions",
    "lint_relative_path",
    "scan",
]
