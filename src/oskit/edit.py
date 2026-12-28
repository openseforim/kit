"""Publish an edit of an English that is already published, with one command: the text, the notes, the sentence pairs, the
kept passage IDs, the names index, the build, and a comparison with the pages before the edit.

    py -3.13 -m oskit.edit <reader> <edit folder>                          a dry run (default): nothing in the reader changes
    py -3.13 -m oskit.edit <reader> <edit folder> --publish "<message>"    the same run, then commit and push
    py -3.13 -m oskit.edit <reader> <edit folder> --check                  only the list against the reader's files, with no build and
                                                                           no git; writes the new text to new.txt (for an editor)
        [--from REV]      the text before the edit (default origin/main); --publish needs origin/main
        [--no-wait]       with --publish: do not wait for the build on GitHub (several edits in a row: wait only after the last)
        [--same-as REV]   a test: build the reader at REV too, and name every page that differs from the result

Everything happens in clean worktrees beside the reader (<reader>-edit, and <reader>-old-edit for the pages before; only copies,
each run makes them again), so the pages can be read there after a dry run: <reader>-edit/docs/<page>. The old and the new pages
are built at the same time. To take the worktrees away: git worktree remove --force <folder>. The run stops (exit status 1) at an error, and then it cannot publish.

The edit folder has edit.json, and the list of the approved changes:

    {"page": "gate-01.html",                  the built page
     "text": "data/gate-01.en.txt",           a text file (unit = its line number), or a JSON file with "paras" (unit = the
                                              paragraph from 1; "en" and "notes" inside: Ma'agal Tov)
     "more_text": ["data/en/part-18.fn.en.txt"],   files whose ⚠ marks are counted on after those of the text (footnotes)
     "notes": "data/gate-01.notes.json",      {"1": {"he": ..., "note": ...}}
     "changes": "changes.json",               [{"unit": 5, "old": "exact words", "new": "...", "kind": "error", "why": ""}]; "old"
                                              stands one time in the unit; an entry with "approved": false is left out
     "edit_notes": [{"note": "8", "old": "ploughed", "new": "plowed"}, {"note": "3", "text": "the whole new note"}],
                                              ("he": other source words). The number is the one BEFORE the edit; in a "paras" file "3.1" = paragraph 3, note 1
     "new_notes": [{"unit": 59, "after": "crown of glory", "he": "...", "note": "..."}],
                                              "after": words of the NEW text, one time in the unit. All marks are counted again
     "other": [{"file": "data/index/entities.json", "old": "...", "new": "..."}],
                                              any other file: a new form in the names index, a corrected letter of the source
     "seg": {"align": "data/seg/part-18.align.txt", "lines": {"u3": "H1=E1 | H2=E2-3"}, "run": ["check 18", "apply 18"]},
                                              the sentence pairs of the changed rows; run: the commands of scripts/seg_align.py
     "accept": {"words of a message": "why it is right"}}      an error that was looked at becomes a remark

What it catches (the pilot of 28-Dec-2026 did this by hand, and the note links and an index name went wrong at first):
- the words of `old` that are not there, changes that overlap, marks (⚠3, {12}, [p. 5], ¦) and verse halves that changed;
- a note that still quotes the old English;
- a note whose ID, words or place in the text is another one than before, and a mark that does not lead to its own note;
- a page (names, places, citations) that has lost a link to this page, because its words changed;
- rows without sentence pairs that had them; rows that changed and are not in the list, and changes that are not on the page;
- the errors of oskit.check that were not there before.
`report.md` in the edit folder has all of it, and what a person must read: the lint, the references that came or went, the notes on
changed lines, the pairs of the changed rows. After the push it waits for the build on GitHub, as oskit.publish does.
"""
import argparse
import collections
import difflib
import html
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import check, ids, lint
from . import publish as P

Stop = P.Stop
MARKS = re.compile(r"⚠\d+|\{[^}]*\}|\[p\. ?\d+\]|¦")
REFS = re.compile(r"\[(?:cf\. )?([^\]]*(?:\d+:\d+|\d+[ab]\b|, )[^\]]*)\]")
QUOTED = re.compile(r"‘([^‘’]+(?:’\w[^‘’]*)*)’|“([^“”]+)”|\"([^\"]+)\"|(?<!\w)'([^']+(?:'\w[^']*)*)'")
WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
COMMON = set("a an and are as at be but by for from he her him his i in is it its me my not of on or our she so that the their them they "
             "this to us was we were what who will with you your".split())
