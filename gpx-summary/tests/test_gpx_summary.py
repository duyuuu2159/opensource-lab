"""Tests for gpx-summary."""
from __future__ import annotations
import contextlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from gpx_summary import GPXError, summarize_gpx, summarize_text
from gpx_summary.core import EARTH_RADIUS_M, _haversine
from gpx_summary.__main__ import main


def gpx(inner: str, *, namespace: str = "http://www.topografix.com/GPX/1/1") -> str:
    attr = f' xmlns="{namespace}"' if namespace else ""
    return f'<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1"{attr}>{inner}</gpx>'


def trk(*points: str) -> str:
    return "<trk><trkseg>" + "".join(points) + "</trkseg></trk>"


def pt(lat: float, lon: float, *, ele: str | None = None, time: str | None = None) -> str:
    parts = [f'<trkpt lat="{lat}" lon="{lon}">']
    if ele is not None:
        parts.append(f"<ele>{ele}</ele>")
    if time is not None:
        parts.append(f"<time>{time}</time>")
    parts.append("</trkpt>")
    return "".join(parts)


class CoreTests(unittest.TestCase):
    def test_two_equator_points_use_haversine_radius(self):
        report = summarize_gpx(gpx(trk(pt(0, 0), pt(0, 1))))
        expected = EARTH_RADIUS_M * math.radians(1)
        self.assertAlmostEqual(report["distance_meters"], round(expected, 3), places=3)
        self.assertEqual(report["tracks"], 1)
        self.assertEqual(report["segments"], 1)
        self.assertEqual(report["points"], 2)
        self.assertEqual(report["valid_points"], 2)

    def test_ascent_and_descent_accumulate_positive_and_negative_changes(self):
        report = summarize_gpx(gpx(trk(pt(0, 0, ele="10"), pt(0.001, 0, ele="25"), pt(0.002, 0, ele="20"), pt(0.003, 0, ele="30"))))
        self.assertEqual(report["ascent_m"], 25.0)
        self.assertEqual(report["descent_m"], 5.0)
        self.assertEqual(report["missing_elevation_count"], 0)

    def test_missing_or_invalid_elevation_is_counted_and_ignored(self):
        report = summarize_gpx(gpx(trk(pt(0, 0, ele="10"), pt(0.001, 0), pt(0.002, 0, ele="NaN"), pt(0.003, 0, ele="20"))))
        self.assertEqual(report["ascent_m"], 10.0)
        self.assertEqual(report["missing_elevation_count"], 2)

    def test_distance_and_climb_do_not_cross_segments(self):
        inner = "<trk><trkseg>" + pt(0, 0, ele="10") + pt(0, 1, ele="20") + "</trkseg><trkseg>" + pt(10, 10, ele="100") + pt(10, 11, ele="110") + "</trkseg></trk>"
        report = summarize_gpx(gpx(inner))
        expected = EARTH_RADIUS_M * math.radians(1) + EARTH_RADIUS_M * math.cos(math.radians(10)) * math.radians(1)
        self.assertAlmostEqual(report["distance_meters"], round(expected, 3), delta=0.05)
        self.assertEqual(report["ascent_m"], 20.0)
        self.assertEqual(report["segments"], 2)

    def test_invalid_coordinates_are_skipped_and_counted(self):
        inner = trk(pt(0, 0), '<trkpt lat="91" lon="0"/>', '<trkpt lat="0" lon="-181"/>', '<trkpt lat="no" lon="0"/>', pt(0, 1))
        report = summarize_gpx(gpx(inner))
        self.assertEqual(report["points"], 5)
        self.assertEqual(report["valid_points"], 2)
        self.assertEqual(report["invalid_point_count"], 3)
        self.assertEqual(report["distance_meters"], round(EARTH_RADIUS_M * math.radians(1), 3))
        self.assertEqual(len(report["warnings"]), 1)

    def test_times_accept_z_and_offsets_and_report_duration(self):
        inner = trk(pt(0, 0, time="2026-01-01T00:00:00Z"), pt(0, 0, time="2026-01-01T01:00:00+01:00"), pt(0, 0, time="2026-01-01T01:00:01Z"))
        report = summarize_gpx(gpx(inner))
        self.assertEqual(report["invalid_time_count"], 0)
        self.assertEqual(report["duration_seconds"], 3601.0)

    def test_naive_iso_timestamp_is_invalid_time(self):
        report = summarize_gpx(gpx(trk(pt(0, 0, time="2026-01-01T00:00:00"), pt(0, 1))))
        self.assertEqual(report["invalid_time_count"], 2)
        self.assertEqual(report["duration_seconds"], 0.0)

    def test_single_or_no_timestamps_duration_is_zero(self):
        report = summarize_gpx(gpx(trk(pt(0, 0, time="2026-01-01T00:00:00Z"))))
        self.assertEqual(report["duration_seconds"], 0.0)
        report = summarize_gpx(gpx(trk(pt(0, 0), pt(0, 1))))
        self.assertEqual(report["duration_seconds"], 0.0)
        self.assertEqual(report["invalid_time_count"], 2)

    def test_unnamespaced_gpx_is_supported(self):
        report = summarize_gpx(gpx(trk(pt(10, 20), pt(10, 21)), namespace=""))
        self.assertEqual(report["points"], 2)
        self.assertGreater(report["distance_meters"], 0)

    def test_wrong_namespace_and_wrong_root_and_missing_tracks_fail(self):
        for payload in (
            gpx(trk(pt(0, 0)), namespace="http://www.topografix.com/GPX/1/0"),
            '<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark/></kml>',
            gpx("<wpt lat=\"0\" lon=\"0\"/>"),
        ):
            with self.subTest(payload=payload[:40]), self.assertRaises(GPXError):
                summarize_gpx(payload)

    def test_malformed_xml_raises_gpx_error(self):
        with self.assertRaises(GPXError):
            summarize_gpx("<gpx><trk>")

    def test_doctype_entity_declarations_are_rejected(self):
        with self.assertRaises(GPXError):
            summarize_gpx('<!DOCTYPE gpx [<!ENTITY x "y">]>' + gpx(trk(pt(0, 0))))

    def test_bom_and_str_and_bytes_are_supported(self):
        text = gpx(trk(pt(0, 0), pt(0, 1)))
        first = summarize_text(text)
        self.assertEqual(summarize_gpx(b"\xef\xbb\xbf" + text.encode("utf-8")), first)
        with self.assertRaises(TypeError):
            summarize_gpx(123)

    def test_multiple_tracks_are_counted_and_distance_summed(self):
        inner = trk(pt(0, 0), pt(0, 1)) + trk(pt(20, 0), pt(20, 1))
        report = summarize_gpx(gpx(inner))
        self.assertEqual(report["tracks"], 2)
        self.assertEqual(report["segments"], 2)
        self.assertGreater(report["distance_meters"], EARTH_RADIUS_M * math.radians(1))

    def test_haversine_zero_distance_has_no_negative_rounding(self):
        self.assertEqual(_haversine(10, 20, 10, 20), 0.0)


