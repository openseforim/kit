"""oskit.validate: the EPUB and TEI files that oskit.export writes pass; broken ones are reported."""
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from oskit import validate

try:  # the export extra (bs4, Pillow) writes the files that are checked here
    from oskit import export
except ImportError:
    export = None

W = {"title": "*Sefer* Test", "url": "https://openseforim.org/test-work/", "summary": "A test & a half.",
     "author": "Ploni ben Almoni", "licence": {"name": "CC BY 4.0"}, "base_edition": {"label": "Vilna 1875"}}
CHS = [{"title": "Part 1 <one>", "file": "part-01", "url": "https://openseforim.org/test-work/part-01.html", "units": [
            {"lang": "he", "src": "בראשית ברא", "en": "In the beginning & after"},
            {"lang": "he", "src": "שורה\nשנייה", "en": "Line\ntwo"}]},
       {"title": "Part 2", "file": "part-02", "url": "https://openseforim.org/test-work/part-02.html", "units": [{"lang": "he", "src": "סוף", "en": "The end"}]}]


def rewrite(src, dst, change=None, drop=(), first=None, compress_mimetype=False):
    """Copy an EPUB with one fault put in."""
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w") as b:
        names = [n for n in a.namelist() if n not in drop]
        if first:
            names.remove(first)
            names.insert(0, first)
        for n in names:
            data = a.read(n)
            if change and n in change:
                data = change[n](data.decode("utf-8")).encode("utf-8")
            kind = zipfile.ZIP_DEFLATED if (n != "mimetype" or compress_mimetype) else zipfile.ZIP_STORED
            b.writestr(zipfile.ZipInfo(n), data, compress_type=kind)


@unittest.skipUnless(export, "needs the export extra: pip install oskit[export]")
class Validate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        export.write_epub(W, CHS, self.d / "book.epub", "test-work")
        export.write_tei(W, CHS, self.d / "book.tei.xml")

    def tearDown(self):
        self.tmp.cleanup()

    def test_good_files_pass(self):
        self.assertEqual(validate.check_epub(self.d / "book.epub"), [])
        self.assertEqual(validate.check_tei(self.d / "book.tei.xml"), [])
        self.assertEqual(validate.main([str(self.d)]), 0)

    def bad(self, **kw):
        rewrite(self.d / "book.epub", self.d / "bad.epub", **kw)
        return " | ".join(validate.check_epub(self.d / "bad.epub"))

    def test_epub_faults(self):
        self.assertIn("not the first entry", self.bad(first="OEBPS/content.opf"))
        self.assertIn("mimetype is compressed", self.bad(compress_mimetype=True))
        self.assertIn("c0002.xhtml is not in the zip", self.bad(drop=("OEBPS/c0002.xhtml",)))
        self.assertIn("not well-formed", self.bad(change={"OEBPS/c0001.xhtml": lambda t: t.replace("</h1>", "", 1)}))
        self.assertIn("not in the book", self.bad(change={"OEBPS/nav.xhtml": lambda t: t.replace("c0002.xhtml", "c0009.xhtml")}))
        self.assertIn("is not in the manifest", self.bad(change={"OEBPS/content.opf": lambda t: t.replace('idref="c2"', 'idref="c7"')}))
        self.assertIn("dc:language", self.bad(change={"OEBPS/content.opf": lambda t: re.sub("<dc:language>.*?</dc:language>", "", t)}))
        self.assertIn("0 navigation documents", self.bad(change={"OEBPS/content.opf": lambda t: t.replace(' properties="nav"', "")}))
        (self.d / "junk.epub").write_text("not a zip", encoding="utf-8")
        self.assertIn("not a zip file", validate.check_epub(self.d / "junk.epub")[0])
        self.assertEqual(validate.main([str(self.d)]), 1)

    def test_tei_faults(self):
        t = (self.d / "book.tei.xml").read_text(encoding="utf-8")
        f = self.d / "bad.tei.xml"
        f.write_text(t.replace("<text><body>", "<text><body><p>&nbsp;</p>"), encoding="utf-8")
        self.assertIn("not well-formed", validate.check_tei(f)[0])
        f.write_text(t.replace('xmlns="http://www.tei-c.org/ns/1.0"', ""), encoding="utf-8")
        self.assertIn("not TEI in the TEI namespace", validate.check_tei(f)[0])
        a, b = t.index("<text><body>"), t.index("</body>")
        f.write_text(t[:a] + "<text><body>" + t[b:], encoding="utf-8")
        self.assertIn("the body is empty", validate.check_tei(f))


if __name__ == "__main__":
    unittest.main()
