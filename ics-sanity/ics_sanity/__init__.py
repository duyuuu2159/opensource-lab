"""ics-sanity: offline iCalendar structure checks."""
from .core import DEFAULT_MAX_LINE_OCTETS, check_ics, report_json, __version__

__all__ = ["DEFAULT_MAX_LINE_OCTETS", "check_ics", "report_json", "__version__"]
