"""Export a work's reading edition as plain text, TEI P5 XML and EPUB 3, from its built HTML pages.

python -m oskit.export <slug> <pages folder> <out folder>

Since kit 0.10.0 a reader's build on GitHub Actions runs it (build-reader.yml) with <out folder> =
<pages folder>/downloads, so the files are published with the reader, at /<slug>/downloads/. For a reader that is
not built there, the site's build.py runs it into the site's downloads/<slug>/ (tools/export.py there loads this
module). It needs beautifulsoup4, lxml and Pillow: pip install "oskit[export]".

Pages are taken in the order of the work's contents page (index.html; for Hyman, mt/index.html). A "unit" is an
element whose children hold the source text (class he / heb / syr / de, or lang he / la / de / syr) and the English
(class en). Pages without units (search, indexes, about pages) are skipped. Output is deterministic, so an unchanged
work gives byte-identical files.
"""
import html, json, os, re, shutil, sys, zipfile
from collections import Counter
from datetime import date
from importlib import resources
from pathlib import Path
from urllib.parse import quote, unquote, urljoin
from bs4 import BeautifulSoup, NavigableString
from oskit import ids, titles, verse_refs

sys.stdout.reconfigure(encoding="utf-8")
SITE = "https://openseforim.org"
SRC_LANGS = {"he", "la", "de", "syr", "ar"}
RTL = {"he", "yi", "syr", "ar"}
JUNK = ".ptool, .anchor, a.self, .scanlink, a.sefaria, .fix, .scanimg, .ln, .sn, .warn, button, script, style, .n, .fnback, .fnup, a.sef-entry"


def plain(s):
    return re.sub(r"\*", "", s or "")


def cls(el):
    return set(el.get("class", [])) if hasattr(el, "get") else set()


def src_lang(el):
    lang = (el.get("lang") or "").split("-")[0]
    if lang in SRC_LANGS:
        return lang
    c = cls(el)
    if c & {"he", "heb"}:
        return "he"
    if "syr" in c:
        return "syr"
    if "de" in c:
        return "de"
    return None


def is_en(el):
    return "en" in cls(el) or (el.get("lang") or "") == "en"


FN_A, FN_B, PG_A, PG_B = "", "", "", ""  # private-use marks, never in the texts


JK, SEP = "\ue0f0", "\ue0f1"  # a tool taken out of the text; between the label and the address of a note mark


def marks(s, kind="plain"):
    """Footnote markers and page marks: [1] and [p. VIII] in plain text and TEI; <sup> and a small span in EPUB."""
    if kind == "epub":
        s = re.sub(FN_A + "(.*?)" + FN_B, r'<sup class="fn">\1</sup>', s)
        return re.sub(PG_A + "(.*?)" + PG_B, r'<span class="pg">[\1]</span>', s)
    s = re.sub(FN_A + "(.*?)" + FN_B, r"[\1]", s)
    return re.sub(PG_A + "(.*?)" + PG_B, r"[\1]", s)


def drop_junk(s):
    """Without the marks JK, and without the space that stood before a tool at a comma, a full stop or a space."""
    s = re.sub(f"[ \\xa0]*{JK}(?=[{JK}\\s,.;:!?)\\]»”’]|</|$)", "", s)
    return s.replace(JK, "")


IT = {"i": "\ue0a0\ue0a1", "em": "\ue0a0\ue0a1", "b": "\ue0a2\ue0a3", "strong": "\ue0a2\ue0a3"}  # italics and bold in linked()
IT_ANY = re.compile("[\ue0a0-\ue0a3]")
LN_A, LN_S, LN_B = "\ue0b0", "\ue0b1", "\ue0b2"  # a link to another place on the web in linked(): LN_A address LN_S words LN_B
LN_ANY = re.compile(f"{LN_A}[^{LN_S}]*{LN_S}|{LN_B}")


def outside(a):
    """The full address of a link that leaves the book (Sefaria, a library, another work of this site), in ASCII; "" for a
    link inside the work, a note mark and a tool."""
    h = (a.get("href") or "").strip()
    if h.startswith("/") and not h.startswith("//"):
        h = SITE + h
    if not re.match(r"https?://[^/]", h) or not a.get_text().strip():
        return ""
    return quote(h, safe="/:?#[]@!$&'()*+,;=%~")


def with_links(s):
    """An inline text with the marks LN as <a class="ext">; the address was made ready for an attribute already."""
    def one(m):
        words = m[2].rstrip()
        if not re.search(r"\w", re.sub("<[^>]*>", "", words)):
            return m[2]
        return f'<a class="ext" href="{m[1]}">{words}</a>' + m[2][len(words):]
    return re.sub(f"{LN_A}([^{LN_S}]*){LN_S}([^{LN_B}]*){LN_B}", one, s)


def styled(h):
    """The marks of italics and bold as tags; without them when they do not close (a text that was cut)."""
    out, open_ = [], []
    for c in re.split("([\ue0a0-\ue0a3])", h):
        if c in ("\ue0a0", "\ue0a2"):
            open_.append("i" if c == "\ue0a0" else "b")
            c = f"<{open_[-1]}>"
        elif c in ("\ue0a1", "\ue0a3"):
            k = "i" if c == "\ue0a1" else "b"
            if not open_ or open_.pop() != k:
                return IT_ANY.sub("", h)
            c = f"</{k}>"
        out.append(c)
    return IT_ANY.sub("", h) if open_ else "".join(out)


def linked(el):
    """The text of an element with its note marks (kit 0.23.0): FN_A label SEP address FN_B. The address is the id that
    the mark links to ("" without a link); the label of a translator's mark (a.warn) begins with ⚠, that of an editor's
    mark (a.ed: a reading of the print, kit 0.37.1) with ⚠=: it keeps its number, and like ⚠ stands only in the EPUB."""
    el = BeautifulSoup(str(el), "lxml")
    for j in el.select(JUNK):
        if not (j.name == "a" and "warn" in cls(j)):
            j.replace_with(NavigableString(JK))
    # footnote markers and page marks keep their role: marked here, shown by each writer (see marks())
    done = set()
    for a in el.select("a.fn, sup, a.warn, a.ed"):
        if any(id(p) in done for p in a.parents):
            continue
        done.add(id(a))
        k = a if a.name == "a" else a.find("a") or a.find_parent("a")
        to = (k.get("href") or "") if k is not None else ""
        lab = " ".join(a.get_text().replace(JK, "").split())
        if k is not None and "warn" in cls(k):
            lab = "⚠" + lab.replace("⚠", "").strip()
        elif k is not None and "ed" in cls(k):
            lab = "⚠=" + lab
        a.replace_with(NavigableString(FN_A + lab + SEP + (to[1:] if to[:1] == "#" else "") + FN_B))
    for a in el.select("a.pg"):
        a.replace_with(NavigableString(PG_A + " ".join(a.get_text().split()) + PG_B))
    for a in el.find_all("a", href=True):
        if to := outside(a):
            a.insert(0, NavigableString(LN_A + to + LN_S))
            a.append(NavigableString(LN_B))
    for br in el.find_all("br"):
        br.replace_with(NavigableString("\n"))
    for i in el.find_all(list(IT)):
        if i.get_text().strip():
            i.insert(0, NavigableString(IT[i.name][0]))
            i.append(NavigableString(IT[i.name][1]))
    for p in el.find_all(["p", "div", "li", "h2", "h3", "tr"]):
        p.insert_after(NavigableString("\n"))
    t = drop_junk(el.get_text())
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def unlinked(t):
    """linked() without the addresses and without the ⚠ marks: the text of the TXT, TEI and CSV files."""
    t = LN_ANY.sub("", IT_ANY.sub("", t))
    t = re.sub(f"{FN_A}⚠[^{FN_B}]*{FN_B}", JK, t)
    t = drop_junk(re.sub(f"{SEP}[^{FN_B}]*{FN_B}", FN_B, t))
    return re.sub(" {2,}", " ", t).strip()


def text(el):
    return unlinked(linked(el))


def units(soup, page=""):
    out = []
    for el in soup.find_all(True):
        if "cols-head" in cls(el):
            continue
        kids = el.find_all(True, recursive=False)
        srcs = [k for k in kids if src_lang(k) and not is_en(k)]
        ens = [k for k in kids if is_en(k)]
        if not srcs or not ens:
            continue
        # Barhebraeus has Hebrew-letter transliteration and the Syriac: the source is the Syriac
        src = next((k for k in srcs if src_lang(k) == "syr"), srcs[0])
        sl, enl = linked(src), linked(ens[0])
        s, e = unlinked(sl), unlinked(enl)
        if s or e:
            # the writers of the TXT, TEI and EPUB files read id, lang, src, en; the PDF and CSV files (since kit
            # 0.17.0) also read the rest: notes apart, the printed page, inline HTML and the aligned sentences
            uid = el.get("id") or ""
            if not uid:  # Emden: the passage is a printed page, and the ID is on its section
                sec = el.find_parent("section", id=True)
                uid = sec["id"] if sec is not None and "page" in cls(sec) else ""
            pg = page_label(el, src)
            if pg:
                page = pg
            out.append({"id": uid, "lang": src_lang(src), "src": s, "en": e,
                        "head": "head" in cls(el), "note": "fnrow" in cls(el) or bool(re.fullmatch(r"fn-?\w+", uid)),
                        "page": pg or page, "src_html": rich(src), "en_html": rich(ens[0]),
                        "sents": sentences(src, ens[0]), "src_l": sl, "en_l": enl, "el": el})
    return out


PAGE_IN_LABEL = re.compile(r"\b(pp?\. [^,()]+?)\s*(?:[,)]|$)")


