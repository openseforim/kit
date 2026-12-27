"""The short references of the readers ("[Gen 24:14]", "[b. BK 38b]" in span.ref) as links to Sefaria, for the download files.

On the site these references are plain text in the page; its script assets/os-verses.js finds them and makes them buttons. An
EPUB or a PDF has no script, so the export makes the same links here. The tables (names of books and tractates, the number of
verses of each chapter) are read from that script, so there is one copy of them. Without the site clone no link is made."""
import re
from functools import lru_cache
from urllib.parse import quote, unquote, urlparse

from bs4 import NavigableString

from oskit import paths

SEFARIA = "https://www.sefaria.org/"
PREFIX = {"b": "", "m": "Mishnah ", "y": "Jerusalem Talmud ", "t": "Tosefta "}


def one_of(d):
    return "|".join(re.escape(k) for k in sorted(d, key=len, reverse=True))


class Refs:
    """The rules of os-verses.js (its text is js)."""

    def __init__(self, js):
        def table(name):
            body = re.search(rf"var {name} = \{{(.*?)\n  \}};", js, re.S).group(1)
            return dict(re.findall(r'"([^"]+)": "([^"]+)"', re.sub(r"(?m)//.*$", "", body)))
        self.books = table("BOOKS")
        self.books |= {v: v for v in self.books.values()}
        self.tract, self.midrash = table("TRACT"), table("MIDRASH")
        self.verses = {b: [int(n) for n in v.split()] for b, v in table("VERSES").items()}
        self.find = re.compile(
            rf"((?:Rashi|Ibn Ezra|Ramban|Radak) on )?\b({one_of(self.books)}) (\d+)(?::(\d+)(?:[–-](\d+))?)?(?![\w:])"
            r"|\b([bmyt])\. ([A-ZḤ][\w'ḥḤ.]*(?: [A-Z][\w'.]*)?) (\d+[ab]?(?::\d+)?(?:[–-]\d+[ab]?|[–-][ab])?)(?![\w:])"
            rf"|\b({one_of(self.midrash)}) (\d+(?::\d+)?)(?![\w:])")

    def verse(self, book, ch, v="", end="", before=""):
        """verseRef(): "Genesis 24:14", or None when the book has no such verse."""
        n = self.verses[book]
        if book == "Ezra" and re.search(r"(?:\d|I|V)\s*$", before):
            return None
        if not 0 < int(ch) <= len(n):
            return f"Yalkut Shimoni on Nach {ch}" if "Yalkut" in before and not v and list(self.verses).index(book) > 4 else None
        if v and not 0 < int(v) <= n[int(ch) - 1]:
            return None
        end = min(int(end), n[int(ch) - 1]) if end else 0
        return f"{book} {ch}" + (f":{v}" + (f"-{end}" if end > int(v) else "") if v else "")

    def parse(self, t):
        """[(start, end, Sefaria reference)] of a text, as sefariaRef() finds them."""
        out = []
        for m in self.find.finditer(t):
            r = None
            if m[2]:
                before = t[:m.start()]
                one = m[2] == "Obad" and not m[4]  # a book of one chapter: the number is the verse
                r = self.verse(self.books[m[2]], "1", m[3], "", before) if one else \
                    self.verse(self.books[m[2]], m[3], m[4] or "", m[5] or "", before)
                if r and m[1] and not r.startswith("Yalkut"):
                    r = m[1] + r
            elif m[6] and m[7] != "Yoḥai":  # "R. Simeon b. Yoḥai 12:6"
                name = self.tract.get(m[7], m[7])
                loc = re.sub(r"^(\d+)([ab])-([ab])$", r"\1\2-\1\3", m[8].replace("–", "-"))
                r = ("" if name == "Pirkei Avot" else PREFIX[m[6]]) + name + " " + loc
            elif m[9]:
                r = self.midrash[m[9]] + " " + m[10]
            if r:
                out.append((m.start(), m.end(), r))
        return out

    def missing(self, href):
        """A Bible link to a verse that does not exist (a misprint of the old book): the site shows it without a link."""
        if not href.startswith(SEFARIA):
            return False
        path = re.sub(r"[_\s]+", " ", unquote(urlparse(href).path.lstrip("/")))
        m = re.fullmatch(r"(.+?)[ .](\d+)(?:[.:](\d+))?(?:-(\d+))?", path)
        return bool(m and m[1] in self.verses and not self.verse(m[1], m[2], m[3] or "", m[4] or ""))


@lru_cache(maxsize=1)
def rules():
    site = paths.site_root()
    js = site / "assets" / "os-verses.js" if site else None
    if not js or not js.is_file():
        print("  verse_refs: no assets/os-verses.js, the short references get no link", flush=True)
        return None
    return Refs(js.read_text(encoding="utf-8"))


def address(ref):
    """ "I Samuel 26:24" -> https://www.sefaria.org/I_Samuel.26.24"""
    title, loc = ref.rsplit(" ", 1)
    return SEFARIA + quote(title.replace(" ", "_") + "." + loc.replace(":", "."), safe="/._-',")


def add_links(soup, r=None):
    """The links of os-verses.js in a parsed page, in place; the words do not change. Returns their number."""
    r = r or rules()
    if r is None:
        return 0
    n = 0
    for a in soup.select('a.ref[href*="sefaria.org/"]'):
        if r.missing(a["href"]):
            a.unwrap()
    for span in soup.select("span.ref"):
        if span.find(["a", "button"]) or span.find_parent(["a", "header", "footer", "details"]):
            continue
        nodes, at = [], 0
        for s in span.find_all(string=True):
            nodes.append((at, s))
            at += len(s)
        found = r.parse("".join(s for _, s in nodes))
        for start, s in nodes:
            inside = [(a - start, b - start, ref) for a, b, ref in found if start <= a and b <= start + len(s)]
            if not inside:
                continue
            new, last = [], 0
            for a, b, ref in inside:
                link = soup.new_tag("a", href=address(ref))
                link["class"] = ["ref"]
                link.string = str(s)[a:b]
                new += [NavigableString(str(s)[last:a]), link]
                last = b
                n += 1
            s.replace_with(*new, NavigableString(str(s)[last:]))
    return n
