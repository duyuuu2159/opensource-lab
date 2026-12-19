"""Offline OpenAPI 3.x JSON local-reference checker."""
from .core import InputError, check_document, check_text, main, resolve_local_reference

__version__ = "0.1.0"
__all__ = ["InputError", "check_document", "check_text", "main", "resolve_local_reference", "__version__"]
