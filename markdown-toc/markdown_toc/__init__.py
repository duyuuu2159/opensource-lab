"""Generate a table of contents from Markdown ATX headings."""
from .core import extract_headings, render_toc, update_document
__all__ = ["extract_headings", "render_toc", "update_document"]
