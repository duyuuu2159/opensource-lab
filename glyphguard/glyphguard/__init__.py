"""Heuristic screening for visually confusable and invisible characters."""
from .core import __version__, audit_domain, audit_url, decode_punycode_label, scan_text

__all__ = ["__version__", "audit_domain", "audit_url", "decode_punycode_label", "scan_text"]
