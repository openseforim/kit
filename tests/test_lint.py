"""Tests of oskit.lint on a small made-up reader."""
import json
import tempfile
import unittest
from pathlib import Path

from oskit import lint


class LintTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "data" / "en").mkdir(parents=True)
        (self.root / "data" / "he").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.write_text(text, encoding="utf-8")
        return p

    def rules(self, *rules):
        return [(f.rule, f.msg) for f in lint.lint(self.root, rules or lint.RULES)]

    def test_clean(self):
        self.write("data/en/part-01.en.txt", "R. Ishmael said: in the year 5426 [1665/66] he came.⚠1\n\nAnd Hebrew.\n")
        self.write("data/en/part-01.notes.json", json.dumps({"1": {"he": "x", "note": "y"}}))
        self.assertEqual(self.rules(), [])

    def test_terms(self):
        self.write("data/en/part-01.en.txt",
                   "The kings of Edom and Ishmael, in the holy tongue, in the era of contracts.\n\n"
                   "Rabbi Ishmael and Ishmael son of Phiabi and R. Ishmael ben Elisha.\n")
        found = [m for r, m in self.rules("terms")]
        self.assertEqual(len(found), 4)
        self.assertTrue(any('"holy tongue"' in m for m in found))

    def test_calques_and_spelling(self):
        self.write("data/en/part-01.en.txt",
                   "It follows for us that their minds were not at rest, under the hands of Hillel.\n\n"
                   "The honourable travellers ploughed; the honorable travelers plowed, and it follows that all were satisfied.\n")
        self.assertEqual(len(self.rules("calques")), 3)
        self.assertEqual(len(self.rules("spelling")), 3)

    def test_thus_far(self):
        self.write("data/en/part-01.en.txt",
                   '“He came,” thus far [his words].\n\nHe wrote: he came—thus far [his words].\n\n'
                   "‘And so,’ thus far his words.\n")
        self.assertEqual(len(self.rules("thus-far")), 2)

    def test_years(self):
        self.write("data/en/part-01.en.txt",
                   "In 5426⚠1 [1 or 31 March 1666] and in 5427 he wrote, on p. 5120, in 4000 lines,"
                   " in [5426] and in the fifth millennium.\n\nThe sixth millennium [2240–3240] began.\n")
        found = [m for r, m in self.rules("years")]
        self.assertEqual(len(found), 2, found)
        self.assertIn("5427", found[0])
        self.assertIn("fifth millennium", found[1])

    def test_warn_marks(self):
        self.write("data/en/part-01.en.txt", "A⚠1 b⚠3 c⚠3 d⚠5.\n")
        self.write("data/en/part-01.fn.en.txt", "1) e⚠6.\n")
        self.write("data/en/part-01.notes.json",
                   json.dumps({str(n): {"he": "x", "note": "y"} for n in (1, 3, 6, 7)}))
        msgs = [m for r, m in self.rules("warn-marks")]
        self.assertTrue(any("⚠3 used twice" in m for m in msgs), msgs)
        self.assertTrue(any("⚠5 has no note" in m for m in msgs), msgs)
        self.assertTrue(any("note 7 has no ⚠7" in m for m in msgs), msgs)
        self.assertTrue(any("2, 4 missing" in m for m in msgs), msgs)

    def test_warn_marks_no_notes_file(self):
        self.write("data/en/part-01.en.txt", "A⚠1.\n")
        self.assertEqual(len(self.rules("warn-marks")), 1)

    def test_catchword(self):
        self.write("data/he/p001.txt", "@ 1\n# כותרת\nשורה ראשונה של הדף\nוסוף הדף והנה\n---\n1) הערה\n")
        self.write("data/he/p002.txt", "@ 2\nוְהִנֵּה ממשיך הדף השני\nעוד שורה\n")
        self.write("data/he/p003.txt", "@ 3\nאחר לגמרי\n")
        found = lint.lint(self.root, ("catchword",))
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].path, "data/he/p001.txt")

    def test_part(self):
        self.write("data/en/part-01.en.txt", "the holy tongue\n")
        self.write("data/en/part-02.en.txt", "the holy tongue\n")
        self.assertEqual(len(lint.lint(self.root, ("terms",), part=2)), 1)

    def test_main_strict(self):
        self.write("data/en/part-01.en.txt", "the holy tongue\n")
        self.assertEqual(lint.main([str(self.root)]), 0)
        self.assertEqual(lint.main([str(self.root), "--strict"]), 1)


if __name__ == "__main__":
    unittest.main()
