"""The downloads of kit 0.17.0: book titles, EPUB file names, printed-page lists, CSV files, citation files."""
import json
import tempfile
import unittest
from pathlib import Path

from oskit import citation, export, validate


def unit(page, note=False, src="א", en="a"):
    return {"id": "", "lang": "he", "src": src, "en": en, "note": note, "page": page, "src_html": src,
            "en_html": en, "sents": []}


class TestTitles(unittest.TestCase):
    def test_book_title(self):
        cases = [("Jacob Emden, *Megillat Sefer*", "Jacob Emden (1697–1776)", "Megillat Sefer"),
                 ("I. H. Weiss, *Dor Dor ve-Dorshav*", "Isaac Hirsch Weiss (1815–1905)", "Dor Dor ve-Dorshav"),
                 ("Ḥida, *Ma'agal Tov*", "Ḥayyim Yosef David Azulai (1724–1806)", "Ma'agal Tov"),
                 ("*Mishnat Eretz Yisrael*, the Tractate Introductions", "Shmuel Safrai and Ze'ev Safrai",
                  "Mishnat Eretz Yisrael, The Tractate Introductions"),
                 ("*Geonic Glossaries of the Talmud*", "Rav Sherira Gaon", "Geonic Glossaries of the Talmud")]
        for title, author, want in cases:
            self.assertEqual(export.book_title({"title": title, "author": author}), want)

    def test_epub_name(self):
        w = {"title": "Judah al-Ḥarizi, *Taḥkemoni*", "author": "Judah al-Ḥarizi (about 1165 – 1225)"}
        self.assertEqual(export.epub_name(w), "Tahkemoni - Judah al-Harizi.epub")
        w = {"title": "Leone Modena, *Ari Nohem*", "author": "Judah Aryeh (Leone) Modena (1571–1648)"}
        self.assertEqual(export.epub_name(w), "Ari Nohem - Judah Aryeh (Leone) Modena.epub")


class TestPages(unittest.TestCase):
    def test_volumes_and_ranges(self):
        chs = [{"title": "1", "vol": "I", "units": [unit("p. 1"), unit("pp. 2–3"), unit("p. 1", note=True),
                                                     unit("p. 30")]},
               {"title": "2", "vol": "II", "units": [unit("p. 1"), unit("p. 2")]}]
        labels = [lab for v in export.page_marks(chs).values() for _, lab in v]
        self.assertEqual(labels, ["I 1", "I 2", "I 3", "I 30", "II 1", "II 2"])

    def test_one_volume(self):
        chs = [{"title": "1", "units": [unit("p. 7"), unit("p. 7"), unit("p. 8")]}]
        self.assertEqual([lab for v in export.page_marks(chs).values() for _, lab in v], ["7", "8"])


class TestCsvAndCitation(unittest.TestCase):
    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "w-aligned.csv"
            chs = [{"title": "Part 1", "url": "https://openseforim.org/w/p1.html",
                    "units": [unit("p. 1"), unit("p. 1", note=True)]}]
            export.write_csv(export.aligned_rows(chs), export.CSV_HEAD, f)
            self.assertEqual(validate.check_csv(f), [])
            self.assertEqual(f.read_bytes().decode("utf-8-sig").count("\r\n"), 2)  # header + one row, no note

    def test_citation(self):
        w = {"title": "Judah al-Ḥarizi, *Taḥkemoni*", "summary": "S.", "url": "https://openseforim.org/tahkemoni/",
             "repo": "https://github.com/openseforim/tahkemoni", "source_lang": "he"}
        cff, zj = citation.files("tahkemoni", w)
        self.assertIn('"maqama"', cff)
        self.assertIn("Judaica", json.loads(zj)["keywords"])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(citation.write("tahkemoni", w, d), ["CITATION.cff", ".zenodo.json"])
            self.assertEqual(citation.write("tahkemoni", w, d), [])


if __name__ == "__main__":
    unittest.main()
