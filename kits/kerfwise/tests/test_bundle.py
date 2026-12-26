import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from pathlib import Path

from kerfwise.__main__ import bundle, main
from kerfwise.ledger import ledger, reconcile
from kerfwise.model import Invalid, dump, parse_job, read_json
from kerfwise.solve import solve

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base / "demo"
        self.order = EXAMPLES / "gallery.json"

    def cli(self, *args, expected=0):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(map(str, args)))
        self.assertEqual(code, expected, (args, stdout.getvalue(), stderr.getvalue()))
        return stdout.getvalue(), stderr.getvalue()

    def example(self):
        self.cli("plan", self.order, "-o", self.out)
        return read_json(self.out / "plan.json")

    def test_gallery_end_to_end(self):
        out, err = self.cli("plan", self.order, "-o", self.out, "--json")
        self.assertFalse(err)
        summary = json.loads(out)
        self.assertEqual(summary["status"], "optimal")
        self.assertEqual(summary["totals"]["saved"], "592.2")
        self.assertEqual(summary["totals"]["waste"], "538.3")
        self.assertEqual(summary["totals"]["pieces"], 12)
        self.assertEqual(summary["totals"]["bars"], 5)
        out, _ = self.cli("check", self.out, "--job", self.order)
        self.assertIn("5 files match replay", out)

    def test_deterministic_bytes(self):
        self.example()
        other = self.base / "second"
        self.cli("plan", self.order, "-o", other)
        for file in self.out.iterdir():
            self.assertEqual(file.read_bytes(), (other / file.name).read_bytes())

    def test_no_overwrite(self):
        self.out.mkdir()
        sentinel = self.out / "important.txt"
        sentinel.write_bytes(b"leave me")
        self.cli("plan", self.order, "-o", self.out, expected=2)
        self.assertEqual(sentinel.read_bytes(), b"leave me")
        self.assertEqual(list(self.out.iterdir()), [sentinel])

    def test_next_job_uses_retained_inventory(self):
        self.example()
        next_order = EXAMPLES / "gallery-next.json"
        inv = self.out / "inventory.json"
        next_folder = self.base / "next"
        self.cli("plan", next_order, "--inventory", inv, "-o", next_folder)
        report = read_json(next_folder / "plan.json")
        self.assertEqual(report["totals"]["new"], "0")
        self.assertEqual(report["totals"]["saved"], "108.4")
        self.assertEqual(report["bars"][0]["stock_id"], "R-0001")
        self.assertEqual(report["bars"][0]["offcut_id"], "R-0003")
        self.cli("check", next_folder)
        self.cli("check", next_folder, "--job", next_order, "--inventory", inv)
        self.cli("check", next_folder, "--inventory", inv, expected=5)

    def test_chinese_output(self):
        self.cli("plan", EXAMPLES / "工坊.json", "-o", self.out, "--lang", "zh")
        self.cli("check", self.out)
        html = (self.out / "sheet.html").read_text("utf-8")
        self.assertIn("切料工单", html)
        self.assertIn("已证最优", html)
        self.assertEqual(html.count('type="checkbox"'), 7)
        self.assertNotIn("<script", html)

    def test_feasible_label(self):
        self.cli("plan", self.order, "-o", self.out, "--nodes", 0)
        self.cli("check", self.out)
        for name in ("atlas.svg", "sheet.html"):
            self.assertIn("not proven optimal", (self.out / name).read_text("utf-8"))

    def test_diagnostics_no_partial_plans(self):
        for name, expected, reason in (
            ("search", 4, "node_limit"),
            ("no-fit", 3, "part_does_not_fit"),
        ):
            out, _ = self.cli(
                "plan",
                EXAMPLES / f"{name}.json",
                "-o",
                self.out,
                "--nodes",
                0,
                "--json",
                expected=expected,
            )
            report = json.loads(out)
            self.assertEqual(report["groups"][0]["reason"], reason)
            self.assertFalse(self.out.exists())

    def test_one_unavailable_profile_blocks_whole_job(self):
        data = read_json(self.order)
        data["parts"][0]["profile"] = "No matching stock"
        source = self.base / "broken.json"
        source.write_text(dump(data), encoding="utf-8")
        _, err = self.cli("plan", source, "-o", self.out, expected=3)
        self.assertIn("missing_profile", err)
        self.assertFalse(self.out.exists())

    def test_source_integrity(self):
        self.example()
        self.cli("check", self.out, "--job", EXAMPLES / "工坊.json", expected=5)
        self.cli("check", self.out / "missing", expected=5)

    def test_invalid_limits_or_missing_file(self):
        self.cli("plan", self.order, "-o", self.out, "--nodes", "-1", expected=2)
        self.cli("plan", self.base / "unknown", "-o", self.out, expected=2)
        self.assertFalse(self.out.exists())

    def test_corruption_detected_in_every_artifact(self):
        self.example()
        for file in self.out.iterdir():
            with self.subTest(file=file.name):
                saved = file.read_bytes()
                file.write_bytes(saved + b" ")
                self.cli("check", self.out, expected=5)
                file.write_bytes(saved)

    def test_cut_mark_checks_and_status_replay(self):
        report = self.example()
        path = self.out / "plan.json"
        report["bars"][0]["cuts"][0]["end"] = "200"
        path.write_text(dump(report), encoding="utf-8")
        _, err = self.cli("check", self.out, expected=5)
        self.assertIn("incorrect marks", err)
        report["bars"][0]["cuts"][0]["end"] = "846"
        report["status"] = "feasible"
        path.write_text(dump(report), encoding="utf-8")
        _, err = self.cli("check", self.out, expected=5)
        self.assertIn("replay", err)

    def test_duplicate_bar_audit(self):
        job = parse_job(read_json(self.order))
        plan, inv = ledger(job, solve(job), 30000, "en")
        bars = plan["bars"]
        bars[1] = {**bars[0], "id": "B002"}
        with self.assertRaisesRegex(Invalid, "stock exhausted"):
            reconcile(job, bars, inv)

    def test_svg_geometry_all_segments_share_one_scale(self):
        plan = self.example()
        longest = max(Decimal(b["length"]) for b in plan["bars"])
        svg = ET.parse(self.out / "atlas.svg")
        groups = [g for g in svg.findall(".//{*}g") if g.get("transform") == "translate(0,53)"]
        self.assertEqual(len(groups), len(plan["bars"]))
        for group, bar in zip(groups, plan["bars"], strict=True):
            accumulated = Decimal(0)
            for rect in group.findall("{*}rect"):
                size = Decimal(rect.attrib["data-length"])
                self.assertEqual(Decimal(rect.attrib["data-start"]), accumulated)
                self.assertLess(
                    abs(Decimal(rect.attrib["x"]) - accumulated * 1120 / longest), Decimal("1e-15")
                )
                self.assertLess(
                    abs(Decimal(rect.attrib["width"]) - size * 1120 / longest), Decimal("1e-15")
                )
                accumulated += size
            self.assertEqual(accumulated, Decimal(bar["length"]))

    def test_markup_is_escaped(self):
        data = read_json(self.order)
        data["name"] = "</title><script>no()</script>"
        data["parts"][0]["id"] = 'A < B & C "x"'
        job = parse_job(data)
        _, files = bundle(job, solve(job), 30000, "en")
        ET.fromstring(files["atlas.svg"])
        for name in ("atlas.svg", "sheet.html"):
            self.assertNotIn(b"<script>", files[name])
            self.assertIn(b"A &lt; B &amp; C", files[name])
