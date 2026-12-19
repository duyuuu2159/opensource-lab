"""Unit tests for contrast_check; standard library only."""

import contextlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path

from contrast_check import (
    NEAR_COLOR_RATIO,
    PASS_KEYS,
    ContrastCheckError,
    InvalidColorError,
    PaletteError,
    build_matrix,
    contrast_ratio,
    contrast_report,
    format_color,
    parse_color,
    read_palette,
    relative_luminance,
    render_json,
    wcag_passes,
)
from contrast_check.__main__ import main


class ColorParsingTests(unittest.TestCase):
    def test_long_uppercase_and_lowercase(self):
        self.assertEqual(parse_color("#1a2B3c"), (26, 43, 60))
        self.assertEqual(parse_color("#FF00AA"), (255, 0, 170))

    def test_short_expands_each_nibble(self):
        self.assertEqual(parse_color("#aBc"), (170, 187, 204))
        self.assertEqual(parse_color("#000"), (0, 0, 0))
        self.assertEqual(parse_color("#f0A"), (255, 0, 170))

    def test_short_and_long_equivalent_and_canonical_output(self):
        for short, long_form in [("#abc", "#AaBbCc"), ("#000", "#000000"), ("#FfF", "#ffffff")]:
            with self.subTest(short=short):
                self.assertEqual(parse_color(short), parse_color(long_form))
                self.assertEqual(format_color(short), format_color(long_form))
        self.assertEqual(format_color("#aBc"), "#aabbcc")
        self.assertEqual(format_color("+001020".replace("+", "#")), "#001020")

    def test_invalid_color_text(self):
        for value in ["", "#", "#1", "#12", "#1234", "#12345", "#1234567", "#ggg",
                      "abc", "fff", "#abc ", " #abc", "##abc", " #ffffff",
                      "#+fff", "#-fff", "#0x1", "#123\n", "red", "#12345678", "rgb(0,0,0)"]:
            with self.subTest(value=value):
                with self.assertRaises(InvalidColorError):
                    parse_color(value)

    def test_parse_rejects_non_strings(self):
        for value in [None, 123, 1.5, True, ["#fff"], {"color": "#fff"}]:
            with self.subTest(value=value):
                with self.assertRaises(InvalidColorError):
                    parse_color(value)  # type: ignore[arg-type]
        self.assertTrue(issubclass(InvalidColorError, ContrastCheckError))
        self.assertTrue(issubclass(ContrastCheckError, ValueError))

    def test_rgb_tuple_validation_and_formatting(self):
        self.assertEqual(format_color((0, 255, 170)), "#00ffaa")
        self.assertEqual(parse_color(format_color([1, 2, 3])), (1, 2, 3))
        for value in [(256, 0, 0), (-1, 0, 0), (0, 1), (0, 1, 2, 3),
                      (True, 0, 0), (0, 0, 1.0), "not a color", 0]:
            with self.subTest(value=value):
                with self.assertRaises(InvalidColorError):
                    format_color(value)  # type: ignore[arg-type]


