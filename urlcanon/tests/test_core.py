"""Unit tests for urlcanon.core; standard library unittest only."""

import json
import unittest

from urlcanon import (
    DEFAULT_PORTS,
    DEFAULT_TRACKING_PARAMS,
    RESULT_FIELDS,
    InvalidURLError,
    canonicalize_url,
    normalize_url,
    normalize_urls,
    result_to_json,
)


class CanonicalizationTests(unittest.TestCase):
    def test_scheme_and_host_are_lowercased(self):
        result = normalize_url("HTTPS://ExAmPlE.CoM/Path")
        self.assertEqual(result["normalized_url"], "https://example.com/Path")
        self.assertFalse(result["had_credentials"])
        self.assertFalse(result["had_fragment"])
        self.assertTrue(result["changed"])

    def test_default_ports_are_removed_for_matching_scheme(self):
        self.assertEqual(normalize_url("http://Example.com:80/a")["normalized_url"], "http://example.com/a")
        self.assertEqual(normalize_url("https://Example.com:443/a")["normalized_url"], "https://example.com/a")
        self.assertEqual(normalize_url("HTTP://Example.com:0080")["normalized_url"], "http://example.com/")
        self.assertEqual(normalize_url("https://Example.com:0443")["normalized_url"], "https://example.com/")
        self.assertEqual(DEFAULT_PORTS, {"http": 80, "https": 443})

    def test_non_default_ports_are_preserved(self):
        self.assertEqual(normalize_url("https://EXAMPLE.com:80/a")["normalized_url"], "https://example.com:80/a")
        self.assertEqual(normalize_url("http://example.com:443/a")["normalized_url"], "http://example.com:443/a")
        self.assertEqual(normalize_url("http://example.com:8080/a")["normalized_url"], "http://example.com:8080/a")
        self.assertEqual(normalize_url("https://example.com:08443/a")["normalized_url"], "https://example.com:8443/a")
        self.assertEqual(normalize_url("ftp://example.com:21/a")["normalized_url"], "ftp://example.com:21/a")
        self.assertEqual(normalize_url("http://example.com:0/")["normalized_url"], "http://example.com:0/")
        self.assertEqual(normalize_url("http://example.com:65535/")["normalized_url"], "http://example.com:65535/")

    def test_empty_port_suffix_is_treated_as_unspecified(self):
        self.assertEqual(normalize_url("http://example.com:/a")["normalized_url"], "http://example.com/a")
        self.assertEqual(normalize_url("https://example.com:/a")["normalized_url"], "https://example.com/a")

    def test_empty_path_becomes_slash(self):
        self.assertEqual(normalize_url("https://example.com")["normalized_url"], "https://example.com/")
        self.assertEqual(normalize_url("https://example.com?b=2&a=1")["normalized_url"], "https://example.com/?a=1&b=2")
        self.assertEqual(normalize_url("https://example.com#frag")["normalized_url"], "https://example.com/")
        self.assertEqual(normalize_url("https://example.com/")["normalized_url"], "https://example.com/")
        # Non-empty paths gain no trailing slash and dot segments stay intact.
        self.assertEqual(normalize_url("https://example.com/a/../b")["normalized_url"], "https://example.com/a/../b")
        self.assertEqual(normalize_url("https://example.com//x")["normalized_url"], "https://example.com//x")

    def test_query_sorted_by_key_with_stable_equal_keys(self):
        url = "https://example.com/search?z=1&a=first&b=2&a=second&a=third&Z=upper&%61=encoded"
        result = normalize_url(url)
        self.assertEqual(
            result["normalized_url"],
            "https://example.com/search?Z=upper&a=first&a=second&a=third&%61=encoded&b=2&z=1",
        )
        self.assertEqual(result["query_count"], 7)
        self.assertEqual(result["removed_params"], [])
        self.assertTrue(result["changed"])

    def test_already_canonical_url_is_unchanged(self):
        url = "https://example.com/a?a=1&b=2"
        result = normalize_url(url)
        self.assertEqual(result["normalized_url"], url)
        self.assertFalse(result["changed"])
        self.assertEqual(result["query_count"], 2)
        self.assertFalse(result["had_credentials"])
        self.assertFalse(result["had_fragment"])
        self.assertEqual(result["input_index"], 0)

    def test_fragment_detection_and_fragment_only_removal(self):
        result = normalize_url("https://example.com/a#section")
        self.assertEqual(result["normalized_url"], "https://example.com/a")
        self.assertTrue(result["had_fragment"])
        self.assertTrue(result["changed"])
        self.assertEqual(result["removed_params"], [])
        empty_fragment = normalize_url("https://example.com/a#")
        self.assertTrue(empty_fragment["had_fragment"])
        self.assertTrue(empty_fragment["changed"])
        self.assertEqual(empty_fragment["normalized_url"], "https://example.com/a")
        # The first # starts the fragment; later # characters are fragment content.
        self.assertEqual(normalize_url("https://example.com/a#x#y")["normalized_url"], "https://example.com/a")
        # An encoded # inside the query is data, not a fragment marker.
        encoded = normalize_url("https://example.com/a?q=x%23y#real")
        self.assertEqual(encoded["normalized_url"], "https://example.com/a?q=x%23y")
        self.assertTrue(encoded["had_fragment"])

    def test_userinfo_removed_by_default_and_reported(self):
        result = normalize_url("https://alice:s3cret@Example.com:443/p?x=1#f")
        self.assertEqual(result["normalized_url"], "https://example.com/p?x=1")
        self.assertTrue(result["had_credentials"])
        self.assertTrue(result["had_fragment"])
        self.assertTrue(result["changed"])
        self.assertNotIn("alice", json.dumps(result))
        self.assertNotIn("s3cret", json.dumps(result))
        self.assertEqual(result["removed_params"], [])
        self.assertEqual(result["query_count"], 1)
        # Percent-encoded @ is allowed in the password; the last raw @ separates the host.
        self.assertEqual(normalize_url("https://user:p%40ss@example.com/")["normalized_url"], "https://example.com/")
        self.assertEqual(normalize_url("https://a@b:pw@example.com/")["normalized_url"], "https://example.com/")
        # An @ inside the path is not userinfo.
        self.assertFalse(normalize_url("https://example.com/@user")["had_credentials"])

    def test_keep_userinfo_preserves_it_and_removal_is_still_reported(self):
        result = normalize_url("https://alice:s3cret@EXAMPLE.com:443/p", keep_userinfo=True)
        self.assertEqual(result["normalized_url"], "https://alice:s3cret@example.com/p")
        self.assertTrue(result["had_credentials"])
        self.assertTrue(result["changed"])
        partial = normalize_url("https://alice@example.com", keep_userinfo=True)
        self.assertEqual(partial["normalized_url"], "https://alice@example.com/")
        self.assertTrue(partial["had_credentials"])
        no_password = normalize_url("https://alice:@example.com/", keep_userinfo=True)
        self.assertEqual(no_password["normalized_url"], "https://alice:@example.com/")
        empty = normalize_url("https://@example.com/", keep_userinfo=True)
        self.assertEqual(empty["normalized_url"], "https://@example.com/")
        self.assertTrue(empty["had_credentials"])
        self.assertFalse(normalize_url("https://example.com/", keep_userinfo=True)["had_credentials"])
        self.assertFalse(normalize_url("https://example.com/")["had_credentials"])
        kept = normalize_url("https://user:p%40ss@example.com:8080/p?a=1&utm_source=x#f", keep_userinfo=True)
        self.assertEqual(kept["normalized_url"], "https://user:p%40ss@example.com:8080/p?a=1")
        self.assertTrue(kept["had_credentials"])

    def test_default_tracking_parameters_are_removed_and_reported(self):
        url = (
            "https://example.com/p?utm_source=news&utm_medium=email&utm_campaign=c&utm_term=t"
            "&utm_content=k&utm_id=i&utm_anything=1&fbclid=F&gclid=G&mc_eid=E&mc_cid=C&ref=home"
            "&keep=yes&fbclid=second"
        )
        result = normalize_url(url)
        self.assertEqual(result["normalized_url"], "https://example.com/p?keep=yes")
        self.assertEqual(
            result["removed_params"],
            [
                "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id",
                "utm_anything", "fbclid", "gclid", "mc_eid", "mc_cid", "ref", "fbclid",
            ],
        )
        self.assertEqual(result["query_count"], 1)
        self.assertEqual(DEFAULT_TRACKING_PARAMS, {"fbclid", "gclid", "mc_eid", "mc_cid", "ref"})

    def test_tracking_keys_are_exact_case_sensitive_names_not_substrings(self):
        url = "https://example.com/?Ref=1&REF=2&fbclid_extra=3&my_ref=4&utm=5&UTM_source=6&fbclid=7"
        result = normalize_url(url)
        self.assertEqual(
            result["normalized_url"],
            "https://example.com/?REF=2&Ref=1&UTM_source=6&fbclid_extra=3&my_ref=4&utm=5",
        )
        self.assertEqual(result["removed_params"], ["fbclid"])
        self.assertEqual(result["query_count"], 6)
        # Tracking keys are matched by name whatever their value looks like.
        self.assertEqual(
            normalize_url("https://example.com/?utm_source&ref&keep=1")["normalized_url"],
            "https://example.com/?keep=1",
        )

    def test_keep_tracking_retains_defaults_and_sorts_them(self):
        result = normalize_url("https://example.com/?utm_source=b&ref=a&keep=1#x", keep_tracking=True)
        self.assertEqual(result["normalized_url"], "https://example.com/?keep=1&ref=a&utm_source=b")
        self.assertEqual(result["removed_params"], [])
        self.assertEqual(result["query_count"], 3)
        # keep_tracking only disables the built-in list, not an explicit --strip.
        stripped = normalize_url("https://example.com/?utm_source=b&ref=a&x=1", keep_tracking=True, strip=["ref"])
        self.assertEqual(stripped["normalized_url"], "https://example.com/?utm_source=b&x=1")
        self.assertEqual(stripped["removed_params"], ["ref"])

    def test_strip_adds_exact_names_and_preserves_others(self):
        url = "https://example.com/?b=1&session=abc&Session=xyz&utm_source=s&sid=9&ref=r"
        result = normalize_url(url, strip=["session", "sid", "fbclid"])
        self.assertEqual(result["normalized_url"], "https://example.com/?Session=xyz&b=1")
        self.assertEqual(result["removed_params"], ["session", "utm_source", "sid", "ref"])
        self.assertEqual(result["query_count"], 2)
        # An explicit strip name that is never present is harmless and never reported.
        self.assertNotIn("fbclid", result["removed_params"])

    def test_strip_is_repeatable_and_order_independent(self):
        url = "https://example.com/?token=1&session=2&other=3"
        first = normalize_url(url, strip=["token", "session"])
        second = normalize_url(url, strip=("session", "token"))
        self.assertEqual(first["normalized_url"], "https://example.com/?other=3")
        self.assertEqual(first["removed_params"], ["token", "session"])
        self.assertEqual(second["normalized_url"], "https://example.com/?other=3")
        self.assertEqual(second["removed_params"], ["token", "session"])

    def test_keep_overrides_strip_and_tracking_defaults(self):
        url = "https://example.com/?ref=r&utm_source=s&session=abc&token=t&sid=1&z=2"
        result = normalize_url(url, strip=["session", "ref", "token", "sid"], keep=["ref", "utm_source", "session"])
        # ref is both stripped and kept: keep wins. utm_source is a default exception.
        # session is both stripped and kept: kept. token and sid are stripped; ref is not reported.
        self.assertEqual(
            result["normalized_url"],
            "https://example.com/?ref=r&session=abc&utm_source=s&z=2",
        )
        self.assertEqual(result["removed_params"], ["token", "sid"])
        self.assertEqual(result["query_count"], 4)
        again = normalize_url(url, strip=["session", "ref", "token", "sid"], keep=["session", "ref", "utm_source"])
        self.assertEqual(result["normalized_url"], again["normalized_url"])
        self.assertEqual(result["removed_params"], again["removed_params"])
        # --keep ref leaves the other default trackers stripped.
        only_ref = normalize_url(url, keep=["ref"])
        self.assertEqual(only_ref["normalized_url"], "https://example.com/?ref=r&session=abc&sid=1&token=t&z=2")
        self.assertEqual(only_ref["removed_params"], ["utm_source"])

    def test_keep_works_alongside_keep_tracking_and_explicit_strip(self):
        result = normalize_url(
            "https://example.com/?ref=a&utm_campaign=b&gclid=c&session=d&fbclid=e",
            keep_tracking=True,
            strip=["session"],
            keep=["fbclid"],
        )
        self.assertEqual(result["normalized_url"], "https://example.com/?fbclid=e&gclid=c&ref=a&utm_campaign=b")
        self.assertEqual(result["removed_params"], ["session"])
        self.assertEqual(result["query_count"], 4)

    def test_query_values_are_untouched_and_only_key_names_are_reported(self):
        url = "https://example.com/?b=hello%20world&utm_source=SECRET-CAMPAIGN&a=x+y&token=SECRET-TOKEN&flag&empty="
        result = normalize_url(url, strip=["token"])
        self.assertEqual(
            result["normalized_url"],
            "https://example.com/?a=x+y&b=hello%20world&empty=&flag",
        )
        self.assertEqual(result["removed_params"], ["utm_source", "token"])
        text = result_to_json(result)
        self.assertNotIn("SECRET", text)
        # Values containing encoded separators stay inside their own value.
        self.assertEqual(
            normalize_url("https://example.com/?a=1%26utm_source%3Dx&utm_source=y")["normalized_url"],
            "https://example.com/?a=1%26utm_source%3Dx",
        )
        # A literal = inside a value and a semicolon inside a key are preserved.
        self.assertEqual(normalize_url("https://example.com/?b=x=y&a=1")["normalized_url"], "https://example.com/?a=1&b=x=y")
        self.assertEqual(normalize_url("https://example.com/?b=2;a=1")["normalized_url"], "https://example.com/?b=2;a=1")

    def test_empty_query_fields_are_dropped_without_being_reported(self):
        self.assertEqual(normalize_url("https://example.com/?")["normalized_url"], "https://example.com/")
        self.assertEqual(normalize_url("https://example.com/a?")["removed_params"], [])
        result = normalize_url("https://example.com/?&&b=2&&a=1&&utm_source=x&&")
        self.assertEqual(result["normalized_url"], "https://example.com/?a=1&b=2")
        self.assertEqual(result["removed_params"], ["utm_source"])
        self.assertEqual(result["query_count"], 2)
        all_removed = normalize_url("https://example.com/?utm_source=x&ref")
        self.assertEqual(all_removed["normalized_url"], "https://example.com/")
        self.assertEqual(all_removed["removed_params"], ["utm_source", "ref"])
        self.assertEqual(all_removed["query_count"], 0)