LINK = re.compile(r'<a\b[^>]*\shref="([^"]+)"[^>]*>')
NOTE = re.compile(r'<li\b[^>]*\sid="([^"]+)"[^>]*>(.*?)</li>', re.S)
MARK = re.compile(r'<a class="warn[^"]*" href="#(n[^"]+)" id="(r[^"]+)"[^>]*>⚠?(\d+)</a>')
VERSION = re.compile(r"\?v=[0-9a-f]{8}")


# ------------------------------------------------------------------------------------------------------ small tools
def plain(s):
    """The text of a piece of a page."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s)).split())


def letters(s):
    """Only the letters, to compare a unit of the source file with a row of the page."""
    return "".join(re.findall(r"[^\W\d_]", re.sub(r"\{[^}]*\}|\[p\. ?\d+\]", "", s)))


def words(s):
    return [w.lower().replace("’", "'") for w in WORD.findall(s)]


def one(text, old, new, where):
    n = text.count(old)
    if n != 1:
        raise Stop(f"{where}: the words stand {n} times: {old[:80]!r}")
    return text.replace(old, new)


class File:
    """A text file that keeps its line ends (and, for JSON, its form)."""

    def __init__(self, path):
        self.path = path
        raw = path.read_bytes().decode("utf-8")
        self.nl = "\r\n" if "\r\n" in raw else "\n"
        self.text = raw.replace("\r\n", "\n")

    def json(self):
        d = json.loads(self.text)
        for indent in (1, 2, 4, None):
            if json.dumps(d, ensure_ascii=False, indent=indent) == self.text.rstrip("\n"):
                self.indent = indent
                return d
        self.indent = 1  # another form (a line by hand): the file is written again with one space
        return d

    def set_json(self, d):
        self.text = json.dumps(d, ensure_ascii=False, indent=self.indent) + ("\n" if self.text.endswith("\n") else "")

    def save(self):
        self.path.write_bytes(self.text.replace("\n", self.nl).encode("utf-8"))


# ------------------------------------------------------------------------------------------------------ the edit itself
def apply_changes(units, changes):
    """The new units; stops with the list of all faults."""
    new, bad, spans = dict(units), [], collections.defaultdict(list)
    for i, c in enumerate(changes, 1):
        u, t = c["unit"], units.get(c["unit"], "")
        n = t.count(c["old"]) if c["old"] else 0
        if n != 1:
            bad.append(f"change {i}, unit {u}: the old words stand {n} times: {c['old'][:70]!r}")
            continue
        a = t.index(c["old"])
        spans[u].append((a, a + len(c["old"]), c["new"], i))
    for u, s in spans.items():
        s.sort()
        bad += [f"changes {x[3]} and {y[3]}, unit {u}: they overlap" for x, y in zip(s, s[1:]) if y[0] < x[1]]
        t = units[u]
        for a, b, w, _ in reversed(s):
            t = t[:a] + w + t[b:]
        if MARKS.findall(units[u]) != MARKS.findall(t):
            bad.append(f"unit {u}: the marks changed: {MARKS.findall(units[u])} -> {MARKS.findall(t)}")
        if units[u].count(" / ") != t.count(" / "):
            bad.append(f"unit {u}: the number of verse halves changed")
        if "\n" in t:
            bad.append(f"unit {u}: a line end in the new words")
        new[u] = t
    if bad:
        raise Stop(f"{len(bad)} faults in the changes\n  " + "\n  ".join(bad[:25]) + ("\n  ..." if len(bad) > 25 else ""))
    return new


def change_note(note, x, where):
    if "he" in x:
        note["he"] = x["he"]
    if "text" in x:
        note["note"] = x["text"]
    elif "old" in x:
        note["note"] = one(note["note"], x["old"], x["new"], where)


def renumber(texts, notes, added):
    """Count all ⚠ marks again. ⚠{k} in the texts is the k-th new note."""
    order = []

    def f(m):
        order.append(m[1])
        return f"⚠{len(order)}"
    texts = [re.sub(r"⚠(\d+|\{\d+\})", f, t) for t in texts]
    src = {**notes, **{"{%d}" % i: {"he": x["he"], "note": x["note"]} for i, x in enumerate(added)}}
    twice = [k for k, n in collections.Counter(order).items() if n > 1]
    if twice or set(order) != set(src):
        raise Stop(f"marks and notes differ: twice {twice}, one side only {sorted(set(order) ^ set(src))}")
    return texts, {str(i): src[k] for i, k in enumerate(order, 1)}, order


def write_edit(folder, spec, changes):
    """Write the changed files into `folder`. Returns (files, {unit: (old, new)})."""
    main = File(folder / spec["text"])
    out, new_notes, edits = [main], spec.get("new_notes", []), spec.get("edit_notes", [])

    def with_marks(units):
        for i, x in enumerate(new_notes):
            u = units[x["unit"]]
            units[x["unit"]] = one(u, x["after"], x["after"] + " ⚠{%d}" % i, f"new note {i + 1}, unit {x['unit']}")
        return units

    if main.path.suffix == ".json":
        d = main.json()
        old = {i: p["en"] for i, p in enumerate(d["paras"], 1)}
        new = apply_changes(old, changes)
        marked = with_marks(dict(new))
        for i, x in enumerate(new_notes):
            p = d["paras"][x["unit"] - 1]
            notes = p.setdefault("notes", {})
            k = str(max([int(z) for z in notes] or [0]) + 1)
            marked[x["unit"]] = marked[x["unit"]].replace("⚠{%d}" % i, "⚠" + k)
            notes[k] = {"he": x["he"], "note": x["note"], **({"kind": x["kind"]} if "kind" in x else {})}
        for x in edits:
            u, k = str(x["note"]).split(".")
            change_note(d["paras"][int(u) - 1]["notes"][k], x, f"note {x['note']}")
        for i, p in enumerate(d["paras"], 1):
            p["en"] = marked[i]
        main.set_json(d)
    else:
        old = dict(enumerate(main.text.split("\n"), 1))
        new = apply_changes(old, changes)
        more = [File(folder / f) for f in spec.get("more_text", [])]
        texts = ["\n".join(with_marks(dict(new)).values())] + [f.text for f in more]
        if spec.get("notes"):
            nf = File(folder / spec["notes"])
            notes = nf.json()
            for x in edits:
                if str(x["note"]) not in notes:
                    raise Stop(f"there is no note {x['note']}")
                change_note(notes[str(x["note"])], x, f"note {x['note']}")
            texts, notes, spec["_order"] = renumber(texts, notes, new_notes)
            nf.set_json(notes)
            out.append(nf)
        elif new_notes or edits:
            raise Stop("changes of notes, but edit.json has no \"notes\" file")
        for f, t in zip([main, *more], texts):
            f.text = t
        out += more
    by_path = {f.path.resolve(): f for f in out}
    for x in spec.get("other", []):
        p = (folder / x["file"]).resolve()
        if p not in by_path:
            by_path[p] = File(p)
            out.append(by_path[p])
        by_path[p].text = one(by_path[p].text, x["old"], x["new"], x["file"])
    for f in out:
        f.save()
    return ([f.path.relative_to(folder).as_posix() for f in out],
            {u: (old[u], new[u]) for u in old if old[u] != new[u]})


def write_pairs(folder, spec, rep):
    """The sentence pairs of the changed rows. Returns the files."""
    s = spec.get("seg")
    if not s:
        return []
    f = File(folder / s["align"])
    seg = folder / (s["align"].removesuffix(".align.txt") + ".seg.json")
    before = set(json.loads(seg.read_text(encoding="utf-8"))["rows"]) if seg.exists() else set()
    todo, out = dict(s.get("lines", {})), []
    for line in f.text.split("\n"):
        rid = line.split(":", 1)[0].strip()
        out.append(f"{rid}: {todo.pop(rid)}" if rid in todo else line)
    tail = [f"{k}: {v}" for k, v in todo.items()]
    while out and not out[-1].strip():
        out.pop()
    f.text = "\n".join(out + tail) + "\n"
    f.save()
    for cmd in s["run"]:
        r = subprocess.run([sys.executable, "scripts/seg_align.py", *cmd.split()], cwd=folder, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=600)
        said = (r.stdout + r.stderr).strip()
        rep.look += [f"seg_align {cmd}: {x.strip()}" for x in said.splitlines() if "changed since" in x or "not used" in x]
        if r.returncode or re.search(r"^\s*(?:ERROR|missing):", said, re.M):
            raise Stop(f"the sentence pairs do not fit the new English (seg_align.py {cmd}); give the lines of these rows in "
                       f"\"seg\": \"lines\" (seg_align.py dump shows the pieces, in {folder}):\n" + "\n".join(said.splitlines()[-25:]))
    after = set(json.loads(seg.read_text(encoding="utf-8"))["rows"])
    rep.errors += [f"row {x} has lost its sentence pairs" for x in sorted(before - after)]
    return [p.relative_to(folder).as_posix() for p in (f.path, seg, seg.with_name(seg.name.replace(".seg.", ".refine."))) if p.exists()]


# ------------------------------------------------------------------------------------------------------ the pages
def snapshot(pages):
    """{name: text} of the built pages, without the version stamps."""
    return {p.name: VERSION.sub("", p.read_text(encoding="utf-8")) for p in sorted(Path(pages).glob("*.html"))}


def body(text):
    return text.split("<!--os:foot-->")[0]


def rows(text):
    """{id: (source text, English text, HTML)} of the rows and notes of a page."""
    text, out = body(text), {}
    hits = list(ids.HAS_ID.finditer(text))
    for m, nxt in zip(hits, hits[1:] + [None]):
        part = text[m.end():nxt.start() if nxt else len(text)]
        if m[1] == "li":
            part = part.split("</li>")[0]
        en = " ".join(x[0] for x in ids.EN.finditer(part)) if m[1] != "li" else part
        src = plain(ids.EN.sub(" ", part)) if m[1] != "li" else plain(" ".join(re.findall(r'(?s)<span lang="he"[^>]*>.*?</span>', part)))
        out.setdefault(m[2], (src, plain(en), part))
    return out


def links_to(pages, page):
    """{(other page, words of the entry, target id): number} of the links from the other pages to `page`."""
    out = collections.Counter()
    for name, text in pages.items():
        if name == page:
            continue
        text = body(text)
        starts = [m.start() for m in re.finditer(r"<(?:li|tr|section|h\d)\b", text)]
        k = 0
        for m in LINK.finditer(text):
            href = html.unescape(m[1]).rsplit("/", 1)[-1]
            if not href.startswith(page + "#"):
                continue
            while k + 1 < len(starts) and starts[k + 1] < m.start():
                k += 1
            entry = plain(text[starts[k]:starts[k] + 400])[:60] if starts else ""
            out[name, entry, href.split("#", 1)[1]] += 1
    return out


def old_words(old_units, new_text):
    """A test: does this phrase stand in the old English of a changed unit, and no more in the new text?"""
    old = [" " + " ".join(words(t)) + " " for t in old_units]
    new = " " + " ".join(words(new_text)) + " "

    def gone(ws):
        s = " " + " ".join(ws) + " "
        return any(s in t for t in old) and s not in new
    return gone


def stale_quotes(notes, old_units, new_text):
    """[(note id, words)]: what a note quotes from the old English. Quoted words of any length, else three words in a row."""
    gone, out = old_words(old_units, new_text), []
    for k, t in notes.items():
        found = []
        for m in QUOTED.finditer(t):
            ws = words(next(g for g in m.groups() if g))
            if ws and set(ws) - COMMON and gone(ws):
                found.append(" ".join(ws))
        ws = words(t)
        for i in range(len(ws) - 2):
            w = ws[i:i + 3]
            if len(set(w) - COMMON) >= 2 and gone(w) and not any(" ".join(w) in x for x in found):
                found.append(" ".join(w))
        out += [(k, w) for w in dict.fromkeys(found)]
    return out


class Report:
    def __init__(self):
        self.errors, self.look, self.facts, self.accepted, self.pairs = [], [], [], [], []

    def settle(self, accept):
        """An error that edit.json accepts becomes a remark."""
        rest = []
        for x in self.errors:
            why = next((v for k, v in accept.items() if k in x), None)
            if why:
                self.accepted.append(f"{x} — accepted: {why}")
            else:
                rest.append(x)
        self.errors = rest

    def text(self, title):
        out = [f"# {title}", "", "**" + (f"{len(self.errors)} errors: this edit cannot be published" if self.errors else "No errors") + "**", ""]
        for name, xs in (("Errors", self.errors), ("Accepted", self.accepted), ("To read", self.look), ("Facts", self.facts),
                         ("Sentence pairs of the changed rows: read them", self.pairs)):
            if xs:
                out += [f"## {name}", ""] + [f"- {x}" for x in xs] + [""]
        return "\n".join(out)


def compare(old, new, page, units, changes, spec, rep):
    """The pages before and after the edit. The old pages have their kept IDs, the new ones too."""
    if page not in old or page not in new:
        raise Stop(f"the build did not make {page}")
    a, b = rows(old[page]), rows(new[page])
    lost, moved = ids.compare(ids.marks(old[page]), ids.marks(new[page]),
                              set(re.findall(r'<span id="([^"]+)"></span>', new[page])))
    rep.errors += [f"ID {k} is gone" for k in lost] + [f"ID {k} stands at another passage ({w})" for k, w in moved]
    # the rows
    text_a, text_b = ({k: v for k, v in x.items() if not re.match(r"n\d", k)} for x in (a, b))
    source = {k for k in text_a if k in text_b and text_a[k][0] != text_b[k][0]}
    if source and not spec.get("other"):
        rep.errors += [f"row {k}: the source text changed" for k in sorted(source)]
    changed = [k for k in text_b if k in text_a and letters(text_a[k][1]) != letters(text_b[k][1])]
    news = [letters(c["new"]) for c in changes]
    olds = [letters(c["old"]) for c in changes]
    for k in changed:
        if not any((n and n in letters(text_b[k][1])) or (o and o in letters(text_a[k][1])) for n, o in zip(news, olds)):
            rep.errors.append(f"row {k} changed, but no change of the list belongs to it")
    everything = "\n".join(letters(v[1]) for v in text_b.values())
    rep.errors += [f"the new words are not on the page: unit {c['unit']}, {c['new'][:60]!r}" for c, n in zip(changes, news) if n not in everything]
    # the notes: each mark leads to its own note, and each old note keeps its ID, its words and its place
    call = [{}, {}]
    for side, x in ((0, text_a), (1, text_b)):
        for k, v in x.items():
            for n, r, num in MARK.findall(v[2]):
                call[side][n] = (k, r, num)
    listed = {}
    for n, li in NOTE.findall(body(new[page])):
        m = re.match(r'\s*<a href="#(r[^"]+)">⚠?(\d+)</a>', li)
        if m:
            listed[n] = (m[1], m[2])
    for n, (k, r, num) in call[1].items():
        if listed.get(n) != (r, num):
            rep.errors.append(f"the mark {num} in row {k} leads to #{n}, but that note is {listed.get(n)}")
    rep.errors += [f"note {n} has no mark in the text" for n in listed if n not in call[1]]
    old_nums, nums = ([int(v[2]) for v in c.values()] for c in call)
    if nums != sorted(nums) and old_nums == sorted(old_nums):
        rep.errors.append(f"the numbers of the marks are not in order: {nums}")
    new_he = {plain(html.escape(x["he"])) for x in spec.get("edit_notes", []) if "he" in x}
    for n in call[0]:
        if n not in call[1]:
            rep.errors.append(f"note {n} is gone from the text")
            continue
        if call[0][n][0] != call[1][n][0]:
            rep.errors.append(f"note {n} was at row {call[0][n][0]} and is now at row {call[1][n][0]}")
        if n in a and n in b and a[n][0] != b[n][0] and b[n][0] not in new_he:
            rep.errors.append(f"note {n} has other source words now: {a[n][0]!r} -> {b[n][0]!r}")
    # the notes that quote the old English
    notes = {k: v[1] for k, v in b.items() if re.match(r"n\d", k)}
    new_text = " \n ".join(v[1] for v in text_b.values())
    for k, w in stale_quotes(notes, [o for o, _ in units.values()], new_text):
        rep.errors.append(f"note {k} still has the old English: {w!r}")
    for n, (k, r, num) in call[1].items():
        if k in changed:
            rep.look.append(f"note {num} (#{n}) is on a changed line: {notes.get(n, '')[:230]}")
    # the other pages
    gone = links_to(old, page) - links_to(new, page)
    for (name, entry, target), _ in sorted(gone.items()):
        rep.errors.append(f"{name}: the entry {entry!r} has lost its link to {page}#{target}")
    more = links_to(new, page) - links_to(old, page)
    rep.look += [f"{name}: new link of {entry!r} to #{target}" for (name, entry, target), _ in sorted(more.items())]
    rep.errors += [f"the page {n} is gone" for n in old if n not in new]
    others = [n for n in new if n != page and body(new[n]) != body(old.get(n, ""))]
    pointers = {n for n, _, _ in list(gone) + list(more)}
    for n in others:
        if n in pointers:
            continue
        diff = [x for x in difflib.unified_diff(body(old.get(n, "")).split("\n"), body(new[n]).split("\n"), lineterm="", n=0) if x[:1] in "+-"][2:]
        rep.look.append(f"another page changed: {n} ({len(diff)} lines), for example {plain(diff[-1])[:140] if diff else ''}")
    # the links of the page itself, and its pairs
    la, lb = (collections.Counter(x for x in LINK.findall(body(p[page])) if not x.startswith("#")) for p in (old, new))
    rep.look += [f"a link of the page is gone: {x}" for x in (la - lb)]
    for k in changed:
        p = [re.findall(r'<span class="s" data-s="(\d+)">(.*?)</span>(?=\s*(?:<span class="s"|</p>))', h, re.S)
             for h in re.split(r'(?=<p class="he")', text_b[k][2], maxsplit=1)]
        if len(p) == 2 and p[0]:
            he = dict(p[1])
            rep.pairs += [f"{k}.{i}: {plain(t)[:110]} = {plain(he.get(i, '—'))[:90]}" for i, t in p[0]]
    rep.facts += [f"{len(changes)} changes in {len(units)} units; {len(changed)} rows of the page changed, {len(text_b)} rows in all",
                  f"{len(call[0])} notes before, {len(call[1])} now", f"{len(others)} other pages changed"]


def words_to_read(files, folder, units, spec, rep):
    """The lint of the changed units and the notes, and the references that came or went."""
    text = "\n".join(n for _, n in units.values())
    if spec.get("notes"):
        text += "\n" + "\n".join(v["note"] for v in json.loads((folder / spec["notes"]).read_text(encoding="utf-8")).values())
    for f in (lint.check_terms, lint.check_calques, lint.check_spelling, lint.check_thus_far, lint.check_years):
        rep.look += [f"[{x.rule}] {x.msg} | {x.context}" for x in f(text, "changed text")]
    for u, (o, n) in units.items():
        x, y = REFS.findall(o), REFS.findall(n)
        if x != y:
            rep.look.append(f"unit {u}: references {x} -> {y}")


# ------------------------------------------------------------------------------------------------------ the run
def clean(reader, w, rev):
    """The worktree of the edits at `rev`. It holds only copies, so it is made again each time."""
    if w.resolve() == reader.resolve() or not w.name.endswith("-edit"):
        raise Stop(f"{w} is not a folder for edits")
    if w.exists():
        top = P.git(w, "rev-parse", "--show-toplevel", ok=True)
        if not top or Path(top.strip()).resolve() != w.resolve():
            raise Stop(f"{w} is there, but is not a worktree: look at it")
        P.git(w, "reset", "-q", "--hard")
        P.git(w, "clean", "-fdq")
        P.git(w, "checkout", "-q", "--detach", rev)
    else:
        P.git(reader, "worktree", "add", "-q", "--detach", str(w), rev)


def build(w, s, name):
    pages, start = w / s["pages"], time.time()
    P.git(w, "clean", "-fdXq", "--", s["pages"])
    P.run(P.command(s["build"]), w, timeout=3600)
    print(f"{name}: built in {time.time() - start:.0f} s", flush=True)
    return snapshot(pages)


def faults(w, s):
    return set(check.check_pages(s["slug"], w / s["pages"], strict=s["strict"], allow=s["allow"])[0])


def note_ids(entry, was, order):
    """The kept IDs of the notes, when the order of the marks is known: order[i] = the old number of note i + 1, or {k} for a new
    note. ids.make_map finds them by their words, and that fails when old notes change their places."""
    ren = {k: v for k, v in entry.get("rename", {}).items() if not re.fullmatch(r"[nr]\d+", k)}
    old = {k: was.get("rename", {}).get("n" + k, "n" + k) for k in order if k.isdigit()}
    used, last = set(old.values()), "n0"
    for i, k in enumerate(order, 1):
        if k in old:
            last = old[k]
        else:
            base = re.match(r"n\d+", last)[0]
            last = next(base + c for c in "bcdefghijklmnopqrstuvwxyz" if base + c not in used)
            used.add(last)
        if last != f"n{i}":
            ren[f"n{i}"], ren[f"r{i}"] = last, "r" + last[1:]
    alias = {k: v for k, v in entry.get("alias", {}).items() if k not in used and "n" + k[1:] not in used}  # those notes are still there
    return {**({"rename": ren} if ren else {}), **({"alias": alias} if alias else {})}


def keep_ids(w, page, old_page, new_page, order=None, was=None):
    """Write the entry of the page in data/ids.json. `new_page` is built without that entry, `was` is the entry that was taken out for
    that build. True if the file changed."""
    f = w / "data/ids.json"
    before = f.read_text(encoding="utf-8") if f.exists() else ""
    d = json.loads(before) if before else {}
    was = d.pop(page, None) or was or {}
    entry = ids.make_map(ids.marks(old_page), ids.marks(new_page))
    if order and set(re.findall(r'<li id="n(\d+)">', new_page)) == {str(i) for i in range(1, len(order) + 1)}:
        entry = note_ids(entry, was, order)
    alias = {**was.get("alias", {}), **entry.get("alias", {})}  # a passage that was joined earlier keeps its old address
    if alias:
        entry["alias"] = alias
    if entry:
        d[page] = entry
    if not d and not before:
        return False
    text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
    if json.loads(text) == json.loads(before or "{}"):
        f.write_text(before, encoding="utf-8", newline="\n")
        return False
    f.write_text(text, encoding="utf-8", newline="\n")
    return True


def without_entry(w, page):
    """Take the entry of the page out of data/ids.json. Returns the entry, or None."""
    f = w / "data/ids.json"
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        was = d.pop(page, None)
        if was is not None:
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            return was
    return None


def check_list(reader, folder):
    """The list against the text in the reader's folder, in memory; new.txt = the new text, to read alone."""
    spec = json.loads((folder / "edit.json").read_text(encoding="utf-8"))
    changes = [c for c in json.loads((folder / spec.get("changes", "changes.json")).read_text(encoding="utf-8")) if c.get("approved") is not False]
    f = File(reader / spec["text"])
    if f.path.suffix == ".json":
        old = {i: p["en"] for i, p in enumerate(f.json()["paras"], 1)}
    else:
        old = dict(enumerate(f.text.split("\n"), 1))
    new = apply_changes(old, changes)
    for i, x in enumerate(spec.get("new_notes", []), 1):
        one(new[x["unit"]], x["after"], "", f"new note {i}, unit {x['unit']}")
    (folder / "new.txt").write_text("\n".join(f"[{u}] {t}" if t else "" for u, t in new.items()), encoding="utf-8")
    print(f"{len(changes)} changes {dict(collections.Counter(c.get('kind', '') for c in changes))}\nOK")
    return 0


