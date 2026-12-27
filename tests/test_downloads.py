"""The downloads of kit 0.17.0: book titles, EPUB file names, printed-page lists, CSV files, citation files."""
import json
import tempfile
import unittest
from pathlib import Path

from oskit import citation, export, titles, validate


def unit(page, note=False, src="א", en="a"):
    return {"id": "", "lang": "he", "src": src, "en": en, "note": note, "page": page, "src_html": src,
            "en_html": en, "sents": []}


class TestTitles(unittest.TestCase):
    def test_book_title(self):
        cases = [("Jacob Emden, *Megillat Sefer*", "Jacob Emden (1697–1776)", "Megillat Sefer"),
                 ("I. H. Weiss, *Dor Dor ve-Dorshav*", "Isaac Hirsch Weiss (1815–1905)", "Dor Dor ve-Dorshav"),
                 ("Ḥida, *Ma'agal Tov*", "Ḥayyim Yosef David Azulai (1724–1806)", "Ma'agal Tov"),
                 ("*Mishnat Eretz Yisrael*, the Tractate Introductions", "Shmuel Safrai and Ze'ev Safrai",
                  "Mishnat Eretz Yisrael: The Tractate Introductions"),
                 ("*Geonic Glossaries of the Talmud*", "Rav Sherira Gaon", "Geonic Glossaries of the Talmud")]
        for title, author, want in cases:
            self.assertEqual(export.book_title({"title": title, "author": author}), want)

    def test_epub_name(self):
        w = {"title": "Judah al-Ḥarizi, *Taḥkemoni*", "author": "Judah al-Ḥarizi (about 1165 – 1225)"}
        self.assertEqual(export.epub_name(w), "Tahkemoni - Judah al-Harizi.epub")
        w = {"title": "Leone Modena, *Ari Nohem*", "author": "Judah Aryeh (Leone) Modena (1571–1648)"}
        self.assertEqual(export.epub_name(w), "Ari Nohem - Judah Aryeh (Leone) Modena.epub")
        w = {"title": "*Mishnat Eretz Yisrael*, the Tractate Introductions", "author": "Shmuel Safrai"}
        self.assertEqual(export.epub_name(w), "Mishnat Eretz Yisrael, The Tractate Introductions - Shmuel Safrai.epub")

    def test_english_titles(self):  # kit 0.21.0: oskit.titles
        w = {"slug": "ari-nohem", "title": "Leone Modena, *Ari Nohem*", "author": "Judah Aryeh (Leone) Modena (1571–1648)"}
        self.assertEqual(export.two_titles(w), ("The Roaring Lion", "Ari Nohem"))
        self.assertEqual(export.epub_name(w), "The Roaring Lion (Ari Nohem) - Judah Aryeh (Leone) Modena.epub")
        w = {"slug": "tahkemoni", "title": "Judah al-Ḥarizi, *Taḥkemoni*", "author": "Judah al-Ḥarizi (about 1165 – 1225)"}
        self.assertEqual(export.display_title(w), "The Book of Taḥkemoni")  # the English holds the original
        w = {"slug": "x", "title": "*Sefer X*", "title_en": "The Book X"}  # a work.json may carry its own
        self.assertEqual(export.display_title(w), "The Book X (Sefer X)")
        self.assertEqual(export.display_title({"slug": "x", "title": "*Sefer X*"}), "Sefer X")

    def test_title_list(self):
        data = titles._titles()
        self.assertGreater(len(data), 30)
        for slug, t in data.items():
            self.assertTrue(t["en"].strip() and set(t) <= {"en", "desc"}, slug)

    def test_citation_author(self):  # kit 0.17.2: only the last bracket (the dates) is cut
        from oskit import postbuild
        self.assertEqual(postbuild.strip_dates("Judah Aryeh (Leone) Modena (1571–1648)"), "Judah Aryeh (Leone) Modena")
        self.assertEqual(postbuild.strip_dates("Moses Ḥayyim Luzzatto (Ramḥal, 1707–1746)"), "Moses Ḥayyim Luzzatto")
        self.assertEqual(postbuild.strip_dates("Shmuel Safrai and Ze'ev Safrai"), "Shmuel Safrai and Ze'ev Safrai")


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


class TestPdfReuse(unittest.TestCase):
    """kit 0.17.2: a PDF whose input hash is in the live <base>.pdf-hash.json is taken from there, not printed;
    a group that was printed in halves is reused as a whole."""

    def run_export(self, d, out, live, chs, calls):
        import os
        from unittest import mock
        from oskit import pdf as pdfmod

        def fake_write(w, part, path, title, author, subtitle):
            calls.append(path.name)
            if len(part) > 2:
                return "big"
            path.write_bytes(b"%PDF-1.4 " + title.encode() + b"".join(c["title"].encode() for c in part))
            return True
        env = {"OSKIT_PDF_REUSE": live or "0", "OSKIT_PDF": "1"}
        with mock.patch.object(export, "collect", return_value=chs), \
                mock.patch.object(export, "contents", return_value=None), \
                mock.patch.object(pdfmod, "write_pdf", fake_write), mock.patch.dict(os.environ, env):
            export.main(["w", str(d), str(out)])

    def test_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            w = {"title": "*Work*", "author": "A B (1–2)", "url": "https://openseforim.org/w/"}
            (d / "work.json").write_text(json.dumps(w), encoding="utf-8")
            chs = [{"title": f"Part {i}", "file": f"p{i}", "url": f"https://openseforim.org/w/p{i}.html",
                    "units": [unit("p. 1", src=f"א{i}", en=f"a{i}")]} for i in range(1, 5)]
            calls = []
            self.run_export(d, d / "out1", None, chs, calls)
            self.assertEqual(sorted(calls), ["work-part1.pdf", "work-part3.pdf", "work.pdf"])
            self.assertTrue((d / "out1" / "work.pdf-hash.json").is_file())
            calls.clear()
            self.run_export(d, d / "out2", str(d / "out1"), chs, calls)
            self.assertEqual(calls, [])  # nothing printed: the group of the two halves was reused
            self.assertEqual((d / "out2" / "work-part3.pdf").read_bytes(), (d / "out1" / "work-part3.pdf").read_bytes())
            chs[3]["units"] = [unit("p. 1", src="שינוי", en="changed")]
            calls.clear()
            self.run_export(d, d / "out3", str(d / "out2"), chs, calls)
            self.assertEqual(calls, ["work.pdf", "work-part3.pdf"])  # the whole again (big), then only the changed half
