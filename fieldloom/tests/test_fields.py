"""Unit tests for mathematical fields and streamlines."""
import math
import unittest
from fieldloom.fields import FIELD_TYPES, SCALAR_FIELDS, VECTOR_FIELDS, validate_field, evaluate_field, flow_vector, trace_streamline


class ValidationTests(unittest.TestCase):
    def test_catalog_is_disjoint_and_complete(self):
        self.assertEqual(set(SCALAR_FIELDS), {"metaballs", "ripple", "fbm", "voronoi", "radial"})
        self.assertEqual(set(VECTOR_FIELDS), {"swirl", "curl_noise"})
        self.assertEqual(set(FIELD_TYPES), set(SCALAR_FIELDS) | set(VECTOR_FIELDS))
        self.assertFalse(set(SCALAR_FIELDS) & set(VECTOR_FIELDS))

    def test_each_default_schema_validates(self):
        specs = [
            {"type": "metaballs", "balls": [{"x": 0.5, "y": 0.5, "r": 0.2}]},
            {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5}]},
            {"type": "fbm"}, {"type": "voronoi", "points": [[0.5, 0.5]]},
            {"type": "radial"}, {"type": "swirl"}, {"type": "curl_noise"},
        ]
        for spec in specs:
            with self.subTest(spec=spec):
                self.assertIsNone(validate_field(spec))

    def test_rejects_non_mapping_unknown_type_and_unknown_keys(self):
        for spec in (None, [], {"type": "noise"}, {"type": "radial", "unexpected": 1}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                validate_field(spec)

    def test_rejects_bool_in_numeric_and_integer_fields(self):
        bad_specs = [
            {"type": "fbm", "seed": True},
            {"type": "fbm", "octaves": True},
            {"type": "metaballs", "balls": [{"x": True, "y": 0.5, "r": 0.2}]},
            {"type": "swirl", "strength": False},
        ]
        for spec in bad_specs:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                validate_field(spec)

    def test_rejects_nonfinite_values(self):
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_field({"type": "radial", "frequency": value})

    def test_field_collection_limits(self):
        with self.assertRaises(ValueError):
            validate_field({"type": "metaballs", "balls": []})
        with self.assertRaises(ValueError):
            validate_field({"type": "voronoi", "points": [[0, 0]] * 513})

    def test_scalar_and_vector_type_separation(self):
        with self.assertRaises(ValueError):
            evaluate_field({"type": "swirl"}, 0.5, 0.5)
        with self.assertRaises(ValueError):
            flow_vector({"type": "radial"}, 0.5, 0.5)
        with self.assertRaises(ValueError):
            trace_streamline({"type": "ripple", "sources": [{"x": 0.5, "y": 0.5}]}, 0.5, 0.5)

    def test_coordinates_are_finite_and_normalized(self):
        for x, y in ((-0.01, 0.5), (0.5, 1.01), (float("nan"), 0.5), (True, 0.5)):
            with self.subTest(x=x, y=y), self.assertRaises(ValueError):
                evaluate_field({"type": "radial"}, x, y)

    def test_default_parameters_validate_and_required_values_enforced(self):
        for spec in ({"type": "metaballs", "balls": [{"x": 0, "y": 0}]}, {"type": "ripple", "sources": [{"x": 0}]}, {"type": "swirl", "radius": 0}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                validate_field(spec)


class ScalarEvaluationTests(unittest.TestCase):
    def test_metaball_at_center_and_far_away(self):
        spec = {"type": "metaballs", "balls": [{"x": 0.5, "y": 0.5, "r": 0.2}]}
        self.assertGreater(evaluate_field(spec, 0.5, 0.5), 10000)
        self.assertGreater(evaluate_field(spec, 0.0, 0.0), 0)

    def test_metaball_weight_scales_contribution(self):
        a = evaluate_field({"type": "metaballs", "balls": [{"x": 0.5, "y": 0.5, "r": 0.1, "weight": 1}]}, 0.6, 0.5)
        b = evaluate_field({"type": "metaballs", "balls": [{"x": 0.5, "y": 0.5, "r": 0.1, "weight": 2}]}, 0.6, 0.5)
        self.assertAlmostEqual(b, 2 * a)

    def test_ripple_center_matches_amplitude(self):
        value = evaluate_field({"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "amplitude": 2, "frequency": 3}]}, 0.5, 0.5)
        self.assertEqual(value, 2.0)

    def test_ripple_decay_reduces_absolute_value(self):
        base = {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "frequency": 1, "decay": 0}] }
        decayed = {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5, "frequency": 1, "decay": 3}] }
        self.assertLess(abs(evaluate_field(decayed, 0.75, 0.5)), abs(evaluate_field(base, 0.75, 0.5)))

    def test_fbm_is_deterministic_bounded_and_seeded(self):
        a = {"type": "fbm", "seed": 2, "scale": 3, "octaves": 4}
        b = dict(a, seed=3)
        values = [evaluate_field(a, x / 10, y / 10) for x in range(11) for y in range(11)]
        self.assertTrue(all(0 <= v <= 1 for v in values))
        self.assertEqual(evaluate_field(a, 0.31, 0.67), evaluate_field(a, 0.31, 0.67))
        self.assertNotEqual(evaluate_field(a, 0.31, 0.67), evaluate_field(b, 0.31, 0.67))

    def test_voronoi_single_point_is_distance(self):
        value = evaluate_field({"type": "voronoi", "points": [[0, 0]], "scale": 2}, 0.3, 0.4)
        self.assertAlmostEqual(value, 1.0)

    def test_voronoi_two_points_is_second_minus_first_distance(self):
        spec = {"type": "voronoi", "points": [[0.25, 0.5], [0.75, 0.5]], "scale": 2}
        self.assertAlmostEqual(evaluate_field(spec, 0.25, 0.5), 1.0)

    def test_radial_center_phase_and_decay(self):
        self.assertAlmostEqual(evaluate_field({"type": "radial", "phase": 0}, 0.5, 0.5), 1.0)
        self.assertAlmostEqual(evaluate_field({"type": "radial", "phase": math.pi}, 0.5, 0.5), -1.0)
        self.assertLess(abs(evaluate_field({"type": "radial", "decay": 4}, 0.9, 0.5)), 1.0)

    def test_scalar_outputs_are_finite_across_grid(self):
        specs = [
            {"type": "metaballs", "balls": [{"x": 0.5, "y": 0.5, "r": 0.2}]},
            {"type": "ripple", "sources": [{"x": 0.5, "y": 0.5}]},
            {"type": "fbm"}, {"type": "voronoi", "points": [[0.2, 0.3], [0.8, 0.7]]},
            {"type": "radial"},
        ]
        for spec in specs:
            for x in (0.0, 0.5, 1.0):
                for y in (0.0, 0.5, 1.0):
                    self.assertTrue(math.isfinite(evaluate_field(spec, x, y)))


