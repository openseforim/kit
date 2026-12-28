"""Lint a reader's sources for the mechanical faults that the proofreading rules (AGENTS.md, NEW_READER.md) ask for
again and again, before a human or a review agent reads the part. Every finding is a warning to look at, not an
error: a name or a number can be right where the rule usually catches a fault.

    py -3.13 -m oskit.lint <reader>                 all rules, all parts
    py -3.13 -m oskit.lint <reader> --part 12       one part (its English, notes and pages)
    py -3.13 -m oskit.lint <reader> --rule terms    one rule (several: --rule terms --rule years)
    py -3.13 -m oskit.lint <reader> --strict        exit status 1 when there is a finding (for CI)

The rules:
  terms       unmodernized medieval and early-modern terms in the English: Ishmael and Edom (for the Muslims and
              the Christians), Hagar, "era of contracts", "holy tongue". R. Ishmael, Ishmael son of ..., and the
              like are left out; the rest is shown with its context, for a reader to judge
  calques     source grammar in English words ("it follows for us", "minds were at rest", "under the hands of"): the table
              "Source grammar in English words" of docs/TRANSLATION-RULES.md
  spelling    UK spelling (the house style is US spelling; quotations and titles keep theirs)
  thus-far    "thus far his words" or "thus far [his words]" right after a closing quotation mark (the quotation
              mark already closes the quotation)
  years       a Jewish year of four digits (4xxx or 5xxx), or the word "millennium", with no common-era bracket
              ("5426 [1665/66]", "5426⚠10 [1 or 31 March 1666]") after it; "the fifth millennium" with no bracket
              in the rest of its sentence
  catchword   the catchword of the print kept twice: the last word of the main text of data/he/pNNN.txt is the
              first word of the next page file
  warn-marks  the ⚠n marks of the English (data/en/part-NN.en.txt and .fn.en.txt) against part-NN.notes.json: a
              mark with no note, a note with no mark, a mark used twice, a number missing between 1 and the highest
              (the order of the marks in the text is not checked: some readers number the notes as they were made)

The reader's files are found as oskit.prose lays them out (data/en/part-NN.en.txt, data/en/part-NN.fn.en.txt,
data/en/part-NN.notes.json, data/he/<stem>.txt); English and notes files elsewhere under data/ with the same names
are read too. The run takes well under a second for a reader of some 30 parts.
"""
import argparse
import json
import re
import sys
from pathlib import Path

RULES = ("terms", "calques", "spelling", "thus-far", "years", "catchword", "warn-marks")

# --- terms -------------------------------------------------------------------------------------------------------
# (pattern, what to write instead); the patterns are matched without regard to case except for the names
TERMS = [
    (re.compile(r"\bIshmael(?:ites?)?\b"), "the Muslims / the Arabs (if not the biblical or rabbinic name)"),
    (re.compile(r"\bEdom(?:ites?)?\b"), "the Christians / Christendom / Rome (if not the biblical name)"),
    (re.compile(r"\bHagar(?:enes?|ites?)?\b"), "the Muslims (if not the biblical Hagar)"),
    (re.compile(r"\bera of (?:the )?contracts\b", re.I), "the Seleucid era"),
    (re.compile(r"\bholy tongue\b", re.I), "Hebrew"),
]
# a rabbinic or biblical person: "R. Ishmael", "Rabbi Ishmael", "Ishmael son of", "Ishmael ben", "Ishmael b."
TERM_SKIP = re.compile(r"(?:\b(?:R\.|Rabbi|Rav|Rabban|Rebbe)\s+(?:\w+\s+){0,2}$)", re.I)
TERM_SKIP_AFTER = re.compile(r"^\s*(?:son of|ben\b|b\.|bar\b|the son of|Ba'al|ha-)", re.I)

