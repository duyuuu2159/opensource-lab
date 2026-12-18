"""Parse Markdown ATX headings and build stable GitHub-style anchors."""
from html import unescape
import re

START_MARKER = "<!-- toc:start -->"
END_MARKER = "<!-- toc:end -->"
_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|[ \t]*)$")
_HTML_TAG = re.compile(r"<[^>]*>")
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_INLINE_CODE = re.compile(r"`+(.+?)`+")
_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>])")


def _plain_title(value):
    value = re.sub(r"[ \t]+#+[ \t]*$", "", value).strip()
    value = _LINK.sub(r"\1", value)
    value = _INLINE_CODE.sub(r"\1", value)
    value = _HTML_TAG.sub("", value)
    value = _ESCAPE.sub(r"\1", value)
    value = re.sub(r"[*_~]+", "", value)
    return unescape(value).strip()


def slugify(title):
    output = []
    for char in unescape(title).casefold():
        if char.isspace():
            if output and output[-1] != "-":
                output.append("-")
        elif char.isalnum() or char in "-_":
            output.append(char)
    return "".join(output).strip("-")


def extract_headings(markdown):
    """Return heading records with duplicate-safe anchors, skipping fenced code."""
    headings = []
    used = set()
    counts = {}
    fence_char = None
    fence_size = 0
    for line in markdown.splitlines():
        if fence_char is not None:
            close = re.match(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_size},}}[ \t]*$", line)
            if close:
                fence_char = None
            continue
        opener = _FENCE_OPEN.match(line)
        if opener:
            run = opener.group(1)
            fence_char, fence_size = run[0], len(run)
            continue
        match = _ATX.match(line)
        if not match:
            continue
        level = len(match.group(1))
        title = _plain_title(match.group(2) or "")
        base = slugify(title)
        ordinal = counts.get(base, 0)
        slug = base if ordinal == 0 else f"{base}-{ordinal}"
        while slug in used:
            ordinal += 1
            slug = f"{base}-{ordinal}"
        counts[base] = ordinal + 1
        used.add(slug)
        headings.append({"level": level, "title": title, "slug": slug})
    return headings


def render_toc(markdown):
    """Render a nested Markdown list, or an empty string when no headings exist."""
    headings = extract_headings(markdown)
    if not headings:
        return ""
    minimum = min(item["level"] for item in headings)
    return "\n".join("  " * (item["level"] - minimum) + f"- [{item['title']}](#{item['slug']})" for item in headings)


def update_document(markdown):
    """Replace one marker pair, or append one when no pair exists."""
    starts = [match.start() for match in re.finditer(re.escape(START_MARKER), markdown)]
    ends = [match.start() for match in re.finditer(re.escape(END_MARKER), markdown)]
    if not starts and not ends:
        block = START_MARKER + "\n" + render_toc(markdown) + "\n" + END_MARKER
        return markdown.rstrip() + "\n\n" + block + "\n"
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError("document must contain exactly one correctly ordered TOC marker pair")
    before = markdown[:starts[0] + len(START_MARKER)]
    after = markdown[ends[0]:]
    return before + "\n" + render_toc(markdown) + "\n" + after