def page_label(el, src):
    """The printed page of a unit: from data-label ("row 6, pp. 1–2", "note 1 (p. 1)"), else from a page mark or a
    scan link inside it ("p. 7"); "" when the unit has none (the page of the unit before it then holds)."""
    m = PAGE_IN_LABEL.search(el.get("data-label") or "")
    if m:
        return m.group(1).strip()
    a = el.select_one("a.scanlink, a.pg")
    if a:
        t = " ".join(a.get_text().split()).strip("[]")
        return t if t.startswith("p") else f"p. {t}"
    return ""


def sentences(src, en):
    """The aligned sentence pairs of a unit (oskit.seg marks them span.s data-s="n" on both sides), as
    [(n, source, english)]; [] when the unit is not aligned."""
    a = {s.get("data-s"): s for s in src.select("span.s[data-s]")}
    b = {s.get("data-s"): s for s in en.select("span.s[data-s]")}
    if not a or not b:
        return []
    keys = [k for k in b if k in a] + [k for k in a if k not in b]
    keys += [k for k in b if k not in a]
    return [(k, text(a[k]) if k in a else "", text(b[k]) if k in b else "") for k in keys]


RICH_KEEP = {"i", "b", "em", "strong", "sup", "sub", "span", "br", "small", "u"}
RICH_DROP = JUNK.replace(".scanlink, ", "") + ", a.ed, .warnmark, .eid, .fnpage"


def rich(el):
    """The unit's inline HTML for the PDF: italics, bold, footnote markers (sup.fn) and page marks (span.pg) kept;
    links that leave the book kept (a.ext); other links, buttons and tools taken out; only lang and dir kept as attributes."""
    doc = BeautifulSoup(str(el), "html.parser")
    el = doc.find(True)
    soup = el
    for a in el.select("a.scanlink, a.pg"):
        t = " ".join(a.get_text().split()).strip("[]")
        a.replace_with(NavigableString(PG_A + t + PG_B))
    for j in el.select(RICH_DROP):
        j.replace_with(NavigableString(JK))
    for a in el.select("a.fn, sup"):
        a.replace_with(NavigableString(FN_A + " ".join(a.get_text().split()) + FN_B))
    for t in el.find_all(["p", "div", "li", "h2", "h3", "h4", "tr", "span"]):
        if t.name != "span" or "fi" in (t.get("class") or []):  # a block (geonic notes: span.fi), a line of its own
            t.insert_after(doc.new_tag("br"))
    for t in el.find_all(True):
        if t.name == "a" and (to := outside(t)):
            t.attrs = {"class": "ext", "href": to}
        elif t.name not in RICH_KEEP:
            t.unwrap()
        else:
            t.attrs = {k: v for k, v in t.attrs.items() if k in ("lang", "dir")}
    h = drop_junk(soup.decode_contents()).strip()
    h = re.sub(r"(?:\s*<br\s*/?>)+\s*$", "", h)
    h = re.sub(FN_A + "(.*?)" + FN_B, r'<sup class="fn">\1</sup>', h)
    return re.sub(PG_A + "(.*?)" + PG_B, r'<span class="pg">[\1]</span>', h)


def note_of(soup, us):
    """{address: note} of a page: the notes that the marks in its units lead to (kit 0.23.0). A note is a unit of the
    page (the author's: a footnote row, original and English) or {"en_l": text} (the translator's: a list item). The
    units that are notes get "nt": True. Every reader's marks are links, so no reader needs a form of its own."""
    rows, ids, out = {id(u["el"]): u for u in us}, None, {}
    for u in us:
        row = u["el"]
        u["nt"] = bool(u["note"] or "note" in cls(row) or (row.parent is not None and "fns" in cls(row.parent)))
    todo = [u[k] for u in us for k in ("en_l", "src_l")]
    while todo:
        for to in re.findall(f"{SEP}([^{FN_B}]+){FN_B}", todo.pop(0)):
            if to in out:
                continue
            ids = ids or {e["id"]: e for e in soup.find_all(id=True)}
            el, out[to] = ids.get(to), None
            if el is not None and el.name == "li":
                li = BeautifulSoup(str(el), "lxml").find("li")
                a = li.find("a")
                if a is not None and (a.get("href") or "").startswith("#") and len(a.get_text().strip("⚠ .+↑")) < 5:
                    a.decompose()
                for lab in li.select(".tn-lbl, .fnup, .adto"):
                    lab.decompose()
                he, en = li.select_one("p.ed-he"), li.select_one("p.ed-en")
                if he is not None and en is not None:  # an editor's note: the original and the English
                    out[to] = {"en_l": linked(en), "src_l": linked(he), "lang": src_lang(he) or "he", "ed": True}
                else:
                    out[to] = {"en_l": linked(li)}
                todo.append(out[to]["en_l"])
                continue
            while el is not None:
                if id(el) in rows:
                    out[to] = rows[id(el)] if rows[id(el)]["nt"] else None
                    break
                el = el.parent
    # a note in several rows (Rapoport): the rows after the first are labelled "note, row 6", with no number and no mark
    called, last = {id(v) for v in out.values()}, None
    for u in us:
        label = u.pop("el").get("data-label") or ""
        if id(u) in called:
            last = u
        elif last and u["nt"] and label.startswith("note, row"):
            last.setdefault("more", []).append(u)
            u["more_of"] = True
        else:
            last = None
    return {k: v for k, v in out.items() if v}


def image_type(data):
    """The media type of a picture, from its first bytes (not from its name); "" for a type that an EPUB may not have."""
    for start, kind in ((b"\x89PNG", "image/png"), (b"\xff\xd8\xff", "image/jpeg"), (b"GIF8", "image/gif")):
        if data.startswith(start):
            return kind
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else ""


def pictures(soup, us, f, site, url):
    """The pictures of a page (kit 0.37.0): [(number of the unit above it, or -1, picture)], for each <img> of a
    <figure class="fig">. To be called before note_of(), which takes the elements out of the units."""
    figs = soup.select("figure.fig")
    if not figs:
        return []
    at, last, out = {id(u["el"]): i for i, u in enumerate(us)}, -1, []
    for el in soup.find_all(True):
        if id(el) in at:
            last = at[id(el)]
        elif el.name == "figure" and "fig" in cls(el):
            imgs, cap = el.find_all("img", src=True), el.find("figcaption")
            for k, img in enumerate(imgs, 1):
                src = img["src"].split("?")[0].split("#")[0]
                p = (f.parent / unquote(src)).resolve()
                kind = "" if re.match(r"\w+:|/", src) or not p.is_file() else image_type(p.read_bytes()[:16])
                if not kind:
                    print(f"  {f.name}: the picture {img['src'][:120]} is not on disk, or not a PNG, JPEG, GIF or WebP: left out", flush=True)
                    continue
                rel = p.relative_to(site.resolve()).as_posix() if p.is_relative_to(site.resolve()) else p.name
                out.append((last, {"path": p, "type": kind, "name": re.sub(r"[^A-Za-z0-9._-]", "-", rel), "url": urljoin(url, src),
                                   "alt": " ".join((img.get("alt") or "").split()),
                                   "cap": text(cap) if cap is not None and k == len(imgs) else ""}))
    return out


def place_pictures(us, pics):
    """Give each picture to a unit of the text (not to a note): to the unit above it (u["pics"]: it stands after it and is
    kept with it), or to the unit below it (u["pics_before"]) when that is its caption ("Fig. 3. Domed vault", or the words
    of its alt) or when no unit stands above it."""
    for i, p in pics:
        above = next((u for u in reversed(us[:i + 1]) if not u.get("nt")), None)
        below = next((u for u in us[i + 1:] if not u.get("nt")), None)
        caption = below and (re.match(r"Figs?\. ?\d", below["en"]) or p["alt"] and below["en"].startswith(p["alt"]))
        if below and (caption or not above):
            below.setdefault("pics_before", []).append(p)
        elif above:
            above.setdefault("pics", []).append(p)


def all_pictures(chs):
    return [p for c in chs for u in c.get("units", []) for p in u.get("pics_before", []) + u.get("pics", [])]


def h1(soup):
    h = soup.find("h1")
    if not h:
        return soup.title.get_text(strip=True) if soup.title else ""
    h = BeautifulSoup(str(h), "lxml").find("h1")
    for s in h.select(".sub, small"):
        s.decompose()
    return " ".join(h.get_text(" ").split())


def page_order(slug, site):
    idx = site / ("mt/index.html" if slug == "hyman" else "index.html")
    base = idx.parent
    soup = BeautifulSoup(idx.read_text(encoding="utf-8"), "lxml")
    seen, pages = set(), []
    for a in soup.find_all("a", href=True):
        h = a["href"].split("#")[0].split("?")[0]
        if not h.endswith(".html") or h.startswith(("http", "/", "..")) or h == "index.html":
            continue
        f = (base / h).resolve()
        if f.exists() and f not in seen:
            seen.add(f); pages.append(f)
    # page-per-file works (Barhebraeus p001.html ...): the intro may link a page before the list, so sort by number
    if pages and all(re.fullmatch(r"p\d+\.html", p.name) for p in pages):
        pages.sort(key=lambda p: int(p.stem[1:]))
    return pages


def volumes(slug, site):
    """{page file: volume label ("I", "II", ...)} from the contents page, where it groups the parts by volume
    (oskit.toc: details.grp > summary > span.vt "Volume 2"); {} for a work in one volume."""
    idx = site / ("mt/index.html" if slug == "hyman" else "index.html")
    soup = BeautifulSoup(idx.read_text(encoding="utf-8"), "lxml")
    out = {}
    for g in soup.select("details.grp"):
        vt = g.select_one("summary .vt") or g.find("summary")
        m = re.match(r"\s*(?:Volume|Vol\.|Band|Teil)\s+([0-9]+|[IVX]+)\b", vt.get_text() if vt else "")
        if not m:
            continue
        v = m.group(1)
        v = ROMAN[int(v)] if v.isdigit() and int(v) < len(ROMAN) else v
        for a in g.find_all("a", href=True):
            h = a["href"].split("#")[0].split("?")[0]
            if h.endswith(".html") and not h.startswith(("http", "/", "..")):
                out.setdefault((idx.parent / h).resolve(), v)
    return out


