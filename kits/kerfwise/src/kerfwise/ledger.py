"""Translate placements into left-origin cut marks and an auditable inventory ledger."""

from __future__ import annotations

from collections import Counter
from itertools import count

from . import __version__
from .model import Invalid, Job, Part, Stock, fmt
from .solve import Result, status


def _row(row: Part | Stock, qty: int) -> dict:
    data = {"id": row.id, "profile": row.profile, "length": fmt(row.length), "qty": qty}
    if isinstance(row, Stock):
        data["kind"] = row.kind
    return data


def snapshot(job: Job) -> dict:
    """Embed the normalized, merged input so even a standalone folder can be checked."""
    return {
        "name": job.name,
        "unit": job.unit,
        "kerf": fmt(job.kerf),
        "trim_start": fmt(job.trim_start),
        "trim_end": fmt(job.trim_end),
        "save_at": fmt(job.save_at),
        "stock": [_row(s, s.qty) for s in job.stock],
        "parts": [_row(p, p.qty) for p in job.parts],
    }


def ledger(job: Job, results: list[Result], budget: int, lang: str) -> tuple[dict, dict]:
    if status(results) not in ("optimal", "feasible"):
        raise Invalid("cannot create cutting instructions for an incomplete job")
    used: Counter = Counter()
    bars = []
    offcuts = []
    reserved = {s.id for s in job.stock}
    next_ids = (f"R-{i:04}" for i in count(1) if f"R-{i:04}" not in reserved)
    for group in results:
        for bar in group.bars:
            row = bar.stock
            used[row.id] += 1
            pos = job.trim_start
            cuts = []
            for piece in bar.parts:
                end = pos + piece.length
                saw = end != row.length - job.trim_end
                blade = job.kerf if saw else 0
                cuts.append(
                    {
                        "part_id": piece.id,
                        "start": fmt(pos),
                        "end": fmt(end),
                        "length": fmt(piece.length),
                        "saw": saw,
                        "kerf": fmt(blade),
                    }
                )
                pos = end + blade
            keep = bar.room > 0 and bar.room >= job.save_at
            remnant = next(next_ids) if keep else None
            if keep:
                offcuts.append(
                    {
                        "id": remnant,
                        "profile": row.profile,
                        "length": fmt(bar.room),
                        "qty": 1,
                        "kind": "remnant",
                    }
                )
            bars.append(
                {
                    "id": f"B{len(bars) + 1:03}",
                    "stock_id": row.id,
                    "profile": row.profile,
                    "kind": row.kind,
                    "length": fmt(row.length),
                    "cuts": cuts,
                    "offcut_id": remnant,
                    "balance": {
                        "parts": fmt(sum(p.length for p in bar.parts)),
                        "kerf": fmt(sum(c["saw"] for c in cuts) * job.kerf),
                        "trim": fmt(job.trim),
                        "saved": fmt(bar.room if keep else 0),
                        "scrap": fmt(0 if keep else bar.room),
                    },
                }
            )
    unused = [_row(s, s.qty - used[s.id]) for s in job.stock if s.qty > used[s.id]]
    inventory = {"schema": "kerfwise.inventory/1", "unit": job.unit, "stock": unused + offcuts}
    plan = {
        "schema": "kerfwise.plan/1",
        "version": __version__,
        "name": job.name,
        "unit": job.unit,
        "lang": lang,
        "node_budget": budget,
        "status": status(results),
        "groups": [
            {"profile": g.profile, "status": g.status, "reason": g.reason, "nodes": g.nodes}
            for g in results
        ],
        "totals": reconcile(job, bars, inventory),
        "bars": bars,
    }
    return plan, inventory


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise Invalid(message)


def reconcile(job: Job, bars: list, inventory: dict) -> dict:
    """Separate arithmetic check; no calls to the solver's fit or scoring functions."""
    stock = {s.id: s for s in job.stock}
    parts = {p.id: p for p in job.parts}
    stock_left = Counter({s.id: s.qty for s in job.stock})
    demand = Counter({p.id: p.qty for p in job.parts})
    reserved = set(stock)
    returns = []
    total: Counter = Counter()
    passes = 0
    for i, bar in enumerate(bars, 1):
        tag = f"B{i:03}"
        _require(bar["id"] == tag and bool(bar["cuts"]), f"{tag}: missing bar or empty cut list")
        s = stock[bar["stock_id"]]
        stock_left[s.id] -= 1
        _require(stock_left[s.id] >= 0, f"{tag}: stock exhausted")
        _require(
            (bar["kind"], bar["profile"], bar["length"]) == (s.kind, s.profile, fmt(s.length)),
            f"{tag}: wrong stock",
        )
        occupied = job.trim_start
        product = 0
        blade = 0
        for c in bar["cuts"]:
            p = parts[c["part_id"]]
            demand[p.id] -= 1
            _require(p.profile == s.profile and demand[p.id] >= 0, f"{tag}: wrong part")
            _require(
                c["length"] == fmt(p.length)
                and c["start"] == fmt(occupied)
                and c["end"] == fmt(occupied + p.length),
                f"{tag}: incorrect marks for {p.id}",
            )
            occupied += p.length
            product += p.length
            needs_cut = occupied + job.trim_end < s.length
            amount = job.kerf if needs_cut else 0
            _require(
                c["saw"] is needs_cut and c["kerf"] == fmt(amount),
                f"{tag}: incorrect kerf for {p.id}",
            )
            passes += int(needs_cut)
            blade += amount
            occupied += amount
        tail = s.length - occupied - job.trim_end
        _require(tail >= 0, f"{tag}: cutting past the end")
        saved = tail if tail >= job.save_at else 0
        label = bar["offcut_id"]
        if saved:
            _require(
                isinstance(label, str) and label not in reserved,
                f"{tag}: duplicate or missing offcut id",
            )
            reserved.add(label)
            returns.append(_row(Stock(label, s.profile, saved, 1, "remnant"), 1))
        else:
            _require(label is None, f"{tag}: unexpected offcut")
        expected = {
            "parts": product,
            "kerf": blade,
            "trim": job.trim,
            "saved": saved,
            "scrap": tail - saved,
        }
        _require(
            bar["balance"] == {key: fmt(n) for key, n in expected.items()}
            and sum(expected.values()) == s.length,
            f"{tag}: bar does not balance",
        )
        total.update(expected)
        total[s.kind] += s.length
        total["input"] += s.length
    _require(not any(demand.values()), "missing parts")
    left = [_row(s, stock_left[s.id]) for s in job.stock if stock_left[s.id]]
    _require(
        inventory == {"schema": "kerfwise.inventory/1", "unit": job.unit, "stock": left + returns},
        "inventory mismatch",
    )
    total["waste"] = total["trim"] + total["scrap"] + total["kerf"]
    return {
        "bars": len(bars),
        "pieces": sum(p.qty for p in job.parts),
        "saw_passes": passes,
        **{
            k: fmt(total[k])
            for k in ("input", "new", "remnant", "parts", "trim", "kerf", "saved", "scrap", "waste")
        },
    }
