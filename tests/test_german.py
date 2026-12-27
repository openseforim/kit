"""oskit.german: a very small German work with one section, a note, a second call and a translator's note."""
import json
import tempfile
import unittest
from pathlib import Path

from oskit import german


class Small(german.Reader):
    SLUG, AUTHOR, GERMAN, SHORT = "small", "A. Author", "Das Buch", "Author, Das Buch"
    ITEM, SOURCE, HOME = "https://archive.org/details/x{vol}", "a test", "<h1>The Book</h1>{about}{contents}"

    def work(self):
        return {}


class TestGerman(unittest.TestCase):
    def reader(self, d: Path, **change):
        (d / "docs").mkdir()
        (d / "data/entries/s001").mkdir(parents=True)

        def put(name, x):
            (d / "data" / name).write_text(json.dumps(x), encoding="utf-8")
        put("plan.json", [{"n": "I", "en": "The house", "de": "Das Haus", "vol": 1, "parts": [
            {"key": "i", "letter": "", "de": "Das Haus", "en": "The house", "from": 1, "to": 1, "words": 9}]}])
        put("layout.json", [{"key": "i", "file": "i", "sections": [["s001", "1", 9]], "sub": 0}])
        put("images.json", {"1": {"1": 5, "2": 6}})
        put("page-starts.json", [{"vol": 1, "page": 1, "in": "main"}, {"vol": 1, "page": 2, "in": "notes"}])
        row = {"sec": 1, "para": 0, "page": 1, "type": "text"}
        put("entries/s001/de.json", {"main": [{**row, "text": '<b>1.</b> Das Haus ^{1}) hat ein Dach λ, <a r="Mishnah Peah 1:1">MPea 1,1</a>.<sup>1</sup>'}],
                                     "notes": [{"marker": "^{1})", "page": 2, "text": "Oder בית."}]})
        put("entries/s001/en.json", {"main": [{**row, "text": change.get("en", "<b>1.</b> The house ^{1}) has a roof{tn:a} λ, Mishnah Peah 1:1.<sup>1</sup>")}],
                                     "notes": [{"marker": "^{1})", "page": 2, "text": "Or בית."}], "trans_notes": [{"id": "a", "text": "Of straw."}]})
        (d / "data/section-names.txt").write_text("1 The word house", encoding="utf-8")
        return Small(d)

    def test_page(self):
        with tempfile.TemporaryDirectory() as t:
            r = self.reader(Path(t))
            r.build(r.pages[0])
            page = (Path(t) / "docs/i.html").read_text(encoding="utf-8")
            r.index()
            home = (Path(t) / "docs/index.html").read_text(encoding="utf-8")
        for x in ('id="en-r1"', 'id="en-n1"', '<a class="fn" href="#en-n1">1</a>', 'id="tn-a"', "§ 1 The word house", 'data-scan-label="Notes I, p. 2"',
                  'data-scan-label="Vol. I, p. 1"', '<bdi class="heb" lang="he" dir="rtl">בית</bdi>', 'data-tr="l"', "sefaria.org/Mishnah_Peah.1.1", "Chapter I, The house"):
            self.assertIn(x, page)
        self.assertEqual(page.count('data-tr="l"'), 1)  # the original has no transliteration
        self.assertEqual(r.used, {(1, 1), (1, 2)})
        self.assertIn("i.html", home)

    def test_a_mark_that_is_left_stops_the_build(self):
        with tempfile.TemporaryDirectory() as t:
            r = self.reader(Path(t), en="<b>1.</b> The house ^{1} has a roof{tn:a}.")
            with self.assertRaises(SystemExit):
                r.build(r.pages[0])


if __name__ == "__main__":
    unittest.main()
