"""oskit.german: the builder of a German scholarly work with notes, German beside English (since kit 0.24.0; made for Krauss's
*Archäologie*, meant also for Bacher). A dictionary (Krauss's *Lehnwörter*, the *Arukh*) has a form of its own.

A reader's scripts/build_site.py is a small subclass of Reader with the facts of the work, and calls `MyReader(ROOT).main()`.

Files that the builder reads, all in data/:
  plan.json            the chapters: n, en, de, vol, parts [{key, letter, sub, en, de, from, to, ...}]
  layout.json          the pages of the site: key, file, sections [[slug, name, words], ...], sub, from, to; a page is made when all its
                       sections are finished
  entries/<slug>/      de.json and en.json: main [{sec, para, page, type, text}], notes [{marker, page, text}], trans_notes [{id, text}]
  section-names.txt    "12 The name of § 12" (without the file there are no names of paragraphs)
  images.json          volume -> printed page -> number of the image of the scan
  page-starts.json     [{vol, page, in: "main" | "notes"}]
  notes-head.json      (optional) a footnote of the print on the notes themselves
  figures.json         (optional) the pictures; the image files are in docs/figures/

The marks of a text: ^{12}) a note, {tn:a} a translator's note, <sup>12</sup> a note called a second time, [p. 12] the page of the print begins,
<a r="Mishnah Peah 1:1"> a reference, <abbr t="full title"> an abbreviation, <b>, <i>. A row of the page is a run of sentences of one paragraph
(at least ROW words); each sentence keeps its partner in the other language (the Display option "Sentences")."""
import html
import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

from oskit import cite, oslib, toc, translit

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+Syriac&family=Noto+Naskh+Arabic&display=swap">\n')
HEB = re.compile(r"[\u0590-\u05ff](?:[\u0590-\u05ff'׳״]|\"(?=[\u05d0-\u05ea]))*(?:(?: \.)* [\u05d0-\u05ff](?:[\u0590-\u05ff'׳״]|\"(?=[\u05d0-\u05ea]))*)*")        # a straight " inside a word too: רד"ל
PAGE = re.compile(r"\[p\. (\d+)\]\s*")
CALL = re.compile(r"\^\{(\w+)\}\)")
GREEK = "\u0300-\u03ff\u1f00-\u1fff"
LETTER_ALONE = re.compile(rf"(?<![\w{GREEK}\[])(?<![{GREEK}] )(?<!\d, )([α-ωΑ-Ω])(?![\w{GREEK})\]]| [{GREEK}])")
FIGURE = re.compile(r'<img src="figures/([^"]+)" alt="([^"]*)">')


def on_text(page: str, fn) -> str:
    """fn on the text between the tags."""
    return "".join(x if x.startswith("<") else fn(x) for x in re.split(r"(<[^>]+>)", page))


def foreign(t: str) -> str:
    """Hebrew in its direction; Greek, Syriac and Arabic with their transliteration, a single Greek letter too."""
    t = on_text(t, lambda s: HEB.sub(lambda m: f'<bdi class="heb" lang="he" dir="rtl">{m.group(0)}</bdi>', s))

    def one(m) -> str:
        x = translit.GREEK[m[1].lower()]
        return f'<span class="nl" data-tr="{x.capitalize() if m[1].isupper() else x}" tabindex="-1">{m[1]}</span>'
    return "".join(x if x.startswith("<") else LETTER_ALONE.sub(one, x)
                   for x in re.split(r'(<span class="nl"[^>]*>.*?</span>|<[^>]+>)', translit.mark_html(t), flags=re.S))


def plain(t: str) -> str:
    return re.sub(r"<[^>]+>|\^\{\w+\}\)|\{(?:tn|ad):\w+\}|\[p\. \d+\]", "", t)