class LuminanceAndRatioTests(unittest.TestCase):
    def test_black_and_white_extremes(self):
        self.assertEqual(relative_luminance("#000000"), 0.0)
        self.assertEqual(relative_luminance("#ffffff"), 1.0)
        self.assertEqual(contrast_ratio("#000000", "#FFFFFF"), 21.0)

    def test_identical_colors_have_ratio_one(self):
        self.assertEqual(contrast_ratio("#abcdef", "#abcdef"), 1.0)
        self.assertEqual(contrast_ratio("#abc", "#aabbcc"), 1.0)
        self.assertEqual(contrast_ratio("#000", "#000"), 1.0)
        self.assertEqual(contrast_ratio("#fff", "#fff"), 1.0)

    def test_relative_luminance_uses_channel_weights(self):
        self.assertAlmostEqual(relative_luminance("#ff0000"), 0.2126, places=12)
        self.assertAlmostEqual(relative_luminance("#00ff00"), 0.7152, places=12)
        self.assertAlmostEqual(relative_luminance("#0000ff"), 0.0722, places=12)

    def test_srgb_linear_segment_includes_exact_breakpoint(self):
        # 10 / 255 is below 0.04045 / 12.92; 11 / 255 lies just above it.
        self.assertEqual(relative_luminance("#0a0a0a"), 10 / 255 / 12.92)
        expected_high = ((11 / 255 + 0.055) / 1.055) ** 2.4
        self.assertAlmostEqual(relative_luminance("#0b0b0b"), expected_high, places=15)
        self.assertNotEqual(relative_luminance("#0b0b0b"), 11 / 255 / 12.92)
        self.assertAlmostEqual(relative_luminance("#808080"), 0.21586050011389923, places=15)

    def test_known_pair_ratios_and_symmetry(self):
        self.assertAlmostEqual(contrast_ratio("#777777", "#ffffff"), 4.478089453577214, places=12)
        self.assertAlmostEqual(contrast_ratio("#767676", "#ffffff"), 4.542224959605253, places=12)
        self.assertEqual(contrast_ratio("#ffffff", "#777777"), contrast_ratio("#777777", "#ffffff"))
        self.assertAlmostEqual(contrast_ratio("#000000", "#767676"), 4.623284884997204, places=12)
        self.assertAlmostEqual(contrast_ratio("#000000", "#777777"), 4.68949989000882, places=12)
        self.assertAlmostEqual(contrast_ratio("#abc", "#000"), 10.689265758504293, places=12)

    def test_ratio_bounds_for_mixed_colors(self):
        colors = ["#000000", "#FFFFFF", "#ff0000", "#00ff00", "#0000ff", "#123456", "#abcdef"]
        for first in colors:
            for second in colors:
                with self.subTest(first=first, second=second):
                    ratio = contrast_ratio(first, second)
                    self.assertGreaterEqual(ratio, 1.0)
                    self.assertLessEqual(ratio, 21.0)
                    self.assertEqual(ratio, contrast_ratio(second, first))


class ThresholdBoundaryTests(unittest.TestCase):
    def test_report_shape_and_exact_pass_key_order(self):
        report = contrast_report("#777777", "#ffffff")
        self.assertEqual(list(report), ["foreground", "background", "ratio", "passes"])
        self.assertEqual(list(report["passes"]), list(PASS_KEYS))
        self.assertEqual(report["foreground"], "#777777")
        self.assertEqual(report["background"], "#ffffff")
        self.assertIsInstance(report["ratio"], float)
        self.assertTrue(all(type(value) is bool for value in report["passes"].values()))

    def test_aa_normal_is_strict_about_unrounded_ratio(self):
        # Four decimal-place display rounding would misclassify these pairs.
        just_below = contrast_report("#6d6d6d", "#efefef")
        just_equal = contrast_report("#777777", "#ffffff")
        just_above = contrast_report("#767676", "#ffffff")
        self.assertLess(just_below["ratio"], 4.5)
        self.assertGreater(just_below["ratio"], 4.4999)
        self.assertGreater(just_equal["ratio"], 4.478)
        self.assertLess(just_equal["ratio"], 4.5)
        self.assertFalse(just_below["passes"]["aa_normal"])
        self.assertFalse(just_equal["passes"]["aa_normal"])
        self.assertTrue(just_above["passes"]["aa_normal"])
        self.assertEqual(contrast_report("#ffffff", "#777777")["passes"], just_equal["passes"])

    def test_three_to_one_boundary_for_large_text_and_ui(self):
        below = contrast_report("#1b1b1b", "#666666")
        above = contrast_report("#242424", "#6d6d6d")
        self.assertLess(below["ratio"], 3.0)
        self.assertGreater(below["ratio"], 2.9998)
        self.assertGreater(above["ratio"], 3.0)
        self.assertLess(above["ratio"], 3.00001)
        self.assertFalse(below["passes"]["aa_large"])
        self.assertFalse(below["passes"]["ui_non_text"])
        self.assertTrue(above["passes"]["aa_large"])
        self.assertTrue(above["passes"]["ui_non_text"])
        self.assertFalse(above["passes"]["aaa_large"])
        self.assertFalse(above["passes"]["aa_normal"])

    def test_four_point_five_boundary_for_aa_normal_and_aaa_large(self):
        below = contrast_report("#6d6d6d", "#efefef")
        above = contrast_report("#282828", "#8e8e8e")
        self.assertLess(below["ratio"], 4.5)
        self.assertGreater(above["ratio"], 4.5)
        self.assertLess(above["ratio"], 4.5002)
        self.assertFalse(below["passes"]["aa_normal"])
        self.assertFalse(below["passes"]["aaa_large"])
        self.assertTrue(above["passes"]["aa_normal"])
        self.assertTrue(above["passes"]["aaa_large"])
        self.assertFalse(above["passes"]["aaa_normal"])

    def test_seven_to_one_boundary_for_aaa_normal(self):
        below = contrast_report("#313131", "#bebebe")
        above = contrast_report("#2a2a2a", "#b5b5b5")
        self.assertLess(below["ratio"], 7.0)
        self.assertGreater(below["ratio"], 6.999)
        self.assertGreater(above["ratio"], 7.0)
        self.assertLess(above["ratio"], 7.00005)
        self.assertFalse(below["passes"]["aaa_normal"])
        self.assertTrue(above["passes"]["aaa_normal"])
        self.assertTrue(above["passes"]["aa_normal"])
        self.assertTrue(above["passes"]["aaa_large"])

    def test_threshold_comparisons_are_inclusive(self):
        expected = {
            1.0: (False, False, False, False, False),
            2.999999: (False, False, False, False, False),
            3.0: (False, True, False, False, True),
            4.499999: (False, True, False, False, True),
            4.5: (True, True, False, True, True),
            6.999999: (True, True, False, True, True),
            7.0: (True, True, True, True, True),
            21.0: (True, True, True, True, True),
        }
        for ratio, flags in expected.items():
            with self.subTest(ratio=ratio):
                result = wcag_passes(ratio)
                self.assertEqual(tuple(result[key] for key in PASS_KEYS), flags)
                self.assertTrue(all(type(value) is bool for value in result.values()))

    def test_black_on_white_passes_everything_white_on_black_too(self):
        for foreground, background in [("#000000", "#FFFFFF"), ("#fff", "#000")]:
            with self.subTest(foreground=foreground):
                report = contrast_report(foreground, background)
                self.assertEqual(report["ratio"], 21.0)
                self.assertEqual(list(report["passes"].values()), [True] * 5)

    def test_low_contrast_report_fails_all_checks(self):
        report = contrast_report("#2e2e2e", "#000000")
        self.assertGreater(report["ratio"], 1.5)
        self.assertLess(report["ratio"], 1.6)
        self.assertEqual(list(report["passes"].values()), [False] * 5)


class PaletteFileTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.path = Path(self.tempdir.name) / "colors.txt"

    def test_palette_ignores_comments_blank_lines_and_outer_whitespace(self):
        text = "\ufeff; leading comment\n\n  #abc  \n; another\n\t\n#AABBCC\r\n#123456\n"
        self.path.write_text(text, encoding="utf-8")
        self.assertEqual(read_palette(self.path), [(170, 187, 204), (170, 187, 204), (18, 52, 86)])

    def test_palette_treats_hash_colors_as_colors_not_comments(self):
        self.path.write_text("; theme\n#fff\n#000\n#abc\n", encoding="utf-8")
        self.assertEqual(read_palette(str(self.path)), [(255, 255, 255), (0, 0, 0), (170, 187, 204)])

    def test_palette_reports_one_based_line_for_invalid_color(self):
        self.path.write_text("; theme\n#fff\n\n#12g456\n#000\n", encoding="utf-8")
        with self.assertRaises(PaletteError) as ctx:
            read_palette(self.path)
        self.assertIn("colors.txt:4:", str(ctx.exception))
        self.assertIn("#12g456", str(ctx.exception))
        self.assertIsInstance(ctx.exception, ContrastCheckError)

    def test_palette_rejects_inline_comment_text(self):
        self.path.write_text("#fff ; primary\n#000\n", encoding="utf-8")
        with self.assertRaises(PaletteError) as ctx:
            read_palette(self.path)
        self.assertIn(":1:", str(ctx.exception))

    def test_palette_rejects_bad_utf8_and_missing_file(self):
        self.path.write_bytes(b"#fff\n\xff\n")
        with self.assertRaises(PaletteError) as ctx:
            read_palette(self.path)
        self.assertIn("UTF-8", str(ctx.exception))
        with self.assertRaises(PaletteError):
            read_palette(Path(self.tempdir.name) / "missing.txt")

    def test_palette_empty_comment_only_and_one_color(self):
        self.path.write_text("\n ; comment\n#abc\n", encoding="utf-8")
        with self.assertRaises(PaletteError):
            build_matrix(read_palette(self.path))
        self.path.write_text("; only comments\n\n", encoding="utf-8")
        with self.assertRaises(PaletteError):
            build_matrix(read_palette(self.path))


