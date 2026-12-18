"""Smoke tests of the kit.   py -3.13 -m unittest discover -s tests   (from the kit's folder)

The corpora tests are skipped where corpora/sefaria is not found (set OSKIT_CORPORA)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oskit import paths

WORK = {"schema": 1, "slug": "test-work", "kind": "translation", "title": "A. Author, *Test Book*",
        "short_title": "*Test Book*", "title_he": "ספר", "source_lang": "Hebrew", "summary": "A test work.",
        "url": "https://openseforim.org/test-work/"}
HOME = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><title>Test Book</title>
</head><body><h1>Test Book</h1><p>This book is a test of the post-build pass, with a paragraph long enough to be a
description.</p><a href="part-01.html">Part 1</a></body></html>
"""
PART = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><title>Part 1 — Test Book</title>
</head><body><h1>Part 1</h1><p>The first part of the test book has its own text, long enough for a description of
the page.</p><p dir="rtl">טקסט</p></body></html>
"""


class Imports(unittest.TestCase):
    def test_modules(self):
        import oskit
        from oskit import cite, mt_refs, oslib, postbuild, toc, verses  # noqa: F401
        self.assertTrue(oskit.__version__)
        self.assertTrue(callable(oslib.postbuild) and callable(postbuild.run) and callable(toc.render))


class PostBuild(unittest.TestCase):
    def run_pass(self, docs, site):
        env = dict(os.environ, OSKIT_SITE_ROOT=str(site))
        r = subprocess.run([sys.executable, "-m", "oskit.postbuild", "test-work", str(docs)], env=env,
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_idempotent_and_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            site, docs = Path(tmp) / "site", Path(tmp) / "docs"
            site.mkdir()
            docs.mkdir()
            (docs / "work.json").write_text(json.dumps(WORK, ensure_ascii=False), encoding="utf-8")
            (docs / "index.html").write_text(HOME, encoding="utf-8")
            (docs / "part-01.html").write_text(PART, encoding="utf-8")
            self.assertIn("2/2 pages updated", self.run_pass(docs, site))
            first = {p.name: p.read_text(encoding="utf-8") for p in docs.glob("*.html")}
            self.assertIn("0/2 pages updated", self.run_pass(docs, site))  # a second run changes nothing
            home = first["index.html"]
            self.assertIn("<title>Test Book (ספר) by A. Author: English translation</title>", home)
            self.assertIn('og:title" content="Test Book (ספר) by A. Author: English translation"', home)
            self.assertIn('"@type": "Book"', home)
            self.assertIn('<link rel="canonical" href="https://openseforim.org/test-work/part-01.html">',
                          first["part-01.html"])
            self.assertIn('lang="he"', first["part-01.html"])


@unittest.skipUnless(paths.corpora(), "corpora/sefaria not found")
class Citations(unittest.TestCase):
    def test_talmud_and_mishneh_torah(self):
        from oskit import cite
        out = cite.link("As in Berakhot 2a, and see Hilkhot Teshuvah 3:5.")
        self.assertIn("sefaria.org/Berakhot.2a", out)
        self.assertIn("Mishneh_Torah,_Repentance.3.5", out)

    def test_short_bible_form(self):
        from oskit import cite
        self.assertIn("sefaria.org/", cite.link("as in Isa 53:3 and Gen 1:1"))

    def test_midrash(self):
        from oskit import cite
        for text, ref in (("Genesis Rabbah 12:5", "Bereshit_Rabbah.12.5"), ("Bereshit Rabbah, ch. 68", "Bereshit_Rabbah.68"),
                          ("Kohelet Rabbah 7:2", "Kohelet_Rabbah.7.2"), ("Song of Songs Rabbah 2", "Shir_HaShirim_Rabbah.2"),
                          ("Lamentations Rabbah 1:16", 'Eikhah_Rabbah.1"'), ("Sifre on Deuteronomy § 48", "Sifrei_Devarim.48"),
                          ("Sifrei Bamidbar 157", "Sifrei_Bamidbar.157"), ("Avot de-Rabbi Natan ch. 4", "Avot_DeRabbi_Natan.4")):
            self.assertIn("sefaria.org/" + ref, cite.link(text), text)
        for text in ("Genesis Rabbah 186", "Bamidbar Rabbah 228", "Sifrei Devarim 400", "Sifrei 302",
                     "Avot de-Rabbi Natan 45", "Avot de-Rabbi Natan 4, version B"):
            self.assertNotIn("<a", cite.link(text), text)
        self.assertIn("sefaria.org/Ruth.1.2", cite.link("Ruth 1:2"))  # the book, not Ruth Rabbah


if __name__ == "__main__":
    unittest.main()
