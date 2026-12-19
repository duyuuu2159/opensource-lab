"""Focused tests for recipe normalization and the Fieldloom CLI."""
from __future__ import annotations
import json
import struct
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from fieldloom import __version__
from fieldloom.recipe import RecipeError, TEMPLATES, load_recipe, normalize_recipe, slugify_name
from fieldloom.__main__ import main

PROJECT = Path(__file__).resolve().parents[1]
TEST_TMP = Path("D:/OpenSourceLab/.artifacts/tmp/fieldloom-cli")


def base(**updates):
    result = {"name": "minimal"}
    result.update(updates)
    return result


class RecipeValidationTests(unittest.TestCase):
    def test_defaults_are_complete_and_json_serializable(self):
        result = normalize_recipe({})
        self.assertEqual(set(result), {"name", "width", "height", "mode", "field", "color", "flow", "poster", "png"})
        self.assertEqual((result["name"], result["width"], result["height"], result["mode"]), ("untitled", 960, 640, "raster"))
        self.assertEqual(result["field"]["type"], "ripple")
        self.assertEqual(result["flow"]["type"], "curl_noise")
        self.assertEqual(result["color"]["palette"], "ember")
        self.assertEqual(result["png"], {"compress_level": 6})
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_mapping_type_is_required(self):
        for value in (None, [], "not-a-recipe", 3):
            with self.subTest(value=value), self.assertRaises(RecipeError):
                normalize_recipe(value)

    def test_top_level_unknown_key_is_rejected(self):
        with self.assertRaisesRegex(RecipeError, "unknown key"):
            normalize_recipe(base(secret="not printed"))

    def test_keys_must_be_strings(self):
        with self.assertRaises(RecipeError):
            normalize_recipe({1: "bad"})

    def test_name_is_trimmed_and_empty_names_are_rejected(self):
        self.assertEqual(normalize_recipe({"name": "  Aurora  "})["name"], "Aurora")
        for value in ("", "  ", None, 7):
            with self.subTest(value=value), self.assertRaises(RecipeError):
                normalize_recipe({"name": value})

    def test_dimensions_are_ints_and_in_bounds(self):
        for key, value in (("width", True), ("height", 1.0), ("width", 0), ("height", 8193)):
            with self.subTest(key=key, value=value), self.assertRaises(RecipeError):
                normalize_recipe({key: value})
        result = normalize_recipe({"width": 8192, "height": 1})
        self.assertEqual((result["width"], result["height"]), (8192, 1))

    def test_mode_is_limited_to_three_values(self):
        for mode in ("animation", None, ["raster"]):
            with self.subTest(mode=mode), self.assertRaises(RecipeError):
                normalize_recipe({"mode": mode})
        self.assertEqual(normalize_recipe({"mode": "both"})["mode"], "both")

    def test_field_must_be_supported_scalar(self):
        for value in ({"type": "swirl"}, {"type": "missing"}, {"type": "ripple", "sources": []}):
            with self.subTest(value=value), self.assertRaises(RecipeError):
                normalize_recipe({"field": value})

    def test_flow_must_be_supported_vector(self):
        for value in ({"type": "fbm"}, {"type": "bad"}, {"type": "curl_noise", "octaves": True}):
            with self.subTest(value=value), self.assertRaises(RecipeError):
                normalize_recipe({"flow": value})

    def test_custom_colors_normalize_to_lowercase_six_digit(self):
        result = normalize_recipe({"color": {"palette": ["#ABC", "#00Ff00"]}})
        self.assertEqual(result["color"]["palette"], ["#aabbcc", "#00ff00"])

    def test_palette_names_and_unknown_names(self):
        self.assertEqual(normalize_recipe({"color": {"palette": "ocean"}})["color"]["palette"], "ocean")
        with self.assertRaises(RecipeError):
            normalize_recipe({"color": {"palette": "missing"}})
        with self.assertRaises(RecipeError):
            normalize_recipe({"color": {"palette": ["#fff"]}})

    def test_color_unknown_keys_and_space(self):
        with self.assertRaisesRegex(RecipeError, "unknown"):
            normalize_recipe({"color": {"mystery": 1}})
        with self.assertRaises(RecipeError):
            normalize_recipe({"color": {"space": "display-p3"}})

    def test_clip_requires_finite_ordered_percentiles(self):
        for clip in ([2, 2], [-1, 80], [20, 101], [float("nan"), 80], [True, 99], "0,100"):
            with self.subTest(clip=clip), self.assertRaises(RecipeError):
                normalize_recipe({"color": {"clip": clip}})
        self.assertEqual(normalize_recipe({"color": {"clip": [5, 95]}})["color"]["clip"], [5.0, 95.0])

    def test_gamma_and_color_flags_are_strict(self):
        for value in (0, -1, float("inf"), True):
            with self.subTest(value=value), self.assertRaises(RecipeError):
                normalize_recipe({"color": {"gamma": value}})
        for key, value in (("cyclic", 1), ("invert", "yes")):
            with self.subTest(key=key), self.assertRaises(RecipeError):
                normalize_recipe({"color": {key: value}})

    def test_poster_shape_checked_in_raster_mode(self):
        with self.assertRaises(RecipeError):
            normalize_recipe({"mode": "raster", "poster": {"steps": 0}})
        for poster in ({"extra": 1}, {"streamlines": True}, {"streamlines": 5001}, {"steps": 2001}, {"step": 0}, {"step": 0.251}, {"opacity": -0.1}, {"stroke_width": 0}, {"seed": True}, {"background": "red"}):
            with self.subTest(poster=poster), self.assertRaises(RecipeError):
                normalize_recipe({"poster": poster})
        self.assertEqual(normalize_recipe({"poster": {"background": "#ABC"}})["poster"]["background"], "#aabbcc")

    def test_png_compression_level_is_int_0_to_9(self):
        for level in (-1, 10, True, 3.5):
            with self.subTest(level=level), self.assertRaises(RecipeError):
                normalize_recipe({"png": {"compress_level": level}})
        self.assertEqual(normalize_recipe({"png": {"compress_level": 0}})["png"]["compress_level"], 0)

    def test_normalize_returns_deep_copy(self):
        original = {"field": {"type": "ripple", "sources": [{"x": 0.2, "y": 0.3}]}}
        result = normalize_recipe(original)
        result["field"]["sources"][0]["x"] = 0.9
        self.assertEqual(original["field"]["sources"][0]["x"], 0.2)

    def test_templates_cover_requested_set_and_are_valid(self):
        self.assertTrue({"ripple", "metaballs", "voronoi", "fbm", "festival"} <= set(TEMPLATES))
        for key, fragment in TEMPLATES.items():
            with self.subTest(template=key):
                self.assertEqual(normalize_recipe({**fragment, "name": key})["name"], key)

    def test_slugify_portable_and_fallback(self):
        self.assertEqual(slugify_name(" Aurora / Night 02! "), "aurora-night-02")
        self.assertEqual(slugify_name("東京"), "artwork")
        with self.assertRaises(TypeError):
            slugify_name(None)

    def test_load_utf8_bom_and_bad_files(self):
        TEST_TMP.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            bom = root / "bom.json"
            bom.write_bytes(b"\xef\xbb\xbf" + b'{"name":"bom"}')
            self.assertEqual(load_recipe(bom)["name"], "bom")
            for name, text in (("duplicate", '{"name":"a","name":"b"}'), ("nan", '{"name":"x","value":NaN}'), ("syntax", "{")):
                path = root / (name + ".json")
                path.write_text(text, encoding="utf-8")
                with self.subTest(name=name), self.assertRaises(RecipeError):
                    load_recipe(path)
            with self.assertRaises(RecipeError):
                load_recipe(root / "missing.json")


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TEST_TMP.mkdir(parents=True, exist_ok=True)

    def run_cli(self, *args):
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUTF8"] = "1"
        return subprocess.run([sys.executable, "-B", "-m", "fieldloom", *map(str, args)], cwd=PROJECT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)

    def write_recipe(self, path, value):
        path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return path

    def test_list_and_version(self):
        listed = self.run_cli("list")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        catalog = json.loads(listed.stdout)
        self.assertTrue({"fields", "vector_fields", "palettes", "templates", "modes"} <= set(catalog))
        self.assertTrue({"metaballs", "ripple", "fbm", "voronoi", "radial"} <= set(catalog["fields"]))
        self.assertTrue({"swirl", "curl_noise"} <= set(catalog["vector_fields"]))
        self.assertEqual(catalog["palettes"], sorted(catalog["palettes"]))
        version = self.run_cli("--version")
        self.assertEqual((version.returncode, version.stdout.strip()), (0, "fieldloom " + __version__))

    def test_validate_recipe_summary_and_invalid_json_suppression(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            valid = self.write_recipe(root / "good.json", {"name": "test", "width": 321})
            proc = self.run_cli("validate", valid)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout), {"valid": True, "name": "test", "mode": "raster", "width": 321, "height": 640})
            bad = root / "bad.json"
            bad.write_text('{"name":"DO_NOT_LEAK","unexpected":1}', encoding="utf-8")
            result = self.run_cli("validate", bad)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("fieldloom: error:", result.stderr)
            self.assertNotIn("DO_NOT_LEAK", result.stderr)

    def test_init_all_templates_overwrite_and_force(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            for template in sorted(TEMPLATES):
                path = root / (template + ".json")
                created = self.run_cli("init", path, "--template", template)
                self.assertEqual(created.returncode, 0, created.stderr)
                self.assertEqual(json.loads(self.run_cli("validate", path).stdout)["valid"], True)
                original = path.read_bytes()
                denied = self.run_cli("init", path)
                self.assertEqual(denied.returncode, 2)
                self.assertEqual(path.read_bytes(), original)
                forced = self.run_cli("init", path, "--template", "festival", "--force")
                self.assertEqual(forced.returncode, 0, forced.stderr)
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["mode"], "both")

    def _png_size(self, data):
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(data[12:16], b"IHDR")
        return struct.unpack(">II", data[16:24])

    def test_render_small_png(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            recipe = self.write_recipe(root / "tiny.json", {"name": "Tiny Test", "width": 64, "height": 48})
            out = root / "out"
            result = self.run_cli("render", recipe, "--output", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads(result.stdout)
            self.assertEqual((manifest["mode"], manifest["width"], manifest["height"]), ("raster", 64, 48))
            self.assertEqual(Path(manifest["files"][0]).name, "tiny-test.png")
            self.assertEqual(self._png_size(Path(manifest["files"][0]).read_bytes()), (64, 48))

    def test_render_both_produces_deterministic_png_and_svg(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            recipe = self.write_recipe(root / "both.json", {"name": "repeat", "width": 64, "height": 48, "mode": "both", "poster": {"streamlines": 20, "steps": 12}})
            outputs = []
            for folder in ("one", "two"):
                result = self.run_cli("render", recipe, "--output", root / folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                outputs.append({Path(p).suffix: Path(p).read_bytes() for p in json.loads(result.stdout)["files"]})
            self.assertEqual(outputs[0], outputs[1])
            self.assertEqual(self._png_size(outputs[0][".png"]), (64, 48))
            self.assertEqual(ET.fromstring(outputs[0][".svg"]).tag, "{http://www.w3.org/2000/svg}svg")

    def test_render_poster_overrides(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            recipe = self.write_recipe(root / "poster.json", {"name": "poster", "mode": "poster", "width": 60, "height": 40, "poster": {"streamlines": 12, "steps": 8}})
            proc = self.run_cli("render", recipe, "--format", "svg", "--output", root / "out", "--palette", "neon", "--seed", "3", "--width", "42", "--height", "28")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            manifest = json.loads(proc.stdout)
            self.assertEqual((manifest["width"], manifest["height"]), (42, 28))
            self.assertEqual(Path(manifest["files"][0]).suffix, ".svg")
            self.assertEqual(ET.parse(manifest["files"][0]).getroot().tag, "{http://www.w3.org/2000/svg}svg")

    def test_render_rejects_bad_options_without_partial_files(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            recipe = self.write_recipe(root / "ok.json", {"name": "ok"})
            for idx, options in enumerate((["--scale", "0"], ["--scale", "nan"], ["--width", "0"], ["--height", "8193"], ["--palette", "bad"], ["--png-level", "10"], ["--format", "gif"])):
                out = root / f"out-{idx}"
                out.mkdir()
                proc = self.run_cli("render", recipe, "--output", out, *options)
                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(proc.stdout, "")
                self.assertEqual(list(out.iterdir()), [])

    def test_scale_explicit_dimension_and_repeated_render(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as tmp:
            root = Path(tmp)
            recipe = self.write_recipe(root / "scale.json", {"name": "scale", "width": 40, "height": 30})
            result = self.run_cli("render", recipe, "--output", root / "out", "--scale", "1.5", "--width", "31")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((json.loads(result.stdout)["width"], json.loads(result.stdout)["height"]), (31, 45))


if __name__ == "__main__":
    unittest.main()