def collect(slug, site):
    chapters, page = [], ""
    vols = volumes(slug, site)
    for f in page_order(slug, site):
        # the IDs of the passages, as the post-build pass writes them: in a reader with committed pages it runs only after this
        page_html = ids.keep(ids.fill(f.read_text(encoding="utf-8"), slug), f.relative_to(site).as_posix(), ids.load(site))
        soup = BeautifulSoup(page_html, "lxml")
        verse_refs.add_links(soup)
        m = re.fullmatch(r"Page (\d+)", h1(soup))  # a page-per-file work (Barhebraeus): the page is the file's
        us = units(soup, f"p. {m.group(1)}" if m else page)
        if us:
            page = us[-1]["page"]
            rel = f.relative_to(site).as_posix()
            pics = pictures(soup, us, f, site, f"{SITE}/{slug}/{rel}")
            notes = note_of(soup, us)
            place_pictures(us, pics)
            chapters.append({"title": h1(soup), "url": f"{SITE}/{slug}/{rel}", "units": us, "notes": notes, "vol": vols.get(f),
                             "file": rel[:-5].replace("/", "-"), "path": f})
    return chapters


def contents(slug, site, chs):
    """The book's contents page (kit 0.17.0), from the reader's own contents page: [("group", title, desc),
    ("section", label), ("item", chapter number (1-based), number, title, Hebrew title, line under it)], in its
    order and grouping (oskit.toc: details.grp, h3, li). A contents page of another layout: one item for each
    chapter, with the line beside its link there when there is one."""
    idx = site / ("mt/index.html" if slug == "hyman" else "index.html")
    soup = BeautifulSoup(idx.read_text(encoding="utf-8"), "lxml")
    by_path = {c["path"]: i for i, c in enumerate(chs, 1) if c.get("path")}

    def target(a):
        h = a["href"].split("#")[0].split("?")[0]
        if not h.endswith(".html") or h.startswith(("http", "/", "..")):
            return None
        return by_path.get((idx.parent / h).resolve())

    out, used = [], set()
    nav = soup.select_one("nav.os-toc")
    if nav:
        for el in nav.find_all(["summary", "h3", "a"]):
            if el.name == "summary" and "grp" in cls(el.parent):
                vt, vs = el.select_one(".vt"), el.select_one(".vs")
                out.append(("group", " ".join((vt or el).get_text().split()), " ".join(vs.get_text().split()) if vs else ""))
            elif el.name == "h3":
                out.append(("section", " ".join(el.get_text().split())))
            elif el.name == "a" and el.has_attr("href"):
                ci = target(el)
                if ci and ci not in used:
                    n, tt, he = el.select_one(".n"), el.select_one(".t"), el.select_one(".he")
                    used.add(ci)
                    out.append(("item", ci, " ".join(n.get_text().split()) if n else "",
                                " ".join((tt or el).get_text().split()), " ".join(he.get_text().split()) if he else "", ""))
    for ci, c in enumerate(chs, 1):  # chapters that the contents page does not list (or no os-toc at all)
        if ci in used:
            continue
        sub = ""
        a = next((a for a in soup.find_all("a", href=True) if target(a) == ci), None)
        if a is not None and a.parent is not None and a.parent.name in ("li", "p", "dd", "td"):
            rest = " ".join(a.parent.get_text(" ").replace(a.get_text(" "), "", 1).split()).strip(" —–-·:,")
            sub = rest if 0 < len(rest) <= 200 else ""
        out.append(("item", ci, "", c["title"], "", sub))
    return out


def set_langs(w, chs):
    """The true language of each unit (kit 0.23.0): Yiddish for a Yiddish work; German for an editor's note in Latin
    letters inside a Hebrew or Yiddish work (Glikl: Kaufmann's glosses stand in a cell for Hebrew)."""
    for c in chs:
        for u in c["units"]:
            if u["lang"] == "he":
                if len(re.findall("[A-Za-zÀ-ž]", u["src"])) > 2 * len(re.findall("[\u05d0-\u05ea]", u["src"])):
                    u["lang"] = "de"
                elif w.get("source_lang") == "yi":
                    u["lang"] = "yi"


# ---------------- writers ----------------
def text_credit(w):
    """(words, address) of the credit that the giver of the source text asks for, from work.json "text_credit":
    {"label": "Hebrew text: ... Press", "url": "https://..."}; ("", "") for a work without one. It stands with its address in
    every download file, because a file is passed on without the page it came from (kit 0.36.0)."""
    c = w.get("text_credit") or {}
    return c.get("label", ""), c.get("url", "")


def credit_line(w):
    return ", ".join(s for s in text_credit(w) if s)


def write_txt(w, chs, path):
    lines = [display_title(w), author_name(w), "", w.get("summary", "").replace("*", ""), "",
             f"Source text: {w.get('base_edition', {}).get('label', '')}", *([credit_line(w)] if credit_line(w) else []),
             f"Licence: {w.get('licence', {}).get('name', '')}", f"Online: {w['url']} (Open Seforim)",
             "", "=" * 60, ""]
    for c in chs:
        lines += [c["title"], "-" * min(len(c["title"]), 60), c["url"], ""]
        for u in c["units"]:
            lines += [marks(u["src"]), "", marks(u["en"]), "", ""]
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def x(s):
    return html.escape(s, quote=True)


def xml_id(w, c, u):
    """The xml:id of a unit: <page>.<id>, so that https://openseforim.org/<slug>/<page>.html#<id> can be read from it."""
    if not u.get("id"):
        return ""
    page = re.sub(r"\.html$", "", c["url"].split(f"/{w.get('slug', '')}/", 1)[-1].rsplit('://', 1)[-1])
    s = re.sub(r"[^\w.-]", "-", f"{page}.{u['id']}")
    return s if re.match(r"[^\W\d]", s) else "_" + s


def tei_figure(p):
    """A picture of the text in TEI: its address on the site, its caption and its description (the alt)."""
    return (f'<figure><graphic url="{x(p["url"])}"/>' + (f'<p>{x(p["cap"])}</p>' if p["cap"] else "") +
            (f'<figDesc>{x(p["alt"])}</figDesc>' if p["alt"] else "") + "</figure>")


def write_tei(w, chs, path):
    be = w.get("base_edition", {})
    lic = w.get("licence", {})
    credit, credit_url = text_credit(w)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<TEI xmlns="http://www.tei-c.org/ns/1.0">', "<teiHeader><fileDesc>",
           f"<titleStmt><title>{x(display_title(w))}</title>",
           f"<author>{x(re.sub(r'\s*\([^()]*\)$', '', w.get('author') or ''))}</author>",
           '<editor>Ezra Brand</editor></titleStmt>',
           '<publicationStmt><publisher>Open Seforim</publisher>',
           f'<pubPlace>{x(w["url"])}</pubPlace>',
           f'<availability><licence target="{x(lic.get("url", ""))}">{x(lic.get("name", ""))}</licence></availability>',
           "</publicationStmt>",
           f'<sourceDesc><bibl>{x(be.get("label", ""))}' + (f' <ref target="{x(be["scan_url"])}">scans</ref>' if be.get("scan_url") else "") + "</bibl>"
           + (f'<bibl><ref target="{x(credit_url)}">{x(credit)}</ref>, {x(credit_url)}</bibl>' if credit else "") + "</sourceDesc>",
           "</fileDesc>",
           f"<encodingDesc><p>{x(w.get('method', ''))} Each source segment (ab) is followed by its English translation "
           "(ab type=\"translation\", corresp).</p></encodingDesc>",
           "</teiHeader>", "<text><body>"]
    n, seen = 0, set()
    for ci, c in enumerate(chs, 1):
        out.append(f'<div type="chapter" n="{ci}" facs="{x(c["url"])}"><head>{x(c["title"])}</head>')
        for u in c["units"]:
            n += 1
            # the ID of the passage on the site (oskit.ids), with its page: part-18.u5
            i = xml_id(w, c, u) or f"s{n}"
            i = i if i not in seen else f"{i}_{n}"
            seen.add(i)
            out += [tei_figure(p) for p in u.get("pics_before", [])]
            out.append(f'<ab xml:id="{i}" xml:lang="{u["lang"]}">{x(marks(u["src"]))}</ab>')
            out.append(f'<ab type="translation" xml:lang="en" corresp="#{i}">{x(marks(u["en"]))}</ab>')
            out += [tei_figure(p) for p in u.get("pics", [])]
        out.append("</div>")
    out += ["</body></text>", "</TEI>"]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


# Kindle and other apps replace fonts and colours, but keep size, indentation and borders: the original is indented and
# ruled at its side; each pair has space around it. The text, the original and the notes have ONE size and no line height:
# Kindle takes the commonest size of a book as its base, and smaller notes made the text of a book with many notes too
# large (owner's test on a Kindle, 27-Dec-2026). No text colours: they are hard to read in dark mode.
EPUB_CSS = """h1{font-size:1.4em;margin:0 0 1em}
h2{font-size:1.1em;margin:1.4em 0 .5em}
.pair{margin:0 0 1.5em}
.src{margin:0 0 .5em 1.4em;padding:.1em 0 .1em .8em;border-left:3px solid #b08a4e;text-indent:0}
.src[dir=rtl]{margin:0 1.4em .5em 0;padding:.1em .8em .1em 0;border-left:0;border-right:3px solid #b08a4e;text-align:right}
.en{margin:0;text-indent:0}
a.nr{text-decoration:none}
a.ext{text-decoration:underline}
sup{font-size:.7em;line-height:0;vertical-align:super}
.pg{font-size:.75em;white-space:nowrap}
.notes{margin-top:2em;border-top:1px solid #b08a4e;padding-top:1em}
.fnote{margin:0 0 .9em}
.fnote p{margin:0 0 .4em}
.orig{margin:0 0 .5em}
.toc-page ol{list-style:none;padding:0;margin:0 0 .8em}
.toc-page li{margin:0 0 .45em}
.toc-page h2{margin:1.2em 0 .2em}
.toc-page h3{font-size:1em;margin:.8em 0 .3em}
.toc-page .vs,.toc-page .sub{display:block;font-size:.85em}"""


