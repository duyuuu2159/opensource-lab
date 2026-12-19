"""Tests for deterministic Fieldloom color normalization and ramps."""
import math
import unittest
from fieldloom.color import ColorError, PALETTES, available_palettes, map_colors, normalize_values, resolve_palette


class PaletteTests(unittest.TestCase):
    def test_required_palettes_exist_and_are_sorted(self):
        required = {"ember", "aurora", "ocean", "mono", "neon", "forest", "sunset", "ice"}
        self.assertTrue(required <= set(PALETTES))
        self.assertEqual(available_palettes(), sorted(PALETTES))
        for name, values in PALETTES.items():
            with self.subTest(name=name):
                self.assertGreaterEqual(len(resolve_palette(name)), 2)

    def test_hex_short_long_and_outer_whitespace(self):
        self.assertEqual(resolve_palette(["#abc", " #00Ff00 "]), ((170, 187, 204), (0, 255, 0)))

    def test_unknown_names_and_bad_colors_are_rejected(self):
        for value in ("missing", [], ["#fff"], ["red", "#000"], ["#1234", "#000"]):
            with self.subTest(value=value), self.assertRaises(ColorError):
                resolve_palette(value)

    def test_invalid_palette_input_type(self):
        for value in (None, 3, b"#fff"):
            with self.subTest(value=value), self.assertRaises(ColorError):
                resolve_palette(value)


class NormalizationTests(unittest.TestCase):
    def test_empty_values_and_constant_values(self):
        self.assertEqual(normalize_values([]), [])
        self.assertEqual(normalize_values([7, 7, 7]), [0.5, 0.5, 0.5])
        self.assertEqual(normalize_values([0, 1, 2], clip=(0, 100)), [0.0, 0.5, 1.0])

    def test_percentile_clipping_and_saturation(self):
        values = [0, 1, 2, 3, 100]
        result = normalize_values(values, clip=(0, 75))
        self.assertEqual(result[0], 0.0)
        self.assertEqual(result[-1], 1.0)
        self.assertEqual(normalize_values([-10, 0, 10], clip=(25, 75)), [0.0, 0.5, 1.0])

    def test_clip_default_full_range_alias_and_explicit_percentiles(self):
        self.assertEqual(normalize_values([0, 1], clip=(0, 1)), [0.0, 1.0])
        self.assertEqual(normalize_values([0, 1], clip=(0, 100)), [0.0, 1.0])

    def test_invert_is_complement(self):
        normal = normalize_values([0, 2, 4], clip=(0, 100))
        inverted = normalize_values([0, 2, 4], clip=(0, 100), invert=True)
        self.assertEqual(inverted, [1.0 - value for value in normal])

    def test_nonfinite_invalid_and_boolean_values_rejected(self):
        for values in ([True], [float("nan")], [float("inf")], ["1"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                normalize_values(values)

    def test_clip_parameters_are_strict(self):
        for clip in ((0, 0), (-1, 50), (0, 101), (True, 100), (0, float("nan")), "0,100"):
            with self.subTest(clip=clip), self.assertRaises(ValueError):
                normalize_values([0, 1], clip=clip)

    def test_invert_must_be_boolean(self):
        with self.assertRaises(TypeError):
            normalize_values([0, 1], invert=1)


class MappingTests(unittest.TestCase):
    def test_two_color_endpoints_in_srgb(self):
        result = map_colors([0, 0.5, 1], ["#000000", "#ffffff"], clip=(0, 100))
        self.assertEqual(result[0], (0, 0, 0))
        self.assertEqual(result[1], (128, 128, 128))
        self.assertEqual(result[2], (255, 255, 255))

    def test_linear_light_midpoint_is_brighter_than_srgb_midpoint(self):
        srgb = map_colors([0, 0.5, 1], ["#000", "#fff"], clip=(0, 100), space="srgb")[1][0]
        linear = map_colors([0, 0.5, 1], ["#000", "#fff"], clip=(0, 100), space="linear")[1][0]
        self.assertEqual(srgb, 128)
        self.assertGreater(linear, srgb)

    def test_gamma_controls_midpoint(self):
        standard = map_colors([0, 0.5, 1], ["#000", "#fff"], clip=(0, 100), gamma=1)[1][0]
        darker = map_colors([0, 0.5, 1], ["#000", "#fff"], clip=(0, 100), gamma=2)[1][0]
        self.assertLess(darker, standard)

    def test_invert_reverses_ramp(self):
        colors = ["#000", "#fff"]
        normal = map_colors([0, 1], colors, clip=(0, 100))
        reverse = map_colors([0, 1], colors, clip=(0, 100), invert=True)
        self.assertEqual(reverse, list(reversed(normal)))

    def test_cyclic_wraps_last_control_point_to_first(self):
        colors = ["#000000", "#ff0000", "#ffffff"]
        self.assertEqual(map_colors([0, 1], colors, cyclic=True, clip=(0, 100)), [(0, 0, 0), (0, 0, 0)])

    def test_sequence_palette_preserves_length_and_order(self):
        values = [4, 1, 3, 2]
        result = map_colors(values, ["#000", "#0f0", "#fff"], clip=(0, 100))
        self.assertEqual(len(result), len(values))
        self.assertEqual(result[1], (0, 0, 0))
        self.assertEqual(result[0], (255, 255, 255))

    def test_invalid_space_gamma_and_flags_raise(self):
        for kwargs in ({"space": "lab"}, {"gamma": 0}, {"gamma": float("inf")}, {"cyclic": 1}, {"invert": None}):
            with self.subTest(kwargs=kwargs), self.assertRaises((ValueError, TypeError)):
                map_colors([0, 1], "mono", clip=(0, 100), **kwargs)

    def test_unknown_color_space_is_color_error(self):
        with self.assertRaises(ColorError):
            map_colors([0, 1], "mono", space="xyz")

    def test_empty_values_preserve_empty_output(self):
        self.assertEqual(map_colors([], "ember"), [])

    def test_mapping_is_deterministic(self):
        values = [0.2, -5, 0.8, 50, 1]
        kwargs = {"space": "linear", "clip": (5, 95), "gamma": 0.8}
        self.assertEqual(map_colors(values, "aurora", **kwargs), map_colors(values, "aurora", **kwargs))


if __name__ == "__main__":
    unittest.main()