class VectorAndStreamlineTests(unittest.TestCase):
    def test_swirl_at_center_is_zero(self):
        self.assertEqual(flow_vector({"type": "swirl"}, 0.5, 0.5), (0.0, 0.0))

    def test_swirl_directions_are_rotational(self):
        spec = {"type": "swirl", "center": [0.5, 0.5], "strength": 1, "radius": 0.5}
        vx, vy = flow_vector(spec, 0.75, 0.5)
        self.assertAlmostEqual(vx, 0.0)
        self.assertGreater(vy, 0.0)
        vx, vy = flow_vector(spec, 0.5, 0.75)
        self.assertLess(vx, 0.0)
        self.assertAlmostEqual(vy, 0.0)

    def test_curl_noise_is_deterministic_and_finite(self):
        spec = {"type": "curl_noise", "seed": 9, "scale": 2, "octaves": 3}
        self.assertEqual(flow_vector(spec, 0.2, 0.7), flow_vector(spec, 0.2, 0.7))
        self.assertTrue(all(math.isfinite(x) for x in flow_vector(spec, 0.2, 0.7)))

    def test_streamline_includes_start_and_is_deterministic(self):
        spec = {"type": "swirl", "center": [0.5, 0.5], "strength": 1, "radius": 0.6}
        first = trace_streamline(spec, 0.2, 0.5, steps=20, step_size=0.01)
        second = trace_streamline(spec, 0.2, 0.5, steps=20, step_size=0.01)
        self.assertEqual(first, second)
        self.assertEqual(first[0], (0.2, 0.5))
        self.assertGreaterEqual(len(first), 2)
        self.assertLessEqual(len(first), 21)

    def test_streamline_outside_bounds_is_empty(self):
        self.assertEqual(trace_streamline({"type": "swirl"}, 2, 2), [])

    def test_streamline_stops_before_boundary_exit(self):
        points = trace_streamline({"type": "swirl", "center": [0.5, 0.5], "strength": 4, "radius": 0.5}, 0.99, 0.5, steps=100, step_size=0.1)
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y in points))

    def test_streamline_rejects_invalid_steps_bounds_and_size(self):
        spec = {"type": "swirl"}
        for kwargs in ({"steps": 0}, {"steps": True}, {"steps": 10001}, {"step_size": 0}, {"step_size": float("nan")}, {"bounds": (0, 0, 0, 1)}, {"bounds": (0, 0, float("inf"), 1)}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                trace_streamline(spec, 0.5, 0.5, **kwargs)


if __name__ == "__main__":
    unittest.main()