# only in a book with pictures: a picture is not cut, and stays with the row above it, or with its caption below it
EPUB_FIG_CSS = """
.fig{margin:0 0 1.5em;text-align:center;break-inside:avoid;break-before:avoid;page-break-before:avoid}
.fig.below{margin:0 0 .5em;break-before:auto;page-break-before:auto;break-after:avoid;page-break-after:avoid}
.fig img{max-width:100%;max-height:85vh}"""


def figure(p, below=False):
    """A picture of the text in the EPUB. below: its caption is the row below it."""
    return (f'<figure class="fig{" below" if below else ""}"><img src="img/{p["name"]}" alt="{x(p["alt"])}"/>' +
            (f"<figcaption>{x(p['cap'])}</figcaption>" if p["cap"] else "") + "</figure>")


def xhtml(title, body, lang="en"):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" xml:lang="{lang}">'
            f'<head><meta charset="UTF-8"/><title>{x(title)}</title><link rel="stylesheet" href="style.css"/></head>'
            f"<body>{body}</body></html>\n")


HEB_RUN = re.compile("[\u0590-\u05ff](?:(?:[\u0590-\u05ff\u200f \\-.,'׳״]|&quot;|&#x27;)*[\u0590-\u05ff])?")
HEB_LINKED = re.compile("[\u0590-\u05ff](?:(?:[\u0590-\u05ff\u200f \\-.,'׳״]|&quot;|&#x27;|" + LN_ANY.pattern + ")*[\u0590-\u05ff])?")


def heb_span(m):
    """A Hebrew run in lang and dir, in ONE span: two spans would change the order of the words. A link inside the run stays;
    a link that only ends in the run ends before it, and one that only begins in it begins after it."""
    run, before, after = m[0], "", ""
    b, a = run.find(LN_B), run.find(LN_A)
    if b >= 0 and not 0 <= a < b:
        run, before = run[:b] + run[b + 1:], LN_B
    if run.rfind(LN_A) > run.rfind(LN_B):
        a = run.rfind(LN_A)
        e = run.index(LN_S, a) + 1
        run, after = run[:a] + run[e:], run[a:e]
    return f'{before}<span lang="he" dir="rtl">{run}</span>{after}'


def para(s, mark=None, lang="en"):
    """A linked() text as inline XHTML; mark(label, address) gives the markup of a note mark (default: a raised label).
    Hebrew words inside a text in another script get lang and dir."""
    s = re.sub(f"[ \\xa0]+(?={FN_A})", "", s)  # no space before a note mark
    s = "<br/>".join(x(line) for line in s.split("\n"))
    if lang not in RTL:
        s = HEB_LINKED.sub(heb_span, s)
    s = re.sub(f"{FN_A}([^{SEP}{FN_B}]*){SEP}?([^{FN_B}]*){FN_B}",
               lambda m: (mark or (lambda a, _: f"<sup>{a}</sup>"))(re.sub("<[^>]+>", "", m[1]), m[2]), s)
    s = s.replace('</sup></a><a class="nr"', '</sup></a>\u2009<a class="nr"')  # two marks at one word: 10 B7, not 10B7
    return with_links(styled(marks(s, "epub")))


def letter(n):
    """1 -> a, 26 -> z, 27 -> aa: the label of a translator's note."""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


def src_p(u, mark=None):
    """The original of a unit as a paragraph."""
    d = ' dir="rtl"' if u["lang"] in RTL else ""
    return f'<p class="src" lang="{u["lang"]}"{d}>{para(u["src_l"] if "src_l" in u else u["src"], mark, u["lang"])}</p>'


def book_body(c, before=lambda ui: "", english=False):
    """The text of a chapter for the EPUB (kit 0.23.0): the pairs, then its notes as <aside epub:type="footnote">, which
    Kindle and Apple Books show as a popup at the mark; each note has a link back. The author's notes keep their
    numbers, the editor's notes on the print too (4, B6); the translator's ⚠ notes get letters. A translator's note on an author's note stands inside that note.
    english=True: the English alone."""
    notes, order, places, warns = c.get("notes") or {}, {}, Counter(), {}

    def label(lab, to):
        if lab.startswith("⚠="):  # an editor's note on the print
            return lab[2:]
        return warns.setdefault(to, letter(len(warns) + 1)) if lab.startswith("⚠") else lab

    def call(lab, to):
        n = notes.get(to)
        if not n:
            return f"<sup>{lab}</sup>" if lab.strip("⚠") and not lab.startswith("⚠") else ""
        lab = label(lab, to)
        k = order.setdefault(id(n), (f"n{len(order) + 1}", lab, n))[0]
        places[k] += 1
        rid = f"r{k}" + (f"-{places[k]}" if places[k] > 1 else "")
        return f'<a class="nr" id="{rid}" epub:type="noteref" role="doc-noteref" href="#{k}"><sup>{lab}</sup></a>'

    out, cut = [], False
    for ui, u in enumerate(c["units"]):
        if u.get("nt"):
            continue
        out.append(before(ui))
        if u.get("pics_before"):
            out.append("".join(figure(p, True) for p in u["pics_before"]))
            cut = False
        src = "" if english else src_p(u, call)
        en = para(u.get("en_l", u["en"]), call)
        if english and en and u.get("head"):  # a heading inside the chapter
            if any("<p>" in o for o in out) or FN_A in u["en_l"] or not re.match(r"(The Last )?(Chapter|Part|Preface)\b", u["en"]) and u["en"] not in c["title"]:
                out.append(f"<h2>{en}</h2>")
            cut = False
        elif english and en:  # a sentence that the print cuts in two paragraphs is one paragraph in an English book
            words = re.sub(r"<sup>.*?</sup>|<[^>]+>|\[[^\]]*\]", "", en).strip()
            if cut and re.match(r"[a-z]", words):
                mark = out.pop()
                last = out.pop()
                out.append(last.removesuffix("</p>") + " " + mark + en + "</p>")
            else:
                out.append(f"<p>{en}</p>")
            cut = not re.search(r"[.?!…][\"'”’)\]]*$", words)
        elif english:
            cut = False
        else:
            out.append(f'<div class="pair">{src}<p class="en">{en}</p></div>')
        if u.get("pics"):
            out.append("".join(figure(p) for p in u["pics"]))
            cut = False
    tail = []
    for k, lab, n in list(order.values()):
        extra = {}
        pg = re.match(r"p\. \d+ ", n["en_l"])
        if pg and n.get("src_l", "").startswith(pg[0]):  # the page label of the row (Lewysohn), in both languages
            n = {**n, "src_l": n["src_l"][pg.end():], "en_l": n["en_l"][pg.end():]}

        def inner(lb, to):
            m = notes.get(to)
            if m and "lang" not in m:  # the translator's note on this note
                lb = label(lb, to)
                extra.setdefault(to, f'<p><sup>{lb}</sup> <i>Translator’s note:</i> {para(m["en_l"])}</p>')
            return f"<sup>{lb}</sup>" if not lb.startswith("⚠") else ""
        en = para(n["en_l"], inner)
        if lab.isdigit():  # "2) In Sefer ha-Agudah": the printed number stands at the front already
            en = re.sub(rf"^\s*{lab}\s*[).:]\s*", "", en)
        src = "" if english or "lang" not in n else src_p(n, inner)
        tail.append(f'<aside class="fnote" id="{k}" epub:type="footnote" role="doc-footnote">'
                    f'<p><a href="#r{k}" role="doc-backlink">{lab}.</a> {en}</p>{src}'
                    + "".join(f'<p>{para(m["en_l"], inner)}</p>' + ("" if english else src_p(m, inner)) for m in n.get("more", []))
                    + "".join(extra.values()) + "</aside>")
    asides = f'<section class="notes" epub:type="footnotes">{"".join(tail)}</section>' if tail else ""
    rest = [u for u in c["units"] if u.get("nt") and id(u) not in order and not u.get("more_of")]  # notes that no mark in the text leads to
    more = "".join('<div class="pair">' + ("" if english else src_p(u)) + f'<p class="en">{para(u["en_l"])}</p></div>' for u in rest)
    return "".join(out) + asides + (f"<h2>Notes</h2>{more}" if more else "")


LANG_NAMES = {"he": "Hebrew", "la": "Latin", "de": "German", "syr": "Syriac", "ar": "Arabic", "yi": "Yiddish"}


def author_name(w):
    return re.sub(r"\s*\([^()]*\)$", "", w.get("author") or "")


def file_as(name):
    """The name for sorting, in plain letters: 'Jacob Emden' -> 'Emden, Jacob', 'Judah al-Ḥarizi' -> 'Harizi, Judah al-',
    "Azariah de' Rossi" -> "Rossi, Azariah de'"; a name with "of", "ben", "bas" and a line of several names stay."""
    name = ascii_name(name)
    if len(name.split()) < 2 or re.search(r"(?i)\b(of|ben|bas|bar|and|with|gaon)\b|,", name):
        return name
    first, last = name.rsplit(" ", 1)
    m = re.match(r"(al-|ha-)(.+)$", last)
    return f"{m.group(2)}, {first} {m.group(1)}" if m else f"{last}, {first}"