class MatrixTests(unittest.TestCase):
    def test_three_colors_produce_three_unordered_pairs(self):
        result = build_matrix(["#ffffff", "#000000", "#abcdef"])
        self.assertEqual(result["colors"], ["#000000", "#abcdef", "#ffffff"])
        self.assertEqual(len(result["pairs"]), 3)
        self.assertEqual([(pair["foreground"], pair["background"]) for pair in result["pairs"]], [
            ("#000000", "#abcdef"), ("#000000", "#ffffff"), ("#abcdef", "#ffffff"),
        ])

    def test_duplicates_of_various_syntaxes_are_removed_before_pairing(self):
        result = build_matrix(["#fff", "#ffffff", "#FFF", "#000000", "#000", "#000"])
        self.assertEqual(result["colors"], ["#000000", "#ffffff"])
        self.assertEqual(len(result["pairs"]), 1)
        self.assertEqual(result["pairs"][0]["foreground"], "#000000")
        self.assertEqual(result["pairs"][0]["background"], "#ffffff")
        self.assertEqual(result["pairs"][0]["ratio"], 21.0)
        self.assertEqual(result["aa_normal_pass_count"], 1)
        self.assertEqual(result["highest_contrast"], result["pairs"][0])
        self.assertEqual(result["lowest_contrast"], result["pairs"][0])

    def test_duplicate_only_palette_is_rejected(self):
        with self.assertRaises(PaletteError):
            build_matrix(["#AABBCC", "#abc", "#ABC"])
        with self.assertRaises(PaletteError):
            build_matrix([])
        with self.assertRaises(PaletteError):
            build_matrix(["#123"])

    def test_every_pair_is_unique_and_symmetric(self):
        colors = ["#777777", "#000", "#2e2e2e", "#ffffff", "#767676", "#e4e4e4", "#3d3d3d"]
        result = build_matrix(colors)
        self.assertEqual(len(result["colors"]), 7)
        self.assertEqual(len(result["pairs"]), 21)
        seen = set()
        for pair in result["pairs"]:
            fg, bg = pair["foreground"], pair["background"]
            self.assertNotEqual(fg, bg)
            key = frozenset((fg, bg))
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertEqual(pair["ratio"], contrast_ratio(fg, bg))
            self.assertEqual(pair["ratio"], contrast_ratio(bg, fg))
            self.assertEqual(pair["passes"], wcag_passes(pair["ratio"]))
        self.assertEqual(len(seen), 21)

    def test_highest_lowest_and_aa_normal_count(self):
        colors = ["#000", "#2e2e2e", "#3d3d3d", "#e4e4e4", "#fff"]
        result = build_matrix(colors)
        self.assertEqual(len(result["pairs"]), 10)
        self.assertEqual(result["highest_contrast"]["foreground"], "#000000")
        self.assertEqual(result["highest_contrast"]["background"], "#ffffff")
        self.assertEqual(result["highest_contrast"]["ratio"], 21.0)
        self.assertEqual((result["lowest_contrast"]["foreground"], result["lowest_contrast"]["background"]), ("#2e2e2e", "#3d3d3d"))
        self.assertAlmostEqual(result["lowest_contrast"]["ratio"], 1.250180698744418, places=12)
        # These six pairs clear AA normal; the other four do not.
        passing = [
            ("#000000", "#e4e4e4"), ("#000000", "#ffffff"),
            ("#2e2e2e", "#e4e4e4"), ("#2e2e2e", "#ffffff"),
            ("#3d3d3d", "#e4e4e4"), ("#3d3d3d", "#ffffff"),
        ]
        observed = [(pair["foreground"], pair["background"]) for pair in result["pairs"] if pair["passes"]["aa_normal"]]
        self.assertEqual(observed, passing)
        self.assertEqual(result["aa_normal_pass_count"], 6)
        for name in ("aa_large", "aaa_normal", "aaa_large", "ui_non_text"):
            self.assertEqual(sum(pair["passes"][name] for pair in result["pairs"]),
                             sum(bool(contrast_report(*observed_pair)["passes"][name]) for observed_pair in observed),
                             f"count mismatch for {name}")
        self.assertEqual(result["aa_normal_pass_count"], sum(pair["passes"]["aa_normal"] for pair in result["pairs"]))

    def test_near_pairs_are_strictly_below_heuristic(self):
        self.assertEqual(NEAR_COLOR_RATIO, 1.25)
        # #e4e4e4 / #fdfdfd is below 1.25 after rounding to four places.
        # #2e2e2e / #3d3d3d is above 1.25. Exact gray midpoint between those bands:
        result = build_matrix(["#000", "#2e2e2e", "#3d3d3d", "#e4e4e4", "#fdfdfd", "#ffffff"])
        near = [(pair["foreground"], pair["background"], pair["ratio"]) for pair in result["near_pairs"]]
        self.assertEqual(near, [
            ("#e4e4e4", "#fdfdfd", contrast_ratio("#e4e4e4", "#fdfdfd")),
            ("#fdfdfd", "#ffffff", contrast_ratio("#fdfdfd", "#ffffff")),
        ])
        self.assertLess(near[0][2], 1.25)
        self.assertGreater(near[0][2], 1.2499)
        self.assertLess(result["lowest_contrast"]["ratio"], 1.25)
        self.assertEqual(result["lowest_contrast"], result["near_pairs"][1])
        self.assertTrue(all(pair["ratio"] < NEAR_COLOR_RATIO for pair in result["near_pairs"]))
        self.assertTrue(all(type(pair["passes"]) is dict for pair in result["near_pairs"]))
        self.assertNotIn("#2e2e2e", [(p["foreground"], p["background"]) for p in result["near_pairs"]])
        self.assertEqual(list(result), ["colors", "pairs", "highest_contrast", "lowest_contrast",
                                        "aa_normal_pass_count", "near_pairs"])

    def test_ties_for_extremes_are_deterministic(self):
        # #000000 has a tie with #ff0000? No: 21 beats red. Same luminance gray options:
        same_black = build_matrix(["#000", "#111111", "#010101"])
        self.assertEqual(same_black["highest_contrast"], same_black["pairs"][1])
        self.assertEqual(same_black["lowest_contrast"], same_black["pairs"][0])
        # Identical pair ratios for the extreme are broken by sorted palette order.
        white_extremes = build_matrix(["#ffffff", "#000000", "#111111"])
        self.assertLess(white_extremes["pairs"][0]["ratio"], 2.0)
        self.assertEqual(white_extremes["pairs"][1]["ratio"], 21.0)
        self.assertLess(white_extremes["pairs"][2]["ratio"], 21.0)
        self.assertEqual(white_extremes["highest_contrast"], white_extremes["pairs"][1])
        self.assertEqual(white_extremes["highest_contrast"]["foreground"], "#000000")
        self.assertEqual(build_matrix(["#ffffff", "#000000", "#111111"]), white_extremes)
        self.assertEqual(build_matrix(["#111111", "#ffffff", "#000"]), white_extremes)

    def test_malformed_palette_entries_raise_and_do_not_mutate_input(self):
        colors = ["#fff", "#000", "bad"]
        with self.assertRaises(InvalidColorError):
            build_matrix(colors)
        self.assertEqual(colors, ["#fff", "#000", "bad"])
        with self.assertRaises(TypeError):
            build_matrix("#ffffff")


