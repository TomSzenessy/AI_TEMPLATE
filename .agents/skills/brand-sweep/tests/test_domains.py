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
            {"return_value": {"objectClassName": "domain", "ldhName": "other.com"}},
        ):
            self.assertEqual(self.status("a.com", **answer)[0], "UNKNOWN")

    def test_unsupported_input_sends_nothing(self):
        for name, expected in (("a.co.uk", "INVALID"), ("bad_name.com", "INVALID"), ("a.old", "UNKNOWN"), ("a.zz", "UNKNOWN")):
            status, fetch = self.status(name)
            self.assertEqual(status, expected, name)
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
