"""All physical dimensions are tenths of a millimetre."""

from collections import Counter
from dataclasses import dataclass
from math import ceil

from .model import Pattern, _integer

CELL = 50
PAPERS = {"a4": (2100, 2970, 40), "letter": (2159, 2794, 36)}


@dataclass(frozen=True)
class Page:
    number: int
    x: int
    y: int
    rows: tuple[str, ...]

    @property
    def width(self) -> int:
        return len(self.rows[0])

    @property
    def height(self) -> int:
        return len(self.rows)

    @property
    def name(self) -> str:
        return f"chart-{self.number:03d}.svg"

    @property
    def counts(self) -> dict[str, int]:
        counts = Counter("".join(self.rows))
        counts.pop(".", None)
        return dict(sorted(counts.items()))


@dataclass(frozen=True)
class Layout:
    paper: str
    width: int
    height: int
    tile: tuple[int, int]
    cols: int
    rows: int
    pages: tuple[Page, ...]


def paginate(pattern: Pattern, paper: str = "a4", tile: tuple[int, int] | None = None) -> Layout:
    """Split left to right, then top to bottom. Page offsets start at zero."""
    if paper not in PAPERS:
        raise ValueError("paper must be a4 or letter")
    width, height, max_rows = PAPERS[paper]
    tw, th = (30, max_rows) if tile is None else tile
    _integer(tw, "tile width", 32)
    _integer(th, "tile height", max_rows)
    cols, rows = ceil(pattern.width / tw), ceil(pattern.height / th)
    if rows * cols > 256:
        raise ValueError("more than 256 sheets; use a larger tile or smaller grid")
    pages = []
    for y in range(0, pattern.height, th):
        for x in range(0, pattern.width, tw):
            section = tuple(line[x : x + tw] for line in pattern.rows[y : y + th])
            pages.append(Page(len(pages) + 1, x, y, section))
    return Layout(paper, width, height, (tw, th), cols, rows, tuple(pages))