def book_title(w, sep=": "):
    """The book's own title, without the author: 'Jacob Emden, *Megillat Sefer*' -> 'Megillat Sefer'. The part
    before the first comma is cut only when it is the author: the author's name starts with it or holds its last
    word ('I. H. Weiss' / 'Isaac Hirsch Weiss'), or it is not in italics and the title after it is ('Ḥida, *Ma'agal
    Tov*'). Otherwise the whole title stays: the main title and the subtitle joined by sep, the subtitle with a
    capital ('*Mishnat Eretz Yisrael*, the Tractate Introductions' -> 'Mishnat Eretz Yisrael: The Tractate
    Introductions'; since kit 0.17.2 a colon, as on a title page, on the cover and in dc:title). epub_name() passes
    sep=", ", so the file name stays as it was."""
    raw = w["title"]
    if ", " not in raw:
        return plain(raw)
    head, tail = raw.split(", ", 1)
    au = author_name(w)
    au_words = set(re.sub(r"[()]", " ", w.get("author") or "").split())
    is_author = "*" not in head and (au.startswith(head) or head.split()[-1] in au_words
                                     or tail.lstrip().startswith("*"))
    if is_author:
        return plain(tail)
    return plain(head) + sep + plain(tail)[:1].upper() + plain(tail)[1:]


def cite_html(w, english=False):
    """How to cite, with the DOI as a link: the words of the site's footer (work.json: cite); for the English book its own title."""
    if english:
        s = f"{x(author_name(w))}, <i>{x(display_title(w))}</i>, English translation, ed. Ezra Brand"
        s += " (Open Seforim, 2026)"
    else:
        s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", x(w.get("cite") or w["title"] + ". Open Seforim"))
    return s + (", " if english else ". ") + ahref("https://doi.org/" + w["doi"] if w.get("doi") else w["url"]) + "."


def original_title(w):
    """The original title as it stands behind the English one: without a subtitle; the short title of a long one."""
    t = book_title(w).split(": ")[0]
    return plain(w["short_title"]) if len(t) > 45 and w.get("short_title") else t


def two_titles(w):
    """(English title, original title) of a work (kit 0.21.0, oskit.titles). The original is "" when the English
    holds it already; a work with no English title gives (its own title, "")."""
    en, orig = titles.english(w)[0], original_title(w)
    if not en:
        return book_title(w), ""
    return en, "" if titles.says_same(en, orig) else orig


def display_title(w, sep=": "):
    """The title of a download: 'The Roaring Lion (Ari Nohem)'."""
    en, orig = two_titles(w)
    return (en + (f" ({orig})" if orig else "")).replace(": ", sep)