# --- calques and spelling (docs/TRANSLATION-RULES.md, 28-Dec-2026) ---------------------------------------------------
CALQUES = [
    (re.compile(r"\bit follows for us\b", re.I), "it follows that / this shows us that"),
    (re.compile(r"\bminds? (?:was|were|is|are|would be)(?: not)? at rest\b", re.I), "satisfied"),
    (re.compile(r"\bunder the hands? of\b", re.I), "through / in the hands of"),
    (re.compile(r"\bthe events? that befell\b", re.I), "what happened to"),
    (re.compile(r"\bissues of (?:life|death)\b", re.I), "wellsprings of life"),
    (re.compile(r"\bcross(?:ed|ing)? (?:\w+ ){0,2}crossings?\b", re.I), "cross at ... places"),
    (re.compile(r"\b(?:to|for) the Name\b(?! of)"), "God (if the Name itself is not the subject)"),
]
UK = re.compile(r"\b(?:(?:dis)?hono|colo|favo|labo|neighbo|behavio|endeavo|splendo|rumo|vigo|harbo|savio|armo|odo|flavo)ur\w*|"
                r"\b(?:cent|theat|lust|meag|sepulch|fib)re\b|\b(?:licen|defen|offen|preten)ce\b|\bplough\w*|\bgrey\b|\bsceptic\w*|"
                r"\b(?:travel|cancel|label|model|counsel|quarrel|marvel|level)l(?:ed|ing|er|ers|or|ors)\b", re.I)

# --- thus far ------------------------------------------------------------------------------------------------------
THUS_FAR = re.compile(r"[\"”’']\s*[,.;:]?\s*[—–-]?\s*thus far,?\s*(?:\[\s*his words\s*\]|his words)", re.I)

# --- years ---------------------------------------------------------------------------------------------------------
YEAR = re.compile(r"(?<![\d.,/:\-–])\b([45]\d{3})\b(?![\d,.]\d)")
# what may stand between the year and its bracket: a ⚠ mark, a footnote token, a quotation mark, a comma
YEAR_GAP = r"(?:\s|⚠\d+|\{[^}]*\}|[\"”’')*,])*"
CE_BRACKET = re.compile(YEAR_GAP + r"\[[^\]]*\b\d{3,4}\b[^\]]*\]")
# a number that is not a year: a page, a line, a count
NOT_YEAR_BEFORE = re.compile(r"(?:\b(?:p|pp|fol|fols|no|nos|n|nn|l|ll|col|cols|vol|§|leaf|leaves)\.?|[§#])\s*$", re.I)
NOT_YEAR_AFTER = re.compile(r"^\s*(?:lines?|words?|pages?|leaves|columns?|times|people|men|souls|letters|verses|entries|references|segments|names|items|files|tokens|characters)\b", re.I)
MILLENNIUM = re.compile(r"\b(?:fourth|fifth|sixth|seventh|4th|5th|6th|7th)\s+millenni(?:um|a)\b", re.I)

# --- ⚠ marks -------------------------------------------------------------------------------------------------------
WARN = re.compile(r"⚠(\d+)")

# --- catchwords ----------------------------------------------------------------------------------------------------
HE_WORD = re.compile(r"[\u05d0-\u05ea\u0591-\u05c7\"'׳״]+")
POINTS = re.compile(r"[\u0591-\u05c7]")


class Finding:
    __slots__ = ("rule", "path", "line", "msg", "context")

    def __init__(self, rule, path, line, msg, context=""):
        self.rule, self.path, self.line, self.msg, self.context = rule, path, line, msg, context

    def __str__(self):
        where = f"{self.path}:{self.line}" if self.line else str(self.path)
        return f"{where}: [{self.rule}] {self.msg}" + (f"  | {self.context}" if self.context else "")


def _context(text, start, end, width=40):
    a, b = max(0, start - width), min(len(text), end + width)
    s = ("…" if a else "") + text[a:b] + ("…" if b < len(text) else "")
    return " ".join(s.split())


def _part_num(path):
    m = re.match(r"part-(\d+)\.", path.name)
    return int(m.group(1)) if m else None


def _rel(root, p):
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


