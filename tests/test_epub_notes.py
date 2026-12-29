"""Kit 0.23.0: popup notes in the EPUB, spaces at removed marks, languages, contents tree, heading of the index page."""
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from bs4 import BeautifulSoup

from oskit import export, postbuild, titles

PAGE = """<html><body><h1>Chapter 1</h1>
<div class="row" id="u1"><p class="he" lang="he">שלום <a class="warn" id="r1" href="#n1">⚠1</a>, עולם<sup class="fn"><a id="fnref-1" href="#fn-1">1</a></sup></p>
<p class="en">Peace <a class="warn" href="#n1">⚠1</a>, world <sup class="fn"><a href="#fn-1">1</a></sup> and בן אדם, m<sup>2</sup>.</p></div>
<div class="row fnrow" id="fn-1" data-label="note 1 (p. 5)"><a class="ln" href="#fnref-1">1 ↩</a><p class="he" lang="he">1) הערה</p>
<p class="en">1) A note<a class="warn" href="#n2">⚠2</a>. <a class="fnback" href="#fnref-1">↩</a></p></div>
<div class="row fnrow" id="fn-2"><p class="he" lang="he">יתומה</p><p class="en">A note without a mark.</p></div>
<ul class="notes"><li id="n1"><a href="#r1">⚠1</a> The first reading.</li><li id="n2"><a href="#r2">⚠2</a> On the note.</li></ul>
</body></html>"""


def chapter(page=PAGE):
    soup = BeautifulSoup(page, "lxml")
    us = export.units(soup)
    return {"title": "Chapter 1", "url": "https://example.org/", "units": us, "notes": export.note_of(soup, us), "vol": None}


class TestNotes(unittest.TestCase):
    def test_plain_text(self):  # the space before a removed mark goes; a note number stays; no address in the text
        u = chapter()["units"][0]
        self.assertEqual(export.marks(u["en"]), "Peace, world [1] and בן אדם, m[2].")
        self.assertEqual(export.marks(u["src"]), "שלום, עולם[1]")

    def test_rich_text(self):  # the PDF: the space before a word stays when a tool stood between them
        el = BeautifulSoup('<p class="en">one <a class="warn">⚠1</a><b>two</b> <a class="warn">⚠2</a>, three</p>', "lxml").p
        self.assertIn("one <b>two</b>, three", export.rich(el))

    def test_editor_notes(self):  # kit 0.37.1: a.ed keeps its number, is a popup in the EPUB, and is not in the plain text
        page = """<html><body><div class="row" id="l1"><p class="en">The goat<a class="ed" href="#e6" id="c6">B6</a> spoke
<a class="warn" href="#n1">⚠1</a></p><p class="he" lang="he" dir="rtl">הצפיר<a class="ed" href="#e6">B6</a></p></div>
<ol><li id="e6"><a class="back" href="#c6"><b>B6</b> ↑</a><p class="ed-he" lang="he" dir="rtl">בדפוס: כן</p><p class="ed-en">So the print.</p></li>
<li id="n1"><a href="#r1">⚠1</a> A reading.</li></ol></body></html>"""
        c = chapter(page)
        self.assertEqual((c["units"][0]["en"], c["units"][0]["src"]), ("The goat spoke", "הצפיר"))
        self.assertNotIn("B6", c["units"][0]["en_html"])
        b = export.book_body(c)
        self.assertEqual(b.count("<sup>B6</sup></a>"), 2)
        self.assertIn('>B6.</a> So the print.</p><p class="src" lang="he" dir="rtl">בדפוס: כן</p>', b)
        self.assertIn("<sup>a</sup>", b)
        self.assertEqual(b.count("<aside"), 2)

    def test_popups(self):
        b = export.book_body(chapter())
        self.assertEqual(len(re.findall('epub:type="noteref"', b)), 4)  # the two marks, in the original and the English
        self.assertEqual(len(re.findall('epub:type="footnote"', b)), 2)
        for h in re.findall(r'href="#([^"]+)"', b):
            self.assertIn(f'id="{h}"', b)
        ids = re.findall(r' id="([^"]+)"', b)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("world<a ", b)  # no space before the number
        self.assertIn("<sup>a</sup></a>, world", b)  # the translator's note has a letter
        self.assertIn(">1.</a> A note<sup>b</sup>.</p>", b)  # the printed "1)" is not said twice
        self.assertIn("<i>Translator’s note:</i> On the note.", b)
        self.assertIn("m<sup>2</sup>", b)  # a raised figure is no note
        self.assertIn('<span lang="he" dir="rtl">בן אדם</span>', b)
        self.assertEqual(b.count("<h2>Notes</h2>"), 1)  # the note that no mark leads to
        self.assertIn("A note without a mark.", b)
        self.assertNotIn("⚠", b)

    def test_english_only(self):
        b = export.book_body(chapter(), english=True)
        self.assertNotIn('class="src"', b)
        self.assertEqual(len(re.findall('epub:type="footnote"', b)), 2)

    def test_long_note(self):  # Rapoport: the second row of a note is labelled "note, row 9"
        more = ('<div class="row fnrow" id="u9" data-label="note, row 9, p. 6"><p class="he" lang="he">עוד</p>'
                '<p class="en">More of it.</p></div><div class="row fnrow" id="fn-2">')
        b = export.book_body(chapter(PAGE.replace('<div class="row fnrow" id="fn-2">', more)))
        aside = re.search(r'<aside.*?A note.*?</aside>', b)[0]
        self.assertIn("More of it.", aside)
        self.assertEqual(b.count("More of it."), 1)

    def test_letters(self):
        self.assertEqual([export.letter(n) for n in (1, 26, 27, 53)], ["a", "z", "aa", "ba"])


