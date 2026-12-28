"""Tests of oskit.ids: the lasting ID of a passage."""
import re
import unittest

from oskit import ids

HE = ["אבגד הוזח טיכל מנסע", "פצקר שתאב גדהו זחטי", "כלמנ סעפצ קרשת אבגד", "הוזח טיכל מנסע פצקר", "שתאב גדהו זחטי כלמנ"]


def page(texts, notes=()):
    rows = "".join(f'<div class="row" id="u{i}" data-label="row {i}"><a class="ln" href="#u{i}">{i}</a><p class="en">English {i} <a class="warn" href="#n1" id="r1">⚠1</a></p>'
                   f'<p class="he" lang="he" dir="rtl">{t}</p></div>' for i, t in enumerate(texts, 1))
    return rows + "".join(f'<li id="n{i}"><a href="#r{i}">⚠{i}</a> {t}</li>' for i, t in enumerate(notes, 1))


class IdsTest(unittest.TestCase):
    def test_same_page(self):
        a = ids.marks(page(HE))
        self.assertEqual(ids.compare(a, ids.marks(page(HE).replace("English", "Other words"))), ([], []))
        self.assertEqual(ids.make_map(a, a), {})

    def test_split_is_found_and_put_right(self):
        old = page(HE)
        new = page(HE[:2] + ["חדש לגמרי בתוך הספר הזה"] + HE[2:])
        lost, moved = ids.compare(ids.marks(old), ids.marks(new))
        self.assertEqual((lost, moved), ([], [("u3", "u4"), ("u4", "u5"), ("u5", "u6")]))
        entry = ids.make_map(ids.marks(old), ids.marks(new))
        self.assertEqual(entry, {"rename": {"u3": "u2b", "u4": "u3", "u5": "u4", "u6": "u5"}})
        done = ids.keep(new, "part-01.html", {"part-01.html": entry})
        self.assertEqual(ids.compare(ids.marks(old), ids.marks(done)), ([], []))
        self.assertIn('id="u2b"', done)
        self.assertIn('href="#u2b">2b</a>', done)
        self.assertEqual(ids.keep(done, "part-01.html", {"part-01.html": entry}), done)       # the second pass changes nothing
        other = ids.keep('<a href="part-01.html#u4">x</a> <a href="part-02.html#u4">y</a>', "part-02.html", {"part-01.html": entry})
        self.assertIn('part-01.html#u3"', other)
        self.assertIn('part-02.html#u4"', other)

    def test_joined_passage_leaves_an_alias(self):
        old, new = page(HE), page([HE[0] + " " + HE[1]] + HE[2:])
        entry = ids.make_map(ids.marks(old), ids.marks(new))
        self.assertEqual(entry["alias"], {"u2": "u1"})
        done = ids.keep(new, "p.html", {"p.html": entry})
        self.assertIn('<span id="u2"></span>', done)
        self.assertEqual(ids.compare(ids.marks(old), ids.marks(done), {"u2"})[0], [])

    def test_lost(self):
        self.assertEqual(ids.compare(ids.marks(page(HE)), ids.marks(page(HE[:4])))[0], ["u5"])

    def test_new_note(self):
        n = ["הערה ראשונה על המלה הזאת", "הערה שניה על דבר אחר לגמרי", "הערה שלישית ואחרונה כאן"]
        entry = ids.make_map(ids.marks(page(HE, n)), ids.marks(page(HE, [n[0], "הערה חדשה שנוספה עכשיו כאן"] + n[1:])))
        self.assertEqual(entry["rename"], {"n2": "n1b", "n3": "n2", "n4": "n3", "r2": "r1b", "r3": "r2", "r4": "r3"})

    def test_new_note_before_a_reworded_one(self):
        old = {"n1": "אחד שנים שלשה ארבעה", "n2": "כל לב הומה אל בין צמא קשה להבין", "n3": "סוף הדברים והכל נשמע"}
        new = {"n1": old["n1"], "n2": "שני פעלים באותה מלה ממש", "n3": "כל לב הומה אל בין צמא הבינה", "n4": old["n3"]}
        self.assertEqual({k: v for k, v in ids.make_map(old, new)["rename"].items() if k[0] == "n"}, {"n2": "n1b", "n3": "n2", "n4": "n3"})

    def test_a_passage_that_gets_its_first_id(self):
        row = '<tr{}><td class="en">x</td><td lang="syr">{}</td></tr>'
        old = ids.marks(row.format(' id="s1"', HE[0]) + row.format(' id="s2"', "") + row.format("", HE[1]))
        self.assertEqual(ids.compare(old, ids.marks(row.format(' id="s1"', HE[0]) + row.format(' id="s2"', "") + row.format(' id="n1"', HE[1]))), ([], []))
        moved = ids.marks(row.format(' id="s1"', HE[0]) + row.format(' id="s2"', HE[2]) + row.format(' id="n1"', HE[1]))
        self.assertEqual(ids.compare(old, moved), ([], [("s2", "n1")]))      # s2 has another text now: a real move

    def test_fill(self):
        lew = ('<div class="row" id="s182"><div class="cell de"><h3>x</h3></div></div><div class="row"><div class="cell de">a</div></div>'
               '<div class="row"><div class="cell de">b</div></div><div class="row note"><div class="cell de" id="de-n2">c</div></div>')
        out = ids.fill(lew, "lewysohn")
        for x in ('id="s182-1"', 'id="s182-2"', '<div class="row note" id="n2">'):
            self.assertIn(x, out)
        self.assertEqual(ids.fill(out.replace('id="s182-', 'id="s182-'), "bochart"), out)
        bar = '<tr><td class="en">x</td><th scope="row" class="n">7</th></tr>'
        self.assertIn('<tr id="s7">', ids.fill(bar, "barhebraeus"))
        two = bar + bar.replace('>7</th>', '>note</th>') + bar.replace('>7</th>', '>8</th>') + bar.replace('>7</th>', '>note</th>')
        got = ids.fill(two, "barhebraeus")
        self.assertEqual(re.findall(r'<tr id="(\w+)">', got), ["s7", "n1", "s8", "n2"])
        self.assertEqual(ids.fill(got, "barhebraeus"), got)
        self.assertEqual(ids.fill(ids.fill(bar, "barhebraeus"), "barhebraeus"), ids.fill(bar, "barhebraeus"))
        self.assertEqual(ids.fill(lew, "weiss"), lew)


if __name__ == "__main__":
    unittest.main()
