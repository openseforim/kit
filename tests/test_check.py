"""Tests of oskit.check on a small made-up reader. The live comparison uses a fake fetch: no network."""
import json
import tempfile
import unittest
from pathlib import Path

from oskit import check

HEAD = '<head><title>{t}</title><meta name="description" content="d"><link rel="canonical" href="x"></head>'
TEXT = "<p>" + "Text of the page. " * 30 + "</p>"


def page(title="T", body=""):
    return f"<!doctype html><html lang='en'>{HEAD.format(t=title)}<body>{TEXT}{body}</body></html>"


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.docs = self.root / "docs"
        self.docs.mkdir()
        (self.docs / "work.json").write_text(json.dumps({"slug": "w"}), encoding="utf-8")
        (self.docs / "index.html").write_text(page(body='<a href="part-01.html#s1">1</a>'), encoding="utf-8")
        (self.docs / "part-01.html").write_text(page(body='<p id="s1">x</p><a href="index.html">up</a>'),
                                                encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self):
        return check.check_pages("w", self.docs, site=self.root)

    def test_clean(self):
        e, w, f = self.run_check()
        self.assertEqual((e, w), ([], []))
        self.assertEqual(len(f), 2)

    def test_stray_marks(self):
        body = ('<p class="en">+ and it goes on, with <i>Zohar</i> and *Guide* and **B** here[^3].</p>'
                '<p class="he">{page:p012} text ⟦4⟧</p><h2># Heading</h2>'
                '<p>See note **. A sign *) of the print, and 2 * 3 * 4. <code>**kept**</code> ⚠1</p>'
                '<script>var a = "**x**";</script>')
        (self.docs / "part-01.html").write_text(page(body='<p id="s1">x</p>' + body), encoding="utf-8")
        found = {k: n for k, n, _ in check.stray_marks((self.docs / "part-01.html").read_text(encoding="utf-8"))}
        self.assertEqual(found, {"a row mark at the start of a paragraph (+, > or #)": 2, "**...** (bold)": 1,
                                 "*...* (italics)": 1, "[^n] (a note call)": 1, "{page:...} or ⟦n⟧ (a token)": 2})
        e, w, _ = self.run_check()
        self.assertEqual(e, [])
        self.assertEqual(len([x for x in w if "source mark left" in x]), 5)
        self.assertTrue(w[0].startswith("part-01.html: source mark left"))

    def test_missing_file_is_error(self):
        (self.docs / "part-01.html").write_text(page(body='<a href="part-02.html">2</a><img src="/w/s.png" alt="">'),
                                                encoding="utf-8")
        e, w, _ = self.run_check()
        self.assertTrue(any("part-02.html" in x for x in e), e)
        self.assertTrue(any("s.png" in x for x in e), e)

    def test_missing_anchor_is_warning(self):
        (self.docs / "index.html").write_text(page(body='<a href="part-01.html#nope">1</a><a href="#top">t</a>'),
                                              encoding="utf-8")
        e, w, _ = self.run_check()
        self.assertEqual(e, [])
        self.assertTrue(any("part-01.html#nope" in x for x in w), w)
        self.assertTrue(any("index.html#top" in x for x in w), w)

    def test_no_title_and_bad_ld(self):
        (self.docs / "index.html").write_text(
            page(title="", body='<script type="application/ld+json">{bad</script>'), encoding="utf-8")
        e, _, _ = self.run_check()
        self.assertTrue(any("no <title>" in x for x in e), e)
        self.assertTrue(any("JSON-LD" in x for x in e), e)

    def test_other_works_and_outside_links_skipped(self):
        (self.docs / "index.html").write_text(
            page(body='<a href="../other/x.html">o</a><a href="/assets/os.css">c</a>'
                      '<a href="https://www.sefaria.org/Gen.1">s</a>'), encoding="utf-8")
        self.assertEqual(self.run_check()[0], [])

    def test_downloads_checked_when_folder_exists(self):
        (self.root / "downloads" / "w").mkdir(parents=True)
        (self.root / "downloads" / "w" / "w.epub").write_text("x")
        (self.docs / "index.html").write_text(
            page(body='<a href="/downloads/w/w.epub">e</a><a href="/downloads/w/w.pdf">p</a>'), encoding="utf-8")
        e, _, _ = self.run_check()
        self.assertEqual(len(e), 1)
        self.assertIn("w.pdf", e[0])

    def test_live_vanished_and_shrunk(self):
        _, _, facts = self.run_check()
        site = "https://example.org"
        long_live = page(body="<p>" + "More text. " * 300 + "</p>")
        pages = {f"{site}/sitemap.xml": f"<urlset><url><loc>{site}/w/</loc></url>"
                                        f"<url><loc>{site}/w/part-01.html</loc></url>"
                                        f"<url><loc>{site}/w/gone.html</loc></url>"
                                        f"<url><loc>{site}/other/</loc></url></urlset>",
                 f"{site}/w/": page(), f"{site}/w/part-01.html": long_live}
        e, notes = check.check_live("w", facts, fetch=lambda u: pages[u], site=site)
        self.assertTrue(any("gone.html" in x for x in e), e)
        self.assertTrue(any(x.startswith("part-01.html: text") for x in e), e)
        self.assertFalse(any(x.startswith("index.html") for x in e), e)
        self.assertIn("3 pages", notes[0])


if __name__ == "__main__":
    unittest.main()
