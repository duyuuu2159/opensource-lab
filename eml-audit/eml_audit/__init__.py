"""eml-audit: offline RFC 5322 email metadata auditing."""
from .core import (
    EmailAuditError,
    MAX_ATTACHMENT_BYTES,
    MAX_HEADER_CHARS,
    REQUIRED_HEADERS,
    __version__,
    audit_bytes,
    render_report,
)

__all__ = [
    "EmailAuditError",
    "MAX_ATTACHMENT_BYTES",
    "MAX_HEADER_CHARS",
    "REQUIRED_HEADERS",
    "__version__",
    "audit_bytes",
    "render_report",
]
