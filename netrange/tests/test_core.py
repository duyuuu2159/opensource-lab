import contextlib
import io
import json
import unittest
from netrange.core import describe_network, run_query
from netrange.__main__ import main


class NetworkTests(unittest.TestCase):
    def test_ipv4_24(self):
        item = describe_network("192.0.2.17/24")
        self.assertEqual(item["network_address"], "192.0.2.0")
        self.assertEqual(item["last_address"], "192.0.2.255")
        self.assertEqual(item["first_usable"], "192.0.2.1")
        self.assertEqual(item["last_usable"], "192.0.2.254")
        self.assertEqual(item["address_count"], 256)

    def test_ipv4_31_uses_both_addresses(self):
        item = describe_network("198.51.100.8/31")
        self.assertEqual((item["first_usable"], item["last_usable"]), ("198.51.100.8", "198.51.100.9"))

    def test_ipv4_32(self):
        item = describe_network("198.51.100.8/32")
        self.assertEqual(item["address_count"], 1)
        self.assertEqual(item["first_usable"], item["last_usable"])

    def test_ipv6_64(self):
        item = describe_network("2001:db8::/64")
        self.assertEqual(item["family"], "IPv6")
        self.assertEqual(item["address_count"], 2**64)
        self.assertEqual(item["first_usable"], "2001:db8::1")

    def test_ipv6_128(self):
        item = describe_network("2001:db8::1/128")
        self.assertEqual((item["first_usable"], item["last_usable"]), ("2001:db8::1", "2001:db8::1"))

    def test_host_bits_are_normalized(self):
        self.assertEqual(describe_network("192.0.2.199/24")["cidr"], "192.0.2.0/24")

    def test_collapse_merges_networks(self):
        data = run_query(["192.0.2.0/25", "192.0.2.128/25"], collapse=True)
        self.assertEqual([item["cidr"] for item in data["networks"]], ["192.0.2.0/24"])

    def test_contains_true(self):
        self.assertTrue(run_query(["192.0.2.0/24"], contains="192.0.2.4")["contains"])

    def test_contains_false(self):
        self.assertFalse(run_query(["192.0.2.0/24"], contains="192.0.3.4")["contains"])

    def test_invalid_address_raises(self):
        with self.assertRaises(ValueError):
            run_query(["invalid"])

    def test_mixed_family_collapse_raises(self):
        with self.assertRaises(TypeError):
            run_query(["192.0.2.0/24", "2001:db8::/32"], collapse=True)

    def test_cli_json_and_invalid_exit(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(["192.0.2.0/24", "--contains", "192.0.2.9"]), 0)
        self.assertTrue(json.loads(stdout.getvalue())["contains"])
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(main(["bad"]), 2)


if __name__ == "__main__":
    unittest.main()
