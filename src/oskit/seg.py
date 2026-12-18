"""Sentence alignment of a part: the reader can show each paragraph row as sentence pairs, the source beside the
English that translates it (the Display option "Sentences" of the site).

A reader makes a subclass of Aligner in its scripts/seg_align.py, gives the rows of a part, and starts the
commands:

    from oskit import seg
    import build_site as B

    class Align(seg.Aligner):
        DASH = "all"

    A = Align(ROOT, B)      # a reader of oskit.prose; a reader with other data gives title() and rows_of() itself
    if __name__ == "__main__":
        A.cli()

The commands (py -3.13 -I scripts/seg_align.py <command> NN):
  dump NN      -> data/seg/part-NN.dump.txt: each paragraph row, its source pieces H1.. and its English pieces E1..
  check NN     fills the rows with one piece on a side into data/seg/part-NN.align.txt and checks every line
               (all pieces, in order); lists the rows that are missing and the errors
  apply NN     reads data/seg/part-NN.align.txt, checks it, writes data/seg/part-NN.seg.json (read by the build)
  refjobs NN   after apply: writes data/seg/part-NN.refjobs.txt, the pairs that are too long (more than WORDS
               English words, 2 or more English sentences)
  refapply NN  reads data/seg/part-NN.refine.txt (lines `J3: E1 > words | E2-4 > words`), finds the places of the
               source words and writes part-NN.refine.json (apply then uses it)

Both sides are cut into small pieces by punctuation (more cuts than needed is harmless). A person or an agent then
writes data/seg/part-NN.align.txt, one line for each row that has more than one piece on a side:

  u3: H1-2=E1 | H3=E2-3 | H4-6=E4

The groups must cover all H and all E pieces of the row, in order (the alignment is monotone; where the source and
the translation change the order, make one larger group). A row that is not listed stays one paragraph.
seg.json keeps the cut positions (characters) in the source row and in the English block, with a hash of each.
When a text fix changes a row later, its hash no longer matches and the build shows that row as one paragraph (and
says so), until the row is aligned again.

The settings of a subclass:
  DASH     what a spaced em dash does: "all" = it ends a piece and begins the next (Frankel strings clauses with
           " — "); "sentence" = only a dash after a sentence end (". — And") does; None = a dash cuts nothing
  WORDS    a pair with more English words than this is a job for refjobs (default 200)
  MIN_HE, MIN_EN   a piece has at least this number of words (default 4 and 3)
  SRC      the language of the source: "he" (default), or "de" for a source in Latin letters (Zunz): its pieces
           are cut by the rules of the English (a capital letter after the stop, the abbreviations)
  STOPS_SRC    the marks that end a sentence of the source (default ".?!"; ".?!:" where a colon ends a sentence)
  SRC_TOKENS_AFTER_STOP   True: a footnote call or a page mark after a stop of the source is skipped, and the cut
           comes after it (default: no cut there)
  OPEN, CLOSE, ABBR, STARTERS   brackets with no cut inside; words that end with a period but do not end a
           sentence; the marks that can begin an English (or German) sentence
  REFJOBS_ALL_ROWS   True: refjobs also takes a row that has no alignment yet (one pair that is too long)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

OPEN, CLOSE = "([{⟦", ")]}⟧"
CLOSERS = set(")]”’\"'»")
# English words that end with a period but do not end a sentence
ABBR = {"p", "pp", "cf", "ch", "chs", "vol", "vols", "ed", "eds", "n", "nn", "v", "vv", "e.g", "i.e", "viz", "etc",
        "ibid", "col", "cols", "fol", "fols", "no", "nos", "lit", "mr", "st", "b", "m", "t", "y", "r", "rav", "sec",
        "ff", "al", "approx", "repr", "trans", "comp", "art"}
TOKEN = re.compile(r"⟦[^⟧]*⟧|\{page:[^}]*\}")


def h(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def merge_short(text, cs, minw):
    """Drop cuts that would leave a piece of fewer than minw words."""
    keep, start = [], 0
    for c in cs:
        if len(text[start:c].split()) >= minw:
            keep.append(c)
            start = c
    if keep and len(text[keep[-1]:].split()) < minw:
        keep.pop()
    return keep


def pieces(text, cs):
    b = [0] + cs + [len(text)]
    return [text[b[i]:b[i + 1]].strip() for i in range(len(b) - 1)]


def readable(s):
    s = re.sub(r"\{page:[^}]+\}\s*", "", s)
    return re.sub(r"⟦[^:⟧]+:(\d+)⟧", r"⟦\1⟧", s)


def check_line(line, nh, ne):
    """None if the line is a valid alignment of nh x ne pieces, else the error."""
    groups = [g for g in line.split("|") if g.strip()]
    if not groups:
        return "no groups"
    nexth = nexte = 1
    for g in groups:
        if "=" not in g:
            return f"group '{g.strip()}' has no '='"
        l, r = g.split("=", 1)
        ranges = []
        for s, side, n in ((l, "H", nh), (r, "E", ne)):
            m = re.fullmatch(rf"{side}(\d+)(?:-{side}?(\d+))?", s.strip())
            if not m:
                return f"cannot read '{s.strip()}'"
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            if not 1 <= a <= b <= n:
                return f"{s.strip()} is outside {side}1..{side}{n}"
            ranges.append((a, b))
        (ha, hz), (ea, ez) = ranges
        if ha != nexth or ea != nexte:
            return f"group '{g.strip()}' does not follow on (expected H{nexth} and E{nexte})"
        nexth, nexte = hz + 1, ez + 1
    if nexth != nh + 1 or nexte != ne + 1:
        return f"the groups end at H{nexth - 1}/E{nexte - 1}, the row has H{nh}/E{ne}"
    return None


def _norm(w):
    return re.sub(r"[^א-ת0-9]", "", TOKEN.sub("", w))


def he_tokens(he, norm=_norm):
    out = []
    for m in re.finditer(r"\S+", he):
        w = m.group(0)
        if TOKEN.fullmatch(w):
            continue
        nw = norm(w)
        if nw:
            out.append((m.start(), nw))
    return out


def find_anchor(toks, anchor, after, norm=_norm):
    aw = [x for x in (norm(w) for w in anchor.split()) if x][:6]
    if not aw:
        return None
    for i in range(after + 1, len(toks) - len(aw) + 1):
        if all(toks[i + j][1] == aw[j] for j in range(len(aw))):
            return i
    return None


def resolve(line, he, ne, norm=_norm):
    """[(source offset, last E of the group before)] of the inner cuts of a pair that is too long."""
    toks = he_tokens(he, norm)
    groups = [g for g in line.split("|") if g.strip()]
    nexte, last, cuts, prev_b = 1, -1, [], 0
    for gi, g in enumerate(groups):
        if ">" not in g:
            raise ValueError(f"group '{g.strip()}' has no '>'")
        l, anchor = g.split(">", 1)
        m = re.fullmatch(r"E(\d+)(?:-E?(\d+))?", l.strip())
        if not m:
            raise ValueError(f"cannot read '{l.strip()}'")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if a != nexte or b < a or b > ne:
            raise ValueError(f"'{l.strip()}' does not follow on (expected E{nexte}, E1..E{ne})")
        i = 0 if gi == 0 else find_anchor(toks, anchor, last, norm)
        if i is None:
            raise ValueError(f"the Hebrew words '{anchor.strip()}' are not found after the previous group")
        if gi:
            cuts.append((toks[i][0], prev_b))
        last, nexte, prev_b = i, b + 1, b
    if nexte != ne + 1:
        raise ValueError(f"the groups end at E{nexte - 1}, the passage has E1..E{ne}")
    return cuts


def read_lines(f):
    out = {}
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if ":" in line:
                rid, rest = line.split(":", 1)
                out[rid.strip()] = rest.strip()
    return out


class Aligner:
    DASH = None
    WORDS = 200
    MIN_HE, MIN_EN = 4, 3
    SRC = "he"
    STOPS_SRC = ".?!"
    SRC_TOKENS_AFTER_STOP = False
    OPEN, CLOSE = OPEN, CLOSE
    ABBR = ABBR
    STARTERS = "\"“‘'[(*"
    REFJOBS_ALL_ROWS = False

    def __init__(self, root, builder=None):
        """builder: the reader's build_site module (or its oskit.prose builder), with PARTS {n: (title, subtitle,
        page specs)}, parse_pages and read_blocks. A reader with other data gives title and rows_of itself."""
        self.root = Path(root)
        self.seg = self.root / "data" / "seg"
        self.B = builder

    # --- what the reader gives ----------------------------------------------------------------------------------
    def title(self, num):
        return self.B.PARTS[num][0]

    def norm(self, w):
        """A word of the source as it is compared with the first words that refine.txt gives."""
        return _norm(w)

    def rows_of(self, num):
        """[(row id, source text, English block)] for the paragraph rows of a part (headings are left out)."""
        units, _ = self.B.parse_pages(self.B.PARTS[num][2])
        en = self.B.read_blocks(self.root / "data" / "en" / f"part-{num:02d}.en.txt")
        if len(en) != len(units):
            sys.exit(f"part {num}: {len(units)} Hebrew units, {len(en)} English blocks")
        return [(f"u{i}", he, x) for i, ((kind, he), x) in enumerate(zip(units, en), 1) if kind == "p"]

    # --- the pieces ---------------------------------------------------------------------------------------------
    def cuts(self, text, lang):
        """Character offsets where a new piece starts (after a sentence end and its space), outside brackets and
        italics."""
        out, depth, ital, i, n = [], 0, False, 0, len(text)
        latin = lang in ("en", "de")  # a capital letter begins a sentence; abbreviations end with a period
        stops = ".?!" if lang == "en" else self.STOPS_SRC
        while i < n:
            c = text[i]
            if c in self.OPEN:
                depth += 1
            elif c in self.CLOSE:
                depth = max(0, depth - 1)
            elif c == "*" and lang == "en" and text[i - 1:i] != ":":
                ital = not ital  # (not the star of a footnote token {STEM:*})
            elif c in stops and depth == 0 and not ital:
                j = i + 1
                while j < n and text[j] in CLOSERS:
                    j += 1
                if lang == "en":
                    # a footnote token or a ⚠ mark right after the stop ("rules.{12} They") belongs to the sentence
                    # before
                    while True:
                        m = re.match(r"\{[^}]+\}|⚠\d+", text[j:])
                        if not m:
                            break
                        j += m.end()
                        while j < n and text[j] in CLOSERS:
                            j += 1
                elif self.SRC_TOKENS_AFTER_STOP:
                    while True:
                        m = re.match(r"⟦\d+⟧|\{page:[^}]+\}", text[j:])
                        if not m:
                            break
                        j += m.end()
                        while j < n and text[j] in CLOSERS:
                            j += 1
                if j < n and text[j] == " ":
                    k = j
                    while k < n and text[k] == " ":
                        k += 1
                    ok = k < n
                    if ok and latin:
                        word = re.search(r"([A-Za-z.]+)$", text[:i])
                        w = word.group(1).lower() if word else ""
                        nxt = text[k]
                        if c == "." and (w in self.ABBR or len(w) == 1
                                         or re.search(r"\d$", text[:i]) and (nxt.islower() or lang == "de")):
                            ok = False
                        elif not (nxt.isupper() or nxt in self.STARTERS or nxt.isdigit()):
                            ok = False
                    if ok and not latin and text[k] in "⟦{":
                        ok = False  # a footnote call or page mark right after the stop stays with the sentence before
                    if ok:
                        out.append(k)
                    i = j
                    continue
            i += 1
        if self.DASH:
            depth = 0
            for i, c in enumerate(text):
                if c in self.OPEN:
                    depth += 1
                elif c in self.CLOSE:
                    depth = max(0, depth - 1)
                elif c == "—" and depth == 0 and text[i - 1:i] == " " and text[i + 1:i + 2] == " ":
                    if self.DASH == "sentence":
                        # only a dash after a sentence end (". — And") begins a piece; a dash inside a sentence
                        # ("would suffice him — from another place too") does not
                        before = re.sub(r"(\s|⚠\d+|\{[^}]*\}|⟦[^⟧]*⟧|[\"”’')\]])+$", "", text[:i])
                        after = re.sub(r"^[—\s]+", "", text[i:])[:1]
                        if not (before[-1:] in ".?!" and not (lang == "en" and after.islower())):
                            continue
                    out.append(i)
        # a cut after ". " that falls on the dash of ". —" is the same cut
        return sorted(set(out))

    def split_row(self, he, en):
        return (merge_short(he, self.cuts(he, self.SRC), self.MIN_HE),
                merge_short(en, self.cuts(en, "en"), self.MIN_EN))

    def show_pieces(self, he, hc):
        """The source pieces of a row as the dump shows them."""
        return [readable(p) for p in pieces(he, hc)]

    def refine_row(self, he):
        """False = the extra cuts of refine.json are not used for this row."""
        return True

    # --- the commands -------------------------------------------------------------------------------------------
    def dump(self, num):
        self.seg.mkdir(parents=True, exist_ok=True)
        out = [f"# Part {num}: {self.title(num)}", "# Write the alignment to part-%02d.align.txt (see scripts/seg_align.py)" % num, ""]
        nh = ne = 0
        for rid, he, en in self.rows_of(num):
            hc, ec = self.split_row(he, en)
            hp, ep = self.show_pieces(he, hc), pieces(en, ec)
            nh += len(hp)
            ne += len(ep)
            out.append(f"======== {rid}  ({len(hp)} H, {len(ep)} E)")
            out += [f"H{i}: {p}" for i, p in enumerate(hp, 1)]
            out.append("")
            out += [f"E{i}: {p}" for i, p in enumerate(ep, 1)]
            out.append("")
        f = self.seg / f"part-{num:02d}.dump.txt"
        f.write_text("\n".join(out), encoding="utf-8")
        print(f"{f}: {nh} Hebrew pieces, {ne} English pieces")

    @staticmethod
    def _range(s, n, side, rid):
        m = re.fullmatch(rf"{side}(\d+)(?:-{side}?(\d+))?", s.strip())
        if not m:
            sys.exit(f"{rid}: cannot read '{s}'")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if not 1 <= a <= b <= n:
            sys.exit(f"{rid}: {s} is outside 1..{n}")
        return a, b

    def apply(self, num):
        f = self.seg / f"part-{num:02d}.align.txt"
        lines = {}
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if line:
                rid, rest = line.split(":", 1)
                lines[rid.strip()] = rest
        all_rows = self.rows_of(num)
        rows, single, done = {}, 0, 0
        for rid, he, en in all_rows:
            hc, ec = self.split_row(he, en)
            if rid not in lines:
                if hc or ec:
                    print(f"{rid}: not aligned ({len(hc) + 1} H, {len(ec) + 1} E), stays one paragraph")
                single += 1
                continue
            hb, eb = [0] + hc + [len(he)], [0] + ec + [len(en)]
            nh, ne = len(hb) - 1, len(eb) - 1
            nexth = nexte = 1
            hcut, ecut = [], []
            for g in [g for g in lines.pop(rid).split("|") if g.strip()]:
                if "=" not in g:
                    sys.exit(f"{rid}: group '{g}' has no '='")
                l, r = g.split("=", 1)
                ha, hz = self._range(l, nh, "H", rid)
                ea, ez = self._range(r, ne, "E", rid)
                if ha != nexth or ea != nexte:
                    sys.exit(f"{rid}: group '{g.strip()}' does not follow on (expected H{nexth} and E{nexte})")
                nexth, nexte = hz + 1, ez + 1
                if hz < nh or ez < ne:
                    hcut.append(hb[hz])
                    ecut.append(eb[ez])
            if nexth != nh + 1 or nexte != ne + 1:
                sys.exit(f"{rid}: the groups end at H{nexth - 1}/E{nexte - 1}, the row has H{nh}/E{ne}")
            if hcut:
                rows[rid] = {"he": h(he), "en": h(en), "he_cuts": hcut, "en_cuts": ecut}
                done += 1
        if lines:
            sys.exit(f"rows in the alignment file that are not paragraph rows of part {num}: {', '.join(lines)}")
        # extra cuts inside pairs that are too long (refapply), used only while the row's text is unchanged
        rf = self.seg / f"part-{num:02d}.refine.json"
        if rf.exists():
            texts = {rid: (he, en) for rid, he, en in all_rows}
            for rid, x in json.loads(rf.read_text(encoding="utf-8")).items():
                he, en = texts.get(rid, ("", ""))
                if x["he"] != h(he) or x["en"] != h(en):
                    print(f"{rid}: text changed since seg_refine.py; its extra cuts are not used")
                    continue
                if not self.refine_row(he):
                    continue
                r = rows.setdefault(rid, {"he": h(he), "en": h(en), "he_cuts": [], "en_cuts": []})
                pairs = sorted(set(zip(r["he_cuts"], r["en_cuts"])) | {tuple(p) for p in x["extra"]})
                if any(b[1] <= a[1] for a, b in zip(pairs, pairs[1:])):
                    print(f"{rid}: extra cuts out of order with the alignment; not used")
                    continue
                r["he_cuts"], r["en_cuts"] = [p[0] for p in pairs], [p[1] for p in pairs]
        out = self.seg / f"part-{num:02d}.seg.json"
        out.write_text(json.dumps({"part": num, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        pairs = sum(len(r["he_cuts"]) + 1 for r in rows.values())
        print(f"{out}: {done} rows split into {pairs} sentence pairs; {single} rows left as one paragraph")

    def check(self, num):
        f = self.seg / f"part-{num:02d}.align.txt"
        lines = read_lines(f)
        order, bad, missing = [], [], []
        for rid, he, en in self.rows_of(num):
            hc, ec = self.split_row(he, en)
            nh, ne = len(hc) + 1, len(ec) + 1
            if nh == 1 and ne == 1:
                continue
            if rid not in lines and (nh == 1 or ne == 1):
                lines[rid] = f"H1{'-' + str(nh) if nh > 1 else ''}=E1{'-' + str(ne) if ne > 1 else ''}"
            if rid not in lines:
                missing.append(f"{rid} ({nh} H, {ne} E)")
                continue
            err = check_line(lines[rid], nh, ne)
            if err:
                bad.append(f"{rid} ({nh} H, {ne} E): {err}")
            order.append(rid)
        f.write_text("".join(f"{r}: {lines[r]}\n" for r in order), encoding="utf-8")
        print(f"part {num}: {len(order)} rows in {f.name}; {len(missing)} missing; {len(bad)} with errors")
        for x in missing:
            print("  missing:", x)
        for x in bad:
            print("  ERROR:", x)
        return not bad and not missing

    def jobs_of(self, num):
        rows = {r: (he, en) for r, he, en in self.rows_of(num)}
        s = json.loads((self.seg / f"part-{num:02d}.seg.json").read_text(encoding="utf-8"))["rows"]
        out = []
        for rid, (he, en) in (rows.items() if self.REFJOBS_ALL_ROWS else [(r, rows[r]) for r in s]):
            x = s.get(rid, {"he_cuts": [], "en_cuts": []})  # a row with no alignment yet is one pair
            hb, eb = [0] + x["he_cuts"] + [len(he)], [0] + x["en_cuts"] + [len(en)]
            for g in range(len(eb) - 1):
                en_seg = en[eb[g]:eb[g + 1]]
                if len(en_seg.split()) > self.WORDS:
                    ec = merge_short(en_seg, self.cuts(en_seg, "en"), 3)
                    if ec:
                        out.append((rid, hb[g], hb[g + 1], eb[g], eb[g + 1], he, en, ec))
        return out

    def refjobs(self, num):
        out = [f"# Part {num}: oversized pairs. Answer in part-{num:02d}.refine.txt, one line per job:",
               "#   J1: E1 > first 4-6 Hebrew words | E2-3 > first 4-6 Hebrew words of the next group | ...", ""]
        js = self.jobs_of(num)
        for i, (rid, h0, h1, e0, e1, he, en, ec) in enumerate(js, 1):
            ep = pieces(en[e0:e1], ec)
            out += [f"======== J{i}  ({rid}, {len(ep)} E)", "Hebrew:", readable(he[h0:h1]), ""]
            out += [f"E{k}: {p}" for k, p in enumerate(ep, 1)] + [""]
        f = self.seg / f"part-{num:02d}.refjobs.txt"
        f.write_text("\n".join(out), encoding="utf-8")
        print(f"{f}: {len(js)} oversized pairs")

    def refapply(self, num):
        js = self.jobs_of(num)
        ans = read_lines(self.seg / f"part-{num:02d}.refine.txt")
        found, fails = {}, []
        for i, (rid, h0, h1, e0, e1, he, en, ec) in enumerate(js, 1):
            line = ans.get(f"J{i}")
            if not line:
                fails.append(f"J{i}: no answer")
                continue
            en_seg = en[e0:e1]
            b = [0] + ec + [len(en_seg)]
            try:
                cs = resolve(line, he[h0:h1], len(ec) + 1, self.norm)
            except ValueError as err:
                fails.append(f"J{i}: {err}")
                continue
            ex = [(h0 + hh, e0 + b[k]) for hh, k in cs if 0 < hh < h1 - h0 and 0 < b[k] < e1 - e0]
            if ex:
                found.setdefault(rid, []).extend(ex)
        f = self.seg / f"part-{num:02d}.refine.json"
        rows = {r: (he, en) for r, he, en in self.rows_of(num)}
        old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        for rid, extra in found.items():
            he, en = rows[rid]
            old[rid] = {"he": h(he), "en": h(en), "extra": sorted(set(map(tuple, extra)))}
        if old:
            f.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
        n = sum(len(x) for x in found.values())
        print(f"part {num}: {len(js)} jobs, {n} extra cuts in {len(found)} rows; {len(fails)} failed")
        for x in fails:
            print("  ERROR:", x)

    def cli(self, argv=None):
        sys.stdout.reconfigure(encoding="utf-8")
        argv = sys.argv[1:] if argv is None else argv
        cmds = {"dump": self.dump, "apply": self.apply, "check": self.check, "refjobs": self.refjobs,
                "refapply": self.refapply}
        if len(argv) != 2 or argv[0] not in cmds:
            sys.exit("usage: seg_align.py dump|check|apply|refjobs|refapply NN")
        sys.exit(1 if cmds[argv[0]](int(argv[1])) is False else 0)
