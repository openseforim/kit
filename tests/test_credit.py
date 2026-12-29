"""The credit of a source text (work.json "text_credit") stands with its address in every download file; none without the key."""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from oskit import export, pdf

W = {"slug": "x", "title": "*Title*", "author": "Author", "url": "https://openseforim.org/x/", "summary": "S.",
     "base_edition": {"label": "Ed. 1743"}, "licence": {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0/"},
     "cite": "Author, *Title*. Open Seforim"}
CREDIT = {"text_credit": {"label": "Hebrew text: A Press", "url": "https://press.example/book"}}
WORDS, URL = "Hebrew text: A Press", "https://press.example/book"


def chapters():
    return [{"title": "Part 1", "url": W["url"] + "part-01.html", "file": "part-01", "vol": None, "notes": {},
             "units": [{"id": "l1", "src": "שלום", "en": "Peace", "src_html": "שלום", "en_html": "Peace", "lang": "he", "page": "p. 2"}]}]


class Credit(unittest.TestCase):
    def files(self, w):
        out = {}
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            export.write_txt(w, chapters(), d / "a.txt")
            export.write_tei(w, chapters(), d / "a.xml")
            export.write_csv(export.aligned_rows(chapters()), export.CSV_HEAD, d / "a.csv", export.credit_line(w))
            export.write_epub(w, chapters(), d / "a.epub", "x")
            for f in ("a.txt", "a.xml", "a.csv"):
                out[f] = (d / f).read_text(encoding="utf-8")
            with zipfile.ZipFile(d / "a.epub") as z:
                out["title"] = z.read("OEBPS/title.xhtml").decode()
                out["opf"] = z.read("OEBPS/content.opf").decode()
        out["pdf"] = pdf.document(w, chapters(), "Title", "Author", "Hebrew and English", fonts="")
        return out

    def test_in_every_file(self):
        for name, text in self.files({**W, **CREDIT}).items():
            self.assertIn(WORDS, text, name)
            self.assertIn(URL, text, name)

    def test_none_without_the_key(self):
        for name, text in self.files(W).items():
            self.assertNotIn("Hebrew text:", text, name)
            self.assertNotIn("credit", text, name)

    def test_csv_leaves_out_our_own_pages(self):
        with tempfile.TemporaryDirectory() as d:
            export.write_csv(export.aligned_rows(chapters()), export.CSV_HEAD, Path(d) / "a.csv", "CREDIT", ["part-01.html"])
            self.assertNotIn("CREDIT", (Path(d) / "a.csv").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
