# SPDX-License-Identifier: MIT
"""Offline tests for domains.py: no request leaves the machine."""

import email.message
import io
import json
import unittest
import urllib.error
from unittest import mock

from _load import load

domains = load("domains")
SERVICES = {"com": ["http://plain.invalid/", "https://rdap.invalid/"], "old": ["http://plain.invalid/"]}


def not_found(body, content_type="application/rdap+json"):
    headers = email.message.Message()
    headers["Content-Type"] = content_type
    return urllib.error.HTTPError("https://rdap.invalid", 404, "no", headers, io.BytesIO(body))


def http_error(code):
    return urllib.error.HTTPError("https://rdap.invalid", code, "no", email.message.Message(), io.BytesIO(b""))


class CheckTests(unittest.TestCase):
    def status(self, name, **answer):
        with mock.patch.object(domains, "get_json", **answer) as fetch:
            return domains.check(name, SERVICES)[1], fetch

    def test_registered_uses_the_https_endpoint(self):
        status, fetch = self.status("Example.com", return_value={"objectClassName": "domain", "ldhName": "EXAMPLE.COM"})
        self.assertEqual(status, "REGISTERED")
        fetch.assert_called_once_with("https://rdap.invalid/domain/example.com")

    def test_empty_rdap_404_is_not_found(self):
        self.assertEqual(self.status("a.com", side_effect=not_found(b""))[0], "NOT_FOUND")

    def test_reserved_name_is_unavailable(self):
        body = json.dumps({"errorCode": 404, "description": ["Reserved name"]}).encode()
        self.assertEqual(self.status("a.com", side_effect=not_found(body))[0], "UNAVAILABLE")

    def test_failures_are_never_available(self):
        for answer in (
            {"side_effect": not_found(b"<html>", "text/html")},
            {"side_effect": TimeoutError("slow")},
            {"side_effect": http_error(429)},
            {"side_effect": http_error(500)},
            {"return_value": {"objectClassName": "domain", "ldhName": "other.com"}},
        ):
            self.assertEqual(self.status("a.com", **answer)[0], "UNKNOWN")

    def test_unsupported_input_sends_nothing(self):
        for name, expected in (("a.co.uk", "INVALID"), ("bad_name.com", "INVALID"), ("a.old", "UNKNOWN"), ("a.zz", "UNKNOWN")):
            status, fetch = self.status(name)
            self.assertEqual(status, expected, name)
            fetch.assert_not_called()

    def test_redirect_off_https_is_refused(self):
        with self.assertRaises(urllib.error.URLError):
            domains.HttpsOnly().redirect_request(None, None, 302, "moved", {}, "http://plain.invalid/")

    def test_bootstrap_failure_exits_1_without_results(self):
        with mock.patch.object(domains, "get_json", side_effect=OSError("down")), mock.patch(
            "sys.argv", ["domains.py", "a.com"]
        ), mock.patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit) as stop:
            domains.main()
        self.assertEqual(stop.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
