"""urlcanon: offline URL canonicalization and privacy cleanup."""

from .core import (
    DEFAULT_PORTS,
    DEFAULT_TRACKING_PARAMS,
    RESULT_FIELDS,
    InvalidURLError,
    canonicalize_url,
    normalize_url,
    normalize_urls,
    result_to_json,
)

__version__ = "1.0.0"

__all__ = [
    "DEFAULT_PORTS",
    "DEFAULT_TRACKING_PARAMS",
    "RESULT_FIELDS",
    "InvalidURLError",
    "canonicalize_url",
    "normalize_url",
    "normalize_urls",
    "result_to_json",
    "__version__",
]
