"""oskit.pieces on a small made-up work with footnotes, and on a dictionary without them."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from oskit import pieces as P

TEXTS = {
    "7": {"main": [{"type": "heading", "page": 10, "text": "Myrte. [p. 11]"},
                   {"type": "body", "page": 11, "text": "Die Myrte*) ist הדס. Sie wächst vgl. Bd. 2 am Bach. [p. 12] Man las ܐܣܐ[?] dort^{2})."},
                   {"type": "heading", "page": 12, "text": "Verwendung"},
                   {"type": "body", "page": 12, "text": "Drei Zweige†) nahm man 1899."}],
          "notes": [{"page": 11, "marker": "*)", "text": "Ein Stern."}, {"page": 12, "marker": "^{2})", "text": "Zwei."},
                    {"page": 12, "marker": "†)", "text": "Ein Kreuz."}],
          "meta": {"title": "Myrte"}},
    "8": {"main": [{"text": "Ein Satz."}]},
    "dict": {"main": [{"type": "entry", "id": f"k{n // 2}", "text": f"{'wort ' * 20}{n}"} for n in range(40)]},
}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.w = P.Work(self.root, lambda key: TEXTS[key])
        self.out = ""

    def go(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = self.w.main(list(argv))
        self.out = buf.getvalue()
        return code

    def put(self, name, data):
        P.save(self.root / "data/pieces" / name, json.dumps(data, ensure_ascii=False))

    def rows(self, name):
        return P.load(self.root / "data/pieces" / name, None)

    def entry(self, slug, lang="en"):
        return P.load(self.root / f"data/entries/{slug}/{lang}.json", None)

    def translate(self, name, **change):
        """An English that has the marks of the source, so that the check is content."""
        rows = self.rows(name)
        for r in rows:
            r["en"] = r["de"].replace("Die Myrte", "The myrtle").replace("Bach", "brook")
        for r in rows:
            for old, new in change.get("en", []):
                r["en"] = r["en"].replace(old, new)
        self.put(name, rows)

    def myrtle(self):
        self.assertEqual(self.go("split", "7:myrtle", "--cuts", "2", "--replace"), 0)
        self.translate("myrtle.1.json", en=[("brook", "brook{tn:a}"), ("ܐܣܐ[?]", "ܐܣܐ[?] [myrtle]")])
        self.translate("myrtle.2.json", en=[("Drei Zweige", "Three twigs{tn:a}")])
        self.put("myrtle.1.tn.json", [{"id": "a", "text": "First."}])
        self.put("myrtle.2.tn.json", [{"id": "a", "text": "Second."}])


class Split(Base):
    def test_sentences(self):
        self.go("split", "7:myrtle")
        rows = self.rows("myrtle.1.json")
        self.assertEqual([r["de"] for r in rows if r.get("para") == 2],
                         ["Die Myrte*) ist הדס.", "Sie wächst vgl. Bd. 2 am Bach.", "[p. 12] Man las ܐܣܐ[?] dort^{2})."])
        self.assertEqual([r["note"] for r in rows if "note" in r], [1, 2, 3])
        self.assertEqual(self.rows("sections.json"), {"myrtle": "7"})

    def test_never_inside_a_tag(self):
        self.assertEqual(self.w.cuts('Siehe <a title="A. Bbb. Ccc">x</a> da. <i>Er kam. Sie</i> auch.'), [38])

    def test_work_without_notes(self):
        self.assertEqual(self.go("plan", "8"), 0)
        self.assertEqual(self.go("split", "8:one"), 0)
        self.translate("one.1.json")
        self.assertEqual(self.go("merge", "one"), 0, self.out)
        self.assertEqual(self.entry("one")["notes"], [])

    def test_dictionary_is_cut_between_entries(self):
        for n in range(2, 9):
            cuts = self.w.propose(self.w.raw("dict"), count=n)
            self.assertEqual(len(cuts), n - 1)
            self.assertTrue(all(c % 2 == 0 for c in cuts), cuts)
        self.go("split", "dict:abc", "--cuts", "20")
        self.assertEqual(self.rows("abc.2.json")[0]["id"], "k10")

    def test_english_is_not_overwritten(self):
        self.myrtle()
        self.assertEqual(self.go("split", "7:myrtle"), 1)
        self.assertTrue(self.rows("myrtle.2.json"))
        self.assertEqual(self.go("split", "7:myrtle", "--replace"), 0)
        self.assertFalse((self.root / "data/pieces/myrtle.2.json").exists())

    def test_part_of_a_section(self):
        part = self.w.raw("7@3-4")
        self.assertEqual([b["text"] for b in part["main"]], ["Verwendung", "Drei Zweige†) nahm man 1899."])
        self.assertEqual([n["text"] for n in part["notes"]], ["Ein Kreuz."])
        with self.assertRaises(P.Problem):
            self.w.raw("7@3-9")

    def test_plan_reports_an_unknown_key_and_goes_on(self):
        self.assertEqual(self.go("plan", "99", "7"), 1)
        self.assertIn("99: PROBLEM", self.out)
        self.assertIn("pp. 10-12", self.out)


class Marks(Base):
    def faults(self, **notes):
        data = self.w.raw("7")
        for i, v in notes.items():
            data["notes"][int(i[1:])].update(v)
        return self.w.mark_faults(data)

    def test_good(self):
        self.assertEqual(self.faults(), [])

    def test_kind_of_the_mark(self):  # a star in the text, "2)" at the note: the link was lost
        found = self.faults(n0={"marker": "^{2})"})
        self.assertEqual(len(found), 1)
        self.assertIn("p. 11, para 2: the mark is *)", found[0])
        self.assertIn("note 1 has 2)", found[0])

    def test_kind_from_the_text_of_the_note(self):
        self.assertEqual(self.w.note_sign({"text": "2) Text"}), "2")
        self.assertEqual(self.w.note_sign({"text": "**) Text"}), "**")
        self.assertEqual(self.w.note_sign({"text": "1899 war"}), "")

    def test_page_and_count(self):
        self.assertIn("p. 12: 2 marks, 1 notes", self.faults(n2={"page": 13}))
        data = self.w.raw("7")
        data["notes"].pop()
        self.assertIn("3 marks in the text, 2 notes", self.w.mark_faults(data))

    def test_one_number_twice_on_a_page(self):
        data = self.w.raw("7")
        data["main"][3]["text"] = "Drei^{2}) nahm man."
        self.assertIn("p. 12: the mark 2) stands 2 times", self.w.mark_faults(data))

    def test_setup_fixes(self):
        P.save(self.root / "data/setup-fixes.json", json.dumps({"7": [{"para": 4, "from": "†)", "to": "**)", "why": "scan"}]}))
        self.assertEqual(self.go("marks", "7"), 1)
        self.assertIn("the mark is **)", self.out)


class Check(Base):
    def test_good_piece(self):
        self.myrtle()
        self.assertEqual(self.go("check", "myrtle.1", "myrtle.2"), 0, self.out)

    def one(self, change, piece="myrtle.1.json"):
        self.myrtle()
        rows = self.rows(piece)
        change(rows)
        self.put(piece, rows)
        code = self.go("check", piece[:-5])
        return code, self.out

    def test_the_source_was_changed(self):
        code, out = self.one(lambda r: r[1].update(de="Der Myrte*) ist הדס."))
        self.assertEqual(code, 1)
        self.assertIn("para 2: the source was changed", out)

    def test_rows_may_be_joined(self):
        def join(rows):
            b = rows.pop(2)
            rows[1]["de"] += " " + b["de"]
            rows[1]["en"] += " " + b["en"]
        self.assertEqual(self.one(join)[0], 0)

    def test_errors_of_a_pair(self):
        for change, words in (({"en": ""}, "no English"), ({"en": "The myrtle is הדס."}, "footnote marks"),
                              ({"en": "<i>The myrtle*) is הדס."}, "unbalanced"), ({"en": "Myrtle*) [?] הדס {tn:a}"}, "[?]")):
            code, out = self.one(lambda r: r[1].update(change))
            self.assertEqual(code, 1)
            self.assertIn(words, out)

    def test_warnings(self):
        code, out = self.one(lambda r: r[1].update(en="The myrtle*) is 3."))
        self.assertEqual(code, 0)
        self.assertIn("words only in the source ['הדס']", out)
        self.assertIn("numbers only in the source [], only in the English [3]", out)

    def test_a_fix_is_applied_before_the_pairs_are_compared(self):
        self.put("myrtle.1.doubts.json", [{"page": 12, "para": 2, "fix": "ܐܣܐ[?] -> ܐܣܐ", "fix_en": "ܐܣܐ[?] -> ܐܣܐ"}])
        self.assertEqual(self.one(lambda r: None)[0], 0)
        self.put("myrtle.1.doubts.json", [{"page": 12, "para": 2, "fix": "ܐܣܘ[?] -> ܐܣܐ"}])
        self.assertEqual(self.one(lambda r: None)[0], 1)


class Merge(Base):
    def test_fixes_and_notes(self):
        self.myrtle()
        self.put("myrtle.1.doubts.json", [
            {"page": 12, "para": 2, "reading": "ܐܣܐ", "fix": "ܐܣܐ[?] -> ܐܣܐ", "seen": "scan"},
            {"page": 11, "para": "note 1", "fix": [["Ein Stern", "Ein; Stern -> hier"]], "seen": "sense"}])
        self.assertEqual(self.go("merge", "myrtle"), 0, self.out)
        de, en = self.entry("myrtle", "de"), self.entry("myrtle")
        self.assertEqual([r["page"] for r in de["main"]], [10, 11, 11, 12, 12, 12])
        self.assertEqual(de["main"][3]["text"], "[p. 12] Man las ܐܣܐ dort^{2}).")
        self.assertEqual(en["main"][3]["text"], "[p. 12] Man las ܐܣܐ [myrtle] dort^{2}).")  # the [?] goes from both sides
        self.assertEqual(de["notes"][0]["text"], "Ein; Stern -> hier.")
        self.assertEqual(en["trans_notes"], [{"id": "a", "text": "First."}, {"id": "b", "text": "Second."}])
        self.assertIn("twigs{tn:b}†)", en["main"][5]["text"])
        book = P.load(self.root / "data/corrections.json", None)["7"]
        self.assertEqual([(c.get("para"), c.get("note"), c["why"]) for c in book],
                         [(2, None, "read on the scan"), (None, 1, "by the sense")])
        self.assertEqual(self.go("check", "myrtle"), 0, self.out)

    def test_a_fix_must_match_one_time(self):
        self.myrtle()
        for fix, words in (("Myrta -> Myrte", "0 times"), ("i -> j", "times in the rows"), ("no arrow", "cannot read"),
                           ("Bach. [p. 12] -> Bach [p. 12]", "run over two rows")):
            self.put("myrtle.1.doubts.json", [{"para": 2, "fix": fix}])
            self.assertEqual(self.go("merge", "myrtle"), 1, fix)
            self.assertIn(words, self.out)
            self.assertIn("NOT WRITTEN", self.out)
            self.assertIsNone(self.entry("myrtle"))

    def test_all_places(self):
        self.myrtle()
        self.put("myrtle.2.doubts.json", [{"para": 4, "fix": "n -> m", "all": True}])
        self.assertEqual(self.go("merge", "myrtle"), 0, self.out)
        self.assertEqual(self.entry("myrtle", "de")["main"][-1]["text"], "Drei Zweige†) mahm mam 1899.")

    def test_every_section_is_worked(self):  # merge_pieces.py read only its first argument
        self.myrtle()
        self.go("split", "8:one")
        self.translate("one.1.json")
        self.go("split", "8:two")
        self.assertEqual(self.go("merge", "two", "myrtle", "unknown", "one"), 1)
        self.assertIn("no English", self.out)
        self.assertIn("2 of 4 sections merged", self.out)
        self.assertTrue(self.entry("myrtle") and self.entry("one"))
        self.assertIsNone(self.entry("two"))

    def test_dry_run_writes_nothing(self):
        self.myrtle()
        self.assertEqual(self.go("merge", "myrtle", "--dry"), 0)
        self.assertFalse((self.root / "data/entries").exists())
        self.assertFalse((self.root / "data/corrections.json").exists())

    def test_hand_edits_are_safe(self):
        self.myrtle()
        self.assertEqual(self.go("merge", "myrtle"), 0)
        self.assertEqual(self.go("merge", "myrtle"), 0)
        en = self.entry("myrtle")
        en["main"][1]["text"] += " (by hand)"
        P.save(self.root / "data/entries/myrtle/en.json", json.dumps(en, ensure_ascii=False))
        self.assertEqual(self.go("merge", "myrtle"), 1)
        self.assertIn("1 rows differ", self.out)
        self.assertEqual(self.entry("myrtle"), en)
        self.assertEqual(self.go("merge", "myrtle", "--replace"), 0)

    def test_drop_a_false_note(self):
        self.myrtle()
        self.put("myrtle.1.doubts.json", [{"para": 2, "drop_note": 1, "fix": "*) -> ", "fix_en": "*) -> "}])
        self.put("myrtle.1.doubts.json", [{"para": 2, "drop_note": 1, "fix": [["Myrte*)", "Myrte"]], "fix_en": [["myrtle*)", "myrtle"]]}])
        self.assertEqual(self.go("merge", "myrtle"), 0, self.out)
        self.assertEqual([n["text"] for n in self.entry("myrtle", "de")["notes"]], ["Zwei.", "Ein Kreuz."])

    def test_a_doubt_by_the_id_of_an_entry(self):
        self.go("split", "dict:abc")
        self.translate("abc.1.json")
        self.put("abc.1.doubts.json", [{"entry": "k3", "fix": "wort 7 -> Wort 7", "fix_en": "wort 7 -> word 7"}])
        self.assertEqual(self.go("merge", "abc"), 0, self.out)
        self.assertTrue(self.entry("abc")["main"][7]["text"].endswith("word 7"))
        self.assertEqual(self.entry("abc")["main"][7]["id"], "k3")

    def test_add_notes(self):
        self.myrtle()
        self.go("merge", "myrtle")
        f = self.root / "new.json"
        f.write_text(json.dumps([{"para": 2, "after": "The myrtle", "text": "New."}]), encoding="utf-8")
        self.assertEqual(self.go("notes", "myrtle", str(f)), 0, self.out)
        self.assertEqual(self.go("notes", "myrtle", str(f)), 0)  # a second run changes nothing
        en = self.entry("myrtle")
        self.assertEqual([t["text"] for t in en["trans_notes"]], ["New.", "First.", "Second."])
        self.assertTrue(en["main"][1]["text"].startswith("The myrtle{tn:a}*)"))
        f.write_text(json.dumps([{"para": 2, "after": "nowhere", "text": "X."}]), encoding="utf-8")
        self.assertEqual(self.go("notes", "myrtle", str(f)), 1)


class Helpers(unittest.TestCase):
    def test_fix_pairs(self):
        self.assertEqual(P.fix_pairs("a; b -> c; d"), [("a; b", "c; d")])
        self.assertEqual(P.fix_pairs("a -> b; c -> d"), [("a", "b"), ("c", "d")])
        self.assertEqual(P.fix_pairs(None), [])

    def test_letters_and_tags(self):
        self.assertEqual([P.letters(n) for n in (1, 26, 27, 53)], ["a", "z", "aa", "ba"])
        self.assertTrue(P.balanced('<i>a</i><br><img src="x"><span class="c">b</span>'))
        self.assertFalse(P.balanced("<i>a</b>"))

    def test_numbers(self):
        w = P.Work(".")
        self.assertEqual(w.numbers("XIV, 26₁₄ [p. 3] a*)"), w.numbers("14, 26, 14, I", english=True))

    def test_unknown_setting(self):
        with self.assertRaises(TypeError):
            P.Work(".", WORTE=3)


if __name__ == "__main__":
    unittest.main()
