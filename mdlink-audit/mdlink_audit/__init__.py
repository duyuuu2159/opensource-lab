"""Local Markdown link auditing."""

from .core import BrokenLink, audit_path

__all__ = ["BrokenLink", "audit_path"]
__version__ = "0.1.0"
