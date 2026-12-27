"""The links that the EPUB and the PDF keep (Sefaria, other works), and the short references of os-verses.js."""
import re
import unittest

from bs4 import BeautifulSoup

from oskit import export, verse_refs

JS = '''
  var BOOKS = {
    "Gen": "Genesis", "Obad": "Obadiah", "Ezra": "Ezra", // a comment
    "1 Sam": "I Samuel"
  };
  var TRACT = {
    "BK": "Bava Kamma", "Avot": "Pirkei Avot"
  };
  var MIDRASH = {
    "Gen. Rab.": "Bereshit Rabbah"
  };
  var VERSES = {
    "Genesis": "31 25",
    "I Samuel": "28 36",
    "Obadiah": "21",
    "Ezra": "11 70"
  };
'''
PAGE = """<html><body><h1>C</h1><div class="row" id="u1"><p class="he" lang="he">ראו <a class="ref" href="https://www.sefaria.org/Genesis.1.1">בראשית א</a></p>
<p class="en">See <i><a class="work" href="/krauss-lehnwoerter/pe-08.html#u71">LW 1</a></i>, <a class="ref" href="https://www.sefaria.org/Zohar?a=1&amp;b=ḥ">Zohar</a>,
<a href="other.html">inside</a><sup class="fn"><a href="#fn-1">1</a></sup> <span class="ref">[Gen 2:4; b. BK 38b]</span>
<a class="ref" href="https://www.sefaria.org/Genesis.9.1">Gen 9:1</a> and אב <a href="https://x.org/">בג</a> דה.</p></div></body></html>"""


def unit(page=PAGE):
    soup = BeautifulSoup(page, "lxml")
    verse_refs.add_links(soup, verse_refs.Refs(JS))
    return export.units(soup)[0]


class TestRefs(unittest.TestCase):
    def test_parse(self):
        r = verse_refs.Refs(JS)
        got = lambda t: [x[2] for x in r.parse(t)]
        self.assertEqual(got("cf. Gen 1:2-3; 1 Sam 2:40; Obad 6"), ["Genesis 1:2-3", "Obadiah 1:6"])
        self.assertEqual(got("Rashi on Gen 1:1; b. BK 99a-b; m. Avot 1:1"), ["Rashi on Genesis 1:1", "Bava Kamma 99a-99b", "Pirkei Avot 1:1"])
        self.assertEqual(got("R. Simeon b. Yoḥai 12:6; IV Ezra 2:1; Gen. Rab. 5:1"), ["Bereshit Rabbah 5:1"])

    def test_address(self):
        self.assertEqual(verse_refs.address("I Samuel 26:24"), "https://www.sefaria.org/I_Samuel.26.24")

    def test_words_do_not_change(self):
        self.assertEqual(unit()["en"], export.units(BeautifulSoup(PAGE, "lxml"))[0]["en"])


class TestLinks(unittest.TestCase):
    HREFS = ["https://openseforim.org/krauss-lehnwoerter/pe-08.html#u71", "https://www.sefaria.org/Zohar?a=1&amp;b=%E1%B8%A5",
             "https://www.sefaria.org/Genesis.2.4", "https://www.sefaria.org/Bava_Kamma.38b", "https://x.org/"]

    def test_epub(self):
        h = export.para(unit()["en_l"])
        self.assertEqual(re.findall('href="([^"]*)"', h), self.HREFS)
        self.assertIn('<i><a class="ext"', h)  # well nested
        self.assertIn('<span lang="he" dir="rtl">אב <a class="ext" href="https://x.org/">בג</a> דה</span>', h)  # one Hebrew run
        self.assertNotRegex(h, "[\ue000-\uf8ff]")

    def test_link_that_ends_in_a_hebrew_run(self):  # the run stays one span
        a, m, b = export.LN_A + "https://x.org/" + export.LN_S, '<span lang="he" dir="rtl">אב גד</span>', export.LN_B
        self.assertEqual(export.para(f"{a}Gen 1 אב{b} גד."), f'<a class="ext" href="https://x.org/">Gen 1</a> {m}.')
        self.assertEqual(export.para(f"אב {a}גד Gen 1{b}."), f'{m}<a class="ext" href="https://x.org/"> Gen 1</a>.')

    def test_pdf(self):
        u = unit()
        self.assertEqual(re.findall('<a class="ext" href="([^"]*)"', u["en_html"]), self.HREFS)
        self.assertIn('href="https://www.sefaria.org/Genesis.1.1"', u["src_html"])

    def test_plain_files(self):
        self.assertNotRegex(unit()["en"], "http|[\ue0a0-\ue0bf]")


if __name__ == "__main__":
    unittest.main()
