"""Talmud links to the exact Sefaria segment (owner's request, 15-Dec-2026; first built in the Arukh reader).

A link "Nedarim 8b" (href .../Nedarim.8b) goes to the top of a page side on Sefaria, and a Yerushalmi link
"Yerushalmi Ta'anit 2:12" (.../Jerusalem_Talmud_Taanit.2.12) to the top of a halakhah; a page side or a halakhah has
10-30 segments. This pass points each such link of a row at the segment that holds the quotation: it finds the
longest run of words that the row's Hebrew shares with each segment of that unit (corpora/sefaria/Bavli,
.../Yerushalmi). The link gets the segment ("Nedarim.8b.5"; "Nedarim.8b.5-6" when two adjacent segments tie;
"Jerusalem_Talmud_Taanit.2.12.3") only when the match is clear; otherwise it stays on the unit. A wrong segment is
worse than none, so the rule is strict:

  - the run is at least MIN_RUN (3) words, and no other segment of the unit has a run as long;
  - "ben" / "bar" at the end of the run does not count: there the two names part ("רבי חנניה בן עקשיא" in the row,
    "רבי חנניה בן גמליאל" in the segment);
  - a run of up to COMMON_UPTO (5) words counts only if one of its three-word groups occurs at most MAX_COMMON (25)
    times in the whole Bavli (for a Yerushalmi link: in both Talmuds): a stock phrase ("כל אחד ואחד", 86 times)
    or a sage's name ("רמי בר חמא", 187) shared by the row and one segment is no evidence;
  - Yerushalmi: the Mishnah block of a halakhah (segment 1, "משנה: ...") is used only when no Gemara segment of
    the halakhah matches clearly (a row that also quotes the Mishnah matched it; see locate()).

Hand check of 45 of the weakest matches (runs of 3 and 4 words, all readers, 15-Dec-2026): 3 wrong without the last
two rules, all three removed by them. The text of the link does not change: segment numbers are Sefaria's, not a
standard citation. A link that has a segment already is not matched again, so the pass is safe to run twice.

  point(en_html, he_text)  -> en_html with its Talmud links pointed at a segment where the match is clear
  point_page(html)         -> the same for every row (div.row with p.en and p.he) of a built page; the footnotes
                              under the page are not touched. Called by oskit.postbuild, so every reader gets it.
  py -3.13 -m oskit.talmud_seg <docs folder> [--report] [--again]   -> counts (and the matches), without writing;
                              --again: first take the segments off the links (to measure a change of the rule)

The corpus is found by oskit.paths (on CI: OSKIT_CORPORA, fetched by the workflow). With no corpus, nothing changes.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

from oskit import paths

MIN_RUN = 3
MAX_COMMON, COMMON_UPTO = 25, 5
CUT_NAME = {"בנ", "בר"}
_UNITS, _TEXT, _TRI = {}, {}, {}
_A = r'(<a class="ref" href="https://www\.sefaria\.org/)'
# Bavli: Tractate.8b ; Yerushalmi: Jerusalem_Talmud_Tractate.2.12 (a chapter alone, or a range, is not matched)
LINK = re.compile(_A + r'(?:(?P<jt>Jerusalem_Talmud_[A-Z][A-Za-z_]*?)\.(?P<c>\d+)\.(?P<h>\d+)'
                  r'|(?P<bt>[A-Z][A-Za-z_]*?)\.(?P<daf>\d+)(?P<side>[ab]))"')
ROW = re.compile(r'<div class="row\b[^"]*"[^>]*>')
P_EN = re.compile(r'<p class="en"[^>]*>(.*?)</p>', re.S)
P_HE = re.compile(r'<p class="he\b[^"]*"[^>]*>(.*?)</p>', re.S)
FOLDER = {"bt": "Bavli", "jt": "Yerushalmi"}
SEGMENTED = re.compile(r'(href="https://www\.sefaria\.org/(?:Jerusalem_Talmud_[A-Za-z_]+\.\d+\.\d+|[A-Z][A-Za-z_]*\.\d+[ab]))'
                       r'\.\d+(?:-\d+)?"')


def words(s):
    """Hebrew words, normalized for matching: no tags, points, punctuation or brackets; vav and yod dropped inside
    a word (older prints often write defectively, the Vilna print plene); final letters as ordinary letters."""
    s = re.sub(r"<[^>]+>|&nbsp;|‹[^›]*›|\{[^}]*\}", " ", s)
    s = re.sub("[־׀׃]", " ", s)
    s = re.sub("[֑-ׇ]", "", s)
    s = s.translate(str.maketrans("ךםןףץ", "כמנפצ"))
    out = []
    for w in re.findall(r"[א-ת'\"]+", s):
        w = w.replace("'", "").replace('"', "")
        if len(w) > 2:
            w = w[0] + re.sub("[וי]", "", w[1:])
        if w:
            out.append(w)
    return out


def longest_run(a, b):
    """(length, end) of the longest common run of words of a and b; end: the index in b of its last word."""
    pos = {}
    for j, y in enumerate(b):
        pos.setdefault(y, []).append(j)
    best, end, prev = 0, -1, {}
    for x in a:
        cur = {}
        for j in pos.get(x, ()):
            n = cur[j] = prev.get(j - 1, 0) + 1
            if n > best:
                best, end = n, j
        prev = cur
    return best, end


def work_text(kind, name):
    """Sefaria's text array of a Bavli tractate ("Nedarim") or Yerushalmi tractate ("Jerusalem Talmud Taanit")."""
    key = (kind, name)
    if key not in _TEXT:
        f = paths.corpus(FOLDER[kind], f"{name}.json")
        _TEXT[key] = json.loads(f.read_text(encoding="utf-8"))["text"] if f.is_file() else None
    return _TEXT[key]


