import csv
import io
import json
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tileloom import Pattern, Swatch, convert, paginate, write_bundle
from tileloom.cli import main
from tileloom.model import SYMBOLS
from tileloom.svg import cover_svg, foreground, page_svg

NS = {"s": "http://www.w3.org/2000/svg"}


class LayoutTests(unittest.TestCase):
    def test_default_tile_sizes(self):
        chart = convert(Image.new("RGB", (60, 80)), width=60)
        a4, letter = paginate(chart), paginate(chart, "letter")
        self.assertEqual((a4.tile, len(a4.pages)), ((30, 40), 4))
        self.assertEqual((letter.tile, len(letter.pages)), ((30, 36), 6))
        self.assertEqual([(p.x, p.y) for p in a4.pages], [(0, 0), (30, 0), (0, 40), (30, 40)])

    def test_randomized_tilings_round_trip_without_overlap_or_gaps(self):
        rng = random.Random(24)
        for _ in range(40):
            w, h = rng.randint(1, 60), rng.randint(1, 65)
            tw, th = rng.randint(6, 32), rng.randint(6, 36)
            data = [rng.choice("AAB.") for _ in range(w * h)]
            data[0] = "A"
            rows = tuple("".join(data[j : j + w]) for j in range(0, w * h, w))
            inks = tuple(
                Swatch(c, color, data.count(c))
                for c, color in (("A", "004499"), ("B", "AA4433"))
                if c in data
            )
            chart = Pattern(rows, inks)
            layout = paginate(chart, rng.choice(("a4", "letter")), (tw, th))
            restored = {}
            counts = Counter()
            for i, p in enumerate(layout.pages):
                self.assertEqual(p.number, i + 1)
                counts.update(p.counts)
                for y, line in enumerate(p.rows, p.y):
                    for x, cell in enumerate(line, p.x):
                        self.assertNotIn((x, y), restored)
                        restored[x, y] = cell
            self.assertEqual(len(restored), w * h)
            self.assertEqual([restored[i % w, i // w] for i in range(w * h)], data)
            self.assertEqual(counts, {s.symbol: s.count for s in inks})

    def test_tile_limits(self):
        chart = convert(Image.new("RGB", (17, 17)))
        for paper, tile in (
            ("a3", None),
            ("a4", (1, 1)),
            ("letter", (29, 37)),
            ("a4", (33, 30)),
            ("a4", (12, 41)),
            ("a4", (0, 30)),
        ):
            with self.subTest(paper=paper, tile=tile), self.assertRaises(ValueError):
                paginate(chart, paper, tile)

    def test_lines_stay_aligned_when_tile_size_is_not_multiple_of_ten(self):
        chart = convert(Image.new("RGB", (58, 29)))
        layout = paginate(chart, tile=(29, 29))
        page = layout.pages[1]
        root = ET.fromstring(page_svg(chart, layout, page, "Test", False, "en"))
        x = (layout.width - 29 * 50) // 2
        y = 332 + (layout.height - 970 - 29 * 50) // 2
        major = [p.get("d") for p in root.findall("s:path", NS) if p.get("stroke-width") == "3.6"]
        self.assertIn(f"M{x + 50} {y}L{x + 50} {y + 1450}", major)
        self.assertNotIn(f"M{x + 500} {y}L{x + 500} {y + 1450}", major)
        self.assertIn("COLUMNS  30–58", "".join(root.itertext()))

    def test_full_cover_legend_clears_the_materials_note(self):
        chart = Pattern(
            (SYMBOLS,),
            tuple(Swatch(letter, f"{i:06X}", 1) for i, letter in enumerate(SYMBOLS)),
        )
        for paper in ("a4", "letter"):
            svg = ET.fromstring(cover_svg(chart, paginate(chart, paper), "Full palette", "en"))
            swatches = [rect for rect in svg.findall("s:rect", NS) if rect.get("width") == "65"]
            self.assertEqual(len(swatches), 24)
            end = max(int(rect.get("y")) + 65 for rect in swatches)
            note = next(t for t in svg.findall("s:text", NS) if t.text.startswith("RGB "))
            self.assertGreater(int(note.get("y")) - end, int(note.get("font-size")) + 20)

    def test_symbol_foreground_for_light_and_dark_stock(self):
        for code, ink in (
            ("#010101", "#fff"),
            ("#0000FF", "#fff"),
            ("#FFFFFF", "#000"),
            ("#FFFF00", "#000"),
        ):
            self.assertEqual(foreground(code), ink)


class OutputTests(unittest.TestCase):
    def setUp(self):
        context = tempfile.TemporaryDirectory()
        self.addCleanup(context.cleanup)
        self.root = Path(context.name)
        self.target = self.root / "bundle"
        self.chart = Pattern(
            ("A.B.", ".AB.", ".A.."), (Swatch("A", "442211", 3), Swatch("B", "ffffee", 2))
        )

    def test_sheet_inventory_preview_and_csv(self):
        layout = write_bundle(self.chart, self.target, title="Alpine", tile=(2, 2))
        self.assertEqual(
            {f.name for f in self.target.iterdir()},
            {
                "print.html",
                "overview.svg",
                "preview.png",
                "materials.csv",
                "pattern.json",
                *(page.name for page in layout.pages),
            },
        )
        with Image.open(self.target / "preview.png") as proof:
            self.assertEqual(proof.tobytes(), self.chart.preview().tobytes())
        self.assertTrue((self.target / "materials.csv").read_bytes().startswith(b"\xef\xbb\xbf"))
        with (self.target / "materials.csv").open(encoding="utf-8-sig", newline="") as fp:
            self.assertEqual(
                list(csv.DictReader(fp)),
                [
                    {"符号": "A", "RGB 色值": "#442211", "格数": "3"},
                    {"符号": "B", "RGB 色值": "#FFFFEE", "格数": "2"},
                ],
            )

    def test_json_can_rebuild_exact_pattern(self):
        layout = write_bundle(self.chart, self.target, title="山河", tile=(2, 2))
        obj = json.loads((self.target / "pattern.json").read_text(encoding="utf-8"))
        self.assertEqual(obj["format"], "tileloom.pattern/v1")
        self.assertEqual(obj["title"], "山河")
        parsed = Pattern(
            tuple(obj["rows"]),
            tuple(Swatch(s["symbol"], s["hex"], s["cells"]) for s in obj["palette"]),
        )
        self.assertEqual(parsed, self.chart)
        self.assertEqual([p["counts"] for p in obj["pages"]], [p.counts for p in layout.pages])
        self.assertEqual(obj["pages"][-1]["x"], 2)
        self.assertEqual(obj["pages"][-1]["y"], 2)

    def test_each_svg_symbol_corresponds_to_one_cell_and_right_paper(self):
        for paper, w, h in (("a4", "210mm", "297mm"), ("letter", "215.9mm", "279.4mm")):
            folder = self.root / paper
            layout = write_bundle(self.chart, folder, paper=paper, tile=(2, 2))
            for page in layout.pages:
                svg = ET.parse(folder / page.name).getroot()
                self.assertEqual((svg.get("width"), svg.get("height")), (w, h))
                cells = svg.findall("s:g[@class='symbols']/s:text", NS)
                self.assertEqual(
                    "".join(t.text for t in cells), "".join(page.rows).replace(".", "")
                )
                if not cells:
                    self.assertIn("本区留空", "".join(svg.itertext()))

    def test_print_book_is_self_contained_and_title_is_escaped(self):
        title = "</title><script>X</script> &"
        write_bundle(self.chart, self.target, title=title, tile=(2, 2))
        html = (self.target / "print.html").read_text(encoding="utf-8")
        self.assertNotIn(title, html)
        self.assertIn("&lt;/title&gt;", html)
        self.assertEqual(html.count("<script>"), 1)
        self.assertNotIn(" src=", html)
        self.assertIn("@page { size: 210mm 297mm", html)
        self.assertIn('<html lang="zh-CN">', html)
        self.assertIn("打印全部", html)
        self.assertIn("图纸总览", html)
        page = (self.target / "chart-001.svg").read_text(encoding="utf-8")
        self.assertIn("图纸 01 / 04", page)
        self.assertIn("材料清单 / 本页", page)
        self.assertIn("1–2", page)
        self.assertNotIn("SHEET 01", page)
        for file in self.target.glob("*.svg"):
            svg = file.read_text(encoding="utf-8")
            self.assertIn(svg, html)
            self.assertIn(title, "".join(ET.fromstring(svg).itertext()))

    def test_english_print_book_is_an_explicit_opt_in(self):
        write_bundle(self.chart, self.target, title="Alpine", locale="en")
        html = (self.target / "print.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', html)
        self.assertIn("Print all", html)
        cover = (self.target / "overview.svg").read_text(encoding="utf-8")
        self.assertIn("Pattern overview", cover)
        self.assertNotIn("图纸总览", cover)

    def test_invalid_title_creates_no_files(self):
        for title in (" ", "X" * 33, "Hello\x00"):
            with self.assertRaises(ValueError):
                write_bundle(self.chart, self.target, title=title)
            self.assertFalse(self.target.exists())
        with self.assertRaisesRegex(ValueError, "locale"):
            write_bundle(self.chart, self.target, locale="fr")
        self.assertFalse(self.target.exists())

    def test_mono_suppresses_cell_fills_but_keeps_overview_in_color(self):
        write_bundle(self.chart, self.target, mono=True)
        svg = ET.parse(self.target / "chart-001.svg")
        self.assertIsNone(svg.find("s:g[@class='tiles']", NS))
        self.assertEqual(
            {t.get("fill") for t in svg.findall("s:g[@class='symbols']/s:text", NS)}, {"#000"}
        )
        cover = ET.parse(self.target / "overview.svg")
        self.assertIsNotNone(cover.find("s:g[@class='tiles']", NS))

    def test_failed_write_leaves_no_partial_bundle(self):
        with (
            patch("tileloom.export.page_svg", side_effect=OSError("simulated full volume")),
            self.assertRaisesRegex(OSError, "full volume"),
        ):
            write_bundle(self.chart, self.target)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_existing_file_or_folder_is_never_replaced(self):
        self.target.write_text("do not replace")
        with self.assertRaises(FileExistsError):
            write_bundle(self.chart, self.target)
        self.assertEqual(self.target.read_text(), "do not replace")
        with self.assertRaises(FileExistsError):
            write_bundle(self.chart, self.root)
        self.assertEqual(list(self.root.iterdir()), [self.target])

    def test_same_input_recreates_identical_output(self):
        other = self.root / "other"
        for folder in (self.target, other):
            write_bundle(self.chart, folder, title="Repeat")

        def read(root):
            return {p.name: p.read_bytes() for p in root.iterdir()}

        self.assertEqual(read(self.target), read(other))


class SampleTests(unittest.TestCase):
    def test_published_low_tide_sample_matches_the_library(self):
        root = Path(__file__).resolve().parents[1] / "examples"
        chart = convert(root / "low-tide.png", width=54, colors=12)
        self.assertEqual((chart.width, chart.height, chart.total), (54, 72, 3568))
        self.assertEqual(len(chart.palette), 12)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "proof"
            layout = write_bundle(chart, out, title="Low Tide", tile=(27, 36), locale="en")
            self.assertEqual(len(layout.pages), 4)
            for file in out.iterdir():
                sample = root / "low-tide" / file.name
                if file.suffix == ".png":
                    with Image.open(file) as a, Image.open(sample) as b:
                        self.assertEqual(a.tobytes(), b.tobytes())
                else:
                    self.assertEqual(
                        file.read_text(encoding="utf-8"), sample.read_text(encoding="utf-8")
                    )


class CLITests(unittest.TestCase):
    def test_language_flag_controls_generated_book_locale(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "test.png"
            Image.new("RGB", (4, 2), "#123456").save(path)
            for language, expected in (
                ("zh-CN", '<html lang="zh-CN">'),
                ("en", '<html lang="en">'),
            ):
                output = Path(root) / language
                with redirect_stdout(io.StringIO()):
                    result = main([str(path), "--language", language, "-o", str(output)])
                self.assertEqual(result, 0)
                html = (output / "print.html").read_text(encoding="utf-8")
                self.assertIn(expected, html)

    def test_full_conversion_and_input_protection(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "test.png"
            output = Path(root) / "result"
            Image.new("RGBA", (4, 2), "#123456").save(path)
            original = path.read_bytes()
            args = [
                str(path),
                "--palette",
                "#123456",
                "#EEEEEE",
                "--matte",
                "#FFFFFF",
                "--tile",
                "2",
                "2",
                "--mono",
                "--dither",
                "-o",
                str(output),
            ]
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                self.assertEqual(main(args), 0)
                self.assertIn("2 张图纸 + 总览", out.getvalue())
                self.assertEqual(main(args), 2)
                self.assertIn("output already exists", err.getvalue())
                self.assertEqual(main([str(path), "-o", str(path)]), 2)
            self.assertEqual(path.read_bytes(), original)

    def test_bad_source_has_short_error_and_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as root, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main([str(Path(root) / "missing.jpg")]), 2)
            self.assertIn("tileloom:", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())

    def test_conflicting_modes_fail_in_parser(self):
        for options in (
            ["--colors", "4", "--palette", "ABCDEF"],
            ["--matte", "112233", "--alpha", "42"],
        ):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(["input.png", *options])
            self.assertEqual(exc.exception.code, 2)