def ascii_name(s):
    """Plain ASCII for a file name: German umlauts as oe/ue/ae, other marks dropped; * and : out; spaces kept."""
    import unicodedata
    for a, b in (("ö", "oe"), ("ü", "ue"), ("ä", "ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("Ä", "Ae"), ("ʾ", "'"), ("ʿ", "'"),
                 ("’", "'"), ("–", "-"), ("—", "-")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).encode("ascii", "ignore").decode()
    s = re.sub(r'[*:/\\?"<>|]', "", s)
    return " ".join(s.split())


def epub_name(w):
    """The EPUB's readable file name (kit 0.17.0): Send to Kindle takes the book's title from the file name.
    'The Roaring Lion (Ari Nohem) - Judah Aryeh (Leone) Modena.epub'; the hyphenated <file base>.epub stays beside it for old links."""
    au = author_name(w)
    return ascii_name(display_title(w, ", ") + (" - " + au if au else "")) + ".epub"


def sub_title(chs, w=None):
    langs = [u["lang"] for c in chs for u in c["units"] if not (u.get("note") or u.get("nt"))]
    main = max(set(langs), key=langs.count) if langs else "he"
    if main == "he" and w and w.get("source_lang") == "yi":  # Glikl: Hebrew letters, Yiddish text
        main = "yi"
    return f"{LANG_NAMES.get(main, 'Source')} text and English translation"


def file_base(w):
    """Descriptive, URL-safe file name: 'jacob-emden-megillat-sefer'."""
    import unicodedata
    t = plain(w["title"])
    for a, b in (("ö", "oe"), ("ü", "ue"), ("ä", "ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("Ä", "Ae")):
        t = t.replace(a, b)  # German convention: Löw -> Loew
    t = unicodedata.normalize("NFKD", t)
    t = "".join(ch for ch in t if not unicodedata.combining(ch)).replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def make_cover(w, main_title, subtitle, author, blurb="", big=250, orig=""):
    """A simple typographic cover (1600 x 2560 PNG), in the site's colours. big: the largest size of the title; a cover
    whose lines would run into the foot is drawn again with a smaller title."""
    import io
    from PIL import Image, ImageDraw, ImageFont, features
    # the faces by role: Windows (the owner's laptop), then Noto Serif (GitHub Actions: apt install fonts-noto-core)
    faces = {"georgia.ttf": ["NotoSerif-Regular.ttf", "DejaVuSerif.ttf"],
             "georgiab.ttf": ["NotoSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"],
             "georgiai.ttf": ["NotoSerif-Italic.ttf", "DejaVuSerif-Italic.ttf", "NotoSerif-Regular.ttf"],
             "FRANKB.TTF": ["NotoSerifHebrew-Bold.ttf", "NotoSerifHebrew-Regular.ttf", "NotoSansHebrew-Bold.ttf",
                            "DejaVuSans-Bold.ttf"]}
    dirs = [Path(r"C:\Windows\Fonts")] + [p for p in (Path("/usr/share/fonts/truetype/noto"),
                                                       Path("/usr/share/fonts/truetype/dejavu")) if p.is_dir()]
    W, H = 1600, 2560  # Kindle's cover ratio (1:1.6)
    bg, fg, muted, accent = "#f3ead6", "#2b2116", "#6f5f48", "#7a4b12"
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 36], fill=accent); d.rectangle([0, H - 36, W, H], fill=accent)
    d.rectangle([90, 90, W - 90, H - 90], outline="#d8c7a4", width=4)

    dotted = any(c in "ḥḤṭṬẓẒṣṢḳḲ" for c in f"{author} {main_title} {subtitle} {blurb} {orig}")  # Georgia has none of these
    plain = {"georgia.ttf": "times.ttf", "georgiab.ttf": "timesbd.ttf", "georgiai.ttf": "timesi.ttf"}

    def font(name, size):
        for n in [plain.get(name, name) if dotted else name] + faces.get(name, []):
            for d_ in dirs:
                if (d_ / n).is_file():
                    return ImageFont.truetype(str(d_ / n), size)
        return ImageFont.load_default(size)  # no face found: the cover is still made

    def wrap(text, f, width):
        lines, cur = [], ""
        for word in text.split():
            t = (cur + " " + word).strip()
            if d.textlength(t, font=f) <= width or not cur:
                cur = t
            else:
                lines.append(cur); cur = word
        return lines + ([cur] if cur else [])

    def centered(lines, f, y, fill, gap=1.18):
        for ln in lines:
            wdt = d.textlength(ln, font=f)
            d.text(((W - wdt) / 2, y), ln, font=f, fill=fill)
            y += int(f.size * gap)
        return y

    def fit(text, face, big, small, width, most):
        """The largest size at which the text takes at most `most` lines and no word is wider than the cover."""
        for size in range(big, small, -6):
            f = font(face, size)
            lines = wrap(text, f, width)
            if len(lines) <= most and all(d.textlength(ln, font=f) <= width for ln in lines):
                return f, lines
        f = font(face, small)
        return f, wrap(text, f, width)

    # A cover is mostly seen as a small picture: the title is the largest thing on it, the author's name comes next, both
    # bold and dark (the owner, 27-Dec-2026)
    y = 230
    if author:
        af, lines = fit(author, "georgiab.ttf", 128, 76, W - 300, 2)
        y = centered(lines, af, y, accent) + 60
        d.line([(W / 2 - 160, y), (W / 2 + 160, y)], fill=accent, width=6)
        y += 80
    tf, lines = fit(main_title, "georgiab.ttf", big, min(110, big), W - 280, 2 if len(main_title) < 24 else 3 if len(main_title) < 45 else 5)
    y = centered(lines, tf, y, fg, 1.12) + (85 if orig or w.get("title_he") else 50)
    if orig:  # the original title in Latin letters, right under the English one (the owner, 27-Dec-2026)
        of, lines = fit(orig, "georgiai.ttf", 136, 100, W - 300, 1)
        if len(lines) > 1:
            of, lines = fit(orig, "georgiai.ttf", 112, 88, W - 300, 2)
        y = centered(lines, of, y, fg) + 60
    he = w.get("title_he")
    if he:
        hf = font("FRANKB.TTF", 130)
        txt = he if features.check("raqm") else he[::-1]  # without libraqm Pillow does not reorder right-to-left text
        if features.check("raqm"):
            wdt = d.textlength(txt, font=hf, direction="rtl"); d.text(((W - wdt) / 2, y), txt, font=hf, fill=accent, direction="rtl")
        else:
            wdt = d.textlength(txt, font=hf); d.text(((W - wdt) / 2, y), txt, font=hf, fill=accent)
        y += 200
    if blurb:  # a few words that say what the book is (oskit.titles; kit 0.23.0)
        bf, lines = fit(blurb, "georgia.ttf", 92, 74, W - 320, 2)
        y = centered(lines, bf, y + 20, fg) + 20
    sf, lines = fit(subtitle, "georgiai.ttf", 66, 54, W - 360, 2)
    y = centered(lines, sf, y + 40, muted)
    if y > H - 570 and big > 80:
        return make_cover(w, main_title, subtitle, author, blurb, big - 20, orig)
    ed = "Edited by Ezra Brand"
    centered([ed], font("georgia.ttf", 58), H - 520, muted)
    centered(["Open Seforim"], font("georgiab.ttf", 72), H - 360, accent)
    centered(["openseforim.org"], font("georgia.ttf", 48), H - 270, muted)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
PAGE_RE = re.compile(r"^(?:([IVX]+),\s*)?(?:pp?\.|S\.|Seite|page)?\s*([0-9]+|[ivxlc]+|[IVXLC]+)(?:\s*[–-]\s*([0-9]+))?$")


def page_marks(chs):
    """{(chapter index, unit index): [(id, label)]}: the printed pages that begin at a unit, from the units' page
    labels ("p. 7", "pp. 10–11", "II, S. 57"; notes left out). A page is listed once, at the first unit that has it;
    the pages of a range all go at its first unit. When a label names the volume ("II, S. 57"), or the contents page
    groups the parts by volume (Weiss), the label is "II 57"."""
    seq = []
    for ci, c in enumerate(chs):
        for ui, u in enumerate(c["units"]):
            if u.get("note") or u.get("nt") or not u.get("page"):
                continue
            m = PAGE_RE.match(u["page"].strip())
            if not m:
                continue
            vol, a, b = m.groups()
            nums = [a]
            if b and a.isdigit() and 0 < int(b) - int(a) < 10:
                nums = [str(n) for n in range(int(a), int(b) + 1)]
            seq.append((ci, ui, vol, nums))
    # the volume: named in the label ("II, S. 57"), else by the contents page (details.grp "Volume 2": Weiss)
    auto = [vol or chs[ci].get("vol") or "" for ci, ui, vol, nums in seq]
    has_vols = any(auto)
    out, seen = {}, set()
    for (ci, ui, vol, nums), av in zip(seq, auto):
        for n in nums:
            label = f"{av} {n}" if has_vols and av else n
            if label in seen:
                continue
            seen.add(label)
            pid = "pg-" + re.sub(r"[^A-Za-z0-9]+", "-", label)
            out.setdefault((ci, ui), []).append((pid, label))
    return out


NUMBERED = re.compile(r"(?:Chapter|Book|Gate|Part|Letter|Volume)\b|§|\d")  # a title with a number of its own


def item_label(n, title):
    """'12. The Lion'; a title that has its number ("Chapter 1") does not get a second one."""
    return f"{n}. {title}" if n and not NUMBERED.match(title) else title


def one_numbering(entries):
    """No list number at any title when most titles have their own ("Chapter 1"): no "1., Chapter 1, 33." in one list."""
    own = [bool(NUMBERED.match(e[3])) for e in entries if e[0] == "item"]
    if sum(own) * 2 <= len(own):
        return entries
    return [(*e[:2], "", *e[3:]) if e[0] == "item" else e for e in entries]


def tree(entries):
    """The entries of contents() as a tree (kit 0.23.0): [(label, chapter number, children)]. A group or a section leads
    to its first chapter; one without chapters is left out."""
    root = []
    stack = [(0, root)]
    for e in entries:
        if e[0] == "item":
            stack[-1][1].append([item_label(e[2], e[3]), e[1], []])
            continue
        level = 1 if e[0] == "group" else 2
        while stack[-1][0] >= level:
            stack.pop()
        node = [e[1], 0, []]
        stack[-1][1].append(node)
        stack.append((level, node[2]))

    def close(nodes):
        out = []
        for lab, ci, kids in nodes:
            kids = close(kids)
            if ci or kids:
                out.append((lab, ci or kids[0][1], kids))
        return out
    return close(root)


def ncx(uid, nodes, title, plist):
    """toc.ncx (EPUB 2), for older readers: the contents (tree()) and the printed pages (pageList)."""
    num, plays = 0, {}  # playOrder: the same number for the same target

    def points(ns):
        nonlocal num
        out = ""
        for lab, ci, kids in ns:
            num += 1
            k, play = num, plays.setdefault(ci, len(plays) + 1)
            out += (f'<navPoint id="np{k}" playOrder="{play}"><navLabel><text>{x(lab)}</text></navLabel>'
                    f'<content src="c{ci:04d}.xhtml"/>{points(kids)}</navPoint>')
        return out

    def depth(ns):
        return 1 + max((depth(k) for _, _, k in ns if k), default=0)
    pts = points(nodes)
    n = len(plays)
    pages = ""
    if plist:
        pages = ('<pageList><navLabel><text>Pages</text></navLabel>' +
                 "".join(f'<pageTarget id="pt{k}" type="normal" value="{k}" playOrder="{n + k}"><navLabel><text>'
                         f'{x(label)}</text></navLabel><content src="{f}#{pid}"/></pageTarget>'
                         for k, (f, pid, label) in enumerate(plist, 1)) + "</pageList>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
            f'<head><meta name="dtb:uid" content="{x(uid)}"/><meta name="dtb:depth" content="{depth(nodes)}"/>'
            f'<meta name="dtb:totalPageCount" content="{len(plist)}"/><meta name="dtb:maxPageNumber" content="{len(plist)}"/></head>'
            f"<docTitle><text>{x(title)}</text></docTitle><navMap>{pts}</navMap>{pages}</ncx>\n")


def contents_page(entries, chs):
    """contents.xhtml: the entries of contents(), each line a link to its chapter file."""
    body, open_ol = ['<section class="toc-page" epub:type="toc"><h1>Contents</h1>'], False

    def close():
        nonlocal open_ol
        if open_ol:
            body.append("</ol>"); open_ol = False
    for e in entries:
        if e[0] == "group":
            close()
            body.append(f"<h2>{x(e[1])}" + (f'<span class="vs">{x(e[2])}</span>' if e[2] else "") + "</h2>")
        elif e[0] == "section":
            close()
            h = "h3" if any(g[0] == "group" for g in entries) else "h2"
            body.append(f"<{h}>{x(e[1])}</{h}>")
        else:
            _, ci, n, title, he, sub = e
            if not open_ol:
                body.append("<ol>"); open_ol = True
            body.append(f'<li><a href="c{ci:04d}.xhtml">' + f"{x(item_label(n, title))}</a>" + (f' <span lang="he" dir="rtl">{x(he)}</span>' if he else "") +
                        (f'<span class="sub">{x(sub)}</span>' if sub else "") + "</li>")
    close()
    return "".join(body) + "</section>"


def ahref(url, text=None):
    return f'<a href="{x(url)}">{x(text or url)}</a>'


def subjects(slug):
    """The work's own keywords (data/keywords.json), as the subjects of the book."""
    k = json.loads(resources.files("oskit").joinpath("data/keywords.json").read_text(encoding="utf-8"))
    return k["works"].get(slug, [])


def write_epub(w, chs, path, slug, toc_entries=None, edition=None):
    """The EPUB. edition: the English alone, as a book (oskit.english_edition): {"about": [HTML], "first": the number of
    the first chapter of the text}; a chapter with "html" is a page that is written already (an introduction)."""
    title = display_title(w)
    en, orig = two_titles(w)
    files = {}
    pics = {p["name"]: p for p in all_pictures(chs)}
    files["OEBPS/style.css"] = EPUB_CSS + (EPUB_FIG_CSS if pics else "")
    lic = w.get("licence", {})
    be_ = w.get("base_edition", {})
    scans = f" · {ahref(be_['scan_url'], 'page scans')}" if be_.get("scan_url") else ""
    licence = ahref(lic["url"], lic.get("name", "")) if lic.get("url") else x(lic.get("name", ""))
    credit, credit_url = text_credit(w)
    credit_html = f"{x(credit)}, {ahref(credit_url)}<br/>" if credit else ""
    doi = f"<br/>DOI: {ahref('https://doi.org/' + w['doi'], w['doi'])}" if w.get("doi") else ""
    blurb = titles.english(w)[1]
    has_notes = any(c.get("notes") for c in chs)
    files["OEBPS/title.xhtml"] = xhtml(title, f"<h1>{x(en)}</h1>" + (f'<p class="orig"><i>{x(orig)}</i></p>' if orig else "") +
                                       (f'<p class="orig">{x(blurb)}</p>' if blurb else "") +
                                       (f'<p class="orig">{x(author_name(w))}</p>' if w.get("author") else "") +
                                       f"<p>{x(plain(w.get('summary', '')))}</p>"
                                       f"<p class=\"note\">Source text: {x(be_.get('label', ''))}{scans}.<br/>{credit_html}"
                                       f"{x(w.get('method', ''))}<br/>Licence: {licence}.<br/>"
                                       f"Open Seforim · {ahref(w['url'])}{doi}</p>"
                                       f"<p class=\"note\">How to cite: {cite_html(w)}</p>"
                                       f"<p class=\"legend\">Each passage gives the {x(sub_title(chs, w).split(' text')[0])} "
                                       "original first (set in, with a line at its side), then the English "
                                       "translation." + (" A raised number or letter opens a note; the letters are "
                                                         "the translator's notes." if has_notes else "") + "</p>")
    if edition:
        files["OEBPS/title.xhtml"] = xhtml(title, f"<h1>{x(en)}</h1>" + (f'<p class="orig"><i>{x(orig)}</i></p>' if orig else "") +
                                           (f'<p class="orig">{x(blurb)}</p>' if blurb else "") + f'<p class="orig">{x(author_name(w))}</p>'
                                           '<p>Translated into English from the Hebrew. Edited by Ezra Brand.</p><p>Open Seforim, 2026</p><hr/>'
                                           '<h2>About this edition</h2>' + "".join(f"<p>{p}</p>" for p in edition["about"]) +
                                           f"<p><b>How to cite:</b> {cite_html(w, True)}</p>")
    pmarks = page_marks(chs)
    plist = []  # (file, id, label) of the page list
    for i, c in enumerate(chs, 1):
        def before(ui, i=i):
            out = ""
            for pid, label in pmarks.get((i - 1, ui), []):
                out += f'<span epub:type="pagebreak" role="doc-pagebreak" id="{pid}" aria-label="{x(label)}"></span>'
                plist.append((f"c{i:04d}.xhtml", pid, label))
            return out
        files[f"OEBPS/c{i:04d}.xhtml"] = xhtml(c["title"], f"<h1>{x(c['title'])}</h1>" + (c.get("html") or book_body(c, before, bool(edition))))
    entries = toc_entries or [("item", i, "", c["title"], "", "") for i, c in enumerate(chs, 1)]
    entries = one_numbering(entries)
    nodes = tree(entries)

    def nav_list(ns):
        return "".join(f'<li><a href="c{ci:04d}.xhtml">{x(lab)}</a>' + (f"<ol>{nav_list(kids)}</ol>" if kids else "") + "</li>"
                       for lab, ci, kids in ns)
    pl = ""
    if plist:  # the printed edition's pages (Kindle and other readers show them instead of locations)
        pl = ('<nav epub:type="page-list" id="page-list" hidden="hidden"><h2>Pages</h2><ol>' +
              "".join(f'<li><a href="{f}#{pid}">{x(label)}</a></li>' for f, pid, label in plist) + "</ol></nav>")
    files["OEBPS/nav.xhtml"] = xhtml("Contents", f'<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>'
                                     f'<li><a href="title.xhtml">{x(title)}</a></li>{nav_list(nodes)}</ol></nav>{pl}')
    # a visible contents page after the title page, the TOC landmark (EPUB 3) and guide reference (EPUB 2, Kindle)
    files["OEBPS/contents.xhtml"] = xhtml("Contents", contents_page(entries, chs))
    files["OEBPS/nav.xhtml"] = files["OEBPS/nav.xhtml"].replace("</body>", (
        '<nav epub:type="landmarks" id="landmarks" hidden="hidden"><h2>Landmarks</h2><ol>'
        '<li><a epub:type="cover" href="cover.xhtml">Cover</a></li>'
        '<li><a epub:type="titlepage" href="title.xhtml">Title page</a></li>'
        '<li><a epub:type="toc" href="contents.xhtml">Contents</a></li>'
        '<li><a epub:type="bodymatter" href="c%04d.xhtml">Text</a></li></ol></nav></body>') % (edition or {}).get("first", 1))
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="css" href="style.css" media-type="text/css"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="title" href="title.xhtml" media-type="application/xhtml+xml"/>',
                '<item id="contents" href="contents.xhtml" media-type="application/xhtml+xml"/>']
    spine = ['<itemref idref="title"/>', '<itemref idref="contents"/>']
    for i in range(1, len(chs) + 1):
        manifest.append(f'<item id="c{i}" href="c{i:04d}.xhtml" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{i}"/>')
    for k, (name, p) in enumerate(sorted(pics.items()), 1):
        files[f"OEBPS/img/{name}"] = p["path"].read_bytes()
        manifest.append(f'<item id="img{k}" href="img/{name}" media-type="{p["type"]}"/>')
    author = author_name(w)
    main_title, subtitle = title, "English translation" if edition else sub_title(chs, w)
    # cover: an image, and a cover page first in the reading order
    files["OEBPS/cover.png"] = make_cover(w, en, subtitle, author, blurb, orig=orig)
    files["OEBPS/cover.xhtml"] = xhtml(main_title, '<div style="text-align:center;margin:0;padding:0">'
                                       f'<img src="cover.png" alt="{x(main_title)}" style="max-width:100%;max-height:100vh"/></div>')
    manifest += ['<item id="cover-image" href="cover.png" media-type="image/png" properties="cover-image"/>',
                 '<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>']
    spine.insert(0, '<itemref idref="cover"/>')
    be = w.get("base_edition", {}).get("label", "")
    uid = w["url"] + "english-edition" if edition else w.get("doi") and "doi:" + w["doi"] or w["url"]
    files["OEBPS/toc.ncx"] = ncx(uid, nodes, title, plist)
    files["OEBPS/content.opf"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid" xml:lang="en">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="uid">{x(uid)}</dc:identifier>'
        f'<dc:title id="t1">{x(main_title)}</dc:title><meta refines="#t1" property="title-type">main</meta>'
        f'<dc:title id="t2">{x(subtitle)}</dc:title><meta refines="#t2" property="title-type">subtitle</meta>'
        + (f'<dc:creator id="aut">{x(author)}</dc:creator><meta refines="#aut" property="role" scheme="marc:relators">aut</meta>'
           f'<meta refines="#aut" property="file-as">{x(file_as(author))}</meta>' if author else "") +
        '<dc:contributor id="edt">Ezra Brand</dc:contributor><meta refines="#edt" property="role" scheme="marc:relators">edt</meta>'
        '<meta refines="#edt" property="file-as">Brand, Ezra</meta>'
        '<dc:publisher>Open Seforim</dc:publisher><dc:language>en</dc:language>'
        + "".join(f"<dc:language>{g}</dc:language>" for g in sorted({u["lang"] for c in chs for u in c["units"] if not u.get("nt")} if not edition else ()))
        + "".join(f"<dc:subject>{x(k)}</dc:subject>" for k in subjects(slug)) + '<dc:date>2026</dc:date>'
        f'<dc:description>{x((edition or {}).get("description") or plain(w.get("summary", "")))}</dc:description>'
        + (f"<dc:source>{x(be)}</dc:source>" if be else "") + (f"<dc:source>{x(credit_line(w))}</dc:source>" if credit else "") +
        f'<dc:rights>{x(lic.get("name", ""))}</dc:rights><meta name="cover" content="cover-image"/>'
        f'<meta property="dcterms:modified">{date.today().isoformat()}T00:00:00Z</meta>'
        '<meta property="schema:accessMode">textual</meta><meta property="schema:accessModeSufficient">textual</meta>'
        + ('<meta property="schema:accessMode">visual</meta><meta property="schema:accessibilityFeature">alternativeText</meta>' if pics else "") +
        '<meta property="schema:accessibilityFeature">structuralNavigation</meta>'
        '<meta property="schema:accessibilityFeature">tableOfContents</meta>'
        '<meta property="schema:accessibilityFeature">readingOrder</meta>'
        '<meta property="schema:accessibilityHazard">none</meta>'
        '<meta property="schema:accessibilitySummary">Text with headings, a table of contents, linked notes, and the '
        'language of each passage marked.</meta>'
        f'</metadata><manifest>{"".join(manifest)}</manifest><spine toc="ncx">{"".join(spine)}</spine>'
        '<guide><reference type="cover" title="Cover" href="cover.xhtml"/>'
        '<reference type="title-page" title="Title page" href="title.xhtml"/>'
        '<reference type="toc" title="Contents" href="contents.xhtml"/>'
        f'<reference type="text" title="Text" href="c{(edition or {}).get("first", 1):04d}.xhtml"/></guide></package>\n')
    files["META-INF/container.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" '
                                       'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                                       '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                                       '</rootfiles></container>\n')

    def info(name, compress):
        zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
        zi.external_attr = 0o644 << 16
        return zi
    tmp = path.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(info("mimetype", False), "application/epub+zip")
        for name in sorted(files):
            data = files[name]
            z.writestr(info(name, not name.endswith(".png") and not name.startswith("OEBPS/img/")), data if isinstance(data, bytes) else data.encode("utf-8"))
    if path.exists() and path.read_bytes() == tmp.read_bytes():
        tmp.unlink()
    else:
        tmp.replace(path)