def _segs(lst):
    return [words(x) if isinstance(x, str) else [] for x in lst]


def unit_segments(kind, name, a, b):
    """The segments (word lists) of a Bavli page side (a = daf, b = "a"/"b") or a Yerushalmi halakhah (a = chapter,
    b = halakhah); [] if it is not on disk."""
    key = (kind, name, a, b)
    if key not in _UNITS:
        tx, segs = work_text(kind, name), []
        if tx:
            if kind == "bt":
                i = 2 * a - 2 + (b == "b")
                if 0 <= i < len(tx) and isinstance(tx[i], list):
                    segs = _segs(tx[i])
            elif 1 <= a <= len(tx) and isinstance(tx[a - 1], list) and 1 <= b <= len(tx[a - 1]) \
                    and isinstance(tx[a - 1][b - 1], list):
                segs = _segs(tx[a - 1][b - 1])
        _UNITS[key] = segs
    return _UNITS[key]


def trigram_counts(kind):
    """How often each three-word group occurs in the whole Bavli or Yerushalmi (made once, when first needed)."""
    if kind not in _TRI:
        c = Counter()

        def walk(x):
            if isinstance(x, str):
                w = words(x)
                c.update(zip(w, w[1:], w[2:]))
            elif isinstance(x, list):
                for y in x:
                    walk(y)
        for f in sorted(paths.corpus(FOLDER[kind]).glob("*.json")):
            walk(work_text(kind, f.stem))
        _TRI[kind] = c
    return _TRI[kind]


def rare(kind, run):
    """True if one three-word group of the run occurs at most MAX_COMMON times: in the Bavli for a Bavli link; in
    both Talmuds for a Yerushalmi link (the Yerushalmi alone is about a third of the size, so its counts are too low
    a bar: "בית דין של" occurs 10 times in it and 58 times in the Bavli)."""
    kinds = ("bt",) if kind == "bt" else ("bt", "jt")
    cs = [trigram_counts(k) for k in kinds]
    return any(sum(c[g] for c in cs) <= MAX_COMMON for g in zip(run, run[1:], run[2:]))


def _decide(kind, segs, he_words, first=1):
    """(location or None, best run, segment numbers with that run) over segs, numbered from `first`."""
    runs = [longest_run(he_words, s) for s in segs]
    best = max(r for r, _ in runs)
    idx = [k + first for k, (r, _) in enumerate(runs) if r == best]
    if best < MIN_RUN:
        return None, best, idx
    end = runs[idx[0] - first][1]
    run = segs[idx[0] - first][end - best + 1:end + 1]
    while run and run[-1] in CUT_NAME:
        run = run[:-1]
    if len(run) < MIN_RUN or (len(run) <= COMMON_UPTO and not rare(kind, run)):
        return None, best, idx
    if len(idx) == 1:
        return f"{idx[0]}", best, idx
    if len(idx) == 2 and idx[1] == idx[0] + 1:
        return f"{idx[0]}-{idx[1]}", best, idx
    return None, best, idx