class TestBook(unittest.TestCase):
    def test_file_as(self):
        for a, b in (("Jacob Emden", "Emden, Jacob"), ("Judah Aryeh (Leone) Modena", "Modena, Judah Aryeh (Leone)"),
                     ("Judah al-Ḥarizi", "Harizi, Judah al-"), ("Azariah de' Rossi", "Rossi, Azariah de'"),
                     ("Immanuel of Rome", "Immanuel of Rome"), ("Kalonymus ben Kalonymus", "Kalonymus ben Kalonymus")):
            self.assertEqual(export.file_as(a), b)

    def test_languages(self):
        us = [{"lang": "he", "src": "איין ווארט"}, {"lang": "he", "src": "eingehn (p. 119) א"}]
        export.set_langs({"source_lang": "yi"}, [{"units": us}])
        self.assertEqual([u["lang"] for u in us], ["yi", "de"])

    def test_tree(self):
        e = [("group", "The diary", ""), ("item", 1, "1", "Chapter 1", "", ""), ("group", "The printing", ""),
             ("section", "Tuscany"), ("item", 2, "2", "Siena", "", ""), ("section", "Empty")]
        self.assertEqual(export.tree(e), [("The diary", 1, [("Chapter 1", 1, [])]),
                                          ("The printing", 2, [("Tuscany", 2, [("2. Siena", 2, [])])])])
        n = export.ncx("https://example.org/", export.tree(e), "T", [("c0001.xhtml", "pg-1", "1")])
        self.assertIn('name="dtb:depth" content="3"', n)
        self.assertIn('name="dtb:totalPageCount" content="1"', n)

    def test_one_numbering(self):
        e = [("item", 1, "1", "The preface", "", ""), ("item", 2, "2", "Chapter 1: A", "", ""), ("item", 3, "3", "Chapter 2: B", "", "")]
        self.assertEqual([n[0] for n in export.tree(export.one_numbering(e))], ["The preface", "Chapter 1: A", "Chapter 2: B"])
        self.assertEqual(export.one_numbering(e[:2]), e[:2])

    def test_book(self):
        w = {"slug": "ari-nohem", "title": "Leone Modena, *Ari Nohem*", "author": "Judah Aryeh (Leone) Modena (1571–1648)",
             "url": "https://openseforim.org/ari-nohem/", "title_he": "ארי נוהם"}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "b.epub"
            export.write_epub(w, [chapter()], p, "ari-nohem")
            z = zipfile.ZipFile(p)
            opf = z.read("OEBPS/content.opf").decode("utf-8")
            css = z.read("OEBPS/style.css").decode("utf-8")
            title = z.read("OEBPS/title.xhtml").decode("utf-8")
            c1 = z.read("OEBPS/c0001.xhtml").decode("utf-8")
            z.close()
        self.assertIn("<dc:language>he</dc:language>", opf)
        self.assertIn("<dc:subject>", opf)
        self.assertIn("Modena, Judah Aryeh (Leone)", opf)
        self.assertNotIn("2026-01-01T", opf)
        self.assertNotRegex(css, r"(?<![-\w])color:|line-height:1|page-break-inside")
        self.assertIn("A case against the Kabbalah", title)
        self.assertNotIn("Read this chapter online", c1)


