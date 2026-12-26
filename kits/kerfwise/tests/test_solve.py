"""An independent labelled assignment oracle checks feasibility AND lexicographic score."""

import random
import unittest
from decimal import Decimal
from itertools import product
from pathlib import Path

from kerfwise.ledger import ledger
from kerfwise.model import Job, Part, Stock, parse_job, read_json
from kerfwise.solve import MAX_NODES, after, score, solve, status

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def make(stock, parts, kerf=0, start=0, end=0, save=1, factor=1):
    return Job(
        "oracle",
        "mm",
        kerf * factor,
        start * factor,
        end * factor,
        save * factor,
        tuple(Stock(f"s{i}", "p", n * factor, 1, k) for i, (n, k) in enumerate(stock)),
        tuple(Part(f"p{i}", "p", n * factor, 1) for i, n in enumerate(parts)),
    )


def brute(job):
    """Enumerate all assignments to real, labelled bars; no search pruning or fit helper."""
    rows = [s for s in job.stock for _ in range(s.qty)]
    parts = [p.length for p in job.parts for _ in range(p.qty)]
    best = None
    for assignment in product(range(len(rows)), repeat=len(parts)):
        fresh = raw = opened = kept = 0
        for i, row in enumerate(rows):
            lengths = [n for b, n in zip(assignment, parts, strict=True) if b == i]
            if not lengths:
                continue
            # Independent formula: k between every pair, then zero or a full closing pass.
            gap = row.length - job.trim - sum(lengths) - job.kerf * (len(lengths) - 1)
            if gap < 0 or 0 < gap < job.kerf:
                break
            tail = max(0, gap - job.kerf)
            if tail >= job.save_at:
                kept += tail
            raw += row.length
            fresh += row.length if row.kind == "new" else 0
            opened += 1
        else:
            value = (fresh, raw, opened, raw - sum(parts) - kept)
            best = min(value, best) if best else value
    return best


class Optimizer(unittest.TestCase):
    def test_independent_exhaustive_oracle(self):
        rng = random.Random(601204)
        feasible = impossible = 0
        for case in range(350):
            rows = [
                (rng.randint(4, 21), rng.choice(["new", "remnant"]))
                for _ in range(rng.randint(1, 4))
            ]
            # Include repeated shapes, zero kerfs, exact endpoints, partial blades and both trims.
            job = make(
                rows,
                [rng.randint(1, 11) for _ in range(rng.randint(1, 6))],
                rng.randint(0, 3),
                rng.randint(0, 2),
                rng.randint(0, 2),
                rng.randint(0, 6),
                rng.choice((1, 100, 100001, 1000000)),
            )
            expected = brute(job)
            result = solve(job)
            with self.subTest(case=case, job=job):
                if expected is None:
                    impossible += 1
                    self.assertEqual(status(result), "infeasible")
                else:
                    feasible += 1
                    self.assertEqual(status(result), "optimal")
                    self.assertEqual(score(result[0].bars, job.save_at), expected)
                    report, _ = ledger(job, result, 30000, "en")
                    for b in report["bars"]:
                        self.assertEqual(
                            sum(map(Decimal, b["balance"].values())), Decimal(b["length"])
                        )
        self.assertGreater(feasible, 60)
        self.assertGreater(impossible, 60)

    def test_end_model(self):
        self.assertEqual(after(25, 25, 2), 0)
        self.assertIsNone(after(25, 24, 2))
        self.assertEqual(after(25, 23, 2), 0)
        self.assertEqual(after(25, 20, 2), 3)
        self.assertEqual(after(25, 24, 0), 1)

    def test_exact_end_between_pieces(self):
        job = make([(100, "new")], [60, 32], 2, 3, 3)
        report, _ = ledger(job, solve(job), 30000, "en")
        self.assertEqual(report["totals"]["saw_passes"], 1)
        cuts = report["bars"][0]["cuts"]
        self.assertEqual([c["saw"] for c in cuts], [True, False])
        self.assertEqual(cuts[1]["start"], "0.000065")

    def test_fully_spent_blade(self):
        job = make([(25, "new")], [23], 2)
        report, inventory = ledger(job, solve(job), 30000, "en")
        self.assertEqual(report["totals"]["saw_passes"], 1)
        self.assertEqual(inventory["stock"], [])

    def test_prioritizes_remnants_over_smaller_new_stock(self):
        job = make([(20, "new"), (27, "remnant")], [19])
        result = solve(job)
        self.assertEqual(result[0].bars[0].stock.kind, "remnant")
        self.assertEqual(score(result[0].bars, job.save_at), (0, 27, 1, 0))

    def test_priority_length_then_bars(self):
        for length, wanted in ((20, 1), (21, 2)):
            job = make([(10, "new"), (10, "new"), (length, "new")], [10, 10])
            self.assertEqual(len(solve(job)[0].bars), wanted)

    def test_fourth_tie_break_concentrates_tails(self):
        job = make([(10, "new"), (10, "new")], [6, 6, 2, 2], save=3)
        self.assertEqual(score(solve(job)[0].bars, job.save_at), (20, 20, 2, 0))

    def test_combinatorial_impossibility(self):
        job = make([(10, "new")] * 2, [6] * 3)
        self.assertEqual(solve(job)[0].reason, "not_packable")
        self.assertEqual(solve(job, 0)[0].status, "undecided")

    def test_insufficient_capacity(self):
        job = make([(10, "new")], [5, 5], 1)
        result = solve(job)[0]
        self.assertEqual(result.reason, "capacity_shortfall")
        self.assertEqual(result.details["deficit"], "0.000001")

    def test_missing_profile(self):
        job = make([], [5])
        self.assertEqual(solve(job)[0].reason, "missing_profile")

    def test_trim_closes_bar(self):
        job = make([(10, "new")], [1], 1, 4, 7)
        self.assertEqual(solve(job)[0].reason, "part_does_not_fit")

    def test_budget_does_not_claim_proof(self):
        job = parse_job(read_json(EXAMPLES / "gallery.json"))
        for limit in (0, 1, 3):
            result = solve(job, limit)
            self.assertEqual(status(result), "feasible")
            self.assertLessEqual(sum(g.nodes for g in result), limit)
        self.assertEqual(status(solve(job)), "optimal")

    def test_invalid_budget(self):
        for n in (-1, True, 1.2, MAX_NODES + 1):
            with self.assertRaises(ValueError):
                solve(make([], [1]), n)

    def test_search_rescues_all_four_greedy_runs(self):
        job = parse_job(read_json(EXAMPLES / "search.json"))
        self.assertEqual(status(solve(job, 0)), "undecided")
        exact = solve(job)
        self.assertEqual(status(exact), "optimal")
        self.assertEqual(score(exact[0].bars, job.save_at)[3], 0)

    def test_many_remnant_rows_still_produce_a_plan(self):
        job = make([(150 + i, "remnant") for i in range(300)], [100])
        result = solve(job)[0]
        self.assertEqual((result.status, result.reason), ("feasible", "stock_limit"))
        self.assertEqual(result.bars[0].stock.length, 150)

    def test_large_group_is_heuristic(self):
        job = make([(200, "new")], [1] * 91)
        result = solve(job)[0]
        self.assertEqual(
            (result.status, result.reason, result.nodes), ("feasible", "piece_limit", 0)
        )