def differences(a, b):
    """The pages of two builds that differ, with their first changed lines."""
    out = []
    for n in sorted(set(a) | set(b)):
        if a.get(n) != b.get(n):
            d = [x for x in difflib.unified_diff(b.get(n, "").split("\n"), a.get(n, "").split("\n"), lineterm="", n=0) if x[:1] in "+-"][2:]
            out.append((n, d))
    return out


def edit(reader, folder, base="origin/main", message=None, same_as=None, config=None, wait=True):
    reader, folder = Path(reader).resolve(), Path(folder).resolve()
    s = P.settings(reader, config)
    spec = json.loads((folder / "edit.json").read_text(encoding="utf-8"))
    unknown = set(spec) - {"page", "text", "more_text", "notes", "changes", "edit_notes", "new_notes", "other", "seg", "accept"}
    if unknown:
        raise Stop(f"edit.json: unknown keys {sorted(unknown)}")
    changes = json.loads((folder / spec.get("changes", "changes.json")).read_text(encoding="utf-8"))
    out = [c for c in changes if c.get("approved") is False]
    changes = [c for c in changes if c.get("approved") is not False]
    page, w, rep = spec["page"], reader.parent / f"{reader.name}-edit", Report()
    for i in (1, 2, 3):  # GitHub sometimes gives no answer once
        if P.git(reader, "fetch", "-q", "origin", ok=i < 3) is not None:
            break
        time.sleep(5)
    if message is not None and base != "origin/main":
        raise Stop("--publish starts from origin/main; leave --from out")
    if same_as and message is not None:
        raise Stop("--same-as is for a dry run")
    clean(reader, w, base)
    start = P.git(w, "rev-parse", "HEAD").strip()
    print(f"{len(changes)} changes ({len(out)} not approved, left out), from {start[:9]}, in {w}", flush=True)

    # the faults of the list first: they need no build
    files, units = write_edit(w, spec, changes)
    files += write_pairs(w, spec, rep)
    had = without_entry(w, page)
    w_old, w_same = (reader.parent / f"{reader.name}-{x}-edit" for x in ("old", "same"))
    clean(reader, w_old, start)
    jobs = [(w_old, "before"), (w, "after")]
    if same_as:
        clean(reader, w_same, same_as)
        jobs.append((w_same, same_as))
    with ThreadPoolExecutor(len(jobs)) as ex:
        old, new, *other = ex.map(lambda j: build(j[0], s, j[1]), jobs)
    known = faults(w_old, s)
    if page not in new:
        raise Stop(f"the build did not make {page}")
    if keep_ids(w, page, old[page], new[page], spec.pop("_order", None), had):
        files.append("data/ids.json")
    if had is not None or "data/ids.json" in files:
        new = build(w, s, "after, with the kept IDs")
    rep.errors += [f"check: {x}" for x in sorted(faults(w, s) - known)]
    compare(old, new, page, units, changes, spec, rep)
    words_to_read(files, w, units, spec, rep)
    touched = P.lines(P.git(w, "diff", "--name-only", "HEAD")) + P.lines(P.git(w, "ls-files", "--others", "--exclude-standard"))
    go = [f for f in dict.fromkeys(files) if f in touched]
    rep.look += [f"the build also changed {f}: it is left out" for f in touched if f not in go]
    rep.facts.append("files: " + ", ".join(go))
    rep.settle(spec.get("accept", {}))
    (folder / "report.md").write_text(rep.text(f"{reader.name}, {page}: the edit against {start[:9]}"), encoding="utf-8")
    for x in rep.errors:
        print("ERROR: " + x)
    print("; ".join(rep.facts) + f"\n{len(rep.errors)} errors, {len(rep.accepted)} accepted, {len(rep.look)} things to read: {folder / 'report.md'}")
    print(f"the page: {w / s['pages'] / page}")

    if other:
        d = differences(new, other[0])
        print(f"compared with {same_as}: " + (f"{len(d)} pages differ" if d else f"all {len(new)} pages are the same"))
        for n, x in d:
            print(f"  {n}: {len(x)} lines\n    " + "\n    ".join(y[:300] for y in x[:12]))
    if rep.errors:
        return 1
    if message is None:
        print("DRY RUN: nothing is published. The same command with --publish \"<message>\" publishes it.")
        return 0

    if not message.strip():
        raise Stop("the commit message is empty")
    mine = [f for f in go if P.git(reader, "status", "--porcelain", "--", f).strip()]
    if mine:
        raise Stop(f"these files have changes of their own in {reader}: {', '.join(mine)}")
    P.git(w, "add", "--", *go)
    P.git(w, "commit", "-q", "-m", message.strip() + (f"\n\n{s['trailer'].strip()}" if s["trailer"] else ""))
    P.git(w, "reset", "-q", "--hard")
    head = P.push(reader, w, s)
    P.sync(reader, w, go)
    differ = [f for f in go if not P.same(reader / f, w / f)]  # after the merge: the edit was never in the reader's own files before
    if differ:
        print("changed since the start, left as they are: " + " ".join(differ))
    if not wait:
        print("pushed; not waiting for the build on GitHub")
        return 0
    if s["repo"]:
        P.follow(reader, head, s)
    print("published")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m oskit.edit", description=__doc__.split("\n\n")[0])
    ap.add_argument("reader")
    ap.add_argument("folder", help="the edit folder, with edit.json")
    ap.add_argument("--from", dest="base", default="origin/main", metavar="REV")
    ap.add_argument("--check", action="store_true", help="only check the list, with no build; writes new.txt")
    ap.add_argument("--same-as", metavar="REV")
    ap.add_argument("--publish", metavar="MESSAGE", help="commit and push after a run without errors")
    ap.add_argument("--no-wait", action="store_true", help="with --publish: do not wait for the build on GitHub (several edits in a row: wait only after the last)")
    ap.add_argument("--config", help="the file with PUBLISH (default: scripts/config.py of the reader)")
    a = ap.parse_args(argv)
    try:
        if a.check:
            return check_list(Path(a.reader).resolve(), Path(a.folder).resolve())
        return edit(a.reader, a.folder, a.base, a.publish, a.same_as, a.config, not a.no_wait)
    except (Stop, subprocess.TimeoutExpired) as ex:
        print(f"STOP: {ex}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
