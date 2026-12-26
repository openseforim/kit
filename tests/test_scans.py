"""oskit.scans on made-up pages: a black frame, a shadow at the gutter, crooked lines. Skipped without numpy and scipy."""
import contextlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from oskit import scans

try:
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy import ndimage  # noqa: F401
    READY = True
except ImportError:
    READY = False


def page(angle=0.0, paper=250):
    """1600 x 2300 with 40 lines of 'words' at x 300-1300, y 300-2000."""
    im = Image.new("L", (1600, 2300), paper)
    d = ImageDraw.Draw(im)
    for k in range(40):
        for x in range(300, 1280, 50):
            d.rectangle((x, 300 + 43 * k, x + 34, 318 + 43 * k), fill=30)
    im = im.rotate(angle, fillcolor=paper)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1600, 25), fill=0)      # the frame of the scanner
    d.rectangle((0, 0, 20, 2300), fill=0)
    d.rectangle((1500, 0, 1530, 2300), fill=90)  # the shadow of the gutter
    return im


def quiet(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        return f(*a, **k), buf.getvalue()


@unittest.skipUnless(READY, "numpy, scipy or Pillow is not installed")
class Picture(unittest.TestCase):
    def test_frame_gutter_crop(self):
        for paper in (250, 170):  # also a page on dark paper
            out, angle = scans.process(page(paper=paper))
            a = np.array(out)
            self.assertEqual(out.width, 900)
            self.assertAlmostEqual(angle, 0, delta=0.06)
            self.assertGreater(a[:20].min(), 200)       # no frame above
            self.assertGreater(a[:, -20:].min(), 200)   # no shadow at the side
            self.assertAlmostEqual(out.height / out.width, 1840 / 1090, delta=0.12)  # the print and a margin

    def test_crooked_page(self):
        out, angle = scans.process(page(1.0))
        self.assertAlmostEqual(abs(angle), 1.0, delta=0.11)
        self.assertAlmostEqual(scans.skew(np.array(out)), 0, delta=0.16)

    def test_foot_is_cut(self):
        im = page()
        for x in range(400, 1200, 50):  # the line of a library below the page
            ImageDraw.Draw(im).rectangle((x, 2206, x + 34, 2217), fill=60)
        self.assertGreater(scans.process(im)[0].height, scans.process(im, foot=4.2)[0].height + 50)


@unittest.skipUnless(READY, "numpy, scipy or Pillow is not installed")
class Run(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.src = self.dir / "raw"
        self.src.mkdir()
        for n in (1, 2, 10):
            page().save(self.src / f"s{n}.png")

    def test_resume_and_failures(self):
        (self.src / "s10.png").write_bytes(b"not an image")
        out = self.dir / "docs"
        code, text = quiet(scans.main, [str(self.src), str(out), "--pages", "1-3", "--name", "III_p{page:03}.jpg"])
        self.assertEqual(code, 1)
        self.assertIn("2 made, 0 were there, 1 failed: [3]", text)  # s10 is the third image, not the second
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["III_p001.jpg", "III_p002.jpg"])
        page().save(self.src / "s10.png")
        code, text = quiet(scans.main, [str(self.src), str(out), "--pages", "1-3", "--name", "III_p{page:03}.jpg"])
        self.assertEqual(code, 0)
        self.assertIn("1 made, 2 were there, 0 failed", text)

    def test_zip_offset_and_map(self):
        z = self.dir / "book_jp2.zip"
        with zipfile.ZipFile(z, "w") as f:
            for p in self.src.iterdir():
                f.write(p, f"book/{p.name}")
            f.writestr("book/scandata.xml", "x")
        (self.dir / "map.json").write_text('{"XII": 1}', encoding="utf-8")
        code, _ = quiet(scans.main, [str(z), str(self.dir / "o"), "--pages", "1-2,XII", "--offset", "1", "--map", str(self.dir / "map.json")])
        self.assertEqual(code, 0)
        self.assertEqual(sorted(p.name for p in (self.dir / "o").iterdir()), ["p001.jpg", "p002.jpg", "pXII.jpg"])

    def test_urls_are_cached(self):
        asked = []

        def fetch(url):
            asked.append(url)
            return (self.src / "s1.png").read_bytes()
        source = scans.Urls({5: "https://example.org/5"}, self.dir / "cache", fetch)
        for _ in range(2):
            quiet(scans.make, source, self.dir / "u", [5], force=True)
        self.assertEqual(asked, ["https://example.org/5"])
        self.assertTrue((self.dir / "u/p005.jpg").exists())


class Names(unittest.TestCase):
    def test_pages_and_names(self):
        self.assertEqual(scans.parse_pages("3-5, 9,XII,4"), [3, 4, 5, 9, "XII"])
        self.assertEqual(scans.file_name("III_p{page:03}.jpg", 7), "III_p007.jpg")
        self.assertEqual(scans.file_name("III_p{page:03}.jpg", "XII"), "III_pXII.jpg")


if __name__ == "__main__":
    unittest.main()