CSV_HEAD = ["part", "unit", "page", "source", "english", "url"]


def write_csv(rows, head, path, credit="", not_for=()):
    """A CSV file, UTF-8 with a BOM (Excel opens it with the right letters); written only when it changed.
    credit: the credit of the source text, in a last column "credit"; empty in the rows of the pages not_for."""
    import csv, io
    if credit:
        head, rows = [*head, "credit"], [[*r, "" if r[-1].split("#")[0].rsplit("/", 1)[-1] in not_for else credit] for r in rows]
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator="\r\n")
    wr.writerow(head)
    wr.writerows(rows)
    data = ("\ufeff" + buf.getvalue()).encode("utf-8")
    if not (path.exists() and path.read_bytes() == data):
        path.write_bytes(data)


def aligned_rows(chs):
    """One row per unit (paragraph) of the text, notes left out: part, unit, page, source, english, url."""
    rows = []
    for c in chs:
        n = 0
        for u in c["units"]:
            if u.get("note"):
                continue
            n += 1
            uid = u["id"] or str(n)
            rows.append([c["title"], uid, u.get("page", ""), marks(u["src"]), marks(u["en"]),
                         c["url"] + ("#" + u["id"] if u["id"] else "")])
    return rows


def sentence_rows(chs):
    """One row per aligned sentence pair (oskit.seg), notes left out; [] when the work has no aligned sentences."""
    rows = []
    for c in chs:
        for u in c["units"]:
            if u.get("note"):
                continue
            for k, s, e in u.get("sents") or []:
                rows.append([c["title"], u["id"], k, u.get("page", ""), marks(s), marks(e),
                             c["url"] + ("#" + u["id"] if u["id"] else "")])
    return rows


PDF_SPLIT_CHARS = 4_500_000  # text of one PDF at most: Weiss whole (11.7 M) gave 57 MB and 10 minutes


