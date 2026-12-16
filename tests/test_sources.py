"""Network-independent checks for the opt-in reference verifier."""
import io
import json
import unittest
from urllib.error import HTTPError, URLError
from unittest.mock import patch

import check_sources as refs


class Response(io.BytesIO):
    def __init__(self, url, data):
        super().__init__(data)
        self.url = url
        self.status = 200


class SourceTests(unittest.TestCase):
    def test_inventory_only_uses_reviewed_https_origins(self):
        links = refs.sources()
        self.assertTrue(refs.VERSIONS.keys() <= links.keys())
        self.assertTrue(all(refs.public(k) and v for k, v in links.items()))
        with patch.object(refs, "probe") as probe, patch("builtins.print") as out:
            self.assertEqual(refs.main([]), 0)
            probe.assert_not_called()
            self.assertEqual(json.loads(out.call_args.args[0])["counts"], {"NOT_RUN": len(links)})

    def test_reject_unknown_origins_and_private_queries(self):
        for url in ("http://github.com/public", "https://github.com:9443/a", "https://github.com@localhost/",
                    "https://developer.picoxr.com/path?account=private", "https://developer-cn.picoxr.com/newconsole/private",
                    "https://developer-cn.picoxr.com/newconsole/?id=1", "file:///data", "https://127.0.0.1/"):
            self.assertFalse(refs.public(url))
            with self.assertRaises(ValueError):
                refs.check(url)

    def test_version_comparison_and_unreadable_metadata(self):
        for url, expected in refs.VERSIONS.items():
            with self.subTest(url=url):
                for value, status in [(expected, "PASS"), ("0.0.1", "DRIFT")]:
                    data = (f"<metadata><versioning><release>{value}</release></versioning></metadata>"
                            if url.endswith(".xml") else json.dumps(dict(version=value)))
                    self.assertEqual(refs.check(url, lambda *a, **k: Response(url, data.encode()))["status"], status)
                self.assertEqual(refs.check(url, lambda *a, **k: Response(url, b"<html>"))["status"], "UNKNOWN")

    def test_bad_response_and_transport_are_distinct(self):
        url = "https://developer.picoxr.com/test"
        for code, verdict in ((404, "FAIL"), (410, "FAIL"), (403, "UNKNOWN"), (429, "UNKNOWN"), (503, "UNKNOWN")):
            def fail(*args, **kwargs):
                raise HTTPError(url, code, "message", {}, None)
            self.assertEqual(refs.check(url, fail)["status"], verdict)

        def disconnected(*args, **kwargs):
            raise URLError("offline")
        self.assertEqual(refs.check(url, disconnected)["status"], "UNKNOWN")
        self.assertEqual(refs.check(url, lambda *a, **k: Response(url, b"<title>404"))["status"], "UNKNOWN")

    def test_failed_response_stream_is_closed(self):
        url = "https://developer.picoxr.com/test"
        body = io.BytesIO(b"not found")

        def fail(*args, **kwargs):
            raise HTTPError(url, 404, "missing", {}, body)

        self.assertEqual(refs.check(url, fail), {"status": "FAIL", "http": 404})
        self.assertTrue(body.closed)
