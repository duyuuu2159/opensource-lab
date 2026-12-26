import tempfile
import unittest
from pathlib import Path

from kerfwise.model import Invalid, dump, fmt, measure, parse_job, read_json


def order():
    return {
        "name": "Workshop",
        "unit": "mm",
        "kerf": "2.35",
        "save_at": 30,
        "stock": [{"id": "S", "profile": "P", "qty": 2, "length": 100}],
        "parts": [{"id": "A", "profile": "P", "qty": 1, "length": "80.2"}],
    }


class Contract(unittest.TestCase):
    def read(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            path.write_bytes(data.encode("utf-8"))
            return read_json(path)

    def test_exact_real_token_and_bom(self):
        raw = "\ufeff" + dump(order()).replace('"80.2"', "80.200001")
        job = parse_job(self.read(raw))
        self.assertEqual(job.parts[0].length, 80200001)
        self.assertEqual(fmt(job.kerf), "2.35")

    def test_canonical_positive_and_negative(self):
        self.assertEqual(fmt(0), "0")
        self.assertEqual(fmt(1), "0.000001")
        self.assertEqual(fmt(-1210000), "-1.21")
        self.assertEqual(fmt(1000000000000000), "1000000000")
        for n in (1, 250, 1234567, 999999999999999):
            self.assertEqual(measure(fmt(n), "x"), n)

    def test_rejects_inexact_or_invalid(self):
        for value in (
            True,
            None,
            0.1,
            -1,
            "+1",
            "1e-4",
            " 1",
            "2.",
            ".5",
            "0.0000001",
            "1234567890",
        ):
            with self.subTest(value=value), self.assertRaises(Invalid):
                measure(value, "x")
        with self.assertRaises(Invalid):
            parse_job(self.read(dump(order()).replace('"80.2"', "1.0e1")))

    def test_duplicate_keys_and_nonfinite(self):
        for text in ('{"a":2,"a":3}', '{"k":NaN}', '{"k":Infinity}', '{"x":}'):
            with self.subTest(text=text), self.assertRaises(Invalid):
                self.read(text)

    def test_malformed_rows(self):
        for key, value in (
            ("id", 1),
            ("profile", "\tbad"),
            ("length", 0),
            ("qty", 0),
            ("qty", True),
            ("qty", "2"),
            ("extra", False),
        ):
            data = order()
            data["parts"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(Invalid):
                parse_job(data)

    def test_duplicate_identifiers(self):
        for table in ("stock", "parts"):
            data = order()
            data[table].append(data[table][0].copy())
            with self.assertRaisesRegex(Invalid, "duplicate"):
                parse_job(data)

    def test_unknown_and_missing_fields(self):
        for change in (
            {"blade": 1},
            {"unit": "cm"},
            {"stock": {}},
            {"parts": []},
            {"name": "\u202eABC"},
            {"name": "a" * 65},
        ):
            with self.subTest(change=change), self.assertRaises(Invalid):
                parse_job({**order(), **change})
        data = order()
        del data["kerf"]
        with self.assertRaisesRegex(Invalid, "missing"):
            parse_job(data)

    def test_quantity_bounds(self):
        for table, qty in (("stock", 10001), ("parts", 2001)):
            data = order()
            data[table][0]["qty"] = qty
            with self.assertRaises(Invalid):
                parse_job(data)

    def test_invalid_inventory(self):
        data = order()
        for patch in ({"schema": "other"}, {"unit": "in"}, {"stock": data["stock"]}):
            inventory = {"schema": "kerfwise.inventory/1", "unit": "mm", "stock": [], **patch}
            with self.assertRaises(Invalid):
                parse_job(data, inventory)

    def test_invalid_kind(self):
        data = order()
        data["stock"][0]["kind"] = "used"
        with self.assertRaisesRegex(Invalid, "kind"):
            parse_job(data)