class EncodingTests(unittest.TestCase):
    def test_percent_encoding_is_preserved_exactly_and_not_double_encoded(self):
        url = "https://example.com/a%2Fb/%7euser?q=%2F%20%7E&path=caf%C3%A9#frag%20ment"
        result = normalize_url(url)
        self.assertEqual(result["normalized_url"], "https://example.com/a%2Fb/%7euser?path=caf%C3%A9&q=%2F%20%7E")
        self.assertEqual(result["query_count"], 2)
        self.assertEqual(result["normalized_url"].count("%"), 7)
        # Encoded dot segments and slashes in the path are not decoded or resolved.
        self.assertEqual(
            normalize_url("https://example.com/a/%2E%2E/b%2Fc")["normalized_url"],
            "https://example.com/a/%2E%2E/b%2Fc",
        )

    def test_encoded_keys_are_classified_by_decoded_name(self):
        url = "https://example.com/?%75tm_source=tracked&%72ef=tracked&session=tracked&keep=1&my%20key=yes"
        result = normalize_url(url, strip=["my key", "session"], keep=["ref"])
        # The decoded key "ref" is kept and is emitted with its original spelling %72ef.
        self.assertEqual(result["normalized_url"], "https://example.com/?keep=1&%72ef=tracked")
        self.assertEqual(result["removed_params"], ["utm_source", "session", "my key"])
        self.assertEqual(result["query_count"], 2)
        plus = normalize_url("https://example.com/?a+b=1&other=2", strip=["a b"])
        self.assertEqual(plus["normalized_url"], "https://example.com/?other=2")
        self.assertEqual(plus["removed_params"], ["a b"])
        # Option values are matched against the decoded key as literal text: %72ef is not decoded again.
        literal_option = normalize_url("https://example.com/?ref=1&keep=2", keep=["%61"])
        self.assertEqual(literal_option["normalized_url"], "https://example.com/?keep=2")
        self.assertEqual(literal_option["removed_params"], ["ref"])
        self.assertEqual(normalize_url("https://example.com/?%61=1&b=2", keep=["a"])["normalized_url"], "https://example.com/?%61=1&b=2")
        # Keys with encoded separators are not split.
        embedded = normalize_url("https://example.com/?a%26utm_source%3Dx=1&utm_source=2")
        self.assertEqual(embedded["normalized_url"], "https://example.com/?a%26utm_source%3Dx=1")
        self.assertEqual(embedded["removed_params"], ["utm_source"])

    def test_percent_encoded_host_is_rejected_not_decoded(self):
        for url in ("https://exa%6Dple.com/", "https://exa%2Fmple.com/", "https://example%2Ecom/"):
            with self.subTest(url=url):
                with self.assertRaises(InvalidURLError):
                    normalize_url(url)

    def test_malformed_percent_encoding_is_rejected_in_every_component(self):
        bad_urls = (
            "https://user:p%4@example.com/",
            "https://example.com/%",
            "https://example.com/%2",
            "https://example.com/%GG",
            "https://example.com/?a=%2&b=1",
            "https://example.com/?a=%ZZ",
            "https://example.com/?ok=1#bad%",
            "https://example.com/?ok=1#frag%2G",
        )
        for url in bad_urls:
            with self.subTest(url=url):
                with self.assertRaises(InvalidURLError):
                    normalize_url(url)
        # A stray percent inside a fragment that would be removed still makes the URL invalid.
        with self.assertRaises(InvalidURLError):
            normalize_url("https://user:pw@example.com/?utm_source=x#%", keep_userinfo=False)

    def test_non_ascii_urls_round_trip_as_ascii_json(self):
        result = normalize_url("https://example.com/café?q=猫")
        self.assertEqual(result["normalized_url"], "https://example.com/café?q=猫")
        text = result_to_json(result)
        self.assertTrue(text.isascii())
        self.assertEqual(json.loads(text), result)
        self.assertEqual(result["query_count"], 1)
        ordered = normalize_url("https://example.com/?é=2&a=1&猫=3")
        self.assertEqual(ordered["normalized_url"], "https://example.com/?a=1&é=2&猫=3")


