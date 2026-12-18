"""oskit.seg: the pieces, the alignment file, the commands."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from oskit import seg

HE = "זה משפט ראשון של השורה. זה משפט שני של השורה. וזה משפט שלישי של השורה."
EN = "This is the first sentence, cf. p. 5 of it. This is the second one here. And this is the third one."


class A(seg.Aligner):
    def title(self, num):
        return "Test"

    def rows_of(self, num):
        return [("u1", HE, EN), ("u2", "שורה קצרה אחת בלבד כאן.", "One short row only.")]


class All(A):
    DASH = "all"


class Sent(A):
    DASH = "sentence"


class SegTest(unittest.TestCase):
    def test_cuts(self):
        a = A(".")
        self.assertEqual(seg.pieces(EN, a.cuts(EN, "en")),
                         ["This is the first sentence, cf. p. 5 of it.", "This is the second one here.",
                          "And this is the third one."])
        self.assertEqual(len(a.cuts(HE, "he")), 2)
        self.assertEqual(a.cuts("He said (so. And so) to him.", "en"), [])          # not inside brackets
        self.assertEqual(seg.pieces("The rules.{12} They hold.", a.cuts("The rules.{12} They hold.", "en")),
                         ["The rules.{12}", "They hold."])

    def test_dash(self):
        t = "It would suffice him — from another place too. — And so it is."
        self.assertEqual(len(A(".").cuts(t, "en")), 0)
        self.assertEqual(len(All(".").cuts(t, "en")), 2)
        self.assertEqual(len(Sent(".").cuts(t, "en")), 1)

    def test_settings(self):
        class Colon(A):
            STOPS_SRC = ".?!:"
            OPEN, CLOSE = seg.OPEN + "‹", seg.CLOSE + "›"
        he = "אמר רבי פלוני: זה דבר ראשון ‹ולא. עוד› כאן. וזה דבר שני."
        self.assertEqual(len(A(".").cuts(he, "he")), 2)            # the stop inside ‹ › counts here
        self.assertEqual(len(Colon(".").cuts(he, "he")), 2)        # the colon cuts, the stop inside ‹ › does not
        self.assertEqual(seg.pieces(he, Colon(".").cuts(he, "he"))[0], "אמר רבי פלוני:")

        class Tok(A):
            SRC_TOKENS_AFTER_STOP = True
        he = "זה משפט ראשון.⟦3⟧ זה משפט שני. ⟦4⟧ זה משפט שלישי."
        self.assertEqual(seg.pieces(he, A(".").cuts(he, "he")), ["זה משפט ראשון.⟦3⟧ זה משפט שני. ⟦4⟧ זה משפט שלישי."])
        self.assertEqual(seg.pieces(he, Tok(".").cuts(he, "he"))[0], "זה משפט ראשון.⟦3⟧")

        class German(A):
            SRC = "de"
            ABBR = seg.ABBR | {"vgl", "sabb"}
            STARTERS = A.STARTERS + "„"
        de = "Das ist der erste Satz, vgl. Sabb. 3 und so weiter. „Das ist der zweite Satz. und kein dritter."
        g = German(".")
        self.assertEqual(seg.pieces(de, g.cuts(de, "de")),
                         ["Das ist der erste Satz, vgl. Sabb. 3 und so weiter.", "„Das ist der zweite Satz. und kein dritter."])
        self.assertEqual(g.split_row(de, "One. Two.")[0], g.cuts(de, "de"))

    def test_check_line(self):
        self.assertIsNone(seg.check_line("H1-2=E1 | H3=E2-3", 3, 3))
        self.assertIn("does not follow", seg.check_line("H1=E1 | H3=E2-3", 3, 3))
        self.assertIn("end at", seg.check_line("H1=E1 | H2=E2", 3, 3))
        self.assertIn("outside", seg.check_line("H1-4=E1-3", 3, 3))

    def test_commands(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
            a = A(d)
            a.dump(1)
            dump = (Path(d) / "data/seg/part-01.dump.txt").read_text(encoding="utf-8")
            self.assertIn("======== u1  (3 H, 3 E)", dump)
            self.assertIn("E2: This is the second one here.", dump)
            f = Path(d) / "data/seg/part-01.align.txt"
            f.write_text("", encoding="utf-8")
            self.assertFalse(a.check(1))                       # u1 is missing
            f.write_text("u1: H1=E1 | H2-3=E2-3\n", encoding="utf-8")
            self.assertTrue(a.check(1))
            a.apply(1)
            rows = json.loads((Path(d) / "data/seg/part-01.seg.json").read_text(encoding="utf-8"))["rows"]
            self.assertEqual(list(rows), ["u1"])               # u2 has one piece: it stays one paragraph
            r = rows["u1"]
            self.assertEqual((r["he"], r["en"]), (seg.h(HE), seg.h(EN)))
            self.assertEqual(HE[r["he_cuts"][0]:].split()[2], "שני")
            self.assertTrue(EN[r["en_cuts"][0]:].startswith("This is the second"))
            f.write_text("u1: H1=E1 | H3=E2-3\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                a.apply(1)
        self.assertIn("1 rows split into 2 sentence pairs", out.getvalue())

    def test_refine(self):
        class Small(A):
            WORDS = 8
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
            a = Small(d)
            (Path(d) / "data/seg").mkdir(parents=True)
            (Path(d) / "data/seg/part-01.align.txt").write_text("u1: H1=E1 | H2-3=E2-3\n", encoding="utf-8")
            a.apply(1)
            a.refjobs(1)
            jobs = (Path(d) / "data/seg/part-01.refjobs.txt").read_text(encoding="utf-8")
            self.assertIn("======== J1  (u1, 2 E)", jobs)
            (Path(d) / "data/seg/part-01.refine.txt").write_text("J1: E1 > זה משפט שני | E2 > וזה משפט שלישי של\n", encoding="utf-8")
            a.refapply(1)
            a.apply(1)
            r = json.loads((Path(d) / "data/seg/part-01.seg.json").read_text(encoding="utf-8"))["rows"]["u1"]
            self.assertEqual(len(r["he_cuts"]), 2)
            self.assertTrue(HE[r["he_cuts"][1]:].startswith("וזה משפט שלישי"))
            self.assertTrue(EN[r["en_cuts"][1]:].startswith("And this is the third"))
        self.assertIn("1 jobs, 1 extra cuts in 1 rows; 0 failed", out.getvalue())


if __name__ == "__main__":
    unittest.main()
