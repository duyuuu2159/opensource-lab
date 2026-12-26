"""Bounded one-dimensional packing. A proof only comes from necessary conditions
or from covering the complete search tree after safe dominance cuts.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import accumulate

from .model import Job, Part, Stock, fmt

MAX_EXACT_PIECES = 90
MAX_EXACT_STOCK_ROWS = 256
MAX_NODES = 500_000
DEFAULT_NODES = 30_000
MEMO_ENTRIES = 12_000


@dataclass
class Bar:
    stock: Stock
    parts: list[Part]
    room: int


@dataclass
class Result:
    profile: str
    status: str
    reason: str
    nodes: int
    bars: list[Bar]
    details: dict


def after(room: int, size: int, kerf: int) -> int | None:
    """Exact end needs no closing cut. Any other piece needs the full blade width."""
    if size == room:
        return 0
    remaining = room - size - kerf
    return remaining if remaining >= 0 else None


def score(bars: list[Bar], save_at: int) -> tuple[int, int, int, int]:
    """Purchase length, total stock drawn, bars handled, then irreversible waste."""
    fresh = sum(b.stock.length for b in bars if b.stock.kind == "new")
    raw = sum(b.stock.length for b in bars)
    product = sum(p.length for b in bars for p in b.parts)
    saved = sum(b.room for b in bars if b.room >= save_at)
    return fresh, raw, len(bars), raw - product - saved


def _greedy(job: Job, rows: list[Stock], pieces: list[Part], strategy: str) -> list[Bar]:
    """A few deterministic, intentionally different warm starts."""
    available = [s.qty for s in rows]
    bars: list[Bar] = []
    for part in pieces:
        choices = []
        for i, bar in enumerate(bars):
            rest = after(bar.room, part.length, job.kerf)
            if rest is not None:
                choices.append((rest, i))
        if choices:
            rest, i = max(choices) if strategy == "spread" else min(choices)
            bars[i].parts.append(part)
            bars[i].room = rest
            continue
        options = []
        for i, row in enumerate(rows):
            if not available[i]:
                continue
            rest = after(row.length - job.trim, part.length, job.kerf)
            if rest is None:
                continue
            if strategy == "long":
                key = (-rest, row.kind == "new", i)
            elif strategy == "short":
                key = (rest, row.kind == "new", i)
            else:
                key = (row.kind == "new", rest, i)
            options.append((key, i, rest))
        if not options:
            return []
        _, i, rest = min(options)
        bars.append(Bar(rows[i], [part], rest))
        available[i] -= 1
    return bars


class _Limit(Exception):
    pass


def _group(job: Job, profile: str, limit: int) -> Result:
    rows = sorted(
        [s for s in job.stock if s.profile == profile],
        key=lambda s: (s.kind == "new", s.length, s.id),
    )
    demand = [p for p in job.parts if p.profile == profile]
    pieces = sorted([p for p in demand for _ in range(p.qty)], key=lambda p: (-p.length, p.id))

    def impossible(reason: str, **details: object) -> Result:
        return Result(profile, "infeasible", reason, 0, [], details)

    if not rows:
        return impossible("missing_profile")
    usable = [max(0, s.length - job.trim) for s in rows]
    for part in demand:
        if not any(after(u, part.length, job.kerf) is not None for u in usable):
            return impossible(
                "part_does_not_fit",
                part_id=part.id,
                length=fmt(part.length),
                max_usable=fmt(max(usable)),
                kerf=fmt(job.kerf),
            )
    total = sum(u * s.qty for u, s in zip(usable, rows, strict=True))
    suffix = list(accumulate((p.length for p in reversed(pieces)), initial=0))[::-1]
    minimum = suffix[0] + max(0, len(pieces) - sum(s.qty for s in rows)) * job.kerf
    if minimum > total:
        return impossible(
            "capacity_shortfall",
            minimum_required=fmt(minimum),
            total_usable=fmt(total),
            deficit=fmt(minimum - total),
        )

    best: list[Bar] = []
    incumbent = None
    for strategy in ("reuse", "long", "short", "spread"):
        attempt = _greedy(job, rows, pieces, strategy)
        if attempt:
            value = score(attempt, job.save_at)
            if incumbent is None or value < incumbent:
                best, incumbent = attempt, value

    nodes = 0

    def limited(reason: str) -> Result:
        return Result(profile, "feasible" if best else "undecided", reason, nodes, best, {})

    if len(pieces) > MAX_EXACT_PIECES:
        return limited("piece_limit")
    if len(rows) > MAX_EXACT_STOCK_ROWS:
        return limited("stock_limit")
    if not limit:
        return limited("node_limit")

    available = [s.qty for s in rows]
    opened: list[Bar] = []
    seen: set[tuple] = set()
    pool = sum(u * s.qty for u, s in zip(usable, rows, strict=True) if s.kind == "remnant")

    def visit(depth: int, fresh: int, raw: int, space: int, remnants: int) -> None:
        nonlocal nodes, best, incumbent
        if nodes >= limit:
            raise _Limit
        nodes += 1
        if depth == len(pieces):
            value = score(opened, job.save_at)
            if incumbent is None or value < incumbent:
                incumbent = value
                best = [Bar(b.stock, b.parts.copy(), b.room) for b in opened]
            return

        # Ignore future kerfs: this can underestimate extra material, never overestimate.
        extra = max(0, suffix[depth] - space)
        floor = (
            fresh + max(0, extra - remnants),
            raw + extra,
            len(opened) + int(extra > 0),
            len(opened) * job.trim,
        )
        if incumbent is not None and floor >= incumbent:
            return

        # Stock counts fix all opening costs. At fixed depth only the multiset of
        # residual capacities matters, not the past sequence of interchangeable cuts.
        state = (depth, tuple(available), tuple(sorted(b.room for b in opened)))
        if state in seen:
            return
        if len(seen) < MEMO_ENTRIES:
            seen.add(state)

        piece = pieces[depth]
        tried_room = set()
        for bar in sorted(opened, key=lambda b: b.room):
            prior = bar.room
            if prior in tried_room:
                continue
            tried_room.add(prior)
            rest = after(prior, piece.length, job.kerf)
            if rest is not None:
                bar.parts.append(piece)
                bar.room = rest
                visit(depth + 1, fresh, raw, space - prior + rest, remnants)
                bar.room = prior
                bar.parts.pop()

        tried_rows = set()
        for i, row in enumerate(rows):
            shape = (row.kind, row.length)
            if available[i] == 0 or shape in tried_rows:
                continue
            tried_rows.add(shape)
            rest = after(usable[i], piece.length, job.kerf)
            if rest is None:
                continue
            new = row.kind == "new"
            purchase = fresh + (row.length if new else 0)
            if incumbent is not None and (purchase, raw + row.length) > incumbent[:2]:
                continue
            opened.append(Bar(row, [piece], rest))
            available[i] -= 1
            visit(
                depth + 1,
                purchase,
                raw + row.length,
                space + rest,
                remnants - (0 if new else usable[i]),
            )
            available[i] += 1
            opened.pop()

    try:
        visit(0, 0, 0, 0, pool)
    except _Limit:
        return limited("node_limit")
    if best:
        return Result(profile, "optimal", "tree_exhausted", nodes, best, {})
    return Result(profile, "infeasible", "not_packable", nodes, [], {})


def solve(job: Job, nodes: int = DEFAULT_NODES) -> list[Result]:
    """Return one result per demanded profile; a shared deterministic node budget."""
    if type(nodes) is not int or not 0 <= nodes <= MAX_NODES:
        raise ValueError(f"nodes must be an integer in 0..{MAX_NODES}")
    results = []
    for profile in sorted({p.profile for p in job.parts}):
        group = _group(job, profile, nodes)
        results.append(group)
        nodes -= group.nodes
    return results


def status(results: list[Result]) -> str:
    states = {g.status for g in results}
    return next(s for s in ("infeasible", "undecided", "feasible", "optimal") if s in states)
