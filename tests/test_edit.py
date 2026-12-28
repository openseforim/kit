"""oskit.edit in a made-up reader with a local 'origin': no network, no GitHub."""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from oskit import edit as E

BUILD = '''import html, json, pathlib, re
from oskit import ids, oslib
root = pathlib.Path(".")
docs = root / "docs"; docs.mkdir(exist_ok=True)
he = (root / "data/he.txt").read_text(encoding="utf-8").split("\\n")
en = [x for x in (root / "data/gate-01.en.txt").read_text(encoding="utf-8").split("\\n") if x]
notes = json.loads((root / "data/gate-01.notes.json").read_text(encoding="utf-8"))
rows = "".join(f'<div class="row" id="l{i}"><a class="ln" href="#l{i}">{i}</a><p class="en">{oslib.fmt_warn(html.escape(x, quote=False))}</p>'
               f'<p class="he" lang="he" dir="rtl">{h}</p></div>' for i, (x, h) in enumerate(zip(en, he), 1))
page = f"<!doctype html><title>Gate</title>{'Text. ' * 50}{rows}<ul>{oslib.warn_rows(notes)}</ul>"
(docs / "gate-01.html").write_text(ids.keep(page, "gate-01.html", ids.load(docs)), encoding="utf-8")
names = json.loads((root / "data/names.json").read_text(encoding="utf-8"))
items = "".join("<li>" + n + " " + " ".join(f'<a href="gate-01.html#l{i}">{i}</a>' for i, x in enumerate(en, 1) if re.search(rx, x)) + "</li>"
                for n, rx in names.items())
(docs / "names.html").write_text(f"<!doctype html><title>Names</title>{'Text. ' * 50}<ul>{items}</ul>", encoding="utf-8")
(docs / "work.json").write_text('{"slug": "w"}', encoding="utf-8")
'''
HE = ["אבגד הוזח טיכל מנסע", "פצקר שתאב גדהו זחטי", "כלמנ סעפצ קרשת אבגד"]
EN = ["They shall carry the shoe-latchet ⚠1 of the Rashba,", "", "and he went up to the circle of awe [Ps 1:1],", "a word of the honour ⚠2 of men."]
NOTES = {"1": {"he": "שתים מלים", "note": "The word 'shoe-latchet' is not sure."}, "2": {"he": "מלה אחרת", "note": "A second note."}}


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class Edit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.origin, self.r, self.w, self.f = base / "origin.git", base / "reader", base / "reader-edit", base / "edit"
        git(base, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(base, "clone", "-q", str(self.origin), str(self.r))
        for k, v in (("user.name", "Test"), ("user.email", "test@example.org"), ("core.autocrlf", "false")):
            git(self.r, "config", k, v)
        for name, text in (("scripts/build_site.py", BUILD), ("scripts/config.py", 'PUBLISH = {"slug": "w", "repo": None}\n'),
                           (".gitignore", "docs/\n__pycache__/\n"), ("data/he.txt", "\n".join(HE)), ("data/gate-01.en.txt", "\n".join(EN) + "\n"),
                           ("data/gate-01.notes.json", json.dumps(NOTES, ensure_ascii=False, indent=1) + "\n"),
                           ("data/names.json", json.dumps({"Rashba": "Rashba"}, indent=1) + "\n")):
            p = self.r / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="\n")
        git(self.r, "checkout", "-q", "-b", "main")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-q", "-m", "start")
        git(self.r, "push", "-q", "-u", "origin", "main")
        self.f.mkdir()

    CHANGES = [{"unit": 1, "old": "shoe-latchet", "new": "strap of the sandal", "kind": "idiom", "why": ""},
               {"unit": 3, "old": "circle of awe", "new": "circle of heaven", "kind": "error", "why": "x"}]
    RIGHT = {"edit_notes": [{"note": "1", "old": "'shoe-latchet'", "new": "'strap'"}],
             "new_notes": [{"unit": 3, "after": "circle of heaven", "he": "חוג", "note": "A new note."}]}

    def run_edit(self, changes=None, message=None, **spec):
        (self.f / "changes.json").write_text(json.dumps(changes or self.CHANGES), encoding="utf-8")
        d = {"page": "gate-01.html", "text": "data/gate-01.en.txt", "notes": "data/gate-01.notes.json", **spec}
        (self.f / "edit.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = E.main([str(self.r), str(self.f)] + (["--publish", message] if message else []))
        return code, out.getvalue()

    def test_dry_run_then_publish(self):
        head = git(self.origin, "rev-parse", "main")
        code, out = self.run_edit(**self.RIGHT)
        self.assertEqual(code, 0, out)
        self.assertIn("DRY RUN", out)
        self.assertEqual(git(self.origin, "rev-parse", "main"), head)
        self.assertEqual(git(self.r, "status", "--porcelain"), "")
        page = (self.w / "docs/gate-01.html").read_text(encoding="utf-8")
        self.assertIn('circle of heaven<a class="warn" href="#n1b" id="r1b"', page)       # the new note has a new ID,
        self.assertIn('<li id="n2"><a href="#r2">⚠3</a>', page)                           # and the old one keeps its own
        code, out = self.run_edit(message="The edit", **self.RIGHT)
        self.assertEqual(code, 0, out)
        self.assertEqual(git(self.origin, "log", "-1", "--format=%s", "main"), "The edit")
        self.assertNotIn("left as they are", out)
        self.assertEqual(set(git(self.origin, "show", "--name-only", "--format=", "main").split()),
                         {"data/gate-01.en.txt", "data/gate-01.notes.json", "data/ids.json"})
        self.assertIn("strap of the sandal", (self.r / "data/gate-01.en.txt").read_text(encoding="utf-8"))
        code, out = self.run_edit(**self.RIGHT)
        self.assertEqual(code, 1)
        self.assertIn("the old words stand 0 times", out)

    def test_a_note_that_quotes_the_old_words(self):
        code, out = self.run_edit(message="no")
        self.assertEqual(code, 1)
        self.assertIn("note n1 still has the old English: 'shoe-latchet'", out)
        self.assertNotIn("published", out)
        code, out = self.run_edit(accept={"note n1 still": "it speaks of the old word"})
        self.assertEqual(code, 0, out)

    def test_a_name_that_leaves_the_index(self):
        change = [{"unit": 1, "old": "the Rashba", "new": "Solomon ibn Adret", "kind": "term", "why": ""}]
        code, out = self.run_edit(change)
        self.assertEqual(code, 1)
        self.assertIn("names.html: the entry 'Rashba 1' has lost its link to gate-01.html#l1", out)
        code, out = self.run_edit(change, other=[{"file": "data/names.json", "old": '"Rashba": "Rashba"', "new": '"Rashba": "Rashba|ibn Adret"'}])
        self.assertEqual(code, 0, out)

    def test_faults_of_the_list(self):
        code, out = self.run_edit([{"unit": 1, "old": "shoe-latchet ⚠1", "new": "strap"}, {"unit": 1, "old": "the shoe", "new": "a"}, {"unit": 4, "old": "x", "new": "y"}])
        self.assertEqual(code, 1)
        for x in ("they overlap", "the marks changed", "stand 0 times"):
            self.assertIn(x, out)
        self.assertNotIn("built in", out)

    def test_an_entry_that_is_not_approved_stays_out(self):
        code, out = self.run_edit([self.CHANGES[1], {**self.CHANGES[0], "approved": False}])
        self.assertEqual(code, 0, out)
        self.assertIn("shoe-latchet", (self.w / "data/gate-01.en.txt").read_text(encoding="utf-8"))

    def test_work_of_another_session_stops_the_publishing(self):
        p = self.r / "data/gate-01.en.txt"
        p.write_text(p.read_text(encoding="utf-8") + "more\n", encoding="utf-8", newline="\n")
        code, out = self.run_edit(message="The edit", **self.RIGHT)
        self.assertEqual(code, 1)
        self.assertIn("changes of their own", out)


class Parts(unittest.TestCase):
    def page(self, calls, notes):
        rows = "".join(f'<div class="row" id="l{i}"><p class="en">word{i} <a class="warn" href="#{n}" id="{r}" title="x">⚠{i}</a></p><p class="he">מלה{i}</p></div>'
                       for i, (n, r) in enumerate(calls, 1))
        return rows + "".join(f'<li id="{n}"><a href="#{r}">⚠{i}</a> <span lang="he">{h}</span> — text</li>' for i, (n, r, h) in enumerate(notes, 1))

    def errors(self, new):
        rep = E.Report()
        old = self.page([("n1", "r1"), ("n2", "r2")], [("n1", "r1", "אא"), ("n2", "r2", "בב")])
        E.compare({"p.html": old}, {"p.html": new}, "p.html", {}, [], {}, rep)
        return " ".join(rep.errors)

    def test_links_of_the_notes(self):
        self.assertEqual(self.errors(self.page([("n1", "r1"), ("n2", "r2")], [("n1", "r1", "אא"), ("n2", "r2", "בב")])), "")
        self.assertIn("leads to #n2", self.errors(self.page([("n2", "r1"), ("n1", "r2")], [("n1", "r1", "אא"), ("n2", "r2", "בב")])))
        self.assertIn("other source words", self.errors(self.page([("n1", "r1"), ("n2", "r2")], [("n1", "r1", "אא"), ("n2", "r2", "גג")])))
        self.assertIn("is now at row", self.errors(self.page([("n2", "r2"), ("n1", "r1")], [("n2", "r2", "בב"), ("n1", "r1", "אא")])))

    def test_kept_ids_of_notes_that_change_places(self):
        entry = E.note_ids({"rename": {"l3": "l2b", "n9": "n8"}, "alias": {"n3": "n1"}}, {"rename": {"n2": "n1b", "r2": "r1b"}}, ["1", "{0}", "3", "2"])
        self.assertEqual(entry, {"rename": {"l3": "l2b", "n2": "n1c", "r2": "r1c", "n4": "n1b", "r4": "r1b"}})

    def test_kept_ids_at_a_second_edit(self):
        page = lambda *n: "".join(f'<li id="n{i}">{x}</li>' for i, x in enumerate(n, 1))
        with tempfile.TemporaryDirectory() as t:
            w = Path(t)
            (w / "data").mkdir()
            was = {"rename": {"n2": "n1b", "r2": "r1b", "n3": "n2", "r3": "r2"}, "alias": {"l9": "l8"}}
            (w / "data/ids.json").write_text(json.dumps({"p.html": was}), encoding="utf-8")
            had = E.without_entry(w, "p.html")
            self.assertEqual(had, was)
            E.keep_ids(w, "p.html", page("a", "b", "c"), page("a", "b", "c"), ["1", "2", "3"], had)
            self.assertEqual(json.loads((w / "data/ids.json").read_text(encoding="utf-8")), {"p.html": was})

    def test_quotes(self):
        old = ["what should he reconcile himself to his master"]
        self.assertEqual(E.stale_quotes({"n1": "Echo: 'reconcile himself' here"}, old, "win back"), [("n1", "reconcile himself")])
        self.assertEqual(E.stale_quotes({"n1": "Echo: 'win back' here"}, old, "win back"), [])


if __name__ == "__main__":
    unittest.main()