class IpLiteralTests(unittest.TestCase):
    def test_ipv6_loopback_is_normalized_as_a_host(self):
        result = normalize_url("HTTP://[::1]:80/a?b=2&a=1#f")
        self.assertEqual(result["normalized_url"], "http://[::1]/a?a=1&b=2")
        self.assertEqual(result["query_count"], 2)
        self.assertTrue(result["had_fragment"])

    def test_ipv6_non_default_port_is_kept_and_default_port_removed(self):
        self.assertEqual(normalize_url("https://[::1]:8443/")["normalized_url"], "https://[::1]:8443/")
        self.assertEqual(normalize_url("https://[::1]:443/")["normalized_url"], "https://[::1]/")
        self.assertEqual(normalize_url("http://[::1]:443/")["normalized_url"], "http://[::1]:443/")
        self.assertEqual(normalize_url("http://[::1]:0080/")["normalized_url"], "http://[::1]/")

    def test_ipv6_is_validated_and_lowercased_as_text(self):
        self.assertEqual(
            normalize_url("https://[2001:0DB8:0000:0000:0000:0000:0000:0001]:443/x")["normalized_url"],
            "https://[2001:0db8:0000:0000:0000:0000:0000:0001]/x",
        )
        self.assertEqual(normalize_url("https://[FE80::1%25ETH0]:443/")["normalized_url"], "https://[fe80::1%25eth0]/")
        with self.assertRaises(InvalidURLError):
            normalize_url("https://[2001:db8:::1]/")

    def test_ipv6_with_userinfo_and_query(self):
        result = normalize_url("https://user:pw@[2001:DB8::1]:443/p?b=2&utm_source=x&a=1#f")
        self.assertEqual(result["normalized_url"], "https://[2001:db8::1]/p?a=1&b=2")
        self.assertEqual(result["removed_params"], ["utm_source"])
        self.assertTrue(result["had_credentials"])
        self.assertTrue(result["had_fragment"])
        self.assertNotIn("pw", json.dumps(result))

    def test_invalid_ipv6_forms_are_rejected(self):
        bad = (
            "https://[::1/",
            "https://[::1]extra/",
            "https://[::1]:abc/",
            "https://::1/",
            "https://[not-an-ip]/",
            "https://[1.2.3.4]/",
            "https://[::1%]/",
            "https://[::1%25]/",
            "https://[::1%2%5]/",
            "https://[]/",
            "https://example.com]/",
            "https://[::1]:70000/",
        )
        for url in bad:
            with self.subTest(url=url):
                with self.assertRaises(InvalidURLError):
                    normalize_url(url)

    def test_ipv4_and_registered_names_need_no_dns(self):
        self.assertEqual(normalize_url("http://127.0.0.1:80/x")["normalized_url"], "http://127.0.0.1/x")
        self.assertEqual(normalize_url("http://192.0.2.10:8080/x")["normalized_url"], "http://192.0.2.10:8080/x")
        # No resolution and no trailing-dot removal.
        self.assertEqual(
            normalize_url("https://Does-Not-Exist.Invalid./x")["normalized_url"],
            "https://does-not-exist.invalid./x",
        )
        self.assertEqual(normalize_url("https://localhost/")["normalized_url"], "https://localhost/")
        self.assertEqual(normalize_url("my+scheme://Host.Name/")["normalized_url"], "my+scheme://host.name/")


