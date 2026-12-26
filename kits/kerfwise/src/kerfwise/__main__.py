"""Command-line interface. An output folder is created only for a complete plan."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .ledger import ledger, reconcile, snapshot
from .model import Invalid, Job, dump, parse_job, read_json
from .render import Sheet
from .solve import DEFAULT_NODES, MAX_NODES, Result, solve, status

EXIT = {"optimal": 0, "feasible": 0, "infeasible": 3, "undecided": 4}


def bundle(job: Job, results: list[Result], nodes: int, lang: str) -> tuple[dict, dict[str, bytes]]:
    plan, inventory = ledger(job, results, nodes, lang)
    sheet = Sheet(job, plan)
    files = {
        "job.json": dump(snapshot(job)),
        "plan.json": dump(plan),
        "inventory.json": dump(inventory),
        "atlas.svg": sheet.svg(),
        "sheet.html": sheet.html(),
    }
    return plan, {name: text.encode("utf-8") for name, text in files.items()}


def _record(path: Path, files: dict[str, bytes]) -> None:
    # Own a fresh directory. Never replace an existing job or inventory.
    path.mkdir(parents=True, exist_ok=False)
    written = []
    try:
        for name, data in files.items():
            target = path / name
            with target.open("xb") as f:
                written.append(target)
                f.write(data)
    except OSError:
        for target in written:
            target.unlink(missing_ok=True)
        path.rmdir()
        raise


def _source(args) -> Job:
    if args.inventory is None:
        return parse_job(read_json(args.job))
    inventory = read_json(args.inventory)
    if not isinstance(inventory, dict):
        raise Invalid("inventory: expected an object")
    return parse_job(read_json(args.job), inventory)


def _plan(args) -> int:
    if args.out.exists():
        raise Invalid(f"{args.out}: choose a new output directory")
    job = _source(args)
    results = solve(job, args.nodes)
    result = status(results)
    summary = {
        "status": result,
        "unit": job.unit,
        "groups": [
            dict(profile=g.profile, status=g.status, reason=g.reason, nodes=g.nodes, **g.details)
            for g in results
        ],
    }
    if not EXIT[result]:
        plan, files = bundle(job, results, args.nodes, args.lang)
        _record(args.out, files)
        summary.update(totals=plan["totals"], folder=str(args.out))
    if args.json:
        print(dump(summary), end="")
    else:
        out = sys.stderr if EXIT[result] else sys.stdout
        print(f"{job.name}: {result} [{job.unit}]", file=out)
        for g in results:
            detail = " ".join(f"{k}={v}" for k, v in g.details.items())
            line = f"  {g.profile}: {g.status} / {g.reason} / nodes={g.nodes} {detail}"
            print(line.rstrip(), file=out)
        if EXIT[result]:
            print("No cutting instructions written.", file=out)
        else:
            t = summary["totals"]
            print(
                f"{t['bars']} bars / {t['pieces']} parts / new={t['new']} "
                f"/ saved={t['saved']} / waste={t['waste']}"
            )
            print(args.out / "sheet.html")
    return EXIT[result]


def _check(args) -> int:
    folder = args.folder
    if args.inventory and not args.job:
        raise Invalid("--inventory requires --job when checking an external source")
    job = _source(args) if args.job else parse_job(read_json(folder / "job.json"))
    plan = read_json(folder / "plan.json")
    inventory = read_json(folder / "inventory.json")
    if plan["version"] != __version__ or plan["lang"] not in ("en", "zh"):
        raise Invalid("version or language mismatch; use the original Kerfwise version")
    if reconcile(job, plan["bars"], inventory) != plan["totals"]:
        raise Invalid("totals mismatch")
    budget = plan["node_budget"]
    results = solve(job, budget)
    _, regenerated = bundle(job, results, budget, plan["lang"])
    for name, data in regenerated.items():
        with (folder / name).open("rb") as f:
            if f.read(len(data) + 1) != data:
                raise Invalid(f"{name}: differs from deterministic replay")
    t = plan["totals"]
    print(
        f"OK: {t['bars']} bars, {t['pieces']} parts; balances, inventory and "
        f"{len(regenerated)} files match replay ({plan['status']})."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kerfwise", description=__doc__)
    parser.add_argument("--version", action="version", version=f"kerfwise {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("plan", help="plan a complete job and write a new folder")
    p.add_argument("job", type=Path, help="UTF-8 JSON job")
    p.add_argument(
        "-o", "--out", required=True, type=Path, help="new directory (never overwritten)"
    )
    p.add_argument("--lang", choices=("en", "zh"), default="en", help="print sheet language")
    p.add_argument(
        "--nodes", type=int, default=DEFAULT_NODES, help=f"total search budget 0..{MAX_NODES}"
    )
    p.add_argument("--json", action="store_true", help="machine-readable summary")
    c = commands.add_parser("check", help="balance inventory and replay a plan bundle")
    c.add_argument("folder", type=Path)
    c.add_argument("--job", type=Path, help="also compare the original job")
    for cmd in (p, c):
        cmd.add_argument("--inventory", type=Path, help="additional inventory.json")
    args = parser.parse_args(argv)
    if args.command == "check":
        try:
            return _check(args)
        except (ValueError, OSError, KeyError, TypeError, IndexError, RecursionError) as e:
            print(f"check failed: {e}", file=sys.stderr)
            return 5
    try:
        return _plan(args)
    except (OSError, ValueError) as e:
        print(f"kerfwise: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
