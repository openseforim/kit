"""The lasting ID of a passage (owner, 28-Dec-2026: "keep and freeze"; site issue 50).

The ID is the id of the passage on its page, and the address is https://openseforim.org/<slug>/<page>.html#<id>. The page,
search.json, the CSV and the TEI file (xml:id="<page>.<id>") have the same one. An ID is never given to another passage:

- a passage that is split keeps its ID for the first half, and the second half gets a new one (u5, u5b);
- a new note between two notes gets a new ID too (n2b); the number that the reader sees may change, the ID does not;
- a passage that is joined to the one before leaves its ID there as an alias.

The builders count their rows (u1, u2, ...), so a split moves all later numbers. Three parts put that right:

1. fill(): the passages that had no ID get one in the post-build pass (Lewysohn, Bochart's notes, Barhebraeus).
2. data/ids.json of a reader: {"part-18.html": {"rename": {"u6": "u5b", "u7": "u6"}, "alias": {"u9": "u8"}}}. The post-build pass
   gives each row its kept ID (the key is the number that the builder counts now). To write it, after a build:

       python -m oskit.ids map <old page.html> <new page.html> [<reader>/data/ids.json]

   old page = the page as it is live or before the change; new page = the fresh page. With the third argument the entry is
   written into the file; build again after that.
3. compare(): oskit.check --live stops the deploy when an ID of the live page is gone, or stands at another passage.
"""
import difflib
import html
import itertools
import json
import re
import sys
from pathlib import Path

DONE = "<!--os:ids-->"                       # this page already has its kept IDs (the pass runs two times on GitHub)
HAS_ID = re.compile(r'<(div|tr|section|li(?=[^>]*\sid="(?:[ne]\d[\w-]*|(?:tn|note)-[\w-]+)"))\b[^>]*?\sid="([^"]+)"[^>]*>', re.S)  # li: notes only, no index entries
EN = re.compile(r'<(p|td|div)\b[^>]*class="(?:en|cell en)"[^>]*>.*?</\1>', re.S)
TAGS = re.compile(r"<[^>]+>")
NOT_LETTER = re.compile(r"[\W\d_\u0591-\u05c7]+")
MIN = 15                                     # a passage with fewer letters is not used to find a move
CAP = 60


# ------------------------------------------------------------------------------------------ IDs for passages without one
def fill(body, slug):
    if slug in ("lewysohn", "bochart"):
        state = {"last": "h", "n": 0}

        def row(m):
            cls, own = m[1], m[2]
            if own:
                state.update(last=own, n=0)
                return m[0]
            if "note" in cls:
                k = re.match(r'(?s)\s*<div class="cell de"[^>]*?\sid="de-n(\w+)"', body[m.end():m.end() + 300])
                return f'<div class="{cls}" id="n{k[1]}">' if k else m[0]
            if slug == "bochart":
                return m[0]
            state["n"] += 1
            return f'<div class="{cls}" id="{state["last"]}-{state["n"]}">'
        return re.sub(r'<div class="(row(?: note)?)"(?: id="([^"]+)")?>', row, body)
    if slug == "barhebraeus":
        n = itertools.count(1)                   # the rows of notes have the word "note" for a number: n1, n2 on each page
        body = re.sub(r'<tr(?: id="n\d+")?>((?:(?!</tr>).)*?<th scope="row" class="n">note</th></tr>)', lambda m: f'<tr id="n{next(n)}">{m[1]}', body, flags=re.S)
        return re.sub(r'<tr>((?:(?!</tr>).)*?)<th scope="row" class="n">(\d+)</th></tr>',
                      lambda m: f'<tr id="s{m[2]}">{m[1]}<th scope="row" class="n"><a class="ln os-pn" href="#s{m[2]}">{m[2]}</a></th></tr>',
                      body, flags=re.S)
    return body


# ------------------------------------------------------------------------------------------ the kept IDs of a reader
def load(root):
    for p in (Path(root).parent / "data" / "ids.json", Path(root) / "data" / "ids.json"):
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


def keep(body, page, kept):
    """Give the rows of a page their kept IDs, and correct the links to them, here and on the other pages."""
    if not kept or DONE in body:
        return body
    ren = {k: v.get("rename", {}) for k, v in kept.items()}
    own = ren.get(page, {})
    if own:
        body = re.sub(r'(<a class="ln[^>]*href="#)([^"]+)(">)(\d+)(</a>)',
                      lambda m: m[1] + m[2] + m[3] + (own[m[2]].lstrip("ul") if re.fullmatch(r"[ul]\d+", m[2]) and m[2] in own else m[4]) + m[5], body)
        body = re.sub(r'(\sid=")([^"]+)(")', lambda m: m[1] + own.get(m[2], m[2]) + m[3], body)
    body = re.sub(r'(\shref=")([\w./-]*)#([^"]+)(")',
                  lambda m: m[1] + m[2] + "#" + ren.get(m[2] or page, {}).get(m[3], m[3]) + m[4], body)
    for old, now in kept.get(page, {}).get("alias", {}).items():
        body = re.sub(r'(<(?:div|tr|section|li)\b[^>]*\sid="' + re.escape(now) + r'"[^>]*>(?:\s*<td[^>]*>)?)',
                      lambda m: m[1] + f'<span id="{html.escape(old)}"></span>', body, count=1)
    return body + DONE


