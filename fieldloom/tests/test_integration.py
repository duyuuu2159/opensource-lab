"""End-to-end tests for Fieldloom's JSON recipes and command line interface."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SVG_NS = "http://www.w3.org/2000/svg"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def raster_recipe(**overrides):
    recipe = {
        "name": "integration-demo",
        "width": 96,
        "height": 64,
        "mode": "raster",
        "field": {
            "type": "ripple",
            "sources": [
                {"x": 0.5, "y": 0.5, "amplitude": 1.0, "frequency": 12.0, "decay": 0.05}
            ],
        },
        "color": {
            "palette": "aurora",
            "space": "srgb",
            "cyclic": False,
            "invert": False,
            "clip": [2.0, 98.0],
            "gamma": 1.0,
        },
        "flow": {
            "type": "swirl",
            "center": [0.5, 0.5],
            "strength": 1.0,
            "radius": 0.32,
        },
        "poster": {
            "streamlines": 10,
            "steps": 6,
            "step": 0.012,
            "opacity": 0.55,
            "stroke_width": 0.9,
            "background": "#080b14",
            "seed": 4,
        },
        "png": {"compress_level": 6},
    }
    recipe.update(overrides)
    return recipe


def poster_recipe(**overrides):
    recipe = raster_recipe(
        name="poster-demo",
        width=120,
        height=80,
        mode="poster",
        field={
            "type": "fbm",
            "seed": 11,
            "scale": 2.5,
            "octaves": 2,
            "gain": 0.5,
            "lacunarity": 2.0,
        },
        color={
            "palette": "neon",
            "space": "srgb",
            "cyclic": False,
            "invert": False,
            "clip": [2.0, 98.0],
            "gamma": 1.0,
        },
        flow={"type": "swirl", "center": [0.5, 0.5], "strength": 1.0, "radius": 0.32},
        poster={
            "streamlines": 12,
            "steps": 8,
            "step": 0.012,
            "opacity": 0.55,
            "stroke_width": 0.9,
            "background": "#080b14",
            "seed": 9,
        },
    )
    recipe.update(overrides)
    return recipe


class FieldloomIntegrationTests(unittest.TestCase):
    def run_cli(self, *arguments):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONUTF8"] = "1"
        return subprocess.run(
            [sys.executable, "-B", "-m", "fieldloom", *map(str, arguments)],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )

    def write_recipe(self, path, recipe):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(recipe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        return path

    def inspect_png(self, data, expected_width, expected_height):
        self.assertTrue(data.startswith(PNG_SIGNATURE), "missing PNG signature")
        position = 8
        chunks = []
        width = height = None
        compressed = bytearray()
        while position < len(data):
            self.assertGreaterEqual(len(data) - position, 12, "truncated PNG chunk")
            length = struct.unpack(">I", data[position:position + 4])[0]
            kind = data[position + 4:position + 8]
            payload_end = position + 8 + length
            self.assertLessEqual(payload_end + 4, len(data), "truncated PNG payload")
            payload = data[position + 8:payload_end]
            expected_crc = struct.unpack(">I", data[payload_end:payload_end + 4])[0]
            actual_crc = zlib.crc32(kind + payload) & 0xffffffff
            self.assertEqual(actual_crc, expected_crc, "bad PNG chunk CRC for " + repr(kind))
            chunks.append(kind)
            if kind == b"IHDR":
                self.assertEqual(length, 13)
                width, height, depth, color_type, compression, filter_method, interlace = struct.unpack(">IIBBBBB", payload)
                self.assertEqual((depth, color_type, compression, filter_method, interlace), (8, 2, 0, 0, 0))
            elif kind == b"IDAT":
                compressed.extend(payload)
            position = payload_end + 4
            if kind == b"IEND":
                break
        self.assertEqual(position, len(data), "unexpected bytes after PNG IEND")
        self.assertEqual(chunks[0], b"IHDR")
        self.assertEqual(chunks[-1], b"IEND")
        self.assertIn(b"IDAT", chunks)
        self.assertEqual((width, height), (expected_width, expected_height))
        raw = zlib.decompress(bytes(compressed))
        stride = 1 + width * 3
        self.assertEqual(len(raw), stride * height, "decompressed PNG byte count mismatch")
        for row in range(height):
            self.assertEqual(raw[row * stride], 0, "PNG scanline filter must be zero")
        return raw

    def inspect_svg(self, data, expected_width, expected_height, streamlines, background=None):
        self.assertIn(b'xmlns="http://www.w3.org/2000/svg"', data)
        root = ET.fromstring(data)
        self.assertEqual(root.tag, "{" + SVG_NS + "}svg")
        width_text = root.attrib["width"]
        height_text = root.attrib["height"]
        if width_text.endswith("px"):
            width_text = width_text[:-2]
        if height_text.endswith("px"):
            height_text = height_text[:-2]
        self.assertEqual(float(width_text), float(expected_width))
        self.assertEqual(float(height_text), float(expected_height))
        view_box = [float(value) for value in re.split(r"[\s,]+", root.attrib["viewBox"].strip())]
        self.assertEqual(view_box, [0.0, 0.0, float(expected_width), float(expected_height)])
        for element in root.iter():
            local_name = element.tag.rsplit("}", 1)[-1]
            self.assertNotIn(local_name, {"script", "foreignObject", "image"})
            for key, value in element.attrib.items():
                self.assertNotIn(key.rsplit("}", 1)[-1].lower(), {"href", "onload", "onclick"})
        rects = root.findall(".//{" + SVG_NS + "}rect")
        self.assertGreaterEqual(len(rects), 1, "background rect missing")
        if background is not None:
            self.assertTrue(any((rect.attrib.get("fill") or "").lower() == background.lower() for rect in rects))
        self.assertGreaterEqual(len(root.findall(".//{" + SVG_NS + "}g")), 1, "path group missing")
        style_names = ("fill", "stroke", "stroke-opacity", "stroke-width", "stroke-linecap", "stroke-linejoin")
        paths = []

        def walk(element, inherited):
            styles = dict(inherited)
            for key in style_names:
                if key in element.attrib:
                    styles[key] = element.attrib[key]
            if element.tag == "{" + SVG_NS + "}path":
                paths.append((element.attrib, styles))
            for child in element:
                walk(child, styles)

        walk(root, {})
        self.assertGreaterEqual(len(paths), 1, "no streamlines were rendered")
        self.assertLessEqual(len(paths), streamlines)
        for attributes, styles in paths:
            drawing = attributes.get("d", "")
            self.assertTrue(drawing.lstrip().upper().startswith("M"), drawing)
            self.assertIn("L", drawing.upper())
            self.assertRegex(drawing, r"-?\d")
            self.assertEqual(styles.get("fill"), "none")
            self.assertRegex(styles.get("stroke", ""), r"^#[0-9a-fA-F]{6}$")
            self.assertEqual(styles.get("stroke-linecap"), "round")
            self.assertEqual(styles.get("stroke-linejoin"), "round")
            self.assertGreaterEqual(float(styles["stroke-opacity"]), 0.0)
            self.assertLessEqual(float(styles["stroke-opacity"]), 1.0)
            self.assertGreater(float(styles["stroke-width"]), 0.0)

    def assert_cli_error(self, proc, message=""):
        self.assertEqual(proc.returncode, 2, message or proc.stderr)
        self.assertEqual(proc.stdout, "", message)
        self.assertTrue(proc.stderr.strip(), message)
        self.assertTrue(proc.stderr.startswith("fieldloom: error:"), proc.stderr)

    def test_list_reports_catalog_and_version(self):
        proc = self.run_cli("list")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        payload = json.loads(proc.stdout)
        self.assertTrue({"fields", "vector_fields", "palettes", "templates", "modes"} <= set(payload))
        self.assertTrue({"metaballs", "ripple", "fbm", "voronoi", "radial"} <= set(payload["fields"]))
        self.assertTrue({"swirl", "curl_noise"} <= set(payload["vector_fields"]))
        self.assertTrue({"ember", "aurora", "ocean", "mono", "neon", "forest", "sunset", "ice"} <= set(payload["palettes"]))
        self.assertEqual(payload["palettes"], sorted(payload["palettes"]))
        self.assertTrue({"ripple", "metaballs", "voronoi", "fbm", "festival"} <= set(payload["templates"]))
        self.assertEqual(payload["templates"], sorted(payload["templates"]))
        self.assertEqual(set(payload["modes"]), {"raster", "poster", "both"})
        version = self.run_cli("--version")
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertEqual(version.stdout.strip(), "fieldloom 1.0.0")
        self.assertEqual(version.stderr, "")

    def test_validate_accepts_all_five_example_recipes(self):
        expected = {
            "aurora-ripples": ("both", "ripple", "curl_noise", 800, 500, "aurora"),
            "ember-metaballs": ("both", "metaballs", "swirl", 800, 500, "ember"),
            "forest-voronoi": ("raster", "voronoi", "curl_noise", 800, 500, "forest"),
            "neon-currents": ("poster", "fbm", "curl_noise", 800, 500, "neon"),
            "tide-swirl": ("poster", "radial", "swirl", 800, 500, "ocean"),
        }
        files = sorted((PROJECT_ROOT / "examples").glob("*.json"))
        self.assertEqual({path.stem for path in files}, set(expected))
        for path in files:
            expected_name, (mode, field_type, flow_type, width, height, palette) = path.stem, expected[path.stem]
            with self.subTest(example=expected_name):
                recipe = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(recipe["name"], expected_name)
                self.assertEqual(recipe["field"]["type"], field_type)
                self.assertEqual(recipe["flow"]["type"], flow_type)
                self.assertEqual(recipe["color"]["palette"], palette)
                proc = self.run_cli("validate", path)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(proc.stderr, "")
                self.assertEqual(json.loads(proc.stdout), {
                    "valid": True, "name": expected_name, "mode": mode, "width": width, "height": height,
                })

    def test_validate_accepts_utf8_bom_and_defaults(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "defaults.json"
            path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"name": "bom-defaults"}).encode("utf-8"))
            proc = self.run_cli("validate", path)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertEqual(json.loads(proc.stdout), {
                "valid": True, "name": "bom-defaults", "mode": "raster", "width": 960, "height": 640,
            })

    def test_init_default_template_refuses_overwrite_and_force(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "my-art.json"
            created = self.run_cli("init", target)
            self.assertEqual(created.returncode, 0, created.stderr)
            self.assertEqual(created.stderr, "")
            self.assertEqual(Path(json.loads(created.stdout)["written"]).resolve(), target.resolve())
            initial_bytes = target.read_bytes()
            initial = json.loads(initial_bytes.decode("utf-8"))
            self.assertTrue(initial_bytes.endswith(b"\n"))
            self.assertTrue(initial["name"])
            self.assertTrue(initial_bytes.startswith(b"{\n  "))
            validated = self.run_cli("validate", target)
            self.assertEqual(validated.returncode, 0, validated.stderr)
            self.assertEqual(json.loads(validated.stdout)["name"], initial["name"])
            refused = self.run_cli("init", target)
            self.assert_cli_error(refused)
            self.assertEqual(target.read_bytes(), initial_bytes, "refused init must preserve the file")
            sentinel = b'{"name":"sentinel"}\n'
            target.write_bytes(sentinel)
            forced = self.run_cli("init", target, "--template", "festival", "--force")
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertEqual(forced.stderr, "")
            self.assertNotEqual(target.read_bytes(), sentinel)
            festival_bytes = target.read_bytes()
            self.assertTrue(festival_bytes.endswith(b"\n"))
            validated = self.run_cli("validate", target)
            self.assertEqual(validated.returncode, 0, validated.stderr)
            self.assertEqual(json.loads(validated.stdout)["name"], json.loads(festival_bytes)["name"])

    def test_render_raster_auto_writes_one_valid_png(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "recipe.json", raster_recipe())
            output = root / "nested" / "out"
            proc = self.run_cli("render", recipe, "--output", output)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            manifest = json.loads(proc.stdout)
            self.assertEqual(manifest["name"], "integration-demo")
            self.assertEqual(manifest["mode"], "raster")
            self.assertEqual((manifest["width"], manifest["height"]), (96, 64))
            self.assertEqual(len(manifest["files"]), 1)
            self.assertEqual(Path(manifest["files"][0]).resolve(), (output / "integration-demo.png").resolve())
            self.assertEqual(sorted(path.name for path in output.rglob("*") if path.is_file()), ["integration-demo.png"])
            png = (output / "integration-demo.png").read_bytes()
            self.inspect_png(png, 96, 64)

    def test_render_both_writes_both_files_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "both.json", raster_recipe(name="both-demo", mode="both"))
            first = root / "first" / "out"
            second = root / "second" / "out"
            proc1 = self.run_cli("render", recipe, "--output", first)
            proc2 = self.run_cli("render", recipe, "--output", second)
            self.assertEqual(proc1.returncode, 0, proc1.stderr)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(proc1.stderr + proc2.stderr, "")
            manifest = json.loads(proc1.stdout)
            self.assertEqual(manifest["mode"], "both")
            self.assertEqual((manifest["width"], manifest["height"]), (96, 64))
            self.assertEqual([Path(item).name for item in manifest["files"]], ["both-demo.png", "both-demo.svg"])
            self.assertEqual(sorted(path.name for path in first.iterdir()), ["both-demo.png", "both-demo.svg"])
            png1, png2 = (first / "both-demo.png").read_bytes(), (second / "both-demo.png").read_bytes()
            svg1, svg2 = (first / "both-demo.svg").read_bytes(), (second / "both-demo.svg").read_bytes()
            self.assertEqual(png1, png2, "PNG repeat rendering must be byte-identical")
            self.assertEqual(svg1, svg2, "SVG repeat rendering must be identical")
            manifest1, manifest2 = json.loads(proc1.stdout), json.loads(proc2.stdout)
            self.assertEqual({key: value for key, value in manifest1.items() if key != "files"}, {key: value for key, value in manifest2.items() if key != "files"})
            self.assertEqual([Path(item).name for item in manifest2["files"]], ["both-demo.png", "both-demo.svg"])
            self.inspect_png(png1, 96, 64)
            self.inspect_svg(svg1, 96, 64, 10, background="#080b14")

    def test_render_poster_auto_writes_one_valid_svg(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "poster.json", poster_recipe())
            output = root / "nested" / "poster-out"
            proc = self.run_cli("render", recipe, "--output", output)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            manifest = json.loads(proc.stdout)
            self.assertEqual(manifest["mode"], "poster")
            self.assertEqual((manifest["width"], manifest["height"]), (120, 80))
            self.assertEqual(len(manifest["files"]), 1)
            self.assertEqual(Path(manifest["files"][0]).resolve(), (output / "poster-demo.svg").resolve())
            self.assertEqual(sorted(path.name for path in output.rglob("*") if path.is_file()), ["poster-demo.svg"])
            svg = (output / "poster-demo.svg").read_bytes()
            self.assertTrue(svg.lstrip().startswith(b"<"))
            self.inspect_svg(svg, 120, 80, 12, background="#080b14")
            self.assertNotIn(b"<script", svg.lower())

    def test_poster_seed_and_dimension_overrides(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "poster.json", poster_recipe())
            first = root / "seed-one"
            second = root / "seed-two"
            proc1 = self.run_cli("render", recipe, "--output", first, "--format", "svg", "--seed", "1", "--width", "84", "--height", "56")
            proc2 = self.run_cli("render", recipe, "--output", second, "--format", "svg", "--seed", "2", "--width", "84", "--height", "56")
            self.assertEqual(proc1.returncode, 0, proc1.stderr)
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            manifest = json.loads(proc1.stdout)
            self.assertEqual(manifest["mode"], "poster")
            self.assertEqual((manifest["width"], manifest["height"]), (84, 56))
            self.assertEqual([Path(item).name for item in manifest["files"]], ["poster-demo.svg"])
            self.assertEqual(sorted(path.name for path in first.iterdir()), ["poster-demo.svg"])
            svg1 = (first / "poster-demo.svg").read_bytes()
            svg2 = (second / "poster-demo.svg").read_bytes()
            self.assertNotEqual(svg1, svg2, "different poster seeds should move streamline starts")
            self.inspect_svg(svg1, 84, 56, 12, background="#080b14")
            self.inspect_svg(svg2, 84, 56, 12, background="#080b14")

    def test_scale_palette_png_level_and_explicit_dimension_overrides(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "raster.json", raster_recipe(name="override-demo"))
            scaled = root / "scaled"
            proc = self.run_cli("render", recipe, "--output", scaled, "--scale", "1.5", "--palette", "mono", "--png-level", "0")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            manifest = json.loads(proc.stdout)
            self.assertEqual(manifest["name"], "override-demo")
            self.assertEqual(manifest["mode"], "raster")
            self.assertEqual((manifest["width"], manifest["height"]), (144, 96))
            self.assertEqual([Path(item).name for item in manifest["files"]], ["override-demo.png"])
            png = (scaled / "override-demo.png").read_bytes()
            raw = self.inspect_png(png, 144, 96)
            stride = 1 + 144 * 3
            pixels = [
                tuple(raw[row * stride + 1 + column * 3:row * stride + 4 + column * 3])
                for row in range(96) for column in range(144)
            ]
            self.assertTrue(all(red == green == blue for red, green, blue in pixels), "--palette mono should override the ramp to grayscale")
            self.assertGreater(len({red for red, _green, _blue in pixels}), 1)
            explicit = root / "explicit"
            proc2 = self.run_cli("render", recipe, "--output", explicit, "--format", "png", "--scale", "2", "--width", "70", "--height", "50")
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertEqual(proc2.stderr, "")
            manifest2 = json.loads(proc2.stdout)
            self.assertEqual((manifest2["width"], manifest2["height"]), (70, 50))
            self.assertEqual(len(manifest2["files"]), 1)
            self.assertEqual(Path(manifest2["files"][0]).name, "override-demo.png")
            self.assertEqual(sorted(path.name for path in explicit.iterdir()), ["override-demo.png"])
            self.inspect_png((explicit / "override-demo.png").read_bytes(), 70, 50)

    def test_invalid_recipe_validate_and_render_exit_two_without_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            malformed = root / "malformed.json"
            malformed.write_text('{"name":"bad","secret":"DO_NOT_ECHO"', encoding="utf-8")
            validate = self.run_cli("validate", malformed)
            self.assert_cli_error(validate)
            self.assertNotIn("DO_NOT_ECHO", validate.stderr)
            cases = {
                "unknown-top-key": {"name": "bad", "unexpected": True},
                "empty-ripple": {"name": "bad", "field": {"type": "ripple", "sources": []}},
                "scalar-as-flow": {"name": "bad", "flow": {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5}]}},
                "unknown-palette": {"name": "bad", "color": {"palette": "not-a-palette"}},
                "bad-mode": {"name": "bad", "mode": "animation"},
                "bool-width": {"name": "bad", "width": True},
            }
            for label, recipe in cases.items():
                with self.subTest(case=label):
                    path = self.write_recipe(root / (label + ".json"), recipe)
                    output = root / ("out-" + label)
                    output.mkdir()
                    proc = self.run_cli("render", path, "--output", output)
                    self.assert_cli_error(proc)
                    self.assertEqual(list(output.rglob("*")), [], "invalid recipe must not leave output files")
            output = root / "out-malformed"
            output.mkdir()
            proc = self.run_cli("render", malformed, "--output", output)
            self.assert_cli_error(proc)
            self.assertNotIn("DO_NOT_ECHO", proc.stderr)
            self.assertEqual(list(output.rglob("*")), [])

    def test_invalid_render_options_exit_two_without_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            recipe = self.write_recipe(root / "raster.json", raster_recipe())
            bad_options = [
                ["--scale", "0"],
                ["--scale", "nan"],
                ["--width", "0"],
                ["--height", "8193"],
                ["--palette", "not-a-palette"],
                ["--png-level", "10"],
                ["--format", "gif"],
            ]
            for index, options in enumerate(bad_options):
                with self.subTest(options=options):
                    output = root / ("bad-" + str(index))
                    output.mkdir()
                    proc = self.run_cli("render", recipe, "--output", output, *options)
                    self.assertEqual(proc.returncode, 2, proc.stderr)
                    self.assertEqual(proc.stdout, "")
                    self.assertTrue(proc.stderr.strip())
                    self.assertEqual(list(output.rglob("*")), [])


if __name__ == "__main__":
    unittest.main()
