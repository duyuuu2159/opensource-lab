"""Audit Python project metadata without importing project code."""
from .core import AuditInputError, audit_directory, audit_project

__all__ = ["AuditInputError", "audit_directory", "audit_project"]
__version__ = "0.1.0"