def locate(kind, name, a, b, he_words):
    """(segment location or None, best run, segment numbers with that run); best run -1 if the unit is not on disk.

    Yerushalmi: segment 1 of a halakhah is often the Mishnah ("משנה: ..."). A link to the Yerushalmi means its
    Gemara, and a row that quotes the Mishnah as well would match the Mishnah block (Arukh, ורד: "Yerushalmi
    Shevi'it 7:2" went to 7:2:1, the Mishnah, not to 7:2:7, Nathan's quotation). So the Mishnah block is used only
    when no other segment of the halakhah matches clearly (16-Dec-2026)."""
    segs = unit_segments(kind, name, a, b)
    if not segs:
        return None, -1, []
    if not he_words:
        return None, 0, []
    if kind == "jt" and len(segs) > 1 and segs[0][:1] == ["משנה"]:
        got = _decide(kind, segs[1:], he_words, first=2)
        if got[0]:
            return got
    return _decide(kind, segs, he_words)


def point(en_html, he_text, stats=None, report=None):
    """en_html with each single-side Bavli link and each Yerushalmi halakhah link pointed at its segment, where the
    match is clear. stats: a dict that gets counts per kind ("bt links", "bt segment", "jt links", ...)."""
    he = words(he_text)

    def one(m):
        if m.group("bt"):
            kind, name, a, b = "bt", m.group("bt").replace("_", " "), int(m.group("daf")), m.group("side")
            shown = f"{name} {a}{b}"
        else:
            kind, name, a, b = "jt", m.group("jt").replace("_", " "), int(m.group("c")), int(m.group("h"))
            shown = f"{name} {a}:{b}"
        loc, best, idx = locate(kind, name, a, b, he)
        if best < 0:  # not on disk (a Mishnah or Bible link has another form), or no corpus
            return m.group(0)
        if stats is not None:
            stats[f"{kind} links"] = stats.get(f"{kind} links", 0) + 1
            stats[f"{kind} segment"] = stats.get(f"{kind} segment", 0) + bool(loc)
        if report is not None:
            report.append((shown, best, idx, loc))
        if not loc:
            return m.group(0)
        return m.group(0)[:-1] + f".{loc}" + '"'

    return LINK.sub(one, en_html)


def point_page(html, stats=None, report=None):
    """point() over every row of a built page (a row: div.row with p.en and p.he)."""
    if 'class="ref"' not in html or 'class="row' not in html or not paths.corpora():
        return html
    starts = [m.start() for m in ROW.finditer(html)]
    out, pos = [], 0
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(html)
        row = html[s:e]
        he, en = P_HE.search(row), P_EN.search(row)
        if he and en and LINK.search(en.group(1)):
            rep = [] if report is not None else None
            new = point(en.group(1), he.group(1), stats, rep)
            if rep:
                rid = re.search(r'\bid="([^"]+)"', row[:300])
                report.extend((rid.group(1) if rid else "?", *r) for r in rep)
            row = row[:en.start(1)] + new + row[en.end(1):]
        out.append(html[pos:s] + row)
        pos = e
    out.append(html[pos:])
    return "".join(out)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    docs = Path(argv[0])
    stats, report = {}, []
    for p in sorted(docs.rglob("*.html")):
        rep = []
        t = p.read_text(encoding="utf-8")
        point_page(SEGMENTED.sub(r'\1"', t) if "--again" in argv else t, stats, rep)
        report.extend((p.name, *r) for r in rep)
    g = stats.get
    print(f"{docs}: Bavli links in rows {g('bt links', 0)}, to a segment {g('bt segment', 0)}; "
          f"Yerushalmi {g('jt links', 0)}, to a segment {g('jt segment', 0)}")
    if "--report" in argv:
        for r in report:
            print("  ", *r)


if __name__ == "__main__":
    main()
