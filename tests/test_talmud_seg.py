"""Tests of oskit.talmud_seg (Talmud links to the segment). Skipped where corpora/sefaria is not found."""
import unittest

from oskit import paths, talmud_seg as T

A = '<a class="ref" href="https://www.sefaria.org/{}">x</a>'


@unittest.skipUnless(paths.corpora() and paths.corpus("Bavli", "Berakhot.json").is_file(), "no corpora")
class TalmudSegTest(unittest.TestCase):
    def test_bavli_segment(self):
        out = T.point(A.format("Berakhot.58a"), "נתן עיניו בו ונעשה גל של עצמות")
        self.assertIn("Berakhot.58a.12", out)

    def test_stock_phrase_is_no_evidence(self):
        # "כל אחד ואחד" occurs 86 times in the Bavli: no segment from it alone
        out = T.point(A.format("Yevamot.99a"), "עד כי כל אחד ואחד במקומו")
        self.assertIn('Yevamot.99a"', out)

    def test_cut_name_is_no_evidence(self):
        # "רבי חנניה בן" ends where the names part (ben Akashya in the row, ben Gamliel in the segment)
        out = T.point(A.format("Makkot.23b"), "רבי חנניה בן עקשיא")
        self.assertIn('Makkot.23b"', out)

    def test_yerushalmi_and_idempotent(self):
        he = "ושר בין שיטה לשיטה וכורכין בשער ותולין במטלית ודובקין בדבק ותופרין בגידין"
        once = T.point(A.format("Jerusalem_Talmud_Megillah.1.9"), he)
        self.assertIn("Jerusalem_Talmud_Megillah.1.9.", once)
        self.assertEqual(T.point(once, he), once)

    def test_yerushalmi_gemara_before_mishnah(self):
        # Arukh, ורד: the row quotes the Mishnah and the Yerushalmi; the link must go to the Gemara (7:2:7)
        he = ("ורד חדש שכבשו בשמן ישן ילקט את הוורד וישן בחדש חייב בביעור "
              "ורד שביעית שכבשו בשמן של שביעית וישן בחדש")
        out = T.point(A.format("Jerusalem_Talmud_Sheviit.7.2"), he)
        self.assertNotIn("Sheviit.7.2.1", out)

    def test_page_rows_only(self):
        page = ('<div class="row" id="u1"><p class="en">' + A.format("Berakhot.58a") + '</p>'
                '<p class="he" dir="rtl">ונעשה גל של עצמות</p></div><footer>' + A.format("Berakhot.58a") + '</footer>')
        out = T.point_page(page)
        self.assertEqual(out.count("Berakhot.58a.12"), 1)  # the link in the footer has no row Hebrew


if __name__ == "__main__":
    unittest.main()
