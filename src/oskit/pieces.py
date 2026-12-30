"""A long work translated by many agents: cut a section into pieces, check a piece, merge the pieces and their
corrections into the finished entry (made from the workflow of Löw's *Flora der Juden*, December 2026).

The reader writes a small script, scripts/pieces.py, that says where the source text is, and starts the commands:

    from pathlib import Path
    from oskit.pieces import Work

    def source(key):                    # key: a string, "87"; what it means is the reader's own business
        return {"main": [{"type": "heading", "page": 80, "text": "..."}, {"type": "body", "page": 80, "text": "..."}],
                "notes": [{"page": 80, "marker": "^{1})", "text": "..."}],      # may be left out
                "meta": {"title": "..."}}                                       # and any other key: copied to the entry

    WORK = Work(Path(__file__).resolve().parents[1], source, SRC="de")
    if __name__ == "__main__":
        raise SystemExit(WORK.main())

Text: [p. 81] is a page mark, ^{1}) or *) or †) a footnote mark, [?] a reading that is not certain, <i> <b> <small> ...
inline tags. A dictionary gives each paragraph of an entry the same "id" ({"type": "entry", "id": "k0012", ...}): a cut
then falls only between two entries, and the id goes to the finished files. source() gives the text as it is; it never
applies the corrections.

A section is named KEY or KEY@a-b (its paragraphs a to b, with their notes: a part of a long section), with its slug:
87@105-150:punicaceae-2. `split` records the key of a slug in data/pieces/sections.json; later the slug is enough.

    py -3.13 scripts/pieces.py plan   KEY[:SLUG] ... [--words 2800]     dry run: words, notes, [?], marks, proposed cuts
    py -3.13 scripts/pieces.py marks  KEY|SLUG ... [--list]             the footnote marks against the notes, by page
    py -3.13 scripts/pieces.py split  KEY:SLUG [--cuts 60,115 | --auto] write data/pieces/<slug>.<k>.json
    py -3.13 scripts/pieces.py check  SLUG.k | SLUG ... [--quiet]       one piece, or a finished entry
    py -3.13 scripts/pieces.py merge  SLUG ... [--dry] [--replace]      pieces -> data/entries/<slug>/<src>.json, en.json
    py -3.13 scripts/pieces.py notes  SLUG FILE [--test]                add translator's notes to a finished entry
    py -3.13 scripts/pieces.py status                                   rows filled, open places, what is merged

A piece is a list of rows {"para": 3, "type": "body", "de": "...", "en": ""} (footnotes: "note": 3). A translator fills "en"
and may join two rows or cut one, but never changes the source. Beside the piece:
  <slug>.<k>.doubts.json   [{"page", "para": 3 or "note 2", "reading", "reason", "fix": "old -> new", "fix_en": "old -> new",
                           "seen": "scan" or "sense"}]. `fix` corrects the source, `fix_en` the English of the same paragraph. The
                           left side must stand there exactly one time ("all": true: at every place). Several: "a -> b; c -> d",
                           or a list of pairs [["a", "b"], ...]. "entry": "k0012" may stand in place of "para" in a dictionary.
                           "drop_note": 3 takes out a false footnote, "drop_para": 157 the last paragraph of the section.
  <slug>.<k>.tn.json       translator's notes [{"id": "1a", "text": "..."}]; the call {tn:1a} stands in the English.

`merge` works every section that is named, writes nothing for a section with a problem, and ends with status 1 if there was
one. The corrections of the source go to data/corrections.json (the list of a section is written anew). It does not write
over an English entry that was changed by hand after the last merge, unless --replace is given.
data/setup-fixes.json has the repairs made before the split (wrong footnote marks): {"87": [{"para", "from", "to", "why"}]}.
"""
import argparse
import copy
import hashlib
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

VOID = {"br", "img", "hr", "wbr"}
HEBREW = re.compile(r"[\u05d0-\u05ea\ufb1d-\ufb4f][\u0591-\u05ea\ufb1d-\ufb4f]*")
TN = re.compile(r"\{tn:(\w+)\}")
SUBSUP = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹", "01234567890123456789")
ROMAN = re.compile(r"\b(?=[IVXLC])(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})\b")
SPEC = re.compile(r"(.+?)(?:@(\d+)-(\d+))?$")
# a full stop after one of these (or after one letter or a number) does not end a sentence
ABBR = {"de": set("""bzw usw vgl Vgl sog ed Ed eds Dr Prof Bd Bde Nr nr Anm Einl Komm Kap Abt Aufl Hrsg hrsg Jh Jahrh Chr geb
gest resp dgl pl sg sv St hebr aram arab syr gr griech lat pers ass akk bibl talm jer babyl Cod cod Enc""".split()),
        "en": {"p", "pp", "cf", "ch", "vol", "vols", "ed", "eds", "etc", "ibid", "no", "nos", "col", "fol", "St", "Dr", "Mr"}}


# --- small helpers ---------------------------------------------------------------------------------------------------
def visible(s):
    return re.sub(r"<[^>]+>", "", s)


def squeeze(s):
    return re.sub(r"\s+", "", s)


def balanced(s):
    names = set(re.findall(r"</?([a-zA-Z][a-zA-Z0-9]*)", s)) - VOID
    return all(len(re.findall(rf"<{n}(?=[\s>])", s)) == s.count(f"</{n}>") for n in names)


