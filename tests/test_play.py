"""oskit.play: the blocks of a part and its page."""
import contextlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path

from oskit import play

BLOCKS = [
    {"kind": "cast", "act": 0, "scene": 0, "lines": ["שמשון"], "calls": []},
    {"kind": "cast", "act": 0, "scene": 0, "lines": ["דלילה"], "calls": []},
    {"kind": "scene", "act": 1, "scene": 1, "lines": ["מחזה ראשון"], "calls": []},
    {"kind": "speaker", "act": 1, "scene": 1, "lines": ["שמשון"], "calls": []},
    {"kind": "verse", "act": 1, "scene": 1, "lines": ["שורה ראשונה שגיאה", "שורה שניה"], "calls": [[1, 3]]},
    {"kind": "verse", "act": 2, "scene": 1, "lines": ["מערכה שניה"], "calls": []},
]
EN = "Samson\nDelilah\n\nScene one\n\nSamson\n\nA first line [Judg 14:3]\nA second line{3} ⚠1\n"


def config():
    return types.SimpleNamespace(
        SLUG="t", TITLE_HE="מחזה", BY_ID=1, BY_ANCHORS={(1, 1): 7}, SCAN="https://example.org/p{}", PDF_OFFSET=10,
        PARTS={1: ("Act 1", "The first act", (0, 0), (1, 9))}, PLAN="", PAGES={5: "שורה ראשונה"},
        FIXES=[("שגיאה", "נכונה")], ABOUT="", INDEX_BODY="", WORK={}, SHORT="A Play", TITLE_HTML="<i>A Play</i>",
        SUBTITLE="a play", BACKGROUND_BLURB="", ED_NOTE="the editor's note {n}", ED_HEAD="The editor's notes",
        PART_ABOUT="{n} lines of verse.")


class PlayTest(unittest.TestCase):
    def reader(self, d):
        data = Path(d) / "data"
        data.mkdir()
        (Path(d) / "docs").mkdir()
        (data / "he_all.json").write_text(json.dumps(BLOCKS, ensure_ascii=False), encoding="utf-8")
        (data / "part-01.en.txt").write_text(EN, encoding="utf-8")
        (data / "part-01.notes.json").write_text(json.dumps({"1": {"he": "שניה", "note": "Or: another line."}}, ensure_ascii=False), encoding="utf-8")
        (data / "ed_notes.he.json").write_text(json.dumps({"3": "הערה"}, ensure_ascii=False), encoding="utf-8")
        (data / "ed_notes.en.json").write_text(json.dumps({"3": "A note."}), encoding="utf-8")
        return play.Builder(d, config())

    def test_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            hb = self.reader(d).hebrew_blocks((0, 0), (1, 9))
        self.assertEqual([b["kind"] for b in hb], ["cast", "scene", "speaker", "verse"])
        self.assertEqual(hb[0]["lines"], ["שמשון", "דלילה"])                 # the list of speakers is one block
        self.assertEqual(hb[3]["lines"][0], "שורה ראשונה נכונה")             # the fix

    def test_part_page(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            b = self.reader(d)
            n = b.part_page(1, {"3": "הערה"}, {"3": "A note."})
            page = (Path(d) / "docs/part-01.html").read_text(encoding="utf-8")
        self.assertEqual(n, 2)
        self.assertIn('id="l2" data-label="Act 1, scene 1, line 2 (p. 5)"', page)
        self.assertRegex(page, r'<p class="he"[^>]*><a class="pg"[^>]*>p\. 5</a> שורה ראשונה')    # the scan label before the line
        self.assertIn('href="https://example.org/p15"', page)                # the page of the PDF
        self.assertIn('id="c3" title="the editor&#x27;s note 3">3</a>', page)
        self.assertIn('<li id="e3"', page)
        self.assertIn("benyehuda.org/read/1#ch7", page)
        self.assertIn("2 lines of verse.", page)

    def test_count_mismatch(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            b = self.reader(d)
            (Path(d) / "data/part-01.en.txt").write_text(EN.replace("A first line [Judg 14:3]\n", ""), encoding="utf-8")
            with self.assertRaises(SystemExit):
                b.part_page(1, {"3": "הערה"}, {"3": "A note."})

    def test_continuous_numbers(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            b = self.reader(d)
            b.C.PARTS[2], b.C.CONTINUOUS = ("Act 2", "The second act", (2, 1), (2, 1)), True
            (Path(d) / "data/part-02.en.txt").write_text("The second act\n", encoding="utf-8")
            (Path(d) / "data/part-02.notes.json").write_text("{}", encoding="utf-8")
            n = b.part_page(2, {}, {})
            page = (Path(d) / "docs/part-02.html").read_text(encoding="utf-8")
        self.assertEqual(n, 1)
        self.assertIn('id="l3"', page)
        self.assertIn("1 lines of verse.", page)


if __name__ == "__main__":
    unittest.main()