class SerializationAndCliTests(unittest.TestCase):
    def run_cli(self, *argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                code = main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), stderr.getvalue()

    def test_json_serialization_is_stable_and_pretty(self):
        payload = contrast_report("#abc", "#000000")
        text = render_json(payload)
        self.assertEqual(text, json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
        self.assertEqual(text, render_json(payload))
        self.assertEqual(json.loads(text)["passes"], payload["passes"])
        matrix_text = render_json(build_matrix(["#ffffff", "#000000", "#abc"]))
        self.assertEqual(matrix_text, render_json(build_matrix(["#ABC", "#000", "#fff", "#ffffff"])))
        self.assertEqual(json.loads(matrix_text)["pairs"][0]["foreground"], "#000000")

    def test_ratio_cli_success_json_and_case_equivalence(self):
        code, stdout, stderr = self.run_cli("ratio", "#aBc", "#000000")
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        self.assertTrue(stdout.endswith("\n"))
        data = json.loads(stdout)
        self.assertEqual(data["foreground"], "#aabbcc")
        self.assertEqual(data["background"], "#000000")
        self.assertEqual(data["ratio"], contrast_ratio("#abc", "#000"))
        self.assertEqual(data["passes"], wcag_passes(data["ratio"]))
        self.assertEqual(data, contrast_report("#AABBCC", "#000"))
        self.assertEqual(stdout, render_json(data))
        self.assertEqual(self.run_cli("RATIO", "#abc", "#000")[0], 2)

    def test_ratio_invalid_colors_exit_two_with_clear_stderr_and_no_stdout(self):
        for argv in [("ratio", "#12345", "#fff"), ("ratio", "#fff", "#ggg"), ("ratio", "ffffff", "#000"),
                     ("ratio", "#fff"), ("ratio", "#fff", "#000", "#111")]:
            with self.subTest(argv=argv):
                code, stdout, stderr = self.run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.strip())
                self.assertIn("error", stderr.lower())
                if "#12345" in argv:
                    self.assertIn("#12345", stderr)

    def test_matrix_cli_positional_colors_deduplicates(self):
        code, stdout, stderr = self.run_cli("matrix", "#fff", "#ffffff", "#000", "#abc", "#ABC")
        self.assertEqual(code, 0)
        self.assertEqual(stderr, "")
        data = json.loads(stdout)
        self.assertEqual(data["colors"], ["#000000", "#aabbcc", "#ffffff"])
        self.assertEqual(len(data["pairs"]), 3)
        self.assertEqual(stdout, render_json(build_matrix(["#000000", "#aabbcc", "#ffffff"])))
        for color in ["#000000", "#ffffff", "#aabbcc"]:
            self.assertEqual(sum(color in (pair["foreground"], pair["background"]) for pair in data["pairs"]), 2)

    def test_matrix_cli_file_input_matches_positional_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp) / "colors.txt"
            palette.write_text("; palette\n#fff\n\n#000\n  #abc\n#ABC\n", encoding="utf-8")
            from_file = self.run_cli("matrix", "--file", str(palette))
            positional = self.run_cli("matrix", "#abc", "#000", "#fff")
        self.assertEqual(from_file, positional)
        self.assertEqual(from_file[0], 0)
        self.assertEqual(from_file[2], "")
        self.assertEqual(len(json.loads(from_file[1])["pairs"]), 3)

    def test_matrix_cli_requires_at_least_two_distinct_colors(self):
        for argv in [("matrix",), ("matrix", "#fff"), ("matrix", "#abc", "#AABBCC")]:
            with self.subTest(argv=argv):
                code, stdout, stderr = self.run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertIn("two distinct colors", stderr)
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp) / "tiny.txt"
            palette.write_text("; only one\n#fff\n#FFF\n\n", encoding="utf-8")
            code, stdout, stderr = self.run_cli("matrix", "--file", str(palette))
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("two distinct colors", stderr)

    def test_matrix_cli_rejects_conflicts_bad_arguments_and_unreadable_file(self):
        cases = [
            ("matrix", "--file", "palette.txt", "#fff", "#000", "either"),
            ("matrix", "--unknown", "#fff", "#000", "unrecognized"),
            ("matrix", "#fff", "--color", "#000", "unrecognized"),
            ("matrix", "--file", "", "no palette"),
            ("unknown",),
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                code, stdout, stderr = self.run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.strip())
                self.assertIn("error", stderr.lower())
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp) / "palette.txt"
            palette.write_text("#fff\nnot-a-color\n", encoding="utf-8")
            code, stdout, stderr = self.run_cli("matrix", "--file", str(palette))
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("palette.txt:2:", stderr)
            self.assertIn("not-a-color", stderr)
            missing = self.run_cli("matrix", "--file", str(Path(tmp) / "missing.txt"))
            self.assertEqual(missing[0], 2)
            self.assertEqual(missing[1], "")
            self.assertIn("missing.txt", missing[2])


if __name__ == "__main__":
    unittest.main()
