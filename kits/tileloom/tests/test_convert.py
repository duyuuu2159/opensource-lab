import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tileloom import Pattern, Swatch, convert
from tileloom.model import SYMBOLS


def strip(colors, mode="RGB"):
    image = Image.new(mode, (len(colors), 1))
    image.putdata(colors)
    return image


class ConversionTests(unittest.TestCase):
    def test_default_size_does_not_enlarge_and_limits_long_side(self):
        for size, target in (((8, 7), (8, 7)), ((80, 120), (40, 60)), ((100, 1), (60, 1))):
            pattern = convert(Image.new("RGB", size))
            self.assertEqual((pattern.width, pattern.height), target)

    def test_contain_size_preserves_aspect_ratio(self):
        image = Image.new("RGB", (200, 100))
        for args, size in (
            ({"width": 60}, (60, 30)),
            ({"height": 60}, (120, 60)),
            ({"width": 100, "height": 26}, (52, 26)),
        ):
            with self.subTest(**args):
                self.assertEqual(convert(image, **args).preview().size, size)

    def test_input_not_changed_even_when_read_twice(self):
        image = Image.new("RGBA", (30, 10), "#112233A0")
        before = image.tobytes()
        a = convert(image, width=33, dither=True, matte="#112344")
        b = convert(image, width=33, dither=True, matte="#112344")
        self.assertEqual(a, b)
        self.assertEqual(image.tobytes(), before)

    def test_invalid_dimensions_and_counts(self):
        image = Image.new("RGB", (1, 2))
        for args in (
            {"alpha": 0},
            {"alpha": 256},
            {"colors": 0},
            {"colors": 25},
            {"width": 301},
            {"width": 300},
            {"height": -1},
            {"width": 3.5},
            {"colors": True},
            {"matte": "#fff"},
            {"matte": "123456", "alpha": 127},
        ):
            with self.subTest(**args), self.assertRaises(ValueError):
                convert(image, **args)

    def test_limit_checked_before_pixel_decode(self):
        source = Image.new("RGB", (10, 10))
        with patch("tileloom.model.MAX_PIXELS", 99), patch.object(source, "load") as load:
            with self.assertRaisesRegex(ValueError, "36 megapixels"):
                convert(source)
            load.assert_not_called()

    def test_jpeg_cmyk_exif_transpose(self):
        image = Image.new("CMYK", (7, 3), (0, 255, 255, 0))
        exif = Image.Exif()
        exif[274] = 6
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "picture.jpg"
            image.save(path, exif=exif)
            pattern = convert(path)
        self.assertEqual((pattern.width, pattern.height), (3, 7))
        self.assertEqual(pattern.palette[0].color, "#FF0000")

    def test_png_palette_transparency_and_grayscale(self):
        im = strip([0, 1, 1, 0], "P")
        im.putpalette([255, 0, 0, 25, 25, 25])
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "palette.png"
            im.save(path, transparency=0)
            pattern = convert(path)
        self.assertEqual(pattern.rows, (".AA.",))
        self.assertEqual(pattern.palette[0].color, "#191919")
        self.assertEqual(convert(strip([0, 63], "L")).palette[1].color, "#3F3F3F")

    def test_sixteen_bit_png_scales_full_range_with_transparency(self):
        im = strip([0, 32767, 32768, 65535], "I;16")
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "gray.png"
            im.save(path, transparency=32767)
            pattern = convert(path)
        self.assertEqual(pattern.rows, ("A.BC",))
        self.assertEqual([s.color for s in pattern.palette], ["#000000", "#808080", "#FFFFFF"])

    def test_animated_png_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "moving.png"
            Image.new("RGB", (5, 5), "red").save(
                path, save_all=True, append_images=[Image.new("RGB", (5, 5), "green")]
            )
            with self.assertRaisesRegex(ValueError, "single frame"):
                convert(path)

    def test_unexpected_and_corrupt_files(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "not-png.png"
            Image.new("RGB", (2, 3)).save(path, format="BMP")
            with self.assertRaises(OSError):
                convert(path)
            path.write_bytes(b"\x89PNG\r\n\x1a\n")
            with self.assertRaises(OSError):
                convert(path)

    def test_alpha_inclusive_and_hidden_colors_do_not_use_a_slot(self):
        image = strip([(255, 0, 0, 0), (255, 0, 0, 127), (0, 255, 0, 128)], "RGBA")
        pattern = convert(image, colors=1)
        self.assertEqual(pattern.rows, ("..A",))
        self.assertEqual(pattern.palette[0], Swatch("A", "#00FF00", 1))
        self.assertEqual(convert(image, alpha=127).total, 2)

    def test_fully_transparent_requires_matte(self):
        image = Image.new("RGBA", (5, 4))
        with self.assertRaisesRegex(ValueError, "no visible"):
            convert(image)
        self.assertEqual(convert(image, matte="123456").palette, (Swatch("A", "#123456", 20),))

    def test_partial_alpha_matte_and_no_dark_halo(self):
        image = strip([(255, 0, 0, 128)], "RGBA")
        self.assertEqual(convert(image, matte="0000ff").palette[0].color, "#80007F")
        edge = strip([(0, 0, 0, 0), (255, 255, 255, 255)], "RGBA")
        self.assertEqual(convert(edge, width=1, alpha=100).palette[0].color, "#FFFFFF")

    def test_box_and_nearest_are_different(self):
        stripe = strip([(255, 0, 0), (0, 0, 255)])
        self.assertEqual(convert(stripe, width=1).palette[0].color, "#800080")
        self.assertIn(
            convert(stripe, width=1, pixelated=True).palette[0].color, {"#FF0000", "#0000FF"}
        )

    def test_fixed_palette_skips_unused_codes_without_renumbering(self):
        image = strip([(12, 12, 12), (252, 252, 252)])
        pattern = convert(image, palette=["#FF0000", "000000", "ffffff"])
        self.assertEqual(pattern.rows, ("BC",))
        self.assertEqual(pattern.palette[0], Swatch("B", "#000000", 1))

    def test_invalid_fixed_palette(self):
        for palette in ([], ["FF00FF", "#ff00ff"], ["#12345"], ["notred"], ["#123456"] * 25):
            with self.subTest(palette=palette), self.assertRaises(ValueError):
                convert(Image.new("RGB", (1, 1)), palette=palette)
        with self.assertRaises(ValueError):
            convert(Image.new("RGB", (1, 1)), palette=["abcdef"], colors=1)

    def test_exact_colors_kept_and_sorted_by_frequency_then_rgb(self):
        source = strip([(7, 8, 9), (1, 2, 3), (255, 0, 0), (255, 0, 0)])
        pattern = convert(source, colors=3)
        self.assertEqual(pattern.rows, ("CBAA",))
        self.assertEqual(pattern.preview().tobytes(), source.convert("RGBA").tobytes())

    def test_one_color_is_weighted_mean(self):
        source = strip([(255, 0, 0)] * 3 + [(0, 0, 255)])
        self.assertEqual(convert(source, colors=1).palette, (Swatch("A", "#BF0040", 4),))

    def test_quantization_preserves_two_strong_clusters(self):
        pixels = [(x, 10, 0) for x in range(10)] + [(255, x, 255) for x in range(10)]
        result = convert(strip(pixels), colors=2)
        self.assertEqual(result.rows, ("A" * 10 + "B" * 10,))
        self.assertEqual([s.color for s in result.palette], ["#050A00", "#FF05FF"])

    def test_dither_is_global_and_serpentine(self):
        image = Image.new("RGB", (10, 5), (128, 128, 128))
        fixed = ["000000", "FFFFFF"]
        self.assertEqual(convert(image, palette=fixed).rows[0], "B" * 10)
        a = convert(image, palette=fixed, dither=True)
        b = convert(image, palette=fixed, dither=True)
        self.assertEqual(a, b)
        self.assertEqual(a.rows[:2], ("BA" * 5, "AB" * 5))

    def test_dither_does_not_leak_through_holes_or_wrap_rows(self):
        pixels = [(126, 126, 126, 255), (0, 0, 0, 0), (126, 126, 126, 255)]
        result = convert(strip(pixels, "RGBA"), palette=["000000", "FFFFFF"], dither=True)
        self.assertEqual(result.rows, ("A.A",))
        self.assertEqual(result.preview().getpixel((1, 0)), (0, 0, 0, 0))

    def test_large_histogram_and_all_symbols(self):
        image = Image.frombytes("RGB", (80, 80), random.Random(222).randbytes(80 * 80 * 3))
        result = convert(image, width=80, colors=24)
        self.assertEqual("".join(s.symbol for s in result.palette), SYMBOLS)
        self.assertEqual(result.total, 6400)
        self.assertEqual(
            Counter("".join(result.rows)), {s.symbol: s.count for s in result.palette}
        )

    def test_public_pattern_rejects_inconsistent_data(self):
        a = Swatch("A", "AABBCC", 1)
        b = Swatch("B", "AABBCC", 1)
        for rows, palette in (
            ((), (a,)),
            (("AA",), (a,)),
            (("AB",), (a, b)),
            (("A",), (a, a)),
            (("B",), (a,)),
            ((".",), ()),
            (("A", ".."), (a,)),
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                Pattern(rows, palette)
        for bad in ("I", "O", "A+", "=", "5"):
            with self.assertRaises(ValueError):
                Swatch(bad, "112233", 1)