class CliTests(unittest.TestCase):
    def run_main(self, argv, stdin_text=""):
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", io.StringIO(stdin_text)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_reads_file_and_is_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "track.gpx"
            original = gpx(trk(pt(0, 0), pt(0, 1))).encode("utf-8")
            p.write_bytes(original)
            code, out, err = self.run_main([str(p)])
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(json.loads(out)["points"], 2)
            self.assertEqual(p.read_bytes(), original)

    def test_cli_stdin_default_and_dash(self):
        for args in ([], ["-"]):
            with self.subTest(args=args):
                code, out, err = self.run_main(args, gpx(trk(pt(1, 2), pt(1, 3))))
                self.assertEqual((code, err), (0, ""))
                self.assertEqual(json.loads(out)["valid_points"], 2)

    def test_cli_missing_file_and_invalid_gpx_exit_two(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "missing.gpx"
            code, out, err = self.run_main([str(missing)])
            self.assertEqual((code, out), (2, ""))
            self.assertIn("gpx-summary:", err)
        code, out, err = self.run_main([], "not xml")
        self.assertEqual((code, out), (2, ""))

    def test_cli_invalid_utf8_stdin_exit_two(self):
        buffer = io.BytesIO(b"\xff")
        stdin = type("FakeStdin", (), {"buffer": buffer})()
        out, err = io.StringIO(), io.StringIO()
        with patch("sys.stdin", stdin), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([])
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertTrue(err.getvalue())

    def test_console_module_runs(self):
        import os, subprocess
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run([sys.executable, "-B", "-m", "gpx_summary", "-"], input=gpx(trk(pt(0, 0), pt(0, 1))).encode(), cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["tracks"], 1)


if __name__ == "__main__":
    unittest.main()