def pdf_groups(chs):
    """[(file suffix, label, chapters)]: one PDF of the whole work, or, for a long work, one PDF for each volume
    (the volumes as page_marks() finds them: the printed pages start again) and, where a volume is still too long or
    there are no volumes, for each run of chapters ("-part1", "Parts 1–40")."""
    size = lambda c: sum(len(u["src"]) + len(u["en"]) for u in c["units"])  # noqa: E731
    if sum(size(c) for c in chs) <= PDF_SPLIT_CHARS:
        return [("", "", chs)]
    marks = page_marks(chs)
    vols, cur = [], None
    for ci, c in enumerate(chs):
        first = next((marks[(ci, ui)][0][1] for ui in range(len(c["units"])) if (ci, ui) in marks), None)
        if c.get("vol"):
            cur = c["vol"]
        elif first and " " in first:
            cur = first.split()[0]
        vols.append(cur)
    runs = []
    for ci, c in enumerate(chs):
        if runs and vols[ci] == runs[-1][0]:
            runs[-1][1].append((ci, c))
        else:
            runs.append((vols[ci], [(ci, c)]))
    out = []
    for vol, items in runs:
        chunks, acc, n = [[]], 0, 0
        for ci, c in items:
            if chunks[-1] and acc + size(c) > PDF_SPLIT_CHARS:
                chunks.append([]); acc = 0
            chunks[-1].append((ci, c)); acc += size(c)
        for k, ch in enumerate(chunks, 1):
            a, b = ch[0][0] + 1, ch[-1][0] + 1
            parts = f"Parts {a}–{b}" if a != b else f"Part {a}"
            if vol and vol != "None":
                vi = ROMAN.index(vol) if vol in ROMAN else vol
                suffix = f"-vol{vi}" + (f"-{k}" if len(chunks) > 1 else "")
                label = f"Volume {vol}" + (f" ({parts})" if len(chunks) > 1 else "")
            else:
                suffix, label = f"-part{a}", parts
            out.append((suffix, label, [c for _, c in ch]))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    slug, site, out = argv[0], Path(argv[1]).resolve(), Path(argv[2]).resolve()
    search = argv[argv.index("--search") + 1] if "--search" in argv else None
    w = json.loads((site / "work.json").read_text(encoding="utf-8"))
    chs = collect(slug, site)
    if search:  # the search index from the same reading of the pages (kit 0.38.0: Löw, two minutes less)
        from oskit import search_index
        search_index.write(slug, site, search, chs)
    set_langs(w, chs)
    if not chs:
        print(f"export {slug}: no text units found", flush=True)
        return
    out.mkdir(parents=True, exist_ok=True)
    base = file_base(w)
    ename = epub_name(w)
    own = (base + ".", base + "-aligned.csv", base + "-sentences.csv", base + "-vol", base + "-part", ename)
    for old in out.glob("*"):
        if old.is_file() and not old.name.startswith(own):
            old.unlink()  # files under an earlier name
    write_txt(w, chs, out / f"{base}.txt")
    write_tei(w, chs, out / f"{base}.tei.xml")
    write_epub(w, chs, out / f"{base}.epub", slug, contents(slug, site, chs))
    # the readable name for Send to Kindle (kit 0.17.0); the hyphenated name stays for old links
    if not ((out / ename).exists() and (out / ename).read_bytes() == (out / f"{base}.epub").read_bytes()):
        shutil.copyfile(out / f"{base}.epub", out / ename)
    # since kit 0.17.0: the aligned CSV (one row per paragraph), the sentence pairs where oskit.seg aligned them,
    # and a PDF of the whole work (oskit.pdf; work.json "pdf": false or OSKIT_PDF=0 leaves it out)
    own_pages = (w.get("text_credit") or {}).get("not_for", [])   # pages whose source text is our own
    write_csv(aligned_rows(chs), CSV_HEAD, out / f"{base}-aligned.csv", credit_line(w), own_pages)
    sr = sentence_rows(chs)
    if sr:
        write_csv(sr, ["part", "unit", "sentence", "page", "source", "english", "url"], out / f"{base}-sentences.csv", credit_line(w), own_pages)
    elif (out / f"{base}-sentences.csv").exists():
        (out / f"{base}-sentences.csv").unlink()
    made = {}  # PDF file name -> the chapters in it
    if w.get("pdf") is False or os.environ.get("OSKIT_PDF") == "0":
        print(f"export {slug}: no PDF (work.json \"pdf\": false, or OSKIT_PDF=0)", flush=True)
    else:
        from oskit import pdf as pdfmod
        groups = pdf_groups(chs)
        if len(groups) > 1:
            print(f"  pdf: {len(groups)} files (the work is too long for one): "
                  + ", ".join(lab for _, lab, _ in groups), flush=True)
        index = {id(c): i for i, c in enumerate(chs, 1)}
        # kit 0.17.2: a PDF whose inputs did not change is taken from the live site, not printed (oskit.pdf.Live)
        live = pdfmod.Live(slug, base)
        hashes, parents = {}, []  # file name -> input hash; (hash, chapters) of a group that was cut in halves
        failed = False
        todo = [(suffix, label, part) for suffix, label, part in groups]
        while todo and not failed:
            suffix, label, part = todo.pop(0)
            name = f"{base}{suffix}.pdf"
            ttl = display_title(w) + (f", {label}" if label else "")
            h = pdfmod.input_hash(w, part, ttl, author_name(w), sub_title(chs, w))
            got = live.reuse(h, part, out)
            if got:
                for n, sub in got.items():
                    made[n] = sub
                    hashes[n] = h
                    print(f"  pdf: {n} reused (inputs unchanged, hash {h[:12]})", flush=True)
                if len(got) > 1:
                    parents.append((h, part))
                continue
            r = pdfmod.write_pdf(w, part, out / name, ttl, author_name(w), sub_title(chs, w))
            if r == "big" and len(part) > 1:  # too large: print the two halves (Bochart: images in the text)
                parents.append((h, part))
                half = len(part) // 2
                halves = []
                for k, sub in enumerate((part[:half], part[half:]), 1):
                    a, b = index[id(sub[0])], index[id(sub[-1])]
                    parts_ = f"Parts {a}–{b}" if a != b else f"Part {a}"
                    lab = (label.split(" (")[0] + f" ({parts_})") if label.startswith("Volume") else parts_
                    halves.append(((suffix or "") + f"-{k}" if label.startswith("Volume") else f"-part{a}", lab, sub))
                print(f"  pdf: cut in two: {halves[0][1]}; {halves[1][1]}", flush=True)
                todo[:0] = halves
            elif r is True:
                made[name] = part
                hashes[name] = h
                print(f"  pdf: {name} printed (hash {h[:12]})", flush=True)
            else:
                failed = True
        if failed:  # one file failed: no partial set
            made = {}
    for old in out.glob(f"{base}*.pdf"):
        if old.name not in made:
            old.unlink()
    # which PDF holds each page of the reader, for the citation_pdf_url tag (oskit.postbuild)
    pmap = out / f"{base}.pdf-map.json"
    if made:
        data = json.dumps({c["url"].split(f"/{slug}/", 1)[-1]: n for n, part in made.items() for c in part},
                          ensure_ascii=False, indent=0, sort_keys=True) + "\n"
        if not (pmap.exists() and pmap.read_text(encoding="utf-8") == data):
            pmap.write_text(data, encoding="utf-8", newline="\n")
    elif pmap.exists():
        pmap.unlink()
    # the input hash of each PDF (and of each group printed in halves), for the reuse at the next build
    phash = out / f"{base}.pdf-hash.json"
    if made:
        entries = {}
        for n, part in made.items():
            entries.setdefault(hashes[n], {"files": {}})["files"][n] = {
                "chapters": [0, len(part) - 1], "sha256": pdfmod.sha256_file(out / n)}
        for h, part in parents:  # a group cut in halves: its hash names all its files
            pos = {id(c): k for k, c in enumerate(part)}
            entries[h] = {"files": {n: {"chapters": [pos[id(sub[0])], pos[id(sub[-1])]],
                                        "sha256": pdfmod.sha256_file(out / n)}
                                    for n, sub in made.items() if id(sub[0]) in pos}}
        shas = {n: f["sha256"] for e in entries.values() for n, f in e["files"].items()}
        for h, e in live.entries.items():  # live entries of files reused as they are (the halves of a reused group)
            fs = e.get("files") if isinstance(e, dict) else None
            if h not in entries and fs and all(shas.get(n) == f.get("sha256") for n, f in fs.items()):
                entries[h] = e
        data = json.dumps({"about": "oskit.pdf input hashes (kit 0.17.2): a PDF is reused when its hash is the same",
                           "entries": entries}, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
        if not (phash.exists() and phash.read_text(encoding="utf-8") == data):
            phash.write_text(data, encoding="utf-8", newline="\n")
    elif phash.exists():
        phash.unlink()
    # one chapter (one page of the reader) as plain text and TEI: chapters/<page>.txt, read by /assets/os.js
    cdir = out / "chapters"
    cdir.mkdir(exist_ok=True)
    keep = set()
    for c in chs:
        cw = dict(w, title=f"{plain(w['title'])}: {c['title']}", url=c["url"])
        write_txt(cw, [c], cdir / f"{c['file']}.txt")
        write_tei(cw, [c], cdir / f"{c['file']}.tei.xml")
        keep |= {f"{c['file']}.txt", f"{c['file']}.tei.xml"}
    for old in cdir.glob("*"):
        if old.name not in keep:
            old.unlink()
    n = sum(len(c["units"]) for c in chs)
    sizes = ", ".join(f"{p.name} {p.stat().st_size // 1024} KB" for p in sorted(out.glob(f"{base}.*")))
    print(f"export {slug}: {len(chs)} chapters, {n} units; {sizes}", flush=True)


if __name__ == "__main__":
    main()