def in_tag(s):
    """Does the text end inside a tag or a {call}?"""
    return s.rfind("<") > s.rfind(">") or s.rfind("{") > s.rfind("}")


def letters(n):
    """1 -> a, 26 -> z, 27 -> aa"""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


def _roman(m):
    if not m.group(0):
        return ""
    ds = [{"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[c] for c in m.group(0)]
    return " %d " % sum(-d if i + 1 < len(ds) and d < ds[i + 1] else d for i, d in enumerate(ds))


def load(path, default):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, text):
    """Write the file as a whole: a stop in the middle leaves the old file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    for wait in (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, None):      # on Windows another program can hold the file for a moment
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def dump_rows(rows, path):
    save(path, "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")


def stamp_of(entry):
    return hashlib.sha1(json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def fix_pairs(fix):
    """'a -> b; c -> d' or [["a", "b"], ...] -> [(a, b), ...]; a part that cannot be read stays a tuple of another length."""
    if not fix:
        return []
    if isinstance(fix, list):
        return [tuple(p) if isinstance(p, (list, tuple)) else (p,) for p in fix]
    parts = [fix] if fix.count(" -> ") == 1 else re.split(r";\s+(?=[^;]* -> )", fix)
    return [tuple(x.strip() for x in part.split(" -> ")) for part in parts]


def natural(key):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", key) if x]


def label(r):
    return f"para {r['para']}" if "para" in r else f"note {r['note']}"


class Problem(Exception):
    """A fault of the data that stops the work on one section (the others go on)."""


class Work:
    """The pieces of one reader. A setting is changed by a keyword of the constructor or in a subclass."""
    SRC = "de"                                       # the key of the source language in the rows, and its file name
    PIECES, ENTRIES = "data/pieces", "data/entries"  # folders, from the root of the reader
    CORRECTIONS = "data/corrections.json"
    SETUP = "data/setup-fixes.json"
    PAGE = re.compile(r"\[p\.\s*([^\]\s]+)\]")       # a page mark; group 1 is the page
    MARK = re.compile(r"(?:\*{1,3}|†{1,2}|\^\{\d{1,3}\})\)")  # a footnote mark
    KEPT = HEBREW                                    # words that stand on both sides (a warning); None: no such check
    ABBR = frozenset()                               # more abbreviations of the source (with no full stop)
    SENTENCES = True                                 # False: one row for each paragraph (short dictionary entries)
    WORDS, CHAPTER = 2800, 5000                      # words of a piece, and the most for one page of the site
    HEADING = 450                                    # a cut may move by this number of words to fall at a heading
    EN_META = {}                                     # added to "meta" of en.json (the translator, for example)
    EN_EXTRA = {}                                    # more keys of en.json

    def __init__(self, root, source=None, **settings):
        self.root = Path(root)
        for k, v in settings.items():
            if k != "clean" and (not k.isupper() or not hasattr(type(self), k)):
                raise TypeError(f"oskit.pieces has no setting {k!r}")
            setattr(self, k, v)
        if source:
            self.source = source
        self.pieces, self.entries = self.root / self.PIECES, self.root / self.ENTRIES
        self.registry = self.pieces / "sections.json"
        self.stamps = self.pieces / "merged.json"
        self._cache = {}

    # --- what a reader can give itself
    def source(self, key):
        raise NotImplementedError("give Work() a function source(key)")

    def clean(self, text):
        """A repair of the letters that holds for the source, the rows and the fixes alike (default: none)."""
        return text

    # --- the source text
    def raw(self, key):
        """The section before the corrections: source(), clean(), the set-up fixes, and the part a-b of KEY@a-b."""
        if key not in self._cache:
            base, lo, hi = SPEC.fullmatch(key).groups()
            try:
                data = copy.deepcopy(self.source(base))
            except (KeyError, IndexError, StopIteration) as ex:
                raise Problem(f"source({base!r}) failed: {type(ex).__name__} {ex}") from ex
            data.setdefault("notes", [])
            for b in data["main"] + data["notes"]:
                b["text"] = self.clean(b["text"]).strip()
                b.setdefault("page", None)
            for b in data["main"]:
                b.setdefault("type", "body")
            self._apply(data, load(self.root / self.SETUP, {}).get(base, []), f"{self.SETUP}, {base}")
            if lo:
                data = self._part(data, key, int(lo), int(hi))
            self._cache[key] = data
        return copy.deepcopy(self._cache[key])

    def text(self, key):
        """The section with the corrections of data/corrections.json."""
        return self._apply(self.raw(key), load(self.root / self.CORRECTIONS, {}).get(key, []), f"{self.CORRECTIONS}, {key}")

    def _part(self, data, key, lo, hi):
        main, notes = data["main"], data["notes"]
        if not 1 <= lo <= hi <= len(main):
            raise Problem(f"{key}: the section has the paragraphs 1-{len(main)}")
        counts = [len(self.MARK.findall(b["text"])) for b in main]
        if sum(counts) != len(notes):
            raise Problem(f"{key}: {sum(counts)} footnote marks but {len(notes)} notes: repair the marks before you cut (command marks)")
        opens = self.PAGE.search(main[lo - 1]["text"]) if main[lo - 1]["type"] == "heading" else None
        if opens:  # the heading opens on a new page: its page mark stands behind it
            main[lo - 1]["page"] = self._page(opens.group(1))
        first = sum(counts[:lo - 1])
        return {**data, "main": main[lo - 1:hi], "notes": notes[first:first + sum(counts[lo - 1:hi])]}

    @staticmethod
    def _page(s):
        return int(s) if str(s).isdigit() else s

    @staticmethod
    def _apply(data, corrections, where):
        for c in corrections:
            if "drop_notes" in c:  # always the last lines of the list: the numbers before them are the old ones
                data["notes"] = [x for i, x in enumerate(data["notes"], 1) if i not in c["drop_notes"]]
                continue
            if "drop_paras" in c:
                data["main"] = [x for i, x in enumerate(data["main"], 1) if i not in c["drop_paras"]]
                continue
            kind = "para" if "para" in c else "note"
            group = data["main" if kind == "para" else "notes"]
            if not 1 <= c[kind] <= len(group):
                raise Problem(f"{where}: there is no {kind} {c[kind]}")
            block = group[c[kind] - 1]
            n = block["text"].count(c["from"])
            if n != 1 and not (c.get("all") and n):
                raise Problem(f"{where}: {c['from']!r} stands {n} times in {kind} {c[kind]}")
            block["text"] = block["text"].replace(c["from"], c["to"])
        return data

    # --- names
    def spec(self, name):
        """'KEY:SLUG' or a slug that split has recorded -> (key, slug)"""
        if ":" in name:
            return tuple(name.rsplit(":", 1))
        reg = load(self.registry, {})
        if name in reg:
            return reg[name], name
        raise Problem(f"{name}: not in {self.registry.name}; write KEY:SLUG")

    def key_of(self, name):
        """The key of a slug that is recorded; any other name is a key itself."""
        return name.rsplit(":", 1)[0] if ":" in name else load(self.registry, {}).get(name, name)

    def files(self, slug):
        found = [(int(p.name.split(".")[-2]), p) for p in self.pieces.glob(f"{slug}.*.json")
                 if re.fullmatch(re.escape(slug) + r"\.\d+\.json", p.name)]
        return [p for _, p in sorted(found)]

    # --- the footnote marks
    @staticmethod
    def sign(mark):
        return re.sub(r"[\^{}()\s]", "", mark)

    def marks(self, data):
        """Every footnote mark of the text: (paragraph, page, sign, the words before it)."""
        out, page = [], None
        for n, b in enumerate(data["main"], 1):
            page = b["page"] if b["page"] is not None else page
            found = [(m.start(), self._page(m[1]), None) for m in self.PAGE.finditer(b["text"])]
            found += [(m.start(), None, self.sign(m[0])) for m in self.MARK.finditer(b["text"])]
            for at, new, sign in sorted(found, key=lambda x: x[0]):
                if sign is None:
                    page = new
                else:
                    out.append((n, page, sign, visible(b["text"][:at])[-20:]))
        return out

    def note_sign(self, note):
        """The mark at the head of a note: its "marker", or the sign that its text begins with; "" when it has none."""
        if note.get("marker"):
            return self.sign(note["marker"])
        m = re.match(rf"\s*(?:{self.MARK.pattern}|\d{{1,3}}\))", visible(note["text"]))
        return self.sign(m[0]) if m else ""

    def mark_faults(self, data):
        """The marks of the text against the notes: how many on each page, the kind (a star, a number), twice the same."""
        marks, notes, faults = self.marks(data), data["notes"], []
        if len(marks) != len(notes):
            faults.append(f"{len(marks)} marks in the text, {len(notes)} notes")
        a, b = Counter(str(m[1]) for m in marks), Counter(str(n["page"]) for n in notes if n.get("page") is not None)
        if b:
            faults += [f"p. {p}: {a[p]} marks, {b[p]} notes" for p in dict.fromkeys([*a, *b]) if a[p] != b[p]]
        for (page, s), n in Counter((str(m[1]), m[2]) for m in marks).items():
            if n > 1 and page != "None":
                faults.append(f"p. {page}: the mark {s}) stands {n} times")
        if len(marks) == len(notes):  # otherwise every pair after the first fault would be wrong
            for i, ((para, page, s, before), note) in enumerate(zip(marks, notes), 1):
                own = self.note_sign(note)
                if own and own != s:
                    faults.append(f"p. {page}, para {para}: the mark is {s}) after {before!r}, but note {i} has {own})")
        return faults

    # --- cut into rows
    def starts(self, after):
        """Can a sentence begin with these words? A capital letter; in a Hebrew source any Hebrew letter. A page mark is skipped."""
        first = re.sub(r"^[„“\"(\[*]", "", re.sub(rf"^{self.PAGE.pattern}\s*", "", after))[:1]
        return first.isupper() or (self.SRC == "he" and "א" <= first <= "ת")

    def cuts(self, text):
        """The places of a paragraph where a sentence ends; never inside a tag, a tag pair or a bracket."""
        abbr, out = set(self.ABBR) | ABBR.get(self.SRC, set()), []
        for m in re.finditer(r"(?<= —) | (?=— )|(?<=[.!?:“”\"»\])₀-₉0-9⁾}>]) ", text):
            left, right = text[:m.start()], text[m.end():]
            if text[m.start():m.end() + 2] == " — " or not balanced(left) or in_tag(left):
                continue  # the dash stays at the end of its entry
            plain, after = visible(left), visible(right)
            if plain.count("(") > plain.count(")") and "—" not in plain[-2:]:
                continue
            if plain.endswith(" —"):  # a new entry of a list, not a dash inside a sentence
                if re.match(r"[„“(\[*]?[א-ת0-9]", after) or self.starts(after) or right.startswith("<i>"):
                    out.append(m.start())
                continue
            if plain.endswith("[?]") or not re.search(rf"[.!?][“”\")\]*]*(?:{self.MARK.pattern})?$", plain):
                continue
            word = re.search(r"([^\s(\[„]+?)\.$", plain)
            if word and (word[1] in abbr or re.fullmatch(r"[\d₀-₉ᵃᵇᶜᵈʿ]+|[IVXL]+|\w", word[1])):
                continue
            if self.starts(after):
                out.append(m.start())
        return out

    def rows_of(self, data):
        rows = []
        for n, b in enumerate(data["main"], 1):
            t = b["text"]
            at = [0, *(self.cuts(t) if self.SENTENCES and b["type"] != "heading" else []), len(t)]
            head = {"para": n, **({"id": b["id"]} if "id" in b else {}), "type": b["type"]}
            rows += [{**head, self.SRC: s, "en": ""} for s in (t[i:j].strip() for i, j in zip(at, at[1:])) if s]
        return rows

    def words(self, text):
        return len(self.MARK.sub(" ", self.PAGE.sub(" ", visible(text))).split())

    def propose(self, data, count=None, words=None):
        """The last paragraph of each piece but the last: near equal shares, at a heading or between two entries."""
        main = data["main"]
        cum = [0]
        for b in main:
            cum.append(cum[-1] + self.words(b["text"]))
        total = cum[-1] + sum(self.words(n["text"]) for n in data["notes"])
        k = count or max(1, math.ceil(total / (words or self.WORDS)))
        ids = any("id" in b for b in main)

        def cost(i, goal):  # a cut after paragraph i
            a, b = main[i - 1], main[i]
            if a["type"] == "heading":  # a heading is never the last thing of a piece
                return 10 ** 7 + abs(cum[i] - goal)
            start = b["type"] == "heading" or (ids and a.get("id") != b.get("id"))
            return abs(cum[i] - goal) + (0 if start else 10 ** 6 if ids else self.HEADING)

        found = []
        for j in range(1, k):
            free = range((found[-1] if found else 0) + 1, len(main))
            if free:
                found.append(min(free, key=lambda i: cost(i, total * j / k)))
        return found

    def plan(self, names, words=None):
        """Print what a split would do; nothing is written. Returns the number of faults."""
        bad = total = 0
        for name in names:
            key = self.key_of(name)
            try:
                data = self.raw(key)
            except Problem as ex:
                print(f"{name}: PROBLEM {ex}")
                bad += 1
                continue
            main, notes = data["main"], data["notes"]
            nm, nn = (sum(self.words(b["text"]) for b in g) for g in (main, notes))
            pages = [p for b in main for p in [b["page"], *self.PAGE.findall(b["text"])] if p is not None]
            ids = len({b["id"] for b in main if "id" in b})
            print(f"{name}: {nm + nn} words (notes {nn}), " + (f"pp. {pages[0]}-{pages[-1]}, " if pages else "")
                  + f"{len(main)} paragraphs, " + (f"{ids} entries, " if ids else "") + f"{len(notes)} notes, "
                  f"[?] {sum(b['text'].count('[?]') for b in main + notes)}, drawings {sum(b['text'].count('<img') for b in main)}")
            total += nm + nn
            for x in self.mark_faults(data):
                print(f"   MARKS {x}")
                bad += 1
            if nm + nn > self.CHAPTER:
                at = [0, *self.propose(data, math.ceil((nm + nn) / self.CHAPTER)), len(main)]
                print(f"   more than {self.CHAPTER} words: cut it into chapters, for example "
                      + " ".join(f"{key}@{a + 1}-{b}" for a, b in zip(at, at[1:])))
            at = self.propose(data, words=words)
            if at:
                print(f"   --cuts {','.join(map(str, at))}")
            for i in at:
                print(f"      {visible(main[i - 1]['text'])[-45:]!r} | {'p. %s ' % main[i]['page'] if main[i]['page'] is not None else ''}{visible(main[i]['text'])[:60]!r}")
        print(f"{len(names)} sections, {total} words" + (f", {bad} FAULTS" if bad else ""))
        return bad

    def split(self, key, slug, cuts=(), replace=False):
        data, old = self.raw(key), self.files(slug)
        if old and any(r["en"].strip() for f in old for r in load(f, [])) and not replace:
            raise Problem(f"{slug}: the pieces have English already (--replace to write them again)")
        cuts = sorted(set(cuts))
        if cuts and not (1 <= cuts[0] and cuts[-1] < len(data["main"])):
            raise Problem(f"{slug}: a cut is the last paragraph of a piece, from 1 to {len(data['main']) - 1}")
        rows, bounds = self.rows_of(data), [0, *cuts, len(data["main"])]
        for f in old:
            f.unlink()
        for k, (lo, hi) in enumerate(zip(bounds, bounds[1:]), 1):
            part = [r for r in rows if lo < r["para"] <= hi]
            if k == len(bounds) - 1:  # the notes go with the last piece
                part += [{"note": n, self.SRC: x["text"], "en": ""} for n, x in enumerate(data["notes"], 1)]
            path = self.pieces / f"{slug}.{k}.json"
            dump_rows(part, path)
            print(f"{path.relative_to(self.root).as_posix()}: {len(part)} rows, {sum(self.words(r[self.SRC]) for r in part)} words")
        reg = load(self.registry, {})
        reg[slug] = key
        save(self.registry, json.dumps(reg, ensure_ascii=False, indent=1) + "\n")

    # --- check
    def numbers(self, s, english=False):
        s = re.sub(r"<[^>]+>|\{\w+:\w+\}", "", self.PAGE.sub(" ", self.MARK.sub(" ", s)))
        if english:
            s = re.sub(r"\bI\b", " ", s)  # the pronoun
        s = re.sub(r"[₀-₉⁰¹²³⁴-⁹]+", lambda m: f" {m[0].translate(SUBSUP)} ", s)
        return Counter(int(n) for n in re.findall(r"\d+", ROMAN.sub(_roman, s)))

    def check_pair(self, where, src, en, errors, warnings):
        if not en.strip():
            errors.append(f"{where}: no English")
            return
        for name, find in (("page marks", lambda s: [m[0] for m in self.PAGE.finditer(s)]),
                           ("footnote marks", lambda s: [m[0] for m in self.MARK.finditer(s)]),
                           ("[?]", lambda s: s.count("[?]")),
                           ("drawings", lambda s: re.findall(r'<img[^>]*\bsrc="([^"]*)"', s))):
            a, b = find(src), find(en)
            if a != b:
                errors.append(f"{where}: {name} {a} in the source, {b} in the English")
        for side, s in (("source", src), ("English", en)):
            if not balanced(s):
                errors.append(f"{where}: unbalanced tags in the {side}")
        pairs = [("numbers", self.numbers(src), self.numbers(en, english=True))]
        if self.KEPT:
            pairs.insert(0, ("words", Counter(self.KEPT.findall(src)), Counter(self.KEPT.findall(en))))
        for name, a, b in pairs:
            if a != b:
                warnings.append(f"{where}: {name} only in the source {list((a - b).elements())}, "
                                f"only in the English {list((b - a).elements())}")

    def source_faults(self, data, rows, only=None):
        """The source side of the rows, joined, must be the source text."""
        faults, joined = [], {}
        for r in rows:
            kind = "para" if "para" in r else "note"
            joined[kind, r[kind]] = joined.get((kind, r[kind]), "") + r[self.SRC]
        order = [r["para"] for r in rows if "para" in r]
        if order != sorted(order):
            faults.append("the paragraphs are out of order")
        for kind, group in (("para", data["main"]), ("note", data["notes"])):
            for n, b in enumerate(group, 1):
                have = joined.pop((kind, n), None)
                if have is None and only is not None and (kind, n) not in only:
                    continue
                if have is None or squeeze(have) != squeeze(b["text"]):
                    faults.append(f"{kind} {n}: " + ("no row" if have is None else
                                                     "the source was changed (corrections go into the doubts)"))
        return faults + [f"{k} {n}: the source has no such {k}" for k, n in joined]

    @staticmethod
    def tn_faults(rows, notes, field="en"):
        calls = Counter(TN.findall(" ".join(r[field] for r in rows)))
        ids = Counter(str(t["id"]) for t in notes)
        return ([f"the call {{tn:{i}}} has no text" for i in calls if i not in ids]
                + [f"translator's note {i} has no call" for i in ids if i not in calls]
                + [f"translator's note {i} stands {n} times" for i, n in (calls | ids).items() if n > 1])

    def check_piece(self, key, path):
        """Errors, warnings and the number of rows of one piece. The pairs are compared after the fixes of the piece."""
        rows, base = load(path, []), path.name[:-len(".json")]
        for r in rows:
            r[self.SRC] = self.clean(r[self.SRC])
        only = {("para", r["para"]) if "para" in r else ("note", r["note"]) for r in rows}
        raw = self.raw(key)
        errors, warnings = self.source_faults(raw, rows, only), []
        errors += self._merge_rows(raw, [(base, rows)], partial=True)["problems"]
        errors += self.tn_faults(rows, load(self.pieces / f"{base}.tn.json", []))
        for i, r in enumerate(rows, 1):
            self.check_pair(f"row {i} ({label(r)})", r[self.SRC], r["en"], errors, warnings)
        return errors, warnings, len(rows)

    def check_entry(self, slug, key=None):
        """Errors, warnings and the number of rows of a finished entry."""
        errors, warnings = [], []
        try:
            src, en = (json.loads((self.entries / slug / f"{n}.json").read_text(encoding="utf-8")) for n in (self.SRC, "en"))
        except FileNotFoundError as ex:
            return [f"{Path(ex.filename).name} is missing"], [], 0
        for grp in ("main", "notes"):
            if len(src[grp]) != len(en[grp]):
                errors.append(f"{grp}: {len(src[grp])} blocks in the source, {len(en[grp])} in the English")
            for i, (a, b) in enumerate(zip(src[grp], en[grp]), 1):
                where = f"{grp} {i} (" + (f"para {a['para']}, " if "para" in a else "") + f"p. {a['page']})"
                errors += [f"{where}: {k!r} differs" for k in sorted({*a, *b} - {"text"}) if a.get(k) != b.get(k)]
                self.check_pair(where, a["text"], b["text"], errors, warnings)
        rows = [{"para": b["para"], self.SRC: b["text"]} for b in src["main"]]
        rows += [{"note": n, self.SRC: b["text"]} for n, b in enumerate(src["notes"], 1)]
        errors += self.source_faults(self.text(key or self.spec(slug)[0]), rows)
        errors += self.tn_faults(en["main"] + en["notes"], en.get("trans_notes", []), "text")
        errors += self.mark_faults(src)
        return errors, warnings, len(src["main"])

    def check(self, names, quiet=False):
        bad = 0
        for name in names or sorted(load(self.registry, {})):
            try:
                key, slug = self.spec(name) if ":" in name else (None, name)
                m = re.fullmatch(r"(?:.*[/\\])?([^/\\]+)\.(\d+)(?:\.json)?", slug)
                if m:
                    path = self.pieces / f"{m[1]}.{m[2]}.json"
                    if not path.exists():
                        raise Problem(f"there is no {path}")
                    errors, warnings, n = self.check_piece(key or self.spec(m[1])[0], path)
                else:
                    errors, warnings, n = self.check_entry(slug, key)
            except Problem as ex:
                errors, warnings, n = [str(ex)], [], 0
            for e in errors:
                print(f"ERROR   {name}: {e}")
            for w in [] if quiet else warnings:
                print(f"warning {name}: {w}")
            print(f"{name}: {n} rows, {len(errors)} errors, {len(warnings)} warnings")
            bad += len(errors)
        return bad

    # --- merge
    @staticmethod
    def _place(d, text, words, ids):
        """The paragraph or the note of a doubt: ("para", 8) or ("note", 3); None when it is not clear."""
        if "para" not in d and "entry" in d:
            hits = [k for k in text if k[0] == "para" and ids.get(k) == str(d["entry"]) and words in text[k]]
            return hits[0] if len(hits) == 1 else None
        s = str(d["para"] if "para" in d else f"note {d.get('note', '')}")
        n = re.search(r"\d+", s)
        where = ("note" if re.search("note|addend", s.lower()) else "para", int(n[0])) if n else None
        if where not in text:  # an addendum named by its page: the one note that has the words
            hits = [k for k, t in text.items() if k[0] == "note" and words in t]
            where = hits[0] if len(hits) == 1 else None
        return where

    def _merge_rows(self, raw, parts, partial=False):
        """Apply the doubts of the pieces [(base name, rows)] to the rows, in place.
        partial: one piece only; a fix for a row of another piece is compared with the source alone."""
        text = {("para", i): b["text"] for i, b in enumerate(raw["main"], 1)}
        text |= {("note", i): b["text"] for i, b in enumerate(raw["notes"], 1)}
        ids = {("para", i): str(b["id"]) for i, b in enumerate(raw["main"], 1) if "id" in b}
        rows, problems, fixes, drop, last = [], [], [], [], []
        for base, part in parts:
            rows += part
            for r in part:
                r["en"] = self.clean(r["en"])
            for d in load(self.pieces / f"{base}.doubts.json", []):
                drop += [d["drop_note"]] if "drop_note" in d else []
                last += [d["drop_para"]] if "drop_para" in d else []
                for lang, field in ((self.SRC, "fix"), ("en", "fix_en")):
                    for p in fix_pairs(d.get(field)):
                        if len(p) != 2 or not p[0]:
                            problems.append(f"{base}: cannot read the {field} {d[field]!r}")
                            continue
                        old, new = map(self.clean, p)
                        where = self._place(d, text, old, ids)
                        if where is None:
                            problems.append(f"{base}: no place for the {field} {old!r} (para {d.get('para', d.get('entry'))!r})")
                            continue
                        fixes.append((base, lang, where, old, new, bool(d.get("all")),
                                      "by the sense" if d.get("seen") == "sense" else "read on the scan"))
        corrections, doubtful = [], [r for r in rows if "[?]" in r[self.SRC]]
        for base, lang, (kind, n), old, new, every, why in fixes:
            own = [r for r in rows if r.get(kind) == n]
            if partial and not own and lang == "en":
                continue
            hits = [r for r in own if old in r[lang]]
            count = sum(r[lang].count(old) for r in hits)
            whole = text[kind, n].count(old) if lang == self.SRC else count
            if partial and not own:
                count = whole
            if count != whole or not count or (count > 1 and not every):
                problems.append(f"{base}: {kind} {n}, {lang}: {old!r} -> {new!r}: {count} times in the rows"
                                + (f", {whole} in the source" if lang == self.SRC else "")
                                + (" (the words run over two rows)" if whole > count else ""))
                continue
            for r in hits:
                r[lang] = r[lang].replace(old, new)
            if lang == self.SRC:
                text[kind, n] = text[kind, n].replace(old, new)
                corrections.append({kind: n, "from": old, "to": new, "why": why, **({"all": True} if every else {})})
        for r in doubtful:  # a [?] that a correction settled goes from the English too
            if "[?]" not in r[self.SRC]:
                r["en"] = re.sub(r"\s?\[\?\]", "", r["en"])
        if last:
            n = len(raw["main"])
            if sorted(last) != list(range(n - len(last) + 1, n + 1)):
                problems.append(f"drop_para {last}: these are not the last paragraphs")
            corrections.append({"drop_paras": sorted(last), "why": "belongs to the next section"})
            rows = [r for r in rows if r.get("para") not in last]
        if drop:
            corrections.append({"drop_notes": sorted(drop), "why": "not a footnote of the print"})
            rows = [r for r in rows if r.get("note") not in drop]
            if not partial:
                for i, r in enumerate((r for r in rows if "note" in r), 1):
                    r["note"] = i
        return {"rows": rows, "corrections": corrections, "problems": problems}

    def merge_one(self, key, slug, dry=False, replace=False):
        """One section: (True when it is good, the lines to print)."""
        raw, files = self.raw(key), self.files(slug)
        if not files:
            raise Problem(f"there are no pieces {slug}.N.json in {self.pieces}")
        parts, texts, order, problems = [], {}, [], []
        for k, f in enumerate(files, 1):
            base, rows = f.name[:-len(".json")], load(f, [])
            notes = load(self.pieces / f"{base}.tn.json", [])
            problems += [f"{base}: {x}" for x in self.tn_faults(rows, notes)]
            for r in rows:
                r[self.SRC] = self.clean(r[self.SRC])
                r["en"] = TN.sub(lambda m: "{tn:%d_%s}" % (k, m[1]), r["en"])  # two pieces may both have a note "a"
            texts |= {f"{k}_{t['id']}": t["text"] for t in notes}
            parts.append((base, rows))
        problems += [f"before the fixes: {x}" for x in self.source_faults(raw, [r for _, p in parts for r in p])]
        m = self._merge_rows(raw, parts)
        rows, corrections = m["rows"], m["corrections"]
        problems += m["problems"]

        def call(x):
            if x[1] not in order:
                order.append(x[1])
            return "{tn:%s}" % letters(order.index(x[1]) + 1)

        for r in sorted(rows, key=lambda r: "note" in r):  # the letters run through the text, then through the notes
            r["en"] = TN.sub(call, r["en"])
        trans = [{"id": letters(i), "text": texts.get(o, "")} for i, o in enumerate(order, 1)]
        problems += [f"no English: {label(r)}" for r in rows if not r["en"].strip()]
        if not problems:
            problems += self.source_faults(self._apply(self.raw(key), corrections, slug), rows)
        head = f"{slug}: {len(rows)} rows, {len(trans)} translator's notes, {len(corrections)} corrections, {len(problems)} problems"
        if problems:
            return False, "\n  PROBLEM ".join([head + "; NOT WRITTEN", *problems])
        src, en = self._entry(self._apply(self.raw(key), corrections, slug), rows, trans)
        folder = self.entries / slug
        old, stamps = load(folder / "en.json", None), load(self.stamps, {})
        if old and old != en and not replace and stamps.get(slug) != stamp_of(old):
            a, b = old["main"] + old["notes"], en["main"] + en["notes"]
            n = sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b))
            head += f"; en.json was changed by hand after the last merge ({n} rows differ)"
            if not dry:
                return False, head + "; NOT WRITTEN (--replace writes over it)"
        if dry:
            return True, head + "; dry run"
        book = load(self.root / self.CORRECTIONS, {})
        book[key] = corrections
        save(self.root / self.CORRECTIONS, "{\n" + ",\n".join(
            f"{json.dumps(k, ensure_ascii=False)}: [\n" + ",\n".join(" " + json.dumps(x, ensure_ascii=False) for x in book[k]) + "\n]"
            for k in sorted(book, key=natural) if book[k]) + "\n}\n")
        for name, d in ((self.SRC, src), ("en", en)):
            save(folder / f"{name}.json", json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        stamps[slug] = stamp_of(en)
        save(self.stamps, json.dumps(stamps, indent=1) + "\n")
        errors, warnings, _ = self.check_entry(slug, key)
        return not errors, "\n  ERROR ".join([f"{head}; written; check: {len(errors)} errors, {len(warnings)} warnings", *errors])

    def _entry(self, data, rows, trans):
        """The two finished files, as dicts: one block for each row, on its own page."""
        src_main, en_main = [], []
        for n, b in enumerate(data["main"], 1):
            page = b["page"]
            for r in (r for r in rows if r.get("para") == n):
                lead = self.PAGE.match(r[self.SRC].lstrip())
                if lead:
                    page = self._page(lead[1])
                head = {**{k: v for k, v in b.items() if k != "text"}, "type": r["type"], "page": page, "para": n}
                src_main.append({**head, "text": r[self.SRC].strip()})
                en_main.append({**head, "text": r["en"].strip()})
                marks = self.PAGE.findall(r[self.SRC])
                page = self._page(marks[-1]) if marks else page
        notes = {r["note"]: r["en"].strip() for r in rows if "note" in r}
        src = {**data, "main": src_main}
        en = {"main": en_main, "notes": [{**x, "text": notes[i]} for i, x in enumerate(data["notes"], 1)],
              **copy.deepcopy(self.EN_EXTRA), "trans_notes": trans, "meta": {**data.get("meta", {}), **self.EN_META}}
        return src, en

    def merge(self, names, dry=False, replace=False):
        """Every section that is named; returns the number of those with a problem."""
        good = 0
        for name in names:
            try:
                ok, line = self.merge_one(*self.spec(name), dry=dry, replace=replace)
            except Problem as ex:
                ok, line = False, f"{name}: PROBLEM {ex}"
            print(line, flush=True)
            good += ok
        print(f"{good} of {len(names)} sections {'fit' if dry else 'merged'}")
        return len(names) - good

    # --- translator's notes for a finished entry
    def add_notes(self, slug, new, test=False):
        """new: [{"para": 3 or "note": 1, "after": English words that stand there one time, "text"}]. The letters are given
        again in the order of the page; a note that is there already is left out. Returns the faults."""
        path = self.entries / slug / "en.json"
        d, bad, n = load(path, None), [], 0
        if d is None:
            return [f"there is no {path}"]
        texts = {str(t["id"]): t["text"] for t in d.get("trans_notes", [])}
        for k, x in enumerate(new, 1):
            if x["text"] in texts.values():
                continue
            rows = d["notes"][x["note"] - 1:x["note"]] if "note" in x else [r for r in d["main"] if r["para"] == x["para"]]
            count = sum(r["text"].count(x["after"]) for r in rows) if x["after"] else 0
            if count != 1:
                bad.append(f"entry {k}: {x['after']!r} stands {count} times")
                continue
            row = next(r for r in rows if x["after"] in r["text"])
            at = row["text"].index(x["after"]) + len(x["after"])
            if in_tag(row["text"][:at]):
                bad.append(f"entry {k}: the call would stand inside a tag")
                continue
            n += 1
            texts[f"NEW{n}"] = x["text"]
            row["text"] = row["text"][:at] + "{tn:NEW%d}" % n + row["text"][at:]
        rows, order = d["main"] + d["notes"], []
        bad += self.tn_faults(rows, [{"id": i} for i in texts], "text")
        if bad or test:
            print(f"{slug}: {n} new notes fit, {len(bad)} faults, nothing written")
            return bad

        def again(m):
            if m[1] not in order:
                order.append(m[1])
            return "{tn:%s}" % letters(order.index(m[1]) + 1)

        for r in rows:
            r["text"] = TN.sub(again, r["text"])
        d["trans_notes"] = [{"id": letters(i), "text": texts[o]} for i, o in enumerate(order, 1)]
        save(path, json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        print(f"{slug}: {n} new notes, {len(order)} in all")
        return []

    def status(self):
        for slug, key in load(self.registry, {}).items():
            line = []
            for f in self.files(slug):
                rows, base = load(f, []), f.name[:-len(".json")]
                doubts = load(self.pieces / f"{base}.doubts.json", None)
                line.append(f"{f.name.split('.')[-2]}: {sum(bool(r['en'].strip()) for r in rows)}/{len(rows)} rows, "
                            + ("no doubts file" if doubts is None else f"{len(doubts)} doubts"))
            print(f"{slug} ({key}): " + "; ".join(line) + ("; MERGED" if (self.entries / slug / "en.json").exists() else ""))

    # --- the commands
    def main(self, argv=None):
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        ap = argparse.ArgumentParser(description="The pieces of a long work (oskit.pieces).")
        sub = ap.add_subparsers(dest="cmd", required=True)
        p = sub.add_parser("plan", help="dry run of a split")
        p.add_argument("names", nargs="+", metavar="KEY[:SLUG]")
        p.add_argument("--words", type=int)
        p = sub.add_parser("marks", help="the footnote marks against the notes, page by page")
        p.add_argument("names", nargs="+", metavar="KEY|SLUG")
        p.add_argument("--list", action="store_true", help="list every mark beside its note")
        p = sub.add_parser("split", help="write the pieces of a section")
        p.add_argument("name", metavar="KEY:SLUG")
        g = p.add_mutually_exclusive_group()
        g.add_argument("--cuts", default="", help="the last paragraph of each piece but the last: 60,115")
        g.add_argument("--auto", action="store_true", help="the cuts that plan proposes")
        p.add_argument("--replace", action="store_true")
        p = sub.add_parser("check", help="a piece (slug.k) or a finished entry (slug)")
        p.add_argument("names", nargs="*")
        p.add_argument("--quiet", action="store_true", help="count the warnings, do not list them")
        p = sub.add_parser("merge", help="pieces and corrections -> the finished entry")
        p.add_argument("names", nargs="+", metavar="SLUG")
        p.add_argument("--dry", action="store_true")
        p.add_argument("--replace", action="store_true", help="also write over an English entry that was changed by hand")
        p = sub.add_parser("notes", help="add translator's notes to a finished entry")
        p.add_argument("slug")
        p.add_argument("file")
        p.add_argument("--test", action="store_true")
        sub.add_parser("status", help="how far each section is")
        a = ap.parse_args(argv)
        try:
            if a.cmd == "plan":
                return 1 if self.plan(a.names, a.words) else 0
            if a.cmd == "marks":
                return 1 if sum(self._show_marks(name, a.list) for name in a.names) else 0
            if a.cmd == "split":
                key, slug = self.spec(a.name)
                cuts = self.propose(self.raw(key)) if a.auto else [int(c) for c in a.cuts.split(",") if c]
                self.split(key, slug, cuts, a.replace)
            elif a.cmd == "check":
                return 1 if self.check(a.names, a.quiet) else 0
            elif a.cmd == "merge":
                return 1 if self.merge(a.names, a.dry, a.replace) else 0
            elif a.cmd == "notes":
                bad = self.add_notes(a.slug, load(a.file, []), a.test)
                print("\n".join(bad))
                return 1 if bad else 0
            else:
                self.status()
            return 0
        except Problem as ex:
            print(f"PROBLEM {ex}")
            return 1

    def _show_marks(self, name, every=False):
        data = self.raw(self.key_of(name))
        marks, notes = self.marks(data), data["notes"]
        for i in range(max(len(marks), len(notes)) if every else 0):
            print(i + 1, *(marks[i] if i < len(marks) else "-"), "|",
                  *((notes[i]["page"], self.note_sign(notes[i]) + ")", visible(notes[i]["text"])[:50]) if i < len(notes) else "-"))
        faults = self.mark_faults(data)
        print("\n   ".join([f"{name}: {len(marks)} marks, {len(notes)} notes, {len(faults)} faults", *faults]))
        return len(faults)
