"""Static HTML checks built on :class:`html.parser.HTMLParser`.

The checker deliberately stays small and deterministic: explicit start/end
tag pairing, duplicate ids and attributes, and a handful of basic
accessibility and link-hygiene rules.  README.md is the source of truth for
the exact rule semantics and the report schema.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "CHECK_CODES",
    "VOID_ELEMENTS",
    "HTMLSanityChecker",
    "check_html",
    "check_sources",
]

#: HTML elements that never take an end tag.
VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)

#: Every finding code this package emits, in alphabetical order.
CHECK_CODES = (
    "duplicate_attribute",
    "duplicate_id",
    "empty_href",
    "heading_skip",
    "html_missing_lang",
    "img_missing_alt",
    "javascript_href",
    "mismatched_tag",
    "placeholder_href",
    "unclosed_tag",
)

HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
LINK_TAGS = frozenset({"a", "area"})

# ASCII C0 controls, space and DEL are trimmed from both edges of an href.
_EDGE_CHARS = "".join(chr(code) for code in range(0x21)) + "\x7f"
# Browsers remove tabs and newlines anywhere in a URL before parsing its scheme.
_TAB_OR_NEWLINE = re.compile(r"[\t\n\r]")


@dataclass(frozen=True)
class _OpenTag:
    """An explicitly opened, non-void element waiting for its end tag."""

    tag: str
    line: int
    column: int


def _finding_sort_key(finding: Dict[str, Any]) -> Tuple[Any, ...]:
    """Return one total, JSON-independent ordering for findings."""
    value = finding.get("value")
    return (
        finding["line"],
        finding["column"],
        finding["code"],
        finding.get("tag", ""),
        finding.get("attribute", ""),
        "" if value is None else str(value),
        finding.get("expected") or "",
        finding["message"],
    )


def _summarize(findings: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Count findings by severity and by code."""
    counts = Counter(finding["code"] for finding in findings)
    return {
        "total": len(findings),
        "errors": sum(1 for finding in findings if finding["severity"] == "error"),
        "warnings": sum(1 for finding in findings if finding["severity"] == "warning"),
        "by_code": {code: counts[code] for code in sorted(counts)},
    }


