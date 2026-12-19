"""Unit tests for Fieldloom Raster, PNG, and SVG rendering."""
from __future__ import annotations

import math
import re
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib

from fieldloom.canvas import Raster, encode_png, render_raster, render_svg_poster, write_png


SWIRL = {"type": "swirl", "center": [0.5, 0.5], "strength": 1.0, "radius": 0.4}
RADIAL = {"type": "radial", "center": [0.5, 0.5], "frequency": 3.0, "phase": 0.0, "decay": 0.0}
RIPPLE = {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "frequency": 4.0}]}


def parse_png(data):
    signature = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(signature):
        raise AssertionError("invalid PNG signature")
    pos = len(signature)
    chunks = []
    image_data = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])[0]
        if zlib.crc32(kind + payload) & 0xffffffff != crc:
            raise AssertionError("PNG CRC mismatch")
        chunks.append((kind, payload))
        if kind == b"IDAT":
            image_data.extend(payload)
        pos += 12 + length
    return chunks, zlib.decompress(image_data)


class RasterTests(unittest.TestCase):
    def test_initial_fill_and_pixel_access(self):
        raster = Raster(3, 2, (1, 2, 3))
        self.assertEqual((raster.width, raster.height), (3, 2))
        self.assertEqual(raster.get_pixel(0, 0), (1, 2, 3))
        self.assertEqual(list(raster.rows()), [bytes([1, 2, 3] * 3)] * 2)

    def test_set_pixel_changes_only_selected_pixel(self):
        raster = Raster(2, 2)
        raster.set_pixel(1, 0, (255, 128, 0))
        self.assertEqual(raster.get_pixel(1, 0), (255, 128, 0))
        self.assertEqual(raster.get_pixel(0, 0), (0, 0, 0))
        self.assertEqual(raster.get_pixel(1, 1), (0, 0, 0))

    def test_fill_replaces_every_pixel(self):
        raster = Raster(2, 3, (1, 2, 3))
        raster.fill((4, 5, 6))
        self.assertTrue(all(raster.get_pixel(x, y) == (4, 5, 6) for y in range(3) for x in range(2)))

    def test_dimensions_are_bounded_positive_integers(self):
        for width, height in ((0, 1), (1, 0), (-1, 3), (8193, 1), (1, 8193), (True, 2), (2, 1.5)):
            with self.subTest(width=width, height=height), self.assertRaises(ValueError):
                Raster(width, height)

    def test_fill_color_must_be_three_byte_channels(self):
        for color in ((-1, 0, 0), (0, 256, 0), (0, 0), (0, 0, 0, 0), (True, 0, 0), "#fff"):
            with self.subTest(color=color), self.assertRaises(ValueError):
                Raster(1, 1, color)

    def test_pixel_coordinates_reject_bool_and_non_integer(self):
        raster = Raster(2, 2)
        for x, y in ((True, 0), (0, False), (0.2, 1), (1, "0")):
            with self.subTest(x=x, y=y), self.assertRaises(TypeError):
                raster.get_pixel(x, y)

    def test_pixel_coordinates_outside_canvas_raise_index_error(self):
        raster = Raster(2, 2)
        for x, y in ((-1, 0), (2, 0), (0, -1), (0, 2)):
            with self.subTest(x=x, y=y), self.assertRaises(IndexError):
                raster.get_pixel(x, y)

    def test_rows_are_raw_rgb_without_filter_prefix(self):
        raster = Raster(1, 2, (9, 8, 7))
        self.assertEqual(list(raster.rows()), [bytes([9, 8, 7]), bytes([9, 8, 7])])


