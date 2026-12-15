"""Check Bible references against the Sefaria Tanakh on disk (corpora/sefaria/Tanakh, beside the clones).
Shared by the readers; a reader can keep a two-line scripts/verses.py that runs this file.

Usage: py -3.13 verses.py show "Judg 14:3" "Prov 5:20"     prints the verses without vowel points
       py -3.13 verses.py find "לפידים יהלכו"               every verse that has these words in this order
       py -3.13 verses.py check data/part-01.en.txt        every [Book c:v] of the file: does the verse exist
Verse numbers are Sefaria's (the Hebrew count).
"""
import json
import re
import sys
from pathlib import Path

from oskit import paths

sys.stdout.reconfigure(encoding="utf-8")
TAN = paths.corpus("Tanakh")
ABBR = {"Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
        "Josh": "Joshua", "Judg": "Judges", "1 Sam": "I Samuel", "2 Sam": "II Samuel", "1 Kgs": "I Kings",
        "2 Kgs": "II Kings", "Isa": "Isaiah", "Jer": "Jeremiah", "Ezek": "Ezekiel", "Hos": "Hosea", "Joel": "Joel",
        "Amos": "Amos", "Obad": "Obadiah", "Jonah": "Jonah", "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk",
        "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah", "Mal": "Malachi", "Ps": "Psalms",
        "Prov": "Proverbs", "Job": "Job", "Song": "Song of Songs", "Ruth": "Ruth", "Lam": "Lamentations",
        "Eccl": "Ecclesiastes", "Esth": "Esther", "Dan": "Daniel", "Ezra": "Ezra", "Neh": "Nehemiah",
        "1 Chr": "I Chronicles", "2 Chr": "II Chronicles"}
REF = re.compile(r"((?:[12] )?[A-Z][a-z]+) (\d+):(\d+)(?:[–-](\d+))?")
_books = {}


def plain(s):
    s = re.sub(r"<[^>]+>|&nbsp;|\{[ספ]\}", " ", s)
    s = re.sub(r"[־׀׃]", " ", s)
    s = re.sub(r"[֑-ׇ]", "", s)
    return re.sub(r"\s+", " ", re.sub(r"[^א-ת ]", " ", s)).strip()


def book(name):
    if name not in _books:
        _books[name] = json.loads((TAN / f"{name}.json").read_text(encoding="utf-8"))["text"]
    return _books[name]


def verse(ab, c, v):
    try:
        return plain(book(ABBR[ab])[c - 1][v - 1])
    except (KeyError, IndexError):
        return None


def main():
    mode, args = sys.argv[1], sys.argv[2:]
    if mode == "show":
        for a in args:
            m = REF.fullmatch(a)
            for v in range(int(m.group(3)), int(m.group(4) or m.group(3)) + 1):
                print(f"{m.group(1)} {m.group(2)}:{v}  {verse(m.group(1), int(m.group(2)), v)}")
    elif mode == "find":
        for a in args:
            pat = re.compile(r"(?<![א-ת])" + r"[א-ת]* (?:[א-ת]+ ){0,2}?[א-ת]*".join(map(re.escape, plain(a).split())))
            print(f"== {a}")
            for ab, name in ABBR.items():
                for ci, ch in enumerate(book(name)):
                    for vi, t in enumerate(ch):
                        if pat.search(plain(t)):
                            print(f"   {ab} {ci + 1}:{vi + 1}  {plain(t)[:110]}")
    elif mode == "check":
        text = Path(args[0]).read_text(encoding="utf-8")
        bad = 0
        refs = set()
        for br in re.findall(r"\[([^\]]+)\]", text):
            for m in REF.finditer(br):
                refs.add(m.group(0))
                for v in range(int(m.group(3)), int(m.group(4) or m.group(3)) + 1):
                    if m.group(1) not in ABBR or verse(m.group(1), int(m.group(2)), v) is None:
                        bad += 1
                        print(f"NOT FOUND: {m.group(0)}")
        print(f"{len(refs)} different references, {bad} not found")


if __name__ == "__main__":
    main()