class HTMLSanityChecker(HTMLParser):
    """Collect findings while :class:`HTMLParser` walks one document.

    Feed the document with :meth:`feed`, then call :meth:`close`.  The sorted
    list of raw findings (without the ``file`` key) is available from the
    :attr:`findings` property.  ``handle_data`` is intentionally inherited:
    :class:`HTMLParser` already keeps script/style contents in raw CDATA mode,
    so markup-looking text inside them never reaches the tag handlers.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: List[_OpenTag] = []
        self._findings: List[Dict[str, Any]] = []
        self._first_id_position: Dict[str, Tuple[int, int]] = {}
        self._previous_heading: Optional[int] = None

    @property
    def findings(self) -> List[Dict[str, Any]]:
        """Return findings in stable order (line, column, code, detail)."""
        return [dict(item) for item in sorted(self._findings, key=_finding_sort_key)]

    def _position(self) -> Tuple[int, int]:
        """Return the current parser position as 1-based (line, column)."""
        line, offset = self.getpos()
        return line, offset + 1

    def _add(
        self,
        code: str,
        severity: str,
        message: str,
        position: Tuple[int, int],
        *,
        tag: Optional[str] = None,
        attribute: Optional[str] = None,
        value: Optional[str] = None,
        expected: Optional[str] = None,
    ) -> None:
        finding: Dict[str, Any] = {
            "code": code,
            "severity": severity,
            "message": message,
            "line": position[0],
            "column": position[1],
        }
        if tag is not None:
            finding["tag"] = tag
        if attribute is not None:
            finding["attribute"] = attribute
        if value is not None:
            finding["value"] = value
        if expected is not None:
            finding["expected"] = expected
        self._findings.append(finding)

    def _effective_attributes(
        self,
        tag: str,
        attrs: Sequence[Tuple[str, Optional[str]]],
        position: Tuple[int, int],
    ) -> Dict[str, Optional[str]]:
        """Report duplicates and keep the first occurrence, as browsers do."""
        effective: Dict[str, Optional[str]] = {}
        for raw_name, raw_value in attrs:
            name = raw_name.lower()
            if name in effective:
                self._add(
                    "duplicate_attribute",
                    "error",
                    "Attribute '{0}' appears more than once on <{1}>.".format(name, tag),
                    position,
                    tag=tag,
                    attribute=name,
                    value=raw_value,
                )
                continue
            effective[name] = raw_value
        return effective

    def _check_headings(self, tag: str, position: Tuple[int, int]) -> None:
        level = int(tag[1])
        previous = self._previous_heading
        if previous is not None and level > previous + 1:
            self._add(
                "heading_skip",
                "warning",
                "Heading level jumps from <h{0}> to <{1}>; after <h{0}> the "
                "next level should be at most <h{2}>.".format(previous, tag, previous + 1),
                position,
                tag=tag,
            )
        self._previous_heading = level

    def _check_link(self, tag: str, attrs: Dict[str, Optional[str]], position: Tuple[int, int]) -> None:
        if tag not in LINK_TAGS or "href" not in attrs:
            return
        raw_href = attrs["href"]
        href = "" if raw_href is None else raw_href
        trimmed = href.strip().strip(_EDGE_CHARS).strip()
        probe = _TAB_OR_NEWLINE.sub("", trimmed)
        if not trimmed:
            self._add(
                "empty_href",
                "error",
                "Link has an empty href attribute.",
                position,
                tag=tag,
                attribute="href",
                value=href,
            )
        elif probe.lower().startswith("javascript:"):
            self._add(
                "javascript_href",
                "error",
                "Link uses a javascript: URL in href.",
                position,
                tag=tag,
                attribute="href",
                value=href,
            )
        elif trimmed == "#":
            self._add(
                "placeholder_href",
                "error",
                "Link uses placeholder href='#'.",
                position,
                tag=tag,
                attribute="href",
                value=href,
            )

    def _check_start(self, tag: str, attrs: Dict[str, Optional[str]], position: Tuple[int, int]) -> None:
        if tag == "img" and "alt" not in attrs:
            self._add(
                "img_missing_alt",
                "error",
                "The <img> element is missing an alt attribute.",
                position,
                tag="img",
                attribute="alt",
            )

        if tag == "html":
            if "lang" not in attrs:
                self._add(
                    "html_missing_lang",
                    "error",
                    "The <html> element is missing a lang attribute.",
                    position,
                    tag="html",
                    attribute="lang",
                )
            elif not (attrs["lang"] or "").strip():
                self._add(
                    "html_missing_lang",
                    "error",
                    "The <html> element has an empty lang attribute.",
                    position,
                    tag="html",
                    attribute="lang",
                    value=attrs["lang"],
                )

        if tag in HEADING_TAGS:
            self._check_headings(tag, position)

        self._check_link(tag, attrs, position)

        # Duplicate ids apply to every element, including <img> and headings.
        if "id" in attrs:
            identifier = attrs["id"] or ""
            first = self._first_id_position.get(identifier)
            if first is None:
                self._first_id_position[identifier] = position
            else:
                self._add(
                    "duplicate_id",
                    "error",
                    "Duplicate id '{0}' (first used at {1}:{2}).".format(identifier, first[0], first[1]),
                    position,
                    tag=tag,
                    attribute="id",
                    value=identifier,
                )

    def _start_element(
        self,
        tag: str,
        attrs: Sequence[Tuple[str, Optional[str]]],
        *,
        self_closing: bool,
    ) -> None:
        normalized = tag.lower()
        position = self._position()
        effective = self._effective_attributes(normalized, attrs, position)
        self._check_start(normalized, effective, position)
        if not self_closing and normalized not in VOID_ELEMENTS:
            self._stack.append(_OpenTag(normalized, position[0], position[1]))

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._start_element(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        # XML-style self-closing syntax counts as an explicit close here.
        self._start_element(tag, attrs, self_closing=True)

    def handle_endtag(self, tag: str) -> None:
        normalized = tag.lower()
        if normalized in VOID_ELEMENTS:
            return
        position = self._position()
        if not self._stack:
            self._add(
                "mismatched_tag",
                "error",
                "Closing tag </{0}> has no matching opening tag.".format(normalized),
                position,
                tag=normalized,
            )
            return
        top = self._stack[-1]
        if top.tag == normalized:
            self._stack.pop()
            return
        match_index: Optional[int] = None
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index].tag == normalized:
                match_index = index
                break
        if match_index is None:
            self._add(
                "mismatched_tag",
                "error",
                "Closing tag </{0}> does not match the currently open <{1}>.".format(normalized, top.tag),
                position,
                tag=normalized,
                expected=top.tag,
            )
            return
        # The matching open tag exists deeper in the stack.  Report the
        # premature close and every intervening open tag, then recover.
        self._add(
            "mismatched_tag",
            "error",
            "Closing tag </{0}> appears while <{1}> is still open.".format(normalized, top.tag),
            position,
            tag=normalized,
            expected=top.tag,
        )
        for unclosed in reversed(self._stack[match_index + 1:]):
            self._add(
                "unclosed_tag",
                "error",
                "Opening tag <{0}> is not closed before </{1}>.".format(unclosed.tag, normalized),
                (unclosed.line, unclosed.column),
                tag=unclosed.tag,
            )
        del self._stack[match_index:]

    def close(self) -> None:
        super().close()
        while self._stack:
            opened = self._stack.pop()
            self._add(
                "unclosed_tag",
                "error",
                "Opening tag <{0}> is not closed.".format(opened.tag),
                (opened.line, opened.column),
                tag=opened.tag,
            )


def check_html(source: str, filename: str = "<string>") -> Dict[str, Any]:
    """Check one HTML string and return a JSON-serialisable report."""
    if not isinstance(source, str):
        raise TypeError("source must be a str")
    checker = HTMLSanityChecker()
    checker.feed(source)
    checker.close()
    findings = [{"file": filename, **finding} for finding in checker.findings]
    return {"findings": findings, "summary": _summarize(findings)}


def check_sources(sources: Iterable[Tuple[str, str]]) -> Dict[str, Any]:
    """Check ``(label, source)`` pairs and aggregate them into one report.

    Findings stay grouped in input order; inside each document they follow
    the stable line/column/code ordering.  Summary counts cover every input.
    """
    findings: List[Dict[str, Any]] = []
    for filename, source in sources:
        findings.extend(check_html(source, filename)["findings"])
    return {"findings": findings, "summary": _summarize(findings)}
