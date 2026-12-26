"""oskit.pagework: joining page fragments, the note anchors, cutting a piece of an image."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from oskit import pagework as W


def quiet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a, **k)


class JoinPage(unittest.TestCase):
    def test_two_parts_get_one_break(self):
        self.assertEqual(W.join_page(["א\nב\n", "\nג\n"], "@ 45b"), "@ 45b\nא\nב\n\nג\n")

    def test_blank_top_is_kept_for_the_first_fragment(self):
        self.assertEqual(W.join_page(["\nא\n"], "@ 2"), "@ 2\n\nא\n")

    def test_notes_are_numbered_over_the_page(self):
        a, b = "א 1) ב\n---\n1) ראשון\n", "ג 1) ד (12) 7)\n---\n1) שני\n"
        self.assertEqual(W.join_page([a, b]), "א 1) ב\n\nג 2) ד (12) 7)\n---\n1) ראשון\n2) שני\n")

    def test_a_note_from_the_page_before_stays_first(self):
        self.assertEqual(W.join_page(["א 1)\n---\nהמשך\n1) חדש\n"]), "א 1)\n---\nהמשך\n1) חדש\n")


class Join(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.he = self.root / "data" / "he"
        self.he.mkdir(parents=True)
        self.frag = self.root / "frag"
        self.frag.mkdir()
        (self.frag / "p001.10.txt").write_text("שני\n", encoding="utf-8")
        (self.frag / "p001.9.txt").write_text("ראשון\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def read(self):
        return (self.he / "p001.txt").read_text(encoding="utf-8")

    def test_dry_run_writes_nothing(self):
        quiet(W.join, self.root, self.frag)
        self.assertFalse((self.he / "p001.txt").exists())

    def test_order_of_the_parts_is_by_number(self):
        quiet(W.join, self.root, self.frag, write=True)
        self.assertEqual(self.read(), "ראשון\n\nשני\n")

    def test_a_corrected_page_is_not_overwritten(self):
        (self.he / "p001.txt").write_text("@ 5\nתוקן\n", encoding="utf-8")
        self.assertEqual(quiet(W.join, self.root, self.frag, write=True), ["p001"])
        self.assertEqual(self.read(), "@ 5\nתוקן\n")
        self.assertEqual(quiet(W.join, self.root, self.frag, write=True, replace=True), [])
        self.assertEqual(self.read(), "@ 5\nראשון\n\nשני\n")

    def test_a_page_file_with_only_its_label_is_filled(self):
        (self.he / "p001.txt").write_text("@ 5\n", encoding="utf-8")
        self.assertEqual(quiet(W.join, self.root, self.frag, write=True), [])
        self.assertEqual(self.read(), "@ 5\nראשון\n\nשני\n")


class Anchors(unittest.TestCase):
    ROWS = ["The book *Zohar* says so.", "He came, and he came again."]

    def faults(self, row, after):
        return W.anchor_faults({"a": {"row": row, "after": after}}, self.ROWS)

    def test_good(self):
        self.assertEqual(self.faults(1, "Zohar"), [])

    def test_a_bracket_allows_italics(self):
        rows = ["on profane [*hol*] soil"]
        self.assertEqual(W.anchor_faults({"a": {"row": 1, "after": "profane [*hol*]"}}, rows), [])

    def test_bad(self):
        self.assertIn("italic", self.faults(1, "*Zohar*")[0])
        self.assertIn("0 times", self.faults(1, "book Zohar")[0])
        self.assertIn("2 times", self.faults(2, "came")[0])
        self.assertIn("0 times", self.faults(2, "went")[0])
        self.assertIn("no row 3", self.faults(3, "x")[0])


class Cut(unittest.TestCase):
    def test_size(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d) / "a.png", Path(d) / "b" / "c.png"
            Image.new("L", (200, 100)).save(src)
            self.assertEqual(quiet(W.cut, src, (50, 0, 100, 50), out, zoom=2), (200, 100))
            self.assertEqual(quiet(W.cut, src, (0, 0, 50, 100), out, width=50), (50, 50))
            with self.assertRaises(SystemExit):
                quiet(W.cut, src, (50, 0, 40, 50), out)


class View(unittest.TestCase):
    def test_strips_and_lines(self):
        try:
            import numpy  # noqa: F401
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest("Pillow or numpy is not installed")
        with tempfile.TemporaryDirectory() as t:
            im = Image.new("L", (1000, 1400), 255)
            for y in range(200, 1200, 20):
                ImageDraw.Draw(im).rectangle((200, y, 500, y + 8), fill=0)
            im.save(Path(t) / "p1.png")
            strips = quiet(W.view, Path(t) / "v", [Path(t) / "p1.png"])
            self.assertEqual([f.name for f in strips], ["p1_1.png", "p1_2.png", "p1_3.png", "p1_4.png"])
            self.assertEqual(quiet(W.main, ["view", f"{t}/v", f"{t}/p1.png", "--y", "40-50", "--zoom", "3"]), 0)
            with Image.open(Path(t) / "v/p1_y40-50_x0-100.png") as c:
                self.assertAlmostEqual(c.width, 3 * 350, delta=9)  # the print and 25 pixels at each side


if __name__ == "__main__":
    unittest.main()
