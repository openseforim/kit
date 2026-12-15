"""Offline tests of oskit.sefaria: where the key comes from and how a request is built. No network."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from oskit import sefaria

FAKE = "sfr_" + "x" * 32


class KeyTest(unittest.TestCase):
    def test_env_wins(self):
        with mock.patch.dict(os.environ, {"OSKIT_SEFARIA_KEY": " " + FAKE + "\n"}):
            self.assertEqual(sefaria.api_key(), FAKE)

    def test_key_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "k.txt"
            f.write_text(FAKE + "\n", encoding="utf-8")
            env = {"OSKIT_SEFARIA_KEY": "", "OSKIT_SEFARIA_KEY_FILE": str(f)}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(sefaria.api_key(), FAKE)


class RequestTest(unittest.TestCase):
    def test_header_and_body(self):
        req, _ = sefaria._request("POST", "knn-search", body={"query": "q"}, key=FAKE)
        self.assertEqual(req.full_url, "https://www.sefaria.org/api/knn-search")
        self.assertEqual(req.get_header("X-api-key"), FAKE)
        self.assertEqual(req.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(req.data), {"query": "q"})

    def test_no_key_no_header(self):
        req, _ = sefaria._request("GET", "v3/texts/Genesis.1.1", params=[("version", "hebrew")], key="")
        self.assertIsNone(req.get_header("X-api-key"))
        self.assertEqual(req.full_url, "https://www.sefaria.org/api/v3/texts/Genesis.1.1?version=hebrew")


if __name__ == "__main__":
    unittest.main()
