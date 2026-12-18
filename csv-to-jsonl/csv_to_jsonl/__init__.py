"""Convert UTF-8 CSV data to JSON Lines."""
from .core import CsvToJsonlError, convert_text
from .cli import main

__all__ = ["CsvToJsonlError", "convert_text", "main"]