class TestHomeHeading(unittest.TestCase):
    W = {"slug": "ari-nohem", "title": "Leone Modena, *Ari Nohem*", "title_he": "ארי נוהם", "author": "Judah Aryeh (Leone) Modena (1571–1648)"}

    def test_heading(self):
        b = ('<header class="home"><h1>Leone Modena, <i>Ari Nohem</i></h1>\n<p class="sub">The Roaring Lion (1639): a rabbi\'s case · '
             '<span lang="he" dir="rtl">ארי נוהם</span></p></header>')
        h = postbuild.home_heading(b, self.W)
        self.assertIn("<h1>The Roaring Lion</h1>", h)
        self.assertIn('<p class="os-orig"><i>Ari Nohem</i> · <span lang="he" dir="rtl">ארי נוהם</span></p>', h)
        self.assertIn('<p class="sub">Judah Aryeh (Leone) Modena · 1639: a rabbi\'s case</p>', h)
        self.assertEqual(postbuild.home_heading(h, self.W), h)  # the pass runs twice on CI

    def test_original(self):
        self.assertEqual(titles.original(self.W), "*Ari Nohem*")
        self.assertEqual(titles.original({"slug": "tahkemoni", "title": "Judah al-Ḥarizi, *Taḥkemoni*"}), "")

    def test_descriptions(self):
        self.assertTrue(all(t.get("desc") for t in json.loads(json.dumps(titles._titles())).values()))


class StyledTest(unittest.TestCase):
    """Italics and bold stay in the EPUB, and only there (kit 0.25.0)."""
    def test_italics(self):
        t = export.linked('<p>See <i>Pardes</i>, <b>gate <em>one</em></b><i> </i>.</p>')
        self.assertEqual(export.para(t), "See <i>Pardes</i>, <b>gate <i>one</i></b> .")
        self.assertEqual(export.unlinked(t), "See Pardes, gate one .")

    def test_a_cut_text_has_no_open_tag(self):
        t = export.linked("<p><i>p. 3 Pardes</i></p>")
        self.assertEqual(export.para(t[3:]), " 3 Pardes")

    def test_english_edition(self):
        row = '<div class="row{}" id="u{}"><p class="he" lang="he">א</p><p class="en">{}</p></div>'
        rows = [(" head", "Chapter One"), ("", "My anger has joined itself to them,"), ("", "and rage [Job 1:1]:"), ("", "all my days."),
                (" head", "A second matter"), ("", "He wrote.")]
        soup = export.BeautifulSoup("<body>" + "".join(row.format(k, i, e) for i, (k, e) in enumerate(rows)) + "</body>", "lxml")
        h = export.book_body({"title": "Chapter 1", "units": export.units(soup), "notes": {}}, english=True)
        self.assertEqual(h.replace(" ", ""), "<p>Myangerhasjoineditselftothem,andrage[Job1:1]:allmydays.</p><h2>Asecondmatter</h2><p>Hewrote.</p>")


if __name__ == "__main__":
    unittest.main()