# ------------------------------------------------------------------------------------------ comparing two pages
def marks(text):
    """{id: the first letters of its source text} in the order of the page."""
    text = text.split("<!--os:foot-->")[0]
    out, hits = {}, list(HAS_ID.finditer(text))
    for m, nxt in zip(hits, hits[1:] + [None]):
        part = text[m.end():min(nxt.start() if nxt else len(text), m.end() + 6000)]
        src = EN.sub(" ", part) if m[1] != "li" else part
        out.setdefault(m[2], NOT_LETTER.sub("", html.unescape(TAGS.sub(" ", src)))[:CAP])
    return out


def compare(old, new, new_ids=()):
    """(lost, moved): the IDs of `old` (marks of the live page) that `new` lacks, and those that stand at another passage."""
    from collections import Counter
    n_old, n_new = Counter(old.values()), Counter(new.values())
    where = {t: k for k, t in new.items()}
    lost, moved = [], []
    for k, t in old.items():
        if k not in new:
            if k not in new_ids:
                lost.append(k)
        elif t != new[k] and len(t) >= MIN and n_old[t] == 1 and n_new[t] == 1:
            w = where[t]
            if w not in old and (new[k] + new[w])[:CAP] == t:
                continue                         # the passage after k had no ID, so marks() read it as a part of k; it has one now
            moved.append((k, w))
    return lost, moved


def alike(a, b):
    """The best pairs [(i, j)] of two short lists of texts, in order: where passages were changed and added at one place."""
    r = [[difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() for y in b] for x in a]
    best = [[(0.0, [])] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            s, way = best[i - 1][j - 1]
            best[i][j] = max((best[i - 1][j], best[i][j - 1], (s + r[i - 1][j - 1], way + [(i - 1, j - 1)])), key=lambda v: v[0])
    return best[len(a)][len(b)][1]


def make_map(old, new):
    """The entry of data/ids.json for a page: {number now: kept ID}, from the texts of the old and the new page."""
    ren, alias = {}, {}
    for pre in sorted({re.match(r"\D*", k)[0] for k in new}):
        a = [k for k in old if re.fullmatch(re.escape(pre) + r"\d+\w*", k)]
        b = [k for k in new if re.fullmatch(re.escape(pre) + r"\d+", k)]
        used, last = set(a), None
        sm = difflib.SequenceMatcher(None, [old[k] for k in a], [new[k] for k in b], autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal" or i2 - i1 == j2 - j1:      # the same passages, or corrected ones at the same places
                pair = {j1 + x: i1 + x for x in range(j2 - j1)}
            else:
                pair = {j1 + y: i1 + x for x, y in alike([old[k] for k in a[i1:i2]], [new[k] for k in b[j1:j2]])}
            for x in range(j1, j2):
                k = b[x]
                if x in pair:
                    kept = a[pair[x]]
                else:                                    # a new passage: a letter after the ID before it
                    base = re.match(re.escape(pre) + r"\d+", last or pre + "0")[0]
                    kept = next(base + c for c in "bcdefghijklmnopqrstuvwxyz" if base + c not in used)
                    used.add(kept)
                last = kept
                if kept != k:
                    ren[k] = kept
            for x in range(i1, i2):                      # an old passage with no place of its own now
                if x not in pair.values() and last:
                    alias[a[x]] = last
    if "n" in {re.match(r"\D*", k)[0] for k in new}:   # the mark of a ⚠ note (r5) goes with its note (n5)
        ren.update({"r" + k[1:]: "r" + v[1:] for k, v in ren.items() if re.fullmatch(r"n\d+", k)})
    return {k: v for k, v in (("rename", ren), ("alias", alias)) if v}


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(a) < 3 or a[0] != "map":
        sys.exit(__doc__)
    old, new = (Path(x).read_text(encoding="utf-8") for x in a[1:3])
    if DONE in new:
        sys.exit("the new page already has its kept IDs: build it again without its entry in data/ids.json")
    entry, page = make_map(marks(old), marks(new)), Path(a[2]).name
    if len(a) > 3:
        f = Path(a[3])
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        d.pop(page, None)
        if entry:
            d[page] = entry
        f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({page: entry}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