class InvalidInputTests(unittest.TestCase):
    def assertInvalid(self, url):
        with self.assertRaises(InvalidURLError) as caught:
            normalize_url(url)
        self.assertIsInstance(caught.exception, ValueError)
        return caught.exception

    def test_missing_or_malformed_scheme_and_authority(self):
        for url in (
            "",
            "example.com/path",
            "/relative/path",
            "//example.com/",
            "http:example.com",
            "http:/example.com/",
            "1http://example.com/",
            "://example.com/",
            "mailto:user@example.com",
            "javascript:alert(1)",
            " https://example.com/",
            "https://example.com/ ",
        ):
            with self.subTest(url=url):
                self.assertInvalid(url)

    def test_empty_host_or_bad_port(self):
        for url in (
            "https://",
            "https:///path",
            "https://?a=1",
            "https://#frag",
            "https://:443/",
            "https://user@/",
            "https:///",
            "https://example.com:99999/",
            "https://example.com:65536/",
            "https://example.com:123456/",
            "https://example.com:abc/",
            "https://example.com:8a/",
            "https://example.com:-1/",
            "https://example.com: 80/",
            "https://example.com:8:0/",
            "https://example.com:80:80/",
        ):
            with self.subTest(url=url):
                self.assertInvalid(url)

    def test_whitespace_controls_and_forbidden_characters(self):
        for url in (
            "https://example.com/a b",
            "https://example.com/a\tb",
            "https://example.com/a\nb",
            "https://example.com/a\x00b",
            "https://example.com/a\x7fb",
            "https://example.com/a\u3000b",
            "https://exa mple.com/",
            "https://example.com/<script>",
            "https://example.com/\"x\"",
            "https://example.com/{x}",
            "https://example.com/a|b",
            "https://example.com/a\\b",
            "https://example.com/a^b",
            "https://example.com/`x`",
            "https://example.com/?a=<1>",
            "https://example.com/#a b",
            "https://user name@example.com/",
            "https://user\tname@example.com/",
        ):
            with self.subTest(url=url):
                self.assertInvalid(url)

    def test_invalid_inputs_in_positions_that_are_stripped_or_ignored(self):
        self.assertInvalid("https://example.com/?utm_source=x#bad frag")
        self.assertInvalid("https://example.com/?a=1&bad key=2")
        self.assertInvalid("mailto:user@example.com#frag")
        self.assertInvalid("https://user%ZZ:pw@example.com/")
        self.assertInvalid("https://example.com:99999/?utm_source=x#f")

    def test_non_string_and_non_ascii_digit_inputs(self):
        self.assertInvalid(None)
        self.assertInvalid(123)
        self.assertInvalid(b"https://example.com/")
        # Arabic-Indic digits are not ASCII port digits.
        self.assertInvalid("https://example.com:\u0668\u0660/")

    def test_error_message_does_not_echo_the_url(self):
        exc = self.assertInvalid("https://alice:TOPSECRET@example.com/?api_key=ALSO-SECRET#bad frag")
        self.assertNotIn("TOPSECRET", str(exc))
        self.assertNotIn("ALSO-SECRET", str(exc))
        self.assertNotIn("alice", str(exc))

    def test_invalid_option_values_raise_value_error(self):
        with self.assertRaises(ValueError):
            normalize_url("https://example.com/", strip=[""])
        with self.assertRaises(ValueError):
            normalize_url("https://example.com/", keep=[None])
        with self.assertRaises(ValueError):
            normalize_url("https://example.com/", strip=123)