def letters(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


class Check(HTMLParser):
    """Every tag closed in order; ids unique; links inside the page have a target."""

    def __init__(self):
        super().__init__()
        self.open, self.ids, self.to, self.bad = [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in {"meta", "link", "br", "input", "img", "hr"}:
            self.open.append(tag)
        self.ids += [a["id"]] if "id" in a else []
        if a.get("href", "").startswith("#"):
            self.to.append(a["href"][1:])

    def handle_endtag(self, tag):
        if not self.open or self.open.pop() != tag:
            self.bad.append(f"</{tag}> at {self.getpos()}")


class Reader:
    # ---- the facts of the work: a reader's subclass sets them ----
    SLUG = AUTHOR = GERMAN = ""      # "krauss-archaeologie", "Samuel Krauss", "Talmudische Archäologie"
    SHORT = ""                       # for the <title> of a page: "Krauss, Talmudische Archäologie"
    CLASS = "arch"                   # the class of <main> (docs/style.css)
    ITEM = ""                        # the scan on archive.org, with {vol}
    SOURCE = ""                      # where the German text is from (HTML)
    HOME = ""                        # the index page (HTML) with {about} and {contents}
    LISTS = [("abbreviations.html", "Abbreviations and works cited")]
    ABBREVIATIONS = "The short names of {n} works and periodicals, with the full titles, and the number of places."
    ROW = 60                         # the fewest words of a row
    SEFARIA: list = []               # [(name in the text's links, Sefaria's name)]
    ONE_NOTE: dict = {}              # (chapter, call) -> the note that the print gives for two numbers ("561. 562.")
    NOT_HERE: set = set()            # (section, hash of a picture): a picture that the digital text has once too often
    ALT: dict = {}                   # hash of a picture -> its description

    # ---- what a reader may do in its own way ----
    def prepare(self, p: dict, slug: str, de: dict, en: dict) -> None:
        """Changes the rows of a section before they are built (Krauss: the marks of his addenda, a figure at its place)."""

    def own_marks(self, t: str) -> str:
        """Marks of this work alone -> HTML, in the English."""
        return t

    def after_notes(self, p: dict) -> str:
        """HTML between the notes and the translator's notes."""
        return ""

    def finish(self, rows: list) -> list:
        """The rows of a page, a last time."""
        return rows

    def where(self, p: dict, about: str) -> str:
        """The line under the title of a page."""
        c = p["chapter"]
        return f"Chapter {c['n']}, {c['en']} · {about}" if c["n"] else about

    def work(self) -> dict:
        """The content of work.json."""
        raise NotImplementedError

    # ---- the builder ----
    def __init__(self, root: Path):
        self.root, self.docs, self.used = root, root / "docs", set()
        f = root / "data/section-names.txt"
        self.names_of = dict(x.split(" ", 1) for x in f.read_text("utf-8").splitlines()) if f.exists() else {}
        self.image = self.data("images.json")               # volume -> printed page -> image file, from 0; archive.org's viewer counts one less
        self.notes_pages = {(x["vol"], x["page"]) for x in self.data("page-starts.json") if x["in"] == "notes"}
        self.plan = self.data("plan.json")
        self.parts = {p["key"]: {**p, "chapter": c} for c in self.plan for p in c["parts"]}
        self.layout, self.no_figure, self.plates = self.data("layout.json"), [], self.find_plates()
        for p in self.layout:
            p |= {k: v for k, v in self.parts[p["key"]].items() if k not in p}
            p["name"], p["file"], p["slugs"] = p["file"], p["file"] + ".html", [s[0] for s in p["sections"]]
            p["words"] = sum(s[2] for s in p["sections"])
            p["done"] = all((root / "data/entries" / s / "en.json").exists() for s in p["slugs"])
        self.words = sum(p["words"] for p in self.layout)
        self.pages = [p for p in self.layout if p["done"]]
        self.note_page: dict[tuple[str, str], str] = {}                        # (chapter, note) -> file
        for p in self.pages:
            for slug in p["slugs"]:
                for x in self.data(f"entries/{slug}/de.json")["notes"]:
                    self.note_page[p["chapter"]["n"], CALL.fullmatch(x["marker"])[1]] = p["file"]

    def data(self, name: str):
        return json.loads((self.root / "data" / name).read_text("utf-8"))

    def sefaria(self, address: str) -> str:
        for a, b in self.SEFARIA:
            address = address.replace(a, b)
        return "https://www.sefaria.org/" + re.sub(r"\s(\d+[ab]?)", r".\1", html.unescape(address)).replace(":", ".").replace(" ", "_") + "?lang=bi"

    def scan(self, vol: int, page: int) -> str:
        self.used.add((vol, page))
        label = f"{'Notes' if (vol, page) in self.notes_pages else 'Vol.'} {'I' * vol}, p. {page}"
        return (f'<a class="scanlink" href="{self.ITEM.format(vol=vol)}/page/n{self.image[str(vol)][str(page)] - 1}/mode/1up" data-scan-img="scans/v{vol}-p{page:03d}.jpg" '
                f'data-scan-label="{label}" title="Scan of {label}">p.&nbsp;{page}</a>')

    def convert(self, t: str, lang: str, vol: int, before: str = "", second=None) -> str:
        """The marks of the pieces -> HTML. `before`: the words that come before in the same paragraph (for a bare "ch. 3:2").
        `second(note)`: the page with a note that is called a second time ("" for the same page, None: not on the site yet) and the number of that note."""
        def again(m) -> str:
            page, of = second(m[1]) if second else ("", m[1])
            return f'<sup class="fn2">{m[1]}</sup>' if page is None else f'<a class="fn" href="{page}#{lang}-n{of}">{m[1]}</a>'
        t = re.sub(r"&(?!\w+;|#)", "&amp;", t)
        t = re.sub(r'(<a r="[^"]*">[^<\[]*)(\[p\. \d+\]) ?', r"\2 \1", t)       # a page that ends inside a reference: its mark before the link
        t = re.sub(r'<a r="([^"]*)">(.*?)</a>', lambda m: m[2] if m[1].startswith("plain:") else
                   f'<a class="ref sef" href="{html.escape(self.sefaria(m[1]))}">{m[2]}</a>', t)
        t = re.sub(r'<abbr t="([^"]*)">', r'<abbr title="\1">', t)
        t = CALL.sub(lambda m: f'<a class="fn" href="#{lang}-n{m[1]}" id="{lang}-r{m[1]}">{m[1]}</a>', t)
        t = re.sub(r"<sup>(\w+)</sup>", again, t)
        if lang == "en":
            t = re.sub(r"\{tn:(\w+)\}", r'<sup class="tn" id="tnr-\1"><a href="#tn-\1">\1</a></sup>', cite.link(t, before))
            t = self.own_marks(t)
            t = foreign(t)
            return PAGE.sub("", t)
        t = foreign(t)
        # the original has no transliteration (owner, 26-Dec-2026): only the marks of script and direction stay
        t = re.sub(r'<span class="nl"[^>]*>(.*?)</span>', r"\1", t, flags=re.S)
        return PAGE.sub(lambda m: self.scan(vol, int(m[1])) + " ", t)

    def find_plates(self) -> dict:
        """{the first picture of a page that has only pictures: that page}: no text begins there, so the picture carries the page number."""
        text = {(x["vol"], x["page"]) for x in self.data("page-starts.json")}
        out, seen = {}, set()
        for f in sorted((self.data("figures.json") if (self.root / "data/figures.json").exists() else []), key=lambda f: (f["volume"], f["found_page"], f["index"])):
            k = (f["volume"], f["found_page"])
            if k not in text and k not in seen and k[1] > min(q for v, q in text if v == k[0]):
                seen.add(k)
                out[f["hash"]] = k
        return out

    def write(self, name: str, head: str, body: str) -> None:
        page = oslib.HEAD_OWN_CSS.format(title=html.escape(head))
        page = page.replace("<script src", FONTS + f"<style>\n{translit.CSS}</style>\n<script src", 1) + body + "</body>\n</html>\n"
        c = Check()
        c.feed(page)
        faults = [f"open {c.open}"] * bool(c.open) + c.bad[:5] + [f"id {i} twice" for i in {i for i in c.ids if c.ids.count(i) > 1}]
        faults += [f"no target #{i}" for i in c.to if i not in c.ids]
        faults += re.findall(r"\^\{\w+\}|\{(?:tn|ad):\w*|\[p\. \d+\]|<a r=|<abbr t=", page)[:5]
        if faults:
            raise SystemExit(f"{name}: {faults}")
        (self.docs / name).write_text(page, "utf-8", newline="\n")

    def label(self, p: dict) -> str:
        return " ".join(filter(None, [p["chapter"]["n"], p["letter"], str(p["sub"] or "")])) or p["en"]

    def names(self, p: dict) -> str:
        """The first and the last § of a page, by name."""
        a, b = self.names_of[str(p["from"])], self.names_of[str(p["to"])]
        return a if a == b else f"{a} – {b[0].lower() + b[1:] if b.split()[0] in ('The', 'A') else b}"

    def build(self, p: dict) -> None:
        def second(n):
            n = self.ONE_NOTE.get((p["file"].split("-")[0], n), n)
            page = self.note_page.get((p["chapter"]["n"], n))
            return "" if page == p["file"] else page, n

        def conv(text, lang, volume, before=""):
            return self.convert(text, lang, volume, before, second)
        vol, rows, notes, trans, toc_line, n, shown = p["chapter"]["vol"], [], [], [], [], 0, 0

        def row(cls, name, left, right):
            nonlocal n
            n += 1
            return (f'<div class="row{cls}" id="u{n}" data-label="{name}"><a class="ln" href="#u{n}">{n}</a>'
                    f'<p class="he src" lang="de" dir="ltr">{left}</p><p class="en" lang="en">{right}</p></div>\n')
        for slug in p["slugs"]:
            de, en = (self.data(f"entries/{slug}/{x}.json") for x in ("de", "en"))
            self.prepare(p, slug, de, en)
            names = {t["id"]: letters(len(trans) + i) for i, t in enumerate(en["trans_notes"], 1)}
            again = lambda t: re.sub(r"\{tn:(\w+)\}", lambda m: "{tn:%s}" % names[m[1]], t)          # noqa: E731
            trans += [{"id": names[t["id"]], "text": t["text"]} for t in en["trans_notes"]]
            group: list = []

            def flush():
                nonlocal shown
                if not group:
                    return
                a, b, before, was, first_mark = [], [], "", shown, ""
                for k, (x, y) in enumerate(group, 1):
                    mark = ""
                    own = any(f"[p. {x['page']}]" in q["text"] for q, _ in group)      # the text has the mark of this page itself
                    if k == 1 and x["page"] > shown and not own:
                        mark, shown = self.scan(vol, x["page"]) + " ", x["page"]
                        first_mark = mark
                    a.append(f'<span class="s" data-s="{k}">{mark}{conv(x["text"], "de", vol)}</span>')
                    b.append(f'<span class="s" data-s="{k}">{conv(again(y["text"]), "en", vol, before)}</span>')
                    before += plain(y["text"]) + " "
                    shown = max([shown, *map(int, PAGE.findall(x["text"]))])
                first = group[0][0]
                pic = FIGURE.findall(first["text"])
                if pic and not plain(FIGURE.sub("", first["text"])).strip():
                    for name, alt in dict(pic).items():
                        if len(pic) > 1 and (first["sec"], name[:12]) in self.NOT_HERE:
                            continue
                        alt = self.ALT.get(name[:12], alt)
                        if (self.docs / "figures" / name).exists():
                            line = first_mark + ("" if alt in captions or name[:12] in self.ALT else alt)      # the printed caption is the next row; a page can begin with a picture
                            first_mark = ""
                            if name[:12] in self.plates:
                                line = self.scan(*self.plates[name[:12]]) + " " + line
                            rows.append(f'<figure class="fig"><img src="figures/{name}" alt="{alt}" loading="lazy">' + (f"<figcaption>{line}</figcaption>" if line else "") + "</figure>\n")
                        else:
                            self.no_figure.append(f"{alt} (§ {first['sec']}, p. {first['page']}, {name})")
                    if first_mark:                                     # no picture: the page number goes to the next row
                        shown = was
                    group.clear()
                    return
                m = re.match(r"<b>(\d+)\.</b>", first["text"])
                if m:                                                  # a numbered paragraph begins: its anchor, and a link in the head
                    rows.append(f'<a class="anc" id="s{m[1]}" aria-hidden="true"></a>')
                    toc_line.append(f'<a href="#s{m[1]}">§ {m[1]} {self.names_of.get(m[1], '')}</a>')
                kind = " head" if first["type"] == "heading" else " segd" if len(group) > 1 else ""
                rows.append(row(kind + (" par" if first is firsts.get(first["para"]) else ""), f"§ {first['sec']}, p. {first['page']}", " ".join(a), " ".join(b)))
                group.clear()
            firsts = {}
            captions = " ".join(plain(x["text"]) for x in de["main"] if not FIGURE.search(x["text"]))
            for x, y in zip(de["main"], en["main"]):
                new = x["para"] not in firsts
                firsts.setdefault(x["para"], x)
                if new or FIGURE.search(x["text"]) or (group and group[-1][0]["para"] != x["para"]) or sum(len(plain(g[0]["text"]).split()) for g in group) >= self.ROW:
                    flush()
                group.append((x, y))
            flush()
            for x, y in zip(de["notes"], en["notes"]):
                x["text"], y["text"] = (FIGURE.sub("", z["text"]) for z in (x, y))
                k = CALL.fullmatch(x["marker"])[1]
                notes.append((k, x["page"], x["text"], again(y["text"])))
        n_text, shown, note_rows = n, 0, []
        top = self.data("notes-head.json").get(p["key"]) if (self.root / "data/notes-head.json").exists() else None           # a footnote of the print on the notes themselves
        if top:
            shown = top["page"]
            note_rows.append(row(" fnrow", f"p. {shown}", self.scan(vol, shown) + " " + conv(top["de"], "de", vol), conv(top["en"], "en", vol)))
        # the print gives some numbers twice (§ 84: 670-695): the second call and the second note have an address of their own
        calls: Counter = Counter()

        def own_address(m) -> str:
            calls[m[1], m[2]] += 1
            k = m[2] + (f"x{calls[m[1], m[2]]}" if calls[m[1], m[2]] > 1 else "")
            return f'href="#{m[1]}-n{k}" id="{m[1]}-r{k}"'
        rows = [re.sub(r'href="#(de|en)-n(\w+)" id="\1-r\2"', own_address, x) for x in rows]
        times: Counter = Counter()
        for k, page, a, b in notes:
            times[k] += 1
            i = k + (f"x{times[k]}" if times[k] > 1 else "")
            mark = self.scan(vol, page) + " " if page > shown and f"[p. {page}]" not in a and not PAGE.match(a) else ""
            shown = max([page, shown, *map(int, PAGE.findall(a))])
            back = '<a class="fnback" href="#{0}-r{1}" id="{0}-n{1}" title="Back to the text">{2}</a> '
            up = ' <a class="fnup" href="#{0}-r{1}" title="Back to the text" aria-label="Back to the text at note {2}">↩</a>'
            note_rows.append(row(" fnrow", f"note {k}, p. {page}", back.format("de", i, k) + mark + conv(a, "de", vol) + up.format("de", i, k), back.format("en", i, k) + conv(b, "en", vol) + up.format("en", i, k)))
        tn = "".join(f'<li id="tn-{t["id"]}"><span class="tn-lbl">{t["id"]}.</span> {foreign(cite.link(t["text"]))} '
                     f'<a class="fnup" href="#tnr-{t["id"]}" aria-label="Back to the text">↩</a></li>\n' for t in trans)
        tn = f'<section class="trans-notes"><h2 class="fnhead">Translator’s notes</h2>\n<ol class="tn-list">\n{tn}</ol></section>\n' if tn else ""
        pp = [int(x) for x in re.findall(r'data-scan-label="Vol\. I+, p\. (\d+)"', "".join(rows))]
        np = [int(x) for x in re.findall(r'data-scan-label="Notes I+, p\. (\d+)"', "".join(note_rows))]
        by = {q["name"]: q for q in self.pages}
        pager = oslib.pager(list(by), p["name"], lambda k: k + ".html", lambda k: self.label(by[k]))
        c = p["chapter"]
        about = f"§§ {p['from']}–{p['to']}" if p["to"] > p["from"] else f"§ {p['from']}"
        if p["sub"]:
            about += ": " + self.names(p)
        where = self.where(p, about)
        notes_scan = f" · notes {self.scan(vol, min(np))} – {self.scan(vol, max(np))}" if np else ""
        scans_top = f'<p class="scans-top">Scan: {self.scan(vol, min(pp))} – {self.scan(vol, max(pp))}{notes_scan}</p>\n' if pp else ""      # a preface can have no scan
        notes_html = f'<h2 class="fnhead" id="notes">Notes</h2>\n<div class="blk notes-blk">\n{"".join(note_rows)}</div>\n' if note_rows else ""
        rows = self.finish(rows)
        self.write(p["file"], f'{p["en"]}{" (" + about + ")" if p["sub"] else ""} — {self.SHORT}', f"""<header class="chapter">
<nav class="crumb" aria-label="Chapters"><span><a href="index.html">All chapters</a> · {self.label(p)}</span>{pager}</nav>
<h1>{p["en"]}</h1>
<p class="title-he src" lang="de">{p["de"]}</p>
<p class="sub">{where}</p>
</header>
<main class="prose {self.CLASS}">
<p class="contents">{" · ".join(toc_line)}</p>
{scans_top}<div class="blk">
{"".join(rows)}</div>
{notes_html}{self.after_notes(p)}{tn}<p class="source-attrib">German text: {self.SOURCE}. Scan: <a href="{self.ITEM.format(vol=vol)}">Internet Archive</a>. English: Open Seforim, CC BY-SA 4.0.</p>
</main>
<footer><nav class="crumb foot" aria-label="Chapters"><span><a href="index.html">All chapters</a></span>{pager}</nav></footer>
""")
        links = {x: len(re.findall(r'class="ref', "".join(re.findall(rf'<p class="{x}.*?</p>', "".join(rows + note_rows), re.S)))) for x in ("he src", "en")}
        print(f"{p['file']}: {n_text} rows, {len(notes)} notes, {len(trans)} translator's notes; links: German {links['he src']}, English {links['en']}")

    def percent(self) -> int:
        return max(1, round(100 * sum(p["words"] for p in self.pages) / self.words))

    def status(self, complete: str) -> str:
        """The label of the home page."""
        return complete if len(self.pages) == len(self.layout) else f"In progress · about {self.percent()}% done"

    def index(self) -> None:
        groups = []
        for c in self.plan:
            sections: list = []
            for q in c["parts"]:
                pages = [p for p in self.layout if p["key"] == q["key"]]
                items = []
                for p in pages:
                    count = "" if not c["n"] else f"§§ {p['from']}–{p['to']}" if p["to"] > p["from"] else f"§ {p['from']}"
                    items.append({"href": p["file"] if p["done"] else "", "n": q["letter"] or c["n"] if len(pages) == 1 else p["sub"],
                                  "title": f'{q["en"] if len(pages) == 1 else self.names(p)} <span class="cnt">{count}</span>'})
                label = f'{q["letter"]}. {q["en"]}' if len(pages) > 1 and q["letter"] else None
                if sections and not label and not sections[-1]["label"]:
                    sections[-1]["items"] += items
                else:
                    sections.append({"label": label, "items": items})
            groups.append({"title": f'{c["n"]}. {c["en"]}' if c["n"] else c["en"], "desc": c["de"],
                           "open": any(p["done"] for p in self.layout if p["chapter"] is c), "sections": sections})
        note = "" if len(self.pages) == len(self.layout) else f"{len(self.pages)} of {len(self.layout)} pages are translated. About {self.percent()}% of the work is done, counted in words."
        contents = re.sub(r'<a href="">(.*?)</a>', r'<span class="todo">\1</span>', toc.render(groups, extras=("Lists", self.LISTS), note=note))
        about = '<p class="about-link"><a href="background.html">Background for the reader →</a></p>\n' if (self.root / "BACKGROUND.md").exists() else ""
        self.write("index.html", f"{self.AUTHOR}, {self.GERMAN}: German and English", self.HOME.format(about=about, contents=contents))

    def abbreviations(self) -> None:
        """abbreviations.html: Itkin's explanations of the abbreviations, one row for each work with all its short forms in the finished pages."""
        forms: dict[str, Counter] = {}
        for p in self.pages:
            for slug in p["slugs"]:
                text = self.data(f"entries/{slug}/de.json")
                for x in (*text["main"], *text["notes"]):
                    for full, short in re.findall(r'<abbr t="([^"]*)">(.*?)</abbr>', x["text"]):
                        short = re.sub(r"\[p\. \d+\] ?|<[^>]+>|\^\{\w+\}\)?", "", short).strip(" ,")
                        if short:
                            forms.setdefault(full, Counter())[short] += 1
        def heb(t: str) -> str:
            return on_text(t, lambda s: HEB.sub(lambda m: f'<bdi class="heb" lang="he" dir="rtl">{m.group(0)}</bdi>', s))

        rows = []
        for full, c in sorted(forms.items(), key=lambda x: (x[1].most_common(1)[0][0].casefold(), x[0])):
            names = [a for a, _ in c.most_common()]
            names = [a for k, a in enumerate(names) if re.sub(r"\W", "", a).casefold() not in [re.sub(r"\W", "", b).casefold() for b in names[:k]]]
            rows.append(f'<tr><td lang="de">{heb("; ".join(map(html.escape, names)))}</td><td lang="de">{heb(full)}</td><td class="num">{sum(c.values()):,}</td></tr>')
        self.write("abbreviations.html", f"Abbreviations and works cited — {self.SHORT}", f"""<header class="chapter">
<nav class="crumb" aria-label="Chapters"><span><a href="index.html">All chapters</a></span></nav>
<h1>Abbreviations and works cited</h1>
<p class="title-he src" lang="de">Abkürzungen</p>
</header>
<main class="prose {self.CLASS}">
<p class="lede">{self.ABBREVIATIONS.format(n=len(rows))}</p>
<table class="abbr" style="overflow-wrap:anywhere"><thead><tr><th>Short name</th><th>Title</th><th class="num" style="overflow-wrap:normal">Places</th></tr></thead><tbody>
{chr(10).join(rows)}
</tbody></table>
</main>
<footer><nav class="crumb foot" aria-label="Chapters"><span><a href="index.html">All chapters</a></span></nav></footer>
""")

    def main(self) -> None:
        for p in self.pages:
            self.build(p)
        self.index()
        self.abbreviations()
        oslib.background_page(self.root, self.docs, SimpleNamespace(SHORT=self.SHORT, SRC_NAME="German", TITLE_HE=self.GERMAN))
        oslib.work_json(self.docs, self.work())
        lost = [f"{v}:{n}" for v, n in sorted(self.used) if not (self.docs / "scans" / f"v{v}-p{n:03d}.jpg").exists()]
        if lost:
            raise SystemExit(f"no scan image in docs/scans for pp. {lost}")
        if self.no_figure:
            print("figures without a picture in docs/figures:", ", ".join(self.no_figure))
        print(f"{len(self.pages)} of {len(self.layout)} pages, {self.percent()}% of the words; English references without a link: {len(cite.SKIPPED)} {cite.SKIPPED[:12]}")
        oslib.postbuild(self.SLUG, self.docs)
