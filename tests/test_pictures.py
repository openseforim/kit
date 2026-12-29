"""Kit 0.37.0: the pictures in the text of a page stand in the EPUB, the PDF and the TEI, and only there."""
import io
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image

from oskit import export, pdf, validate

ROW = '<div class="row" id="u{0}"><p class="he" lang="he">{1}</p><p class="en">{2}</p></div>'
PAGE = ("<html><body><h1>Chapter {n}</h1>" + ROW.format(1, "א", "The wolf spoke") +
        '<figure class="fig"><img src="figures/a.png" alt="Woodcut. A wolf &amp; a lamb." width="40" height="20" loading="lazy"></figure>'
        + ROW.format(2, "ב", "and the lamb was silent.") +
        '<figure class="fig"><img src="figures/b.jpg" alt="Fig. 1"><figcaption><a class="scanlink" href="#">p. 30</a> </figcaption></figure>'
        + ROW.format(3, "ג", "Fig. 1. A vault.") +
        '<figure class="fig"><img src="figures/none.png" alt="gone"></figure></body></html>')
PLAIN = "<html><body><h1>Chapter {n}</h1>" + ROW.format(1, "א", "One.") + ROW.format(2, "ב", "Two.") + "</body></html>"
W = {"slug": "x", "title": "*Sefer X*", "author": "A. Author", "url": "https://openseforim.org/x/", "base_edition": {"label": "Venice"}}


class TestPictures(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        (self.d / "figures").mkdir()
        Image.new("P", (40, 20)).save(self.d / "figures" / "a.png")
        Image.new("L", (30, 30)).save(self.d / "figures" / "b.jpg")
        Image.new("L", (30, 30)).save(self.d / "figures" / "not-used.png")

    def chapters(self, *pages):
        (self.d / "index.html").write_text("".join(f'<a href="p-{n}.html">{n}</a>' for n in range(len(pages))), encoding="utf-8")
        for n, p in enumerate(pages):
            (self.d / f"p-{n}.html").write_text(p.replace("{n}", str(n)), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as self.log:
            return export.collect("x", self.d)

    def epub(self, chs, **k):
        p = self.d / "b.epub"
        export.write_epub(W, chs, p, "x", **k)
        self.assertEqual(validate.check_epub(p), [])
        with zipfile.ZipFile(p) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_places(self):
        us = self.chapters(PAGE)[0]["units"]
        self.assertEqual([p["alt"] for p in us[0]["pics"]], ["Woodcut. A wolf & a lamb."])  # with the row above it
        self.assertNotIn("pics", us[1])
        self.assertEqual([p["alt"] for p in us[2]["pics_before"]], ["Fig. 1"])  # with its caption, the row below it
        self.assertEqual(us[2]["pics_before"][0]["cap"], "")  # the link to the scan is no caption
        self.assertIn("none.png", self.log.getvalue())

    def test_before_the_first_row(self):
        page = PLAIN.replace("</h1>", '</h1><figure class="fig"><img src="figures/a.png" alt="A gate"></figure>')
        self.assertEqual(len(self.chapters(page)[0]["units"][0]["pics_before"]), 1)

    def test_epub(self):
        z = self.epub(self.chapters(PAGE, PAGE))
        self.assertEqual([n for n in z if n.startswith("OEBPS/img/")], ["OEBPS/img/figures-a.png", "OEBPS/img/figures-b.jpg"])
        self.assertEqual(z["OEBPS/img/figures-a.png"], (self.d / "figures" / "a.png").read_bytes())
        opf, c1 = z["OEBPS/content.opf"].decode(), z["OEBPS/c0001.xhtml"].decode()
        self.assertIn('href="img/figures-a.png" media-type="image/png"', opf)
        self.assertIn('href="img/figures-b.jpg" media-type="image/jpeg"', opf)
        self.assertIn("alternativeText", opf)
        self.assertIn('spoke</p></div><figure class="fig"><img src="img/figures-a.png" alt="Woodcut. A wolf &amp; a lamb."/></figure><div', c1)
        self.assertIn('<figure class="fig below"><img src="img/figures-b.jpg" alt="Fig. 1"/></figure><div class="pair"', c1)
        self.assertIn("max-width:100%", z["OEBPS/style.css"].decode())

    def test_english_edition(self):  # the picture stands in the middle of a sentence: two paragraphs
        b = export.book_body(self.chapters(PAGE)[0], english=True)
        self.assertRegex(b, r"<p>The wolf spoke</p><figure .*?</figure><p>and the lamb was silent\.</p><figure ")

    def test_wrong_type(self):
        z = self.d / "b.epub"
        chs = self.chapters(PAGE)
        chs[0]["units"][0]["pics"][0]["type"] = "image/jpeg"
        export.write_epub(W, chs, z, "x")
        self.assertEqual(validate.check_epub(z), ["manifest: img/figures-a.png is not image/jpeg"])

    def test_tei_and_txt(self):
        chs = self.chapters(PAGE)
        export.write_tei(W, chs, self.d / "b.xml")
        self.assertEqual(validate.check_tei(self.d / "b.xml"), [])
        self.assertIn('<figure><graphic url="https://openseforim.org/x/figures/a.png"/><figDesc>Woodcut. A wolf &amp; a lamb.</figDesc></figure>',
                      (self.d / "b.xml").read_text(encoding="utf-8"))
        export.write_txt(W, chs, self.d / "b.txt")
        self.assertNotIn("Woodcut", (self.d / "b.txt").read_text(encoding="utf-8"))

    def test_pdf(self):
        chs = self.chapters(PAGE)
        h = pdf.document(W, chs, "X", "A", "s", today="-", fonts="")
        self.assertIn((self.d / "figures" / "a.png").resolve().as_uri(), h)
        self.assertIn("max-width:75%", h)
        a = pdf.input_hash(W, chs, "X", "A", "s")
        self.assertEqual(a, pdf.input_hash(W, chs, "X", "A", "s"))
        Image.new("P", (40, 21)).save(self.d / "figures" / "a.png")
        self.assertNotEqual(a, pdf.input_hash(W, chs, "X", "A", "s"))  # another picture: the PDF is printed again

    def test_no_pictures(self):  # a work without pictures: the files as before
        chs = self.chapters(PLAIN)
        z = self.epub(chs)
        self.assertEqual(z["OEBPS/style.css"].decode(), export.EPUB_CSS)
        self.assertNotIn(b"visual", z["OEBPS/content.opf"])
        self.assertNotIn("fig", pdf.document(W, chs, "X", "A", "s", today="-", fonts=""))


if __name__ == "__main__":
    unittest.main()
