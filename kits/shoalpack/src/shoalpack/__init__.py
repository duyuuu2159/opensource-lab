"""Offline source collections from Git archives."""
from .bundle import BundleError, build, compare, snapshot, verify

__all__ = ["BundleError", "build", "compare", "snapshot", "verify"]
__version__ = "1.0.0"