# --- the rules on the English --------------------------------------------------------------------------------------
def check_terms(text, path):
    out = []
    for lno, line in enumerate(text.splitlines(), 1):
        for pat, instead in TERMS:
            for m in pat.finditer(line):
                if m.group(0).lower().startswith(("ishmael", "edom", "hagar")):
                    if TERM_SKIP.search(line[:m.start()]) or TERM_SKIP_AFTER.match(line[m.end():]):
                        continue
                out.append(Finding("terms", path, lno, f'"{m.group(0)}": modern English is usually {instead}',
                                   _context(line, m.start(), m.end())))
    return out


def check_calques(text, path):
    return [Finding("calques", path, lno, f'"{m.group(0)}": natural English is usually "{instead}"', _context(line, m.start(), m.end()))
            for lno, line in enumerate(text.splitlines(), 1) for pat, instead in CALQUES for m in pat.finditer(line)]


def check_spelling(text, path):
    return [Finding("spelling", path, lno, f'"{m.group(0)}": the house style is US spelling', _context(line, m.start(), m.end()))
            for lno, line in enumerate(text.splitlines(), 1) for m in UK.finditer(line)]


def check_thus_far(text, path):
    out = []
    for lno, line in enumerate(text.splitlines(), 1):
        for m in THUS_FAR.finditer(line):
            out.append(Finding("thus-far", path, lno, '"thus far [his words]" right after a closing quotation mark',
                               _context(line, m.start(), m.end())))
    return out


def check_years(text, path):
    out = []
    for lno, line in enumerate(text.splitlines(), 1):
        for m in YEAR.finditer(line):
            before, after = line[:m.start()], line[m.end():]
            if NOT_YEAR_BEFORE.search(before) or NOT_YEAR_AFTER.match(after):
                continue
            if before.rstrip().endswith("[") or re.search(r"\[[^\]]*$", before):
                continue  # inside a bracket: a common-era year or a reference
            if CE_BRACKET.match(after):
                continue
            out.append(Finding("years", path, lno, f"year {m.group(1)} with no [common-era] bracket after it",
                               _context(line, m.start(), m.end())))
        for m in MILLENNIUM.finditer(line):
            # the bracket may stand anywhere in the rest of the sentence
            rest = re.split(r"(?<=[.!?])\s", line[m.end():], maxsplit=1)[0]
            if not re.search(r"\[[^\]]*\b\d{3,4}\b", rest):
                out.append(Finding("years", path, lno, f'"{m.group(0)}" with no [common-era] bracket in the sentence',
                                   _context(line, m.start(), m.end())))
    return out


def check_warn_marks(en_files, notes_file, root):
    """The ⚠ marks of one part (its .en.txt and .fn.en.txt) against its notes file."""
    out = []
    seen = {}
    for f in en_files:
        for lno, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in WARN.finditer(line):
                n = int(m.group(1))
                if n in seen:
                    out.append(Finding("warn-marks", _rel(root, f), lno, f"⚠{n} used twice (first at {seen[n]})",
                                       _context(line, m.start(), m.end())))
                else:
                    seen[n] = f"{_rel(root, f)}:{lno}"
    notes = {}
    if notes_file and notes_file.exists():
        try:
            data = json.loads(notes_file.read_text(encoding="utf-8"))
            notes = {int(k): v for k, v in data.items() if str(k).isdigit()}
        except (ValueError, AttributeError) as ex:
            out.append(Finding("warn-marks", _rel(root, notes_file), 0, f"notes file cannot be read: {ex}"))
            return out
    elif seen:
        out.append(Finding("warn-marks", _rel(root, en_files[0]), 0,
                           f"⚠ marks {sorted(seen)} but no notes file ({notes_file.name if notes_file else '?'})"))
        return out
    for n in sorted(set(seen) - set(notes)):
        out.append(Finding("warn-marks", seen[n].rsplit(":", 1)[0], int(seen[n].rsplit(":", 1)[1]),
                           f"⚠{n} has no note in {notes_file.name}"))
    for n in sorted(set(notes) - set(seen)):
        out.append(Finding("warn-marks", _rel(root, notes_file), 0, f"note {n} has no ⚠{n} in the English"))
    every = set(seen) | set(notes)
    gaps = sorted(set(range(1, max(every) + 1)) - every) if every else []
    if gaps:
        out.append(Finding("warn-marks", _rel(root, en_files[0]), 0,
                           f"⚠ numbers not contiguous: {', '.join(map(str, gaps))} missing (no mark, no note)"))
    return out


