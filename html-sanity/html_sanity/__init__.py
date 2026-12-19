"""html-sanity: dependency-free static sanity checks for HTML documents."""

from .core import (
    CHECK_CODES,
    VOID_ELEMENTS,
    HTMLSanityChecker,
    check_html,
    check_sources,
)

__version__ = "0.1.0"

__all__ = [
    "CHECK_CODES",
    "VOID_ELEMENTS",
    "HTMLSanityChecker",
    "__version__",
    "check_html",
    "check_sources",
]
