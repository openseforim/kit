"""The standard prose builder: units, footnotes and a split page from page files; one part page."""
import json
import tempfile
import types
import unittest
from pathlib import Path

from oskit import prose

P1 = "@ 7\n# כותרת\n#+ המשך\n\nשורה ראשונה 1)\nשורה שניה\n\nפסקה שניה\n---\n1) הערה\nהמשך ההערה\n"
P2 = "@ 8\nסוף הפסקה\n\nפסקה שלישית 1)\n---\n1) הערה שניה\n"


def reader(tmp, **more):
    root = Path(tmp)
    for d in ("data/he", "data/en", "docs/scans"):
        (root / d).mkdir(parents=True)
    (root / "data/he/p001.txt").write_text(P1, encoding="utf-8")
    (root / "data/he/p002.txt").write_text(P2, encoding="utf-8")
    for s in ("p001", "p002"):
        (root / f"docs/scans/{s}.jpg").write_bytes(b"x")
    C = types.SimpleNamespace(
        SHORT="Author, Work", TITLE_HE="ספר", EDITION="Vilna 1875", SCAN_NAME="the scan", NOTES_HEAD="Notes",
        scan_url=lambda stem: f"https://example.org/{stem}", PART_ABOUT="Pp. {pages} ({edition}); {scan_name}.",
        PARTS={1: ("One", "A *title* here", ["p001", "p002"])}, **more)
    return root, C


class ProseTest(unittest.TestCase):
    def test_units_and_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp)
            B = prose.Builder(root, C)
            units, notes = B.parse_pages(["p001", "p002"])
            self.assertEqual([k for k, _ in units], ["h", "p", "p", "p"])
            self.assertEqual(units[0][1], "{page:p001} כותרת המשך")
            self.assertEqual(units[1][1], "שורה ראשונה⟦1⟧ שורה שניה")
            self.assertEqual(units[2][1], "פסקה שניה {page:p002} סוף הפסקה")
            self.assertEqual(notes, [["p001", "1", "הערה המשך ההערה"], ["p002", "1", "הערה שניה"]])
            self.assertEqual(B.PRINTED, {"p001": "7", "p002": "8"})
            _, seq = B.parse_pages(["p001", "p002"], seq=True)   # numbered through the part
            self.assertEqual([n[1] for n in seq], ["1", "2"])
            self.assertEqual(B.CALLS, {("p001", "1"): 1, ("p002", "1"): 2})

    def test_split_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp)
            B = prose.Builder(root, C)
            first, _ = B.parse_pages(["p001-2"])     # up to the 2nd paragraph break
            rest, _ = B.parse_pages(["p001+2"])      # from it
            self.assertEqual(len(first), 2)
            self.assertEqual(rest, [("p", "{page:p001} פסקה שניה")])

    def test_heading_split_and_repeated_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp, SPLIT_AT="heading", FN_SEQ="all", STEM_RE=r"p\d{3}[a-z]?")
            (root / "data/he/p003b.txt").write_text("ראשון 1)\n# כותרת\nשני 1) שלישי 2)\n---\n1) א\n2) ב\n", encoding="utf-8")
            B = prose.Builder(root, C)
            self.assertEqual(B.split_spec("p003b+1"), ("p003b", "+", 1))
            first, _ = B.parse_pages(["p003b-1"])            # up to the 1st heading
            self.assertEqual(first, [("p", "{page:p003b} ראשון⟦1⟧")])
            units, notes = B.parse_pages(["p003b"])          # the second call '1)' is the same note
            self.assertEqual(units[-1][1], "שני⟦1⟧ שלישי⟦2⟧")
            self.assertEqual([n[1] for n in notes], ["1", "2"])

    def test_subclass_hooks(self):
        class Own(prose.Builder):
            def row_class(self, num, i, h):
                return " mine" if i == 2 else ""

            def part_about(self, num, pages):
                return super().part_about(num, pages) + " More."

        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp, CITE=False, OWN_CSS=True)
            (root / "data/en/part-01.en.txt").write_text("Heading\n\nFirst *It* (Gen. 1:1)\n\nSecond\n\nThird\n", encoding="utf-8")
            (root / "data/en/part-01.fn.en.txt").write_text("1) Note one\n\n1) Note two\n", encoding="utf-8")
            (root / "data/en/part-01.notes.json").write_text("{}", encoding="utf-8")
            Own(root, C).part_page(1)
            t = (root / "docs/part-01.html").read_text(encoding="utf-8")
            self.assertIn('<div class="row mine" id="u2"', t)
            self.assertIn("the scan. More.</p>", t)
            self.assertIn('href="style.css"', t)
            self.assertIn("First <i>It</i> (Gen. 1:1)</p>", t)   # no Sefaria link

    def test_part_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp, FN_SEQ={1})
            (root / "data/en/part-01.en.txt").write_text(
                "Heading\n\nFirst{1} line [Gen. 1:1] ⚠1\n\nSecond\n\nThird{2}\n", encoding="utf-8")
            (root / "data/en/part-01.fn.en.txt").write_text("1) Note one\n\n2) Note two\n", encoding="utf-8")
            (root / "data/en/part-01.notes.json").write_text(json.dumps({"1": {"he": "שורה", "note": "why"}}),
                                                             encoding="utf-8")
            B = prose.Builder(root, C)
            self.assertEqual(B.part_page(1), 4)
            t = (root / "docs/part-01.html").read_text(encoding="utf-8")
            self.assertIn('<p class="sub">A <i>title</i> here</p>', t)
            self.assertIn('<p class="meta">Pp. 7, 8 (Vilna 1875); the scan.</p>', t)
            self.assertIn('id="u3" data-label="row 3, pp. 7–8"', t)
            self.assertIn('<sup class="fn" id="fnref-2"><a href="#fn-2">2</a></sup>', t)
            self.assertIn('id="fn-2" data-label="note 2 (p. 8)"', t)
            self.assertIn('<li id="n1"><a href="#r1">⚠1</a>', t)
            self.assertIn('<h2 class="fnhead">Notes</h2>', t)

    def test_count_mismatch_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, C = reader(tmp)
            (root / "data/en/part-01.en.txt").write_text("Only one\n", encoding="utf-8")
            (root / "data/en/part-01.fn.en.txt").write_text("", encoding="utf-8")
            (root / "data/en/part-01.notes.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(SystemExit):
                prose.Builder(root, C).part_page(1)


if __name__ == "__main__":
    unittest.main()