# --- the rule on the Hebrew pages ----------------------------------------------------------------------------------
def _main_lines(text):
    """The text lines of a page file: no '@ N' line, no headings, nothing after the footnote rule '---'."""
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s == "---":
            break
        if not s or s.startswith("@") or s.startswith("#"):
            continue
        lines.append(s)
    return lines


def _norm(word):
    return POINTS.sub("", word).strip("\"'׳״")


def check_catchwords(he_dir, root):
    out = []
    pages = sorted(p for p in he_dir.glob("*.txt"))
    prev = None
    for p in pages:
        lines = _main_lines(p.read_text(encoding="utf-8"))
        if prev is not None and lines:
            ppath, plines = prev
            last = HE_WORD.findall(plines[-1]) if plines else []
            first = HE_WORD.findall(lines[0])
            if last and first and len(_norm(last[-1])) > 1 and _norm(last[-1]) == _norm(first[0]):
                out.append(Finding("catchword", _rel(root, ppath), 0,
                                   f"last word {last[-1]} is also the first word of {p.name}: the catchword kept twice?",
                                   f"…{plines[-1][-40:]} / {lines[0][:40]}…"))
        prev = (p, lines)
    return out


# --- the run -------------------------------------------------------------------------------------------------------
def find_files(root, part=None):
    """The English files of each part: {part: {"en": [...], "notes": path or None}}."""
    parts = {}
    data = root / "data"
    for f in sorted(data.rglob("part-*.en.txt")) if data.exists() else []:
        n = _part_num(f)
        if n is None or (part is not None and n != part):
            continue
        d = parts.setdefault((f.parent, n), {"en": [], "notes": None})
        d["en"].append(f)
    for (folder, n), d in parts.items():
        d["en"].sort(key=lambda f: (".fn." in f.name, f.name))  # the text first, then the footnotes
        d["notes"] = folder / f"part-{n:02d}.notes.json"
    return parts


def lint(root, rules=RULES, part=None):
    root = Path(root)
    out = []
    parts = find_files(root, part)
    for (folder, n), d in sorted(parts.items(), key=lambda x: (str(x[0][0]), x[0][1])):
        for f in d["en"]:
            text = f.read_text(encoding="utf-8")
            rel = _rel(root, f)
            if "terms" in rules:
                out += check_terms(text, rel)
            if "calques" in rules:
                out += check_calques(text, rel)
            if "spelling" in rules:
                out += check_spelling(text, rel)
            if "thus-far" in rules:
                out += check_thus_far(text, rel)
            if "years" in rules:
                out += check_years(text, rel)
        if "warn-marks" in rules and (d["notes"].exists() or any(WARN.search(f.read_text(encoding="utf-8"))
                                                                  for f in d["en"])):
            out += check_warn_marks(d["en"], d["notes"], root)
    if "catchword" in rules and (root / "data" / "he").is_dir() and part is None:
        out += check_catchwords(root / "data" / "he", root)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m oskit.lint", description=__doc__.split("\n\n")[0])
    ap.add_argument("reader", help="the reader's folder")
    ap.add_argument("--rule", action="append", choices=RULES, help="run only this rule (may be given again)")
    ap.add_argument("--part", type=int, help="only this part (the catchword rule runs only without --part)")
    ap.add_argument("--strict", action="store_true", help="exit status 1 when there is a finding")
    a = ap.parse_args(argv)
    root = Path(a.reader)
    if not root.is_dir():
        ap.error(f"no such folder: {root}")
    found = lint(root, tuple(a.rule) if a.rule else RULES, a.part)
    for f in found:
        print(f)
    counts = {}
    for f in found:
        counts[f.rule] = counts.get(f.rule, 0) + 1
    print(f"{len(found)} finding(s)" + (": " + ", ".join(f"{k} {v}" for k, v in counts.items()) if counts else ""),
          file=sys.stderr)
    return 1 if (a.strict and found) else 0


if __name__ == "__main__":
    sys.exit(main())
