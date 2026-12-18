"""CSV structure validation utilities."""

from .checker import CsvFormatError, analyze_csv

__all__ = ["CsvFormatError", "analyze_csv"]
__version__ = "0.1.0"