class RasterRenderingTests(unittest.TestCase):
    def test_render_raster_dimensions_and_rgb_channels(self):
        raster = render_raster(RIPPLE, width=5, height=3, palette="ember")
        self.assertIsInstance(raster, Raster)
        self.assertEqual((raster.width, raster.height), (5, 3))
        self.assertTrue(all(0 <= channel <= 255 for row in raster.rows() for channel in row))

    def test_pixel_centers_are_sampled_and_palette_is_applied(self):
        raster = render_raster({"type": "radial", "center": [0.5, 0.5], "frequency": 2, "decay": 0},
                               width=3, height=1, palette=("#000000", "#ffffff"), clip=(0, 100))
        # The middle pixel center equals the radial field center: cos(0) == 1.
        self.assertEqual(raster.get_pixel(1, 0), (255, 255, 255))

    def test_constant_field_uses_mid_palette_color(self):
        spec = {"type": "radial", "center": [0.5, 0.5], "frequency": 1, "phase": 1.5707963267948966, "decay": 0}
        raster = render_raster(spec, width=1, height=1, palette=("#000000", "#ffffff"))
        self.assertEqual(raster.get_pixel(0, 0), (128, 128, 128))

    def test_render_raster_is_deterministic(self):
        first = render_raster(RIPPLE, width=9, height=7, palette="aurora")
        second = render_raster(RIPPLE, width=9, height=7, palette="aurora")
        self.assertEqual(list(first.rows()), list(second.rows()))

    def test_scalar_field_output_is_not_mutated(self):
        spec = {"type": "ripple", "sources": [{"x": 0.4, "y": 0.6, "frequency": 5}]}
        original = {"type": "ripple", "sources": [dict(spec["sources"][0])]}
        render_raster(spec, width=3, height=2)
        self.assertEqual(spec, original)

    def test_vector_field_is_rejected_for_raster(self):
        with self.assertRaises(ValueError):
            render_raster(SWIRL, width=2, height=2)

    def test_invalid_size_palette_space_and_gamma_are_rejected(self):
        for kwargs in ({"width": 0, "height": 2}, {"width": 2, "height": True},
                       {"width": 2, "height": 2, "palette": "missing"},
                       {"width": 2, "height": 2, "space": "lab"},
                       {"width": 2, "height": 2, "gamma": float("nan")}):
            options = {"width": 2, "height": 2}
            options.update(kwargs)
            with self.subTest(options=options), self.assertRaises((ValueError, TypeError)):
                render_raster(RIPPLE, **options)

    def test_invalid_field_spec_is_rejected(self):
        for spec in ({"type": "ripple", "sources": []}, {"type": "unknown"}, {"type": "radial", "frequency": float("inf")}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                render_raster(spec, width=2, height=2)


class PngTests(unittest.TestCase):
    def test_png_signature_ihdr_and_rgb8_dimensions(self):
        data = encode_png(Raster(4, 3, (12, 34, 56)))
        chunks, raw = parse_png(data)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(chunks[0][0], b"IHDR")
        self.assertEqual(struct.unpack(">IIBBBBB", chunks[0][1]), (4, 3, 8, 2, 0, 0, 0))
        self.assertEqual(chunks[-1], (b"IEND", b""))
        self.assertEqual(len(raw), 3 * (1 + 4 * 3))
        self.assertEqual([raw[i * 13] for i in range(3)], [0, 0, 0])

    def test_png_chunks_have_valid_crc_and_order(self):
        chunks, _raw = parse_png(encode_png(Raster(2, 2)))
        names = [kind for kind, _ in chunks]
        self.assertEqual(names[0], b"IHDR")
        self.assertEqual(names[-1], b"IEND")
        self.assertIn(b"IDAT", names)
        self.assertTrue(all(len(kind) == 4 for kind in names))

    def test_png_encoding_is_deterministic(self):
        raster = render_raster(RIPPLE, width=7, height=4)
        self.assertEqual(encode_png(raster), encode_png(raster))

    def test_png_compression_level_changes_or_preserves_valid_stream(self):
        raster = Raster(3, 2, (100, 20, 30))
        low = encode_png(raster, compress_level=0)
        high = encode_png(raster, compress_level=9)
        self.assertEqual(parse_png(low)[1], parse_png(high)[1])

    def test_invalid_compression_level_and_raster_raise(self):
        for level in (-1, 10, True, 1.5):
            with self.subTest(level=level), self.assertRaises(ValueError):
                encode_png(Raster(1, 1), compress_level=level)
        with self.assertRaises(TypeError):
            encode_png(b"not raster")

    def test_write_png_creates_binary_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "image.png"
            returned = write_png(Raster(2, 1, (1, 2, 3)), path)
            self.assertEqual(returned, path)
            self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", parse_png(path.read_bytes())[0][0][1][:8]), (2, 1))


class SvgTests(unittest.TestCase):
    def test_svg_is_parseable_standalone_with_expected_size(self):
        text = render_svg_poster(RADIAL, SWIRL, width=120, height=80, streamlines=12, steps=8, seed=4)
        root = ET.fromstring(text)
        ns = "{http://www.w3.org/2000/svg}"
        self.assertEqual(root.tag, ns + "svg")
        self.assertEqual(root.attrib["viewBox"], "0 0 120 80")
        self.assertEqual(root.attrib["width"], "120")
        self.assertEqual(root.attrib["height"], "80")
        self.assertTrue(root.findall(".//" + ns + "path"))
        self.assertEqual(root.findall(".//" + ns + "script"), [])

    def test_svg_has_background_and_line_style(self):
        root = ET.fromstring(render_svg_poster(RADIAL, SWIRL, width=90, height=60, streamlines=5, steps=8, background="#123"))
        ns = "{http://www.w3.org/2000/svg}"
        rect = root.find(".//" + ns + "rect")
        self.assertIsNotNone(rect)
        self.assertEqual(rect.attrib["fill"], "#112233")
        for path in root.findall(".//" + ns + "path"):
            self.assertTrue(path.attrib["d"].startswith("M"))
            self.assertIn("L", path.attrib["d"])
            self.assertEqual(path.attrib["fill"], "none")
            self.assertEqual(path.attrib["stroke-linecap"], "round")
            self.assertEqual(path.attrib["stroke-linejoin"], "round")

    def test_svg_is_deterministic_for_fixed_seed(self):
        args = dict(field_spec=RADIAL, flow_spec=SWIRL, width=100, height=70, streamlines=14, steps=18, seed=42)
        self.assertEqual(render_svg_poster(**args), render_svg_poster(**args))

    def test_svg_seed_changes_streamline_starts(self):
        one = render_svg_poster(RADIAL, SWIRL, width=100, height=70, streamlines=10, steps=12, seed=1)
        two = render_svg_poster(RADIAL, SWIRL, width=100, height=70, streamlines=10, steps=12, seed=2)
        self.assertNotEqual(one, two)

    def test_svg_accepts_default_curl_noise_flow(self):
        root = ET.fromstring(render_svg_poster(width=80, height=60, streamlines=8, steps=8, seed=3))
        self.assertEqual(root.attrib["viewBox"], "0 0 80 60")

    def test_svg_rejects_wrong_field_kinds_and_invalid_colors(self):
        with self.assertRaises(ValueError):
            render_svg_poster(flow_spec=RADIAL, width=20, height=20)
        with self.assertRaises(ValueError):
            render_svg_poster(field_spec=SWIRL, flow_spec=SWIRL, width=20, height=20)
        with self.assertRaises(ValueError):
            render_svg_poster(flow_spec=SWIRL, background="red", width=20, height=20)

    def test_svg_validates_all_numeric_bounds(self):
        bad = ({"width": 0}, {"height": True}, {"streamlines": 0}, {"steps": 0},
               {"step": 0}, {"opacity": 1.1}, {"stroke_width": 0}, {"seed": True})
        for overrides in bad:
            args = {"width": 40, "height": 30, "flow_spec": SWIRL, "streamlines": 2, "steps": 2}
            args.update(overrides)
            with self.subTest(overrides=overrides), self.assertRaises((ValueError, TypeError)):
                render_svg_poster(**args)

    def test_svg_can_color_streamlines_from_scalar_field(self):
        text = render_svg_poster(RADIAL, SWIRL, width=70, height=50, streamlines=8, steps=6, palette="neon")
        root = ET.fromstring(text)
        paths = root.findall(".//{http://www.w3.org/2000/svg}path")
        self.assertTrue(paths)
        self.assertTrue(all(re.fullmatch(r"#[0-9a-f]{6}", path.attrib["stroke"]) for path in paths))


if __name__ == "__main__":
    unittest.main()