class BatchAndOutputTests(unittest.TestCase):
    def test_normalize_urls_assigns_indexes_and_preserves_order(self):
        urls = [
            "HTTPS://Example.com:443/?utm_source=a&z=1#f",
            "https://example.com/?b=2&a=1",
            "https://example.com/",
        ]
        results = normalize_urls(urls, strip=["z"])
        self.assertEqual([r["input_index"] for r in results], [0, 1, 2])
        self.assertEqual(results[0]["normalized_url"], "https://example.com/")
        self.assertEqual(results[0]["removed_params"], ["utm_source", "z"])
        self.assertTrue(results[0]["changed"])
        self.assertEqual(results[1]["normalized_url"], "https://example.com/?a=1&b=2")
        self.assertFalse(results[2]["changed"])
        self.assertEqual(list(results[0]), list(RESULT_FIELDS))

    def test_normalize_urls_is_all_or_nothing_on_error(self):
        with self.assertRaises(InvalidURLError):
            normalize_urls(["https://example.com/", "https://example.com/?a=1", "not a url", "https://example.com/"])
        with self.assertRaises(InvalidURLError):
            normalize_urls(iter(["https://example.com/", 42]))
        with self.assertRaises(ValueError):
            normalize_urls(["https://example.com/"], strip=[""])
        self.assertEqual(normalize_urls([]), [])

    def test_result_has_exactly_the_stable_fields_in_order(self):
        result = normalize_url("https://example.com/?b=2&a=1", input_index=7)
        self.assertEqual(
            list(result),
            [
                "input_index", "normalized_url", "removed_params",
                "had_credentials", "had_fragment", "changed", "query_count",
            ],
        )
        self.assertEqual(result["input_index"], 7)
        self.assertIsInstance(result["query_count"], int)
        self.assertIsInstance(result["removed_params"], list)
        for flag in ("had_credentials", "had_fragment", "changed"):
            self.assertIsInstance(result[flag], bool)

    def test_result_to_json_is_deterministic_compact_and_parses_back(self):
        url = "https://example.com/?b=2&a=1&utm_source=x#f"
        first = normalize_url(url)
        second = normalize_url(url)
        self.assertEqual(result_to_json(first), result_to_json(second))
        text = result_to_json(first)
        self.assertEqual(json.loads(text), first)
        self.assertTrue(text.isascii())
        self.assertNotIn(", ", text)
        self.assertNotIn(": ", text)
        self.assertTrue(text.startswith('{"input_index":0,"normalized_url":"https://example.com/?a=1&b=2",'))
        self.assertTrue(text.endswith(',"changed":true,"query_count":2}'))
        self.assertEqual(list(json.loads(text)), list(RESULT_FIELDS))
        self.assertTrue(canonicalize_url is normalize_url)

    def test_result_to_json_rejects_incomplete_result(self):
        with self.assertRaises(ValueError):
            result_to_json({"input_index": 0, "normalized_url": "https://example.com/"})
        with self.assertRaises(ValueError):
            result_to_json(None)


if __name__ == "__main__":
    unittest.main()
