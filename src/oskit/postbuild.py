"""Open Seforim post-build pass for a work's built pages. Standard library only; safe to run again.

py -3.13 -m oskit.postbuild <slug> <site_dir>      (slug "" for the org site root)
(The old command, py -3.13 openseforim-site/tools/postbuild.py <slug> <site_dir>, still works.)

For each HTML page under site_dir it:
  - writes one marked block before </head> (<!--os:seo--> ... <!--/os:seo-->) with the canonical URL,
    Open Graph / Twitter tags, the site icons and, on the work's home page, JSON-LD from work.json;
  - adds a meta description when the page has none (from the first English paragraph);
  - adds lang="he" / "syr" / "ar" to right-to-left elements that have no lang attribute; gives a Yiddish text, a German
    note and a bare source cell their true language (true_langs);
  - marks the main part of an index page (main_landmark) and writes the work's own 404.html (error_page);
  - adds ?v=<hash> to the work's own .css/.js links, so browsers fetch new files after a deploy (an old ?v= is
    replaced by the current hash); the shared /assets/*.css|js get no stamp, and an old stamp is removed
    (assets/os.js keeps them fresh, see "freshen" there);
  - removes the old inline theme script (the early script below replaces it), and adds the shared os.css / os.js
    when a page does not load them;
  - writes the work's footer before </body> (<!--os:foot--> ... <!--/os:foot-->): edition, citation, licence, the
    download files in downloads/<slug>/ (whole work, and this chapter), corrections; the work's data for os.js in
    <script id="os-work">;
  - gives every exported chapter <link rel="prev/next"> in the order of the contents page, and a shared pager
    (nav.os-pager) at the foot when the page has no previous/next links of its own.
Every reader's build script calls this at its end.

The download files: <site_dir>/downloads when the reader's build made them there (oskit.export, a step of
build-reader.yml; the links are /<slug>/downloads/...), else downloads/<slug>/ of the site clone (/downloads/<slug>/...).
The site clone is found by oskit.paths.site_root(): OSKIT_SITE_ROOT, else a search upward from <site_dir>. With
neither, the footer has no download links and the chapters no pager.
"""
import hashlib, html, json, os, re, sys
from importlib import resources
from pathlib import Path
from urllib.parse import quote

from oskit import dicta_refs, ids, paths, talmud_seg, wikidata
from oskit import titles as titles_mod

sys.stdout.reconfigure(encoding="utf-8")
SITE = "https://openseforim.org"
SITE_ROOT = None  # the openseforim-site clone; set by run() (oskit.paths.site_root)
SEG_STATS = {}  # counts of oskit.talmud_seg over the pages of this run
ASSET_REF = re.compile(r'(href|src)="([^"?]+\.(?:css|js))(?:\?v=[0-9a-f]{8})?"')
# the old per-page theme script, from before the early script (os:early) took over
LEGACY_THEME = re.compile(r"<script>var osT=localStorage\.getItem\('os-theme'\);osT&&osT!='auto'&&"
                          r"document\.documentElement\.setAttribute\('data-theme',osT\)</script>\n?")
OG_IMAGE = SITE + "/assets/og.png"
SKIP_DIRS = {"pipeline", "node_modules", ".git", "scans", "data", ".venv", "tools", "ux-review", "logs", "downloads"}
BLOCK = re.compile(r"\n?<!--os:seo-->.*?<!--/os:seo-->\n?", re.S)
EARLY_BLOCK = re.compile(r"<!--os:early-->.*?<!--/os:early-->", re.S)
# First thing in <head>, before any stylesheet: applies the saved theme (with a matching color-scheme meta, so the
# blank page before the first paint is not in the device's colours), text size and Hebrew font.
# Keys and fonts match assets/os.js. Bochart's old 'bh-size' choice is taken over once.
# The referrer policy: a link to another site (Sefaria, a library's scan) sends no referrer; links inside the site
# keep it. assets/os.js sets the same policy for a page that was built before 12-Dec-2026.
EARLY = ("<!--os:early--><meta name=\"referrer\" content=\"same-origin\"><script>(function(){try{var d=document.documentElement,L=localStorage,"
         "t=L.getItem('os-theme')||'auto';if(t==='paper'&&d.classList.contains('os-own-palette'))t='light';"
         "if(t!=='auto')d.setAttribute('data-theme',t);var m=document.createElement('meta');m.name='color-scheme';"
         "m.content=t==='dark'?'dark':t==='auto'?'light dark':'light';document.head.appendChild(m);"
         "var s=L.getItem('os-size'),"
         "h=L.getItem('os-he'),b=L.getItem('bh-size');if(s===null&&b){s=b;L.setItem('os-size',b)}"
         "if(s)d.setAttribute('data-os-size',s);"
         "var w=L.getItem('os-width'),v=L.getItem('os-mv');if(w)d.setAttribute('data-os-width',w);"
         "if(v)d.setAttribute('data-os-mv',v);"
         "['cols','mn','refs'].forEach(function(k){var x=L.getItem('os-'+k);if(x)d.setAttribute('data-os-'+k,x)});"
         "if(h)d.setAttribute('data-os-he',h)}catch(e){}})()</script><!--/os:early-->")

# The reading fonts are served by the site itself (assets/fonts/, the @font-face rules are in assets/os.css).
OWN_FONTS = ("Noto+Serif", "Noto+Serif+Hebrew", "Frank+Ruhl+Libre", "David+Libre")
GFONT_LINK = re.compile(r'<link\b[^>]*\bhref="(https://fonts\.googleapis\.com/css2\?[^"]*)"[^>]*>\n?')
GFONT_PRE = re.compile(r'<link rel="preconnect" href="https://fonts\.g(?:oogleapis|static)\.com"(?: crossorigin)?>\n?')


def own_fonts(html):
    """Take the Google Fonts links of the self-hosted families out of a page. A link that also asks for another
    family (Syriac, Arabic) keeps only that family; the preconnect hints go when no such link is left."""
    def one(m):
        url = m.group(1)
        fams = re.findall(r"family=([^&]+)", url.replace("&amp;", "&"))
        rest = [f for f in fams if f.split(":")[0] not in OWN_FONTS]
        if len(rest) == len(fams):
            return m.group(0)
        if not rest:
            return ""
        amp = "&amp;" if "&amp;" in url else "&"
        return m.group(0).replace(url, "https://fonts.googleapis.com/css2?" + amp.join(f"family={f}" for f in rest)
                                  + amp + "display=swap")
    html = GFONT_LINK.sub(one, html)
    if "fonts.googleapis.com/css" not in html:
        html = GFONT_PRE.sub("", html)
    return html


HE = re.compile(r"[֐-׿]")
SYR = re.compile(r"[܀-ݏ]")
AR = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-z]")


_ONES = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


def _num(words):
    """'Twenty-Six' -> 26, 'Eleven' -> 11; None if it is not a number in words."""
    w = words.lower().split("-")
    if len(w) == 1:
        return _ONES.index(w[0]) + 1 if w[0] in _ONES else _TENS.get(w[0])
    if len(w) == 2 and w[0] in _TENS and w[1] in _ONES[:9]:
        return _TENS[w[0]] + _ONES.index(w[1]) + 1
    return None


def esc(s):
    return html.escape(s, quote=True)


INLINE_TAG = re.compile(r"(?is)</?(?:a|i|em|b|strong|span|small|abbr|cite|bdi|q|code|u|s|mark|time|var)\b[^>]*>")


def text_of(fragment):
    fragment = re.sub(r"(?is)<(script|style|nav|header|footer|select|form|button|sup)\b.*?</\1>", " ", fragment)
    # margin marks inside a paragraph (row number, scan page, Sefaria paragraph, doubtful-reading sign) are not text
    fragment = re.sub(r'(?is)<a\b[^>]*\bclass="[^"]*\b(?:ln|scanlink|sefaria|warn)\b[^"]*"[^>]*>.*?</a>', " ", fragment)
    fragment = re.sub(r"\s+", " ", fragment)  # a line break in the HTML source is not a break in the text
    fragment = re.sub(r"(?i)<br\s*/?>", "\n", fragment)
    fragment = INLINE_TAG.sub("", fragment)  # inline markup stays in its sentence (a name in <i> is not a break)
    fragment = re.sub(r"(?s)<[^>]+>", "\n", fragment)
    return html.unescape(fragment)


def english_chunks(body):
    """The stretches of English prose after the h1 (60 characters or more, mostly Latin letters)."""
    start = body.find("</h1>")
    t = text_of(body[start + 5:] if start >= 0 else body)
    for chunk in re.split(r"\n\s*\n|\n", t):
        c = " ".join(chunk.split())
        if len(c) < 60:
            continue
        letters = [ch for ch in c if ch.isalpha()]
        if not letters or sum(1 for ch in letters if LATIN.match(ch)) / len(letters) < 0.85:
            continue
        yield c


HOME_HEAD = re.compile(r'(?is)(<p class="title-he[^"]*"[^>]*>.*?</p>\s*)?(<h1[^>]*>)(.*?)</h1>(\s*<p class="(?:sub|muted)"[^>]*>)?')


def home_heading(body, work):
    """The heading of a work's index page as on the site's home page (kit 0.23.0): the English title (oskit.titles), the
    original and the Hebrew title under it, and the author before the line that describes the work. A page whose
    heading is the English title already stays as it is (Krauss, and a second run)."""
    en = titles_mod.english(work)[0]
    m = HOME_HEAD.search(body)
    if not en or not m or " ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).split()) == en:
        return body
    ot = " · ".join(x for x in (ital(titles_mod.original(work)),
                                f'<span lang="he" dir="rtl">{esc(work["title_he"])}</span>' if work.get("title_he") else "") if x)
    head = f"{m.group(2)}{esc(en)}</h1>" + (f'\n<p class="os-orig">{ot}</p>' if ot else "")
    by, rest = esc(author_name(work) or ""), body[m.end():]
    if not m.group(4):
        return body[:m.start()] + head + (f'\n<p class="sub">{by}</p>' if by else "") + rest
    line, end, after = rest.partition("</p>")
    line = re.sub(r'\s*·\s*(?:<span lang="he"[^>]*>[^<]*</span>|<i>[^<]*</i>)\s*$', "", line)  # stands above now
    # "The Roaring Lion (1639): a rabbi's case" -> "1639: a rabbi's case"; "The Touchstone (1322), with" -> "1322, with"
    bare = re.escape(esc(re.sub("^(A|The) ", "", en)))
    cut = re.match(rf"(?i)(?:A |The )?{bare}(?: \((\d{{4}})\))?([:,]) ", line)
    if cut:
        line = (cut.group(1) + cut.group(2) + " " if cut.group(1) else "") + line[cut.end():]
    line = line[:1].upper() + line[1:]
    if by and by.split()[-1] not in line[:70]:
        line = f"{by} · {line}"
    return body[:m.start()] + head + m.group(4) + line + end + after


def boiler_key(c):
    """A stretch with its numbers blanked ('350 lines. One row is...'), to find the text that pages repeat."""
    return re.sub(r"\d+(?:\s*[,–-]\s*\d+)*", "#", c)  # a list or range of numbers ('Pp. 114, 115, 116') is one mark


def first_english(body, avoid=()):
    """First stretch of English prose after the h1, for a meta description. A stretch whose boiler_key is in
    `avoid` (text that 3 or more pages of the work repeat: a credit line, a note on the layout) is passed over."""
    for c in english_chunks(body):
        if boiler_key(c) in avoid:
            continue
        if len(c) > 158:
            c = c[:155].rsplit(" ", 1)[0].rstrip(",;:—-·– ") + "…"
        return c.rstrip(",;:—-·– ")
    return ""


def meta(attr, key, value):
    return f'<meta {attr}="{key}" content="{esc(value)}">'


def stamp(m, base):
    attr, url = m.group(1), m.group(2)
    if url.startswith("/assets/"):
        # a shared file has no stamp: assets/os.js (freshen) gets a new copy by itself, so a change of a shared
        # file needs no change in the pages of the works
        return f'{attr}="{url}"'
    elif url.startswith(("http", "//", "/", "data:")):
        return m.group(0)
    else:
        f = base / url
    if not f.is_file():
        return m.group(0)
    # line ends normalised: a Windows checkout (CRLF) and a CI checkout (LF) of one file get the same stamp
    h = hashlib.md5(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:8]
    return f'{attr}="{url}?v={h}"'


def add_lang(m):
    tag, attrs, after = m.group(1), m.group(2), m.group(3)
    if re.search(r"\blang=", attrs):
        return m.group(0)
    sample = after[:200]
    lang = "he" if HE.search(sample) else "syr" if SYR.search(sample) else "ar" if AR.search(sample) else None
    if not lang:
        return m.group(0)
    return f"<{tag}{attrs} lang=\"{lang}\">{after}"


LANG_NAMES = {"he": "Hebrew", "la": "Latin", "de": "German", "syr": "Syriac", "ar": "Arabic"}
HE_ROW = re.compile(r'(?s)<p class="he" lang="he" dir="rtl">(.*?)</p>')
KEPT = {}  # the kept IDs of this reader (oskit.ids: data/ids.json)
BARE_CELL = re.compile(r'<div class="cell de"(?![^>]*\blang=)(?=[^>]*>(?!\s*(?:German|Latin)\b))')  # not the column title "German (Löw)"


def true_langs(body, work):
    """The true language of the source text (kit 0.33.0). A Yiddish work (Glikl) is built like a Hebrew one: its rows get
    lang="yi", and an editor's note in Latin letters gets lang="de", left to right. The source cells of Bochart and Lewysohn
    that have no language get that of the work."""
    src = src_lang(work)
    if src == "yi":
        def row(m):
            txt = re.sub(r"<[^>]+>|&\w+;", "", re.sub(r'(?s)<span class="fnpage">.*?</span>', "", m[1]))
            german = len(re.findall("[A-Za-zÀ-ž]", txt)) > 2 * len(re.findall("[\u05d0-\u05ea]", txt))
            return f'<p class="he" lang="{"de" if german else "yi"}" dir="{"ltr" if german else "rtl"}">{m[1]}</p>'
        body = HE_ROW.sub(row, body)
    elif src in ("de", "la"):
        body = BARE_CELL.sub(f'<div class="cell de" lang="{src}"', body)
    return body


def main_landmark(body):
    """An index page with no <main>: its one <article> (Emden: its one div.wrap) is the main part, for screen readers. A role,
    not another tag: the style sheets have rules for `main` that are meant for the reading pages."""
    if re.search(r'<main\b|role="main"', body):
        return body
    for pat in (r"<article\b", r'<div (?=class="wrap\b)'):
        if len(re.findall(pat, body)) == 1:
            return re.sub(pat, lambda m: m[0].rstrip() + ' role="main"' + (" " if m[0].endswith(" ") else ""), body, count=1)
    return body


def error_page(root, slug, work):
    """404.html of a work: GitHub Pages shows it for a wrong address below /<slug>/ (without it: GitHub's own page, with no
    way back)."""
    name = work.get("short_title") or work["title"]
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · {esc(plain(name))} · Open Seforim</title>
<meta name="robots" content="noindex">
<script>var osT=localStorage.getItem('os-theme');osT&&osT!='auto'&&document.documentElement.setAttribute('data-theme',osT)</script>
<link rel="stylesheet" href="/assets/os.css">
<script src="/assets/os.js" defer></script>
</head><body class="os-landing">
<main class="wrap"><section class="hero"><h1>Page not found</h1>
<p>{ital(name)} has no page at this address. <a href="/{slug}/">Go to the contents of the work</a>, or to the <a href="/">list of all works</a>.</p></section></main>
</body></html>
"""
    (root / "404.html").write_text(page, encoding="utf-8", newline="\n")


def src_lang(work):
    """work.json source_lang as a code: it may be a code ('la') or a name ('Hebrew', 'Hebrew and Aramaic')."""
    v = (work.get("source_lang") or "he").strip()
    if v in LANG_NAMES:
        return v
    for code, name in LANG_NAMES.items():
        if v.lower().startswith(name.lower()):
            return code
    return v


# The source language(s) of a work, for the citation metadata (citation_language tags here; CITATION.cff and
# .zenodo.json of the site's tools/citation_files.py). A code: ISO 639-1 where there is one, else ISO 639-3.
# "syr" (Syriac, the macrolanguage) is given as "syc" (Classical Syriac): Barhebraeus. "arc" is Aramaic as library
# catalogues use it (ISO 639-2 "Official Aramaic"; the Talmud's Aramaic has no 639-1 code).
LANG_LABELS = {"he": "Hebrew", "arc": "Aramaic", "de": "German", "la": "Latin", "syc": "Syriac", "ar": "Arabic",
               "jrb": "Judeo-Arabic", "yi": "Yiddish"}
ISO3 = {"he": "heb", "arc": "arc", "de": "deu", "la": "lat", "syc": "syc", "ar": "ara", "jrb": "jrb", "yi": "yid"}
_LANG_CODES = {"syr": "syc", "yid": "yi", "heb": "he", "deu": "de", "lat": "la", "ara": "ar"}


def source_langs(work):
    """The languages of the source text, as codes: work.json source_lang may be a code ('la', 'syr') or names
    ('Hebrew and Aramaic', 'Judeo-Arabic and Aramaic'); with none, Hebrew. [] for a catalogue."""
    if work.get("kind") not in ("translation", "source"):
        return []
    v = (work.get("source_lang") or "he").strip()
    if v in LANG_LABELS or v in _LANG_CODES:
        return [_LANG_CODES.get(v, v)]
    by_name = {n.lower(): c for c, n in LANG_LABELS.items()}
    out = []
    for part in re.split(r"\s*(?:,|\band\b)\s*", v):
        c = by_name.get(part.strip().lower())
        if c and c not in out:
            out.append(c)
    return out or ["he"]


def plain(s):
    return s.replace("*", "")


def strip_dates(author):
    """The author line without its last bracket (the dates): 'Isaac Hirsch Weiss (1815–1905)' -> 'Isaac Hirsch
    Weiss'. Only the last bracket: a bracket inside the name stays ('Judah Aryeh (Leone) Modena (1571–1648)' ->
    'Judah Aryeh (Leone) Modena'; before kit 0.17.2 a greedy pattern cut it to 'Judah Aryeh')."""
    return re.sub(r"\s*\([^()]*\)$", "", author or "").strip()


def author_name(work):
    """'Isaac Hirsch Weiss (1815–1905)' -> 'Isaac Hirsch Weiss'; None when the author line is not a person."""
    a = strip_dates(work.get("author"))
    return a if a and not a.lower().startswith(("letters", "various", "anonymous")) else None


def home_title(work):
    """<title> of a work's home page, for search: the book's name first (and the Hebrew title), the author, and what
    the page gives ('English translation'). work.json "page_title" overrides it, and then the kit's data/search-titles.json
    (original name, what the book is, author, "in English"; chosen by the owner, 27-Dec-2026)."""
    chosen = json.loads(resources.files("oskit").joinpath("data/search-titles.json").read_text(encoding="utf-8"))
    if got := work.get("page_title") or chosen.get(work.get("slug")):
        return got
    kind = work.get("kind")
    if kind not in ("translation", "source"):
        return None
    # no short_title: the *Title* part of 'Author, *Title*', so the author does not come twice
    m = re.search(r"\*([^*]+)\*", work["title"])
    short = plain(work.get("short_title") or (m.group(1) if m else work["title"]))
    m = re.match(r"(.+?), \*", work["title"])  # 'I. H. Weiss, *Dor Dor ve-Dorshav*' -> 'I. H. Weiss'
    by = m.group(1) if m else None
    rest = re.match(r"\*[^*]+\*,\s*(.+)$", work["title"])  # '*Iggerot Kena'ot*, Letters of Zeal'
    name = short + (f" ({work['title_he']})" if work.get("title_he") else "") + (f", {rest.group(1)}" if rest else "")
    if by:
        name += f" by {by}"
    src = src_lang(work)
    lang = LANG_NAMES.get(src, "")
    if kind == "source":
        return f"{name}: {lang} text".strip()
    if src == "he" or not lang:
        return f"{name}: English translation"
    return f"{name}: {lang} text and English translation"


def author_ld(work, links=()):
    """The author of a work for JSON-LD: a Person, or a list for Mishnat Eretz Yisrael, whose "author" names three people
    (links, the pages about the author, are Shmuel Safrai's alone there); None for a work with no author."""
    if work.get("slug") == "mishnat-eretz-yisrael":
        people = [{"@type": "Person", "name": n} for n in ("Shmuel Safrai", "Ze'ev Safrai", "Chana Safrai")]
    elif author_name(work):
        people = [{"@type": "Person", "name": author_name(work)}]
    else:
        return None
    if links:
        people[0]["sameAs"] = links
    return people if len(people) > 1 else people[0]


def publisher():
    return {"@type": "Organization", "name": "Open Seforim", "url": SITE + "/",
            "logo": SITE + "/assets/logo-512.png",
            "founder": {"@type": "Person", "name": "Ezra Brand", "url": "https://www.ezrabrand.com/"},
            "sameAs": ["https://github.com/openseforim", wikidata.PUBLISHER]}


def jsonld(work, url):
    # the name of a Book is its title ("Moreh Nevukhei ha-Zeman"); the author has a field of their own
    book = work.get("kind") in ("translation", "source")
    name = book_name(work) if book else plain(work["title"])
    d = {"@context": "https://schema.org", "@type": "Book", "name": name, "url": url, "image": OG_IMAGE,
         "publisher": publisher(),
         "editor": {"@type": "Person", "name": "Ezra Brand"},
         "isAccessibleForFree": True}
    src = src_lang(work)
    other = [t for t in (titles_mod.english(work)[0], work.get("title_he")) if t and t != name]
    if other:
        d["alternateName"] = other if len(other) > 1 else other[0]
    if author_ld(work):
        d["author"] = author_ld(work)
    if work.get("kind") == "translation":
        d["inLanguage"] = [src, "en"]
        orig = {"@type": "Book", "name": plain(work.get("short_title") or work["title"]), "inLanguage": src}
        if work.get("title_he"):
            orig["alternateName"] = work["title_he"]
        if d.get("author"):
            orig["author"] = d["author"]
        d["translationOfWork"] = orig
        d["translator"] = {"@type": "Person", "name": "Ezra Brand"}
    elif work.get("kind") == "source":
        d["inLanguage"] = src
    if work.get("summary"):
        d["description"] = work["summary"].replace("*", "")
    if work.get("licence", {}).get("url"):
        d["license"] = work["licence"]["url"]
    if work.get("base_edition"):
        b = {"@type": "Book", "name": work["base_edition"]["label"]}
        if work["base_edition"].get("scan_url"):
            b["url"] = work["base_edition"]["scan_url"]
        d["isBasedOn"] = b
    same = ([work["repo"]] if work.get("repo") else []) + (["https://doi.org/" + work["doi"]] if work.get("doi") else [])
    slug = work.get("slug")
    if slug in wikidata.IDENTITIES:
        work_links, author_links = wikidata.IDENTITIES[slug]
        same.extend(work_links)
        d["author"] = author_ld(work, author_links)
        if "translationOfWork" in d:
            d["translationOfWork"]["sameAs"] = work_links
            d["translationOfWork"]["author"] = d["author"]
    if same and work.get("kind") != "catalogue":
        d["sameAs"] = same if len(same) > 1 else same[0]
    if work.get("kind") == "catalogue":
        # Google Dataset search: creator is expected; identifier, sameAs, keywords, temporalCoverage and
        # distribution are recommended (work.json keys "keywords", "temporal_coverage", "data_download").
        d["@type"] = "Dataset"
        d["creator"] = {"@type": "Person", "name": "Ezra Brand", "url": "https://www.ezrabrand.com/"}
        if work.get("doi"):
            d["identifier"] = "https://doi.org/" + work["doi"]
        if work.get("repo"):
            d["sameAs"] = work["repo"]
        if work.get("keywords"):
            d["keywords"] = work["keywords"]
        if work.get("temporal_coverage"):
            d["temporalCoverage"] = work["temporal_coverage"]
        if work.get("data_download"):
            d["distribution"] = [{"@type": "DataDownload", "contentUrl": f["url"], "encodingFormat": f["format"]}
                                 for f in work["data_download"]]
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"


def breadcrumb_jsonld(work, slug, url, name):
    """Open Seforim › the work › this page, so search results show the path instead of the bare URL."""
    items = [("Open Seforim", SITE + "/"), (plain(work.get("short_title") or work["title"]), f"{SITE}/{slug}/")]
    if name and url != f"{SITE}/{slug}/":
        items.append((name, url))
    d = {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                             for i, (n, u) in enumerate(items)]}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def book_name(work):
    """The title of a work without its author: "Moreh Nevukhei ha-Zeman"."""
    m = re.search(r"\*([^*]+)\*", work["title"])
    return plain(work.get("short_title") or (m.group(1) if m else work["title"]))


def chapter_jsonld(work, slug, url, name):
    """A chapter page as a Chapter of its Book, with the author, translator, languages and licence of the work."""
    src = src_lang(work)
    d = {"@context": "https://schema.org", "@type": "Chapter", "name": name, "url": url,
         "isPartOf": {"@type": "Book", "name": book_name(work), "url": f"{SITE}/{slug}/"}}
    if author_ld(work):
        d["author"] = author_ld(work)
    if work.get("kind") == "translation":
        d["translator"] = {"@type": "Person", "name": "Ezra Brand"}
        d["inLanguage"] = [src, "en"]
    else:
        d["inLanguage"] = src
    if work.get("licence", {}).get("url"):
        d["license"] = work["licence"]["url"]
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def contents_heading(body):
    """A hidden h2 "Contents" at the start of a contents list whose own headings are h3, when no h2 comes before them:
    a screen reader and a search engine then see h1, h2, h3 with no step left out. Nothing changes for the eye."""
    nav = re.search(r'<nav class="os-toc"[^>]*>', body)
    if not nav or re.search(r"<h2\b", body[:nav.end()]):
        return body
    first = re.search(r"<h([23])\b", body[nav.end():body.find("</nav>", nav.end())])
    if not first or first.group(1) != "3":
        return body
    return body[:nav.end()] + '<h2 class="vh">Contents</h2>' + body[nav.end():]


def site_breadcrumb_jsonld(url, name):
    """Open Seforim › this page, for the site's own pages (About, Help, Next, Resources)."""
    d = {"@context": "https://schema.org", "@type": "BreadcrumbList",
         "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Open Seforim", "item": SITE + "/"},
                             {"@type": "ListItem", "position": 2, "name": name, "item": url}]}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def search_description(slug, work):
    """The meta description of a work's home page where its summary is too long for a search result (over 160
    characters): "search_desc" in work.json, else the kit's data/descriptions.json; "" when there is none."""
    t = json.loads(resources.files("oskit").joinpath("data/descriptions.json").read_text(encoding="utf-8"))
    return work.get("search_desc") or t.get(slug, "")


def site_jsonld():
    d = {"@context": "https://schema.org", "@type": "WebSite", "name": "Open Seforim", "url": SITE + "/",
         "description": "Open readers for Hebrew and Judaica texts: source text, page scans and English translation side by side.",
         "publisher": publisher()}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"


# ---- the work's footer, written into the page (was built by os.js after a fetch of work.json) ----
DOWNLOADS = Path("/nonexistent-oskit-downloads")  # SITE_ROOT / "downloads", set by run()
# The download files of the work in hand, set by run(): the reader's own <pages>/downloads (made by oskit.export in
# the reader's build, published at /<slug>/downloads/), else the site repo's downloads/<slug> (/downloads/<slug>/).
DL_DIR = Path("/nonexistent-oskit-downloads")
DL_URL = ""
FOOT_BLOCK = re.compile(r"\n?<!--os:foot-->.*?<!--/os:foot-->\n?", re.S)
DL_NAMES = {"txt": "Plain text", "xml": "TEI XML", "epub": "EPUB", "pdf": "PDF"}
DL_ORDER = {"txt": 0, "xml": 1, "epub": 2, "pdf": 3, "csv": 4}


def dl_label(fn):
    """The link text of a download file: by its extension; the two CSV files (kit 0.17.0) by their name."""
    if fn.endswith("-aligned.csv"):
        return "CSV (paragraphs)"
    if fn.endswith("-sentences.csv"):
        return "CSV (sentences)"
    m = re.search(r"-(vol|part)(\w+?)(?:-(\d+))?\.pdf$", fn)
    if m:  # a long work's PDF in several files (oskit.export.pdf_groups)
        return (f"PDF vol. {m.group(2)}" + (f".{m.group(3)}" if m.group(3) else "")) if m.group(1) == "vol" \
            else f"PDF from part {m.group(2)}"
    ext = fn.rsplit(".", 1)[1]
    return DL_NAMES.get(ext, ext.upper())


def dl_key(fn):
    num = [int(n) for n in re.findall(r"\d+", fn)]
    return (DL_ORDER.get(fn.rsplit(".", 1)[1], 9), fn.endswith("-sentences.csv"), num, fn)


def pdf_url(slug, rel):
    """The absolute URL of the PDF that holds the page rel (oskit.export, kit 0.17.0: <base>.pdf-map.json names
    the PDF of each page; a long work has one PDF per volume), else None. Postbuild runs again after the export
    (build-reader.yml), so the tag follows the files of the same build."""
    if not slug or DL_URL != f"/{slug}/downloads" or not DL_DIR.is_dir():
        return None
    maps = sorted(DL_DIR.glob("*.pdf-map.json"))
    if not maps:
        return None
    m = json.loads(maps[0].read_text(encoding="utf-8"))
    name = m.get(rel) or (next(iter(m.values())) if len(set(m.values())) == 1 else None)
    if not name and rel == "index.html" and m:
        # the home (contents) page of a work in several PDFs (Weiss, Bochart, Mishnat Eretz Yisrael; kit 0.17.2):
        # citation_pdf_url takes one URL, so it names the first volume's PDF (the first file in the order of the
        # download links), not the whole work
        name = min(set(m.values()), key=dl_key)
    return f"{SITE}{DL_URL}/{quote(name)}" if name and (DL_DIR / name).is_file() else None
# the chapter files are the page's text again: a crawler is not asked to follow them (robots.txt of the site also
# closes /downloads/*/chapters/)
CHAPTER_DL = ' download rel="nofollow"'
H1 = re.compile(r"(?is)<h1[^>]*>(.*?)</h1>")
TITLE_MARK = re.compile(r"\s*(\((?:\d+|[Pp]art \d+[^)]{0,20}|[IVX]+|השני|השלישי)\))$")
TITLE_TAG = re.compile(r"(?is)<title>(.*?)</title>")
OG_TITLE = re.compile(r'<meta property="og:title" content="([^"]*)"')


def ital(s):
    """Escape, then *Book Title* in italics (work.json marks titles with asterisks), as os.js does."""
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", esc(s))


def link(href, text_html, extra=""):
    rel = ' rel="noopener"' if href.startswith("http") else ""
    return f'<a href="{esc(href)}"{rel}{extra}>{text_html}</a>'


def h1_text(t):
    """The page's h1 as plain text, without the subtitle (span.sub, small)."""
    m = H1.search(t)
    if not m:
        return ""
    s = re.sub(r'(?is)<span class="sub">.*?</span>|<small\b.*?</small>', " ", m.group(1))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def chapter_file(rel):
    """downloads/<slug>/chapters/<name>.txt for the page at rel (tools/export.py: page path, / -> -)."""
    return rel[:-5].replace("/", "-")


def work_files(slug):
    d = DL_DIR
    if not slug or not d.is_dir():
        return []
    names = [p.name for p in d.glob("*.*") if p.is_file() and not p.name.endswith(".json")]
    # the EPUB under its readable name ("Tahkemoni - Judah al-Harizi.epub", kit 0.17.0) is the one linked; its
    # hyphenated copy stays on the server for old links
    if any(n.endswith(".epub") and " " in n for n in names):
        names = [n for n in names if not (n.endswith(".epub") and " " not in n)]
    return sorted(names, key=dl_key)


def markdown_copy(slug, rel):
    """The address of the Markdown copy of a page that the export made a chapter of, or of the work's list of chapters; else ""."""
    chapters = DL_DIR / "chapters"
    if rel == "index.html":
        return f"{SITE}/data/{slug}/index.md" if chapters.is_dir() and any(chapters.glob("*.txt")) else ""
    return f"{SITE}/data/{slug}/{rel[:-5]}.md" if (chapters / (chapter_file(rel) + ".txt")).is_file() else ""


def reading_order(root, slug):
    """{page: (previous page, next page, contents page)}: the order of the links in a contents page (index.html;
    the one in the page's own folder first), keeping only pages that tools/export.py exported as chapters."""
    cdir = DL_DIR / "chapters" if slug else None
    if not cdir or not cdir.is_dir():
        return {}
    have = {p.name for p in cdir.glob("*.txt")}
    out = {}
    indexes = [p for p in root.rglob("index.html") if not SKIP_DIRS & set(p.relative_to(root).parts[:-1])]
    for idx in sorted(indexes, key=lambda p: -len(p.relative_to(root).parts)):
        seen, seq = set(), []
        for h in re.findall(r'<a\b[^>]*?\shref="([^"#?]+\.html)(?:[#?][^"]*)?"', idx.read_text(encoding="utf-8")):
            if h.startswith(("http", "/", "..")) or h == "index.html":
                continue
            f = (idx.parent / h).resolve()
            if f in seen or not f.is_file():
                continue
            try:
                rel = f.relative_to(root).as_posix()
            except ValueError:
                continue
            if chapter_file(rel) + ".txt" in have:
                seen.add(f)
                seq.append(f)
        if seq and all(re.fullmatch(r"p\d+\.html", p.name) for p in seq):
            seq.sort(key=lambda p: int(p.stem[1:]))
        for i, f in enumerate(seq):
            out.setdefault(f, (seq[i - 1] if i else None, seq[i + 1] if i + 1 < len(seq) else None, idx))
    return out


def own_link(body, href, arrow, rel):
    """Does the page already link href as its own previous/next link (rel, an arrow or the word)?"""
    h = re.escape(href)
    return bool(re.search(rf'<a\b[^>]*\shref="(?:\./)?{h}(?:#[^"]*)?"[^>]*\srel="{rel}"', body)
                or re.search(rf'<a\b[^>]*\srel="{rel}"[^>]*\shref="(?:\./)?{h}(?:#[^"]*)?"', body)
                or re.search(rf'<a\b[^>]*\shref="(?:\./)?{h}(?:#[^"]*)?"[^>]*>(?:(?!</a>).){{0,200}}?(?:{arrow})',
                             body, re.S))


def short(s, n=60):
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0] + "…"


def pager_html(page, prev, nxt, idx, titles):
    def href(f):
        return Path(os.path.relpath(f, page.parent)).as_posix()
    parts = []
    if prev:
        parts.append(f'<a rel="prev" href="{esc(href(prev))}"><span aria-hidden="true">←</span> {esc(short(titles(prev)))}</a>')
    parts.append(f'<a class="os-pager-toc" href="{esc(href(idx))}">All parts</a>')
    if nxt:
        parts.append(f'<a rel="next" href="{esc(href(nxt))}">{esc(short(titles(nxt)))} <span aria-hidden="true">→</span></a>')
    return '<nav class="os-pager" aria-label="Previous and next page">' + "".join(parts) + "</nav>"


def issue_url(work, where, url):
    """A new issue on the "Report a mistake" form (correction.yml in openseforim/.github), passage filled in."""
    title = "Correction: " + (work.get("short_title") or work["title"]).replace("*", "") + ": " + where
    return (work["repo"] + "/issues/new?template=correction.yml&title=" + quote(title, safe="") +
            "&passage=" + quote(url, safe=""))


def foot_html(w, slug, rel, url, body, chapter):
    """The footer that os.js used to build: edition, citation, downloads, corrections."""
    base = f"/{slug}/"
    c1 = ["<div><h2>About this edition</h2>"]
    st = f"<p>{ital(w['title'])}"
    if w.get("status_label"):
        st += f' <span class="os-status">{esc(w["status_label"])}</span>'
    c1.append(st + "</p>")
    be = w.get("base_edition")
    if be:
        s = "Source text: " + ital(be["label"])
        if be.get("scan_url"):
            s += " · " + link(be["scan_url"], "page scans")
        r = be.get("scan_rights")
        if r:
            s += " (" + (link(r["url"], esc(r["name"])) if r.get("url") else esc(r["name"])) + ")"
        c1.append(f"<p>{s}</p>")
    if w.get("method"):
        c1.append(f"<p>Method: {ital(w['method'])}</p>")
    c1.append("</div>")

    c2 = ["<div><h2>Cite and reuse</h2>"]
    cite = (w.get("cite") or (w["title"] + ". Open Seforim")) + ". " + \
        ("https://doi.org/" + w["doi"] if w.get("doi") else SITE + base)
    c2.append(f'<p class="os-cite">{ital(cite)}<span class="os-acc"></span>.</p>')
    c2.append('<button type="button" class="os-copy" hidden>Copy citation</button>')
    lic = w.get("licence")
    if lic:
        c2.append("<p>Licence: " + (link(lic["url"], esc(lic["name"])) if lic.get("url") else esc(lic["name"])) + "</p>")
    files = work_files(slug)
    if files:
        dl = " · ".join(link(f"{DL_URL}/{quote(fn)}", dl_label(fn), " download")
                        for fn in files)
        c2.append(f"<p>Download the whole work: {dl}</p>")
        # this chapter alone: plain text and TEI (tools/export.py), and PDF through the print dialog (os.js)
        if rel != "index.html" and re.search(r'class="(?:[^"]*\s)?(?:row|en)(?:\s[^"]*)?"', body):
            pdf = '<a href="#" class="os-pdf" title="Opens the print dialog: choose &quot;Save as PDF&quot;">PDF</a>'
            if chapter:
                cb = f"{DL_URL}/chapters/{chapter}"
                c2.append(f'<p class="os-chap">This chapter: {link(cb + ".txt", "Plain text", CHAPTER_DL)} · '
                          f'{link(cb + ".tei.xml", "TEI XML", CHAPTER_DL)}<span class="os-pdfw" hidden> · {pdf}</span></p>')
            else:
                c2.append(f'<p class="os-chap" hidden>This chapter: <span class="os-pdfw" hidden>{pdf}</span></p>')
    if w.get("doi"):
        c2.append("<p>DOI: " + link("https://doi.org/" + w["doi"], esc(w["doi"])) + "</p>")
    c2.append("</div>")

    c3 = ["<div><h2>Corrections</h2>"]
    if w.get("repo"):
        ch = h1_text(body) if rel != "index.html" else ""
        rep = issue_url(w, ch or "whole work", url)
        c3.append(f'<p>Found a misreading or a wrong translation? {link(rep, "Report a mistake", " class=\"os-report-link\" target=\"_blank\"")}.</p>')
        c3.append(f'<p>{link(w["repo"], "Code and data")} on GitHub</p>')
    c3.append("</div>")

    brand = ('<div class="os-brand"><p><a href="/">Open Seforim</a> — open readers for Hebrew and Judaica texts, by Ezra Brand · '
             '<a href="/about/">About</a> · <a href="/#works">All works</a> · <a href="/resources/">Resources</a> · '
             '<a href="https://www.ezrabrand.com/" rel="noopener">ezrabrand.com</a></p></div>')
    data = {k: w[k] for k in ("title", "short_title", "cite", "repo", "start", "start_label", "doi") if w.get(k)}
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return ('<footer class="os-foot"><div class="os-foot-in">' + "".join(c1) + "".join(c2) + "".join(c3) + brand +
            '</div></footer>\n<script type="application/json" id="os-work">' + js + "</script>")


def builder_descriptions(t):
    """The meta descriptions a page's own build wrote (outside the os:seo block), normalised."""
    head = BLOCK.sub("\n", t.split("</head>", 1)[0])
    return [" ".join(html.unescape(v).split())
            for v in re.findall(r'(?is)<meta\s+name="description"\s+content="([^"]*)"', head)]


def process(page, root, slug, work, order=None, titles=None, shared=None, avoid=()):
    t = page.read_text(encoding="utf-8")
    if "</head>" not in t:
        return False
    orig = t
    # the full title of an earlier pass, before its block (with og:title) is removed (used below for long titles)
    prev_og = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    t = BLOCK.sub("\n", t, count=1)
    t = EARLY_BLOCK.sub("", t, count=1)
    t = own_fonts(t)
    t = LEGACY_THEME.sub("", t)
    # after <meta charset> when the page has one near the top: the charset must be in the first 1,024 bytes
    hm = re.search(r"(?i)<head\b[^>]*>", t)
    cm = re.search(r'(?i)<meta\s+charset="?[\w-]+"?\s*/?>', t[:hm.end() + 600]) if hm else None
    if cm and cm.start() > hm.start():
        # one layout whether the page is fresh from its build or already processed (no git noise between the two):
        # <head>\n<meta charset>EARLY\n<next tag>
        nl = "" if t[cm.end():cm.end() + 1] == "\n" else "\n"
        t = t[:cm.end()] + EARLY + nl + t[cm.end():]
        if t[hm.end():hm.end() + 1] != "\n":
            t = t[:hm.end()] + "\n" + t[hm.end():]
    else:
        t = re.sub(r"(?i)(<head\b[^>]*>)", lambda m: m.group(1) + EARLY, t, count=1)
    rel = page.relative_to(root).as_posix()
    path = rel[:-len("index.html")] if rel.endswith("index.html") else rel
    url = f"{SITE}/{slug + '/' if slug else ''}{path}"
    head, body = t.split("</head>", 1)
    body = FOOT_BLOCK.sub("\n", body, count=1)
    # Talmud links to the segment of the quotation; off for a work with "segment_links": false in work.json, or for
    # a run with OSKIT_SEGMENT_LINKS=0 (to compare builds)
    if work and slug and work.get("segment_links", True) and os.environ.get("OSKIT_SEGMENT_LINKS") != "0":
        body = talmud_seg.point_page(body, SEG_STATS)
    if work and slug:
        body = true_langs(dicta_refs.link(body), work)
        body = ids.keep(ids.fill(body, slug), rel, KEPT)

    is_home = rel == "index.html"
    if is_home and work and slug:
        body = main_landmark(contents_heading(home_heading(body, work)))
    # the work's home page: a title made for search (book name, Hebrew title, author, "English translation")
    if is_home and work:
        ht = home_title(work)
        if ht:
            head = re.sub(r"(?is)<title>.*?</title>", lambda m: f"<title>{esc(ht)}</title>", head, count=1)
    title_m = re.search(r"(?is)<title>(.*?)</title>", head)
    title = html.unescape(" ".join(title_m.group(1).split())) if title_m else "Open Seforim"
    # a re-run on pages whose <title> this pass already shortened: the full title is still in og:title
    # (a fresh build has no earlier block, so this only acts on a re-run over pages this pass already processed)
    # (not on a work's home page: its title is made from work.json above, and an old og:title must not undo a change)
    if prev_og and not (is_home and work and home_title(work)) and len(html.unescape(prev_og.group(1))) > len(title):
        title = html.unescape(prev_og.group(1))
    # a long <title> (Weiss chapter titles that list a dozen sages, up to 235 characters) is cut by search engines:
    # shorten the page part at a word boundary and keep the work's name after " — "; og:title keeps the full title
    short = short_title(title) if title_m and not is_home else None
    if short:
        head = head[:title_m.start()] + f"<title>{esc(short)}</title>" + head[title_m.end():]
    # an empty description, or (on an inner page) the work's summary repeated, is no description: drop it
    summary = plain((work or {}).get("summary", ""))
    sibling = False  # the build gave this page the same description as its siblings: they likely share an intro too
    for m in list(re.finditer(r'(?is)\n?<meta\s+name="description"\s+content="([^"]*)"\s*/?>', head)):
        v = " ".join(html.unescape(m.group(1)).split())
        if not v or (not is_home and (v == summary or v in (shared or ()))):
            head = head.replace(m.group(0), "", 1)
            sibling = sibling or bool(v)
    if "<!--os:shared-desc-->" in orig:
        sibling = True
    desc_m = re.search(r'(?is)<meta\s+name="description"\s+content="([^"]*)"', head)
    desc = html.unescape(desc_m.group(1)) if desc_m else ""
    tags = []
    # the summary of some works is longer than a search result shows: a short text for search (data/descriptions.json)
    search = search_description(slug, work) if is_home and work and slug else ""
    if search and search != desc:
        if desc_m:
            head = re.sub(r'(?is)<meta\s+name="description"\s+content="[^"]*"\s*/?>', lambda m: meta("name", "description", search), head, count=1)
        else:
            tags.append(meta("name", "description", search))
        desc = search
    if not desc:
        desc = summary if is_home and summary else first_english(body, avoid)
        h = h1_text(body)
        if sibling and desc and h and h not in desc:
            desc = f"{h}. {desc}"
            if len(desc) > 158:
                desc = desc[:155].rsplit(" ", 1)[0].rstrip(",;:—-·– ") + "…"
        if sibling:
            tags.append("<!--os:shared-desc-->")  # remembered in the block, so a later run without a build does the same
        if not desc and summary:
            h = h1_text(body)
            desc = (f"{h}. {summary}" if h and not is_home else summary)
            if len(desc) > 158:
                desc = desc[:155].rsplit(" ", 1)[0].rstrip(",;:—-·– ") + "…"
        if desc:
            tags.append(meta("name", "description", desc))
    if not re.search(r'rel="canonical"', head):
        tags.append(f'<link rel="canonical" href="{esc(url)}">')
    have = set(re.findall(r'<meta\s+(?:property|name)="((?:og|twitter):[a-z:_]+)"', head))
    og = {"og:title": title, "og:description": desc, "og:url": url, "og:type": "website" if is_home else "article",
          "og:site_name": "Open Seforim", "og:locale": "en_US", "og:image": OG_IMAGE, "og:image:width": "1200", "og:image:height": "630"}
    for k, v in og.items():
        if k not in have and v:
            tags.append(meta("property", k, v))
    if "twitter:card" not in have:
        tags.append(meta("name", "twitter:card", "summary_large_image"))
    if not re.search(r'rel="(?:shortcut )?icon"', head):
        tags.append('<link rel="icon" href="/favicon.svg" type="image/svg+xml">')
        tags.append('<link rel="icon" href="/favicon.ico" sizes="any">')
        tags.append('<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
    # Google Scholar (Highwire Press) tags, so the editions can be found and cited as scholarly works
    if work and "citation_title" not in head:
        wt = work["title"].replace("*", "")
        h1m = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", body)
        h1t = " ".join(html.unescape(re.sub(r"(?s)<span class=\"sub\">.*?</span>|<[^>]+>", " ", h1m.group(1))).split()) if h1m else ""
        ctitle = wt if is_home or not h1t or h1t == wt else f"{wt}: {h1t}"
        tags.append(meta("name", "citation_title", ctitle))
        if work.get("author"):
            tags.append(meta("name", "citation_author", strip_dates(work["author"])))
        tags.append(meta("name", "citation_author", "Brand, Ezra"))
        tags.append(meta("name", "citation_publication_date", "2026"))
        tags.append(meta("name", "citation_publisher", "Open Seforim"))
        tags.append(meta("name", "citation_language", "en"))
        for code in source_langs(work):  # the source language(s): a second citation_language tag
            tags.append(meta("name", "citation_language", code))
        tags.append(meta("name", "citation_public_url", url))
        if work.get("doi"):
            tags.append(meta("name", "citation_doi", work["doi"]))
        pu = pdf_url(slug, rel)
        if pu:  # the PDF of the whole work, where the reader's build made one (kit 0.17.0)
            tags.append(meta("name", "citation_pdf_url", pu))
    if is_home and 'application/ld+json' not in head:
        tags.append(jsonld(work, url) if work else site_jsonld() if not slug else "")
        if work and slug and "BreadcrumbList" not in head:
            tags.append(breadcrumb_jsonld(work, slug, url, ""))
    elif work and slug and "BreadcrumbList" not in head:
        name = h1_text(body) or title.split(" — ")[0].split(" · ")[0]
        tags.append(breadcrumb_jsonld(work, slug, url, name))
        # a page of the text (one that has download files), not an index or a background page
        if work.get("kind") in ("translation", "source") and (DL_DIR / "chapters" / (chapter_file(rel) + ".txt")).is_file():
            tags.append(chapter_jsonld(work, slug, url, name))
    elif not slug and not work and not is_home and rel.endswith("/index.html") and rel.count("/") == 1 \
            and 'application/ld+json' not in head and h1_text(body):
        tags.append(site_breadcrumb_jsonld(url, h1_text(body)))
    # the Markdown copy of the page (repository openseforim/data, made each day): a chapter, and the contents page of the work
    md = markdown_copy(slug, rel) if work and slug and 'type="text/markdown"' not in head else ""
    if md:
        tags.append(f'<link rel="alternate" type="text/markdown" href="{esc(md)}">')
    # reading order: <link rel="prev/next"> for every chapter page, and a pager at the foot when the page has none
    pos = (order or {}).get(page.resolve())
    pager = ""
    if pos:
        prev, nxt, idx = pos
        for f, r in ((prev, "prev"), (nxt, "next")):
            if f and not re.search(rf'<link\s+rel="{r}"', head):
                tags.append(f'<link rel="{r}" href="{esc(Path(os.path.relpath(f, page.parent)).as_posix())}">')
        rp = Path(os.path.relpath(prev, page.parent)).as_posix() if prev else None
        rn = Path(os.path.relpath(nxt, page.parent)).as_posix() if nxt else None
        if (prev or nxt) and not (
                (rp and own_link(body, rp, "←|‹|«|&larr;|&lsaquo;|&laquo;|&#8592;|[Pp]revious", "prev")) or
                (rn and own_link(body, rn, "→|›|»|&rarr;|&rsaquo;|&raquo;|&#8594;|[Nn]ext", "next"))):
            pager = pager_html(page, prev, nxt, idx, titles)
    # the shared theme, for a page whose build does not write it (last in <head>, after the page's own CSS)
    if "/assets/os.css" not in head:
        tags.append('<link rel="stylesheet" href="/assets/os.css">')
    if "/assets/os.js" not in head:
        tags.append('<script src="/assets/os.js" defer></script>')
    block = "<!--os:seo-->\n" + "\n".join(x for x in tags if x) + "\n<!--/os:seo-->\n"

    head = ASSET_REF.sub(lambda m: stamp(m, page.parent), head)
    block = ASSET_REF.sub(lambda m: stamp(m, page.parent), block)
    body = re.sub(r'(src)="([^"?]+\.js)(?:\?v=[0-9a-f]{8})?"', lambda m: stamp(m, page.parent), body)
    body = re.sub(r"<(\w+)((?:\s[^<>]*?)?\sdir=[\"']rtl[\"'][^<>]*?)>([^<]{0,200})", add_lang, body)
    body = re.sub(r'<(\w+)((?:\s[^<>]*?)?\sclass="(?:[^"]*\s)?he(?:\s[^"]*)?"[^<>]*?)>([^<]{0,200})', add_lang, body)
    if work and slug:
        chapter = chapter_file(rel)
        if not (DL_DIR / "chapters" / (chapter + ".txt")).is_file():
            chapter = None
        foot = "<!--os:foot-->\n" + pager + foot_html(work, slug, rel, url, body, chapter) + "\n<!--/os:foot-->\n"
        i = body.rfind("</body>")
        body = body[:i].rstrip("\n") + "\n" + foot + body[i:] if i >= 0 else body.rstrip("\n") + "\n" + foot
    t = head.rstrip("\n") + "\n" + block + "</head>" + body
    if t != orig:
        page.write_text(t, encoding="utf-8")
        return True
    return False


def short_title(title, keep_mark=False):
    """A long <title> (Weiss chapter titles that list a dozen sages, up to 235 characters) is cut by search engines:
    the page part shortened at a word boundary, the work's name kept after " — ". None when the title stays as it
    is. keep_mark: a closing "(2)", "(part 3)", "(השני)" of the page part stays after the cut (see unique_titles)."""
    sep = " — " if " — " in title else (" · " if " · " in title else None)
    if len(title) <= 70 or not sep:
        return None
    front, suffix = title.rsplit(sep, 1)
    front = re.sub(r"^Chapter ([A-Z][a-z]+(?:-[A-Za-z]+)?)(?=:)",
                   lambda m: f"Ch. {_num(m.group(1))}" if _num(m.group(1)) else m.group(0), front)
    room = 70 - len(suffix) - 4
    mk = TITLE_MARK.search(front) if keep_mark else None
    mark, body, body_room = "", front, room
    if mk and room - len(mk.group(1)) - 1 >= 20:
        mark, body, body_room = " " + mk.group(1), front[:mk.start()], room - len(mk.group(1)) - 1
    if room >= 25 and len(front) > room + 3:
        cut = body[:body_room].rsplit(" ", 1)[0]
        if cut.count("[") > cut.count("]"):  # do not end inside a bracket ("[c…")
            cut = cut[:cut.rfind("[")]
        cut = cut.rstrip(" ,;:.([")
        return f"{cut}…{mark}{sep}{suffix}"
    if front != title.rsplit(sep, 1)[0]:  # "Ch. 23" alone makes it fit
        return f"{front}{sep}{suffix}"
    return None


def unique_titles(pages):
    """When the cut of long titles (short_title) gives 2 or more pages of the work the same <title>, a search engine
    cannot tell them apart ("Gate 11: The inquiry of the…" four times). Those pages get the cut that keeps the
    closing number ("Gate 11: The inquiry of the… (2)"); if that is still not unique, the full title (it is in
    og:title). Returns the count of pages changed."""
    by = {}
    for p in pages:
        t = p.read_text(encoding="utf-8")
        tm, om = TITLE_TAG.search(t), OG_TITLE.search(t)
        if tm and om and "…" in tm.group(1) and len(om.group(1)) > len(tm.group(1)):
            by.setdefault(tm.group(1), []).append((p, t, tm, html.unescape(om.group(1))))
        elif tm:
            by.setdefault(tm.group(1), []).append(None)
    n = 0
    for group in by.values():
        cut = [x for x in group if x]
        if len(group) < 2 or not cut:
            continue
        marked = [short_title(full, keep_mark=True) or full for _, _, _, full in cut]
        if len(set(marked)) < len(marked):
            marked = [full for _, _, _, full in cut]
        for (p, t, tm, _), new in zip(cut, marked):
            p.write_text(t[:tm.start()] + f"<title>{esc(new)}</title>" + t[tm.end():], encoding="utf-8")
            n += 1
    return n


def run(slug, root):
    """The pass over every page under root (the built pages of the work `slug`; "" for the org site root)."""
    global SITE_ROOT, DOWNLOADS, DL_DIR, DL_URL
    slug, root = slug.strip("/"), Path(root).resolve()
    if not root.is_dir() or not any(root.rglob("*.html")):
        # a wrong path used to pass silently (Lewysohn and Löw found it by the folder name, which CI does not have)
        raise SystemExit(f"oskit.postbuild: no HTML pages in {root}")
    SITE_ROOT = paths.site_root(root)
    if SITE_ROOT is None:
        if not (root / "downloads").is_dir():
            print("oskit.postbuild: openseforim-site not found (set OSKIT_SITE_ROOT): no download links, no pager",
                  file=sys.stderr)
        DOWNLOADS = Path("/nonexistent-oskit-downloads")
    else:
        DOWNLOADS = SITE_ROOT / "downloads"
    own = root / "downloads"
    if slug and own.is_dir() and any(p.is_file() for p in own.iterdir()):
        DL_DIR, DL_URL = own, f"/{slug}/downloads"
    else:
        DL_DIR, DL_URL = DOWNLOADS / slug, f"/downloads/{slug}"
    wj = root / "work.json"
    work = json.loads(wj.read_text(encoding="utf-8")) if wj.exists() else None
    pages = [p for p in root.rglob("*.html")
             if not SKIP_DIRS & set(p.relative_to(root).parts[:-1]) and p.name != "404.html"]
    order = reading_order(root, slug) if work else {}
    KEPT.clear()
    KEPT.update(ids.load(root) if work and slug else {})
    cache = {}

    def titles(f):
        if f not in cache:
            cache[f] = h1_text(f.read_text(encoding="utf-8")) or f.stem
        return cache[f]
    # a description that the build gave to 3 or more pages says nothing about each page: those pages get their own
    from collections import Counter
    counts = Counter(d for p in pages for d in set(builder_descriptions(p.read_text(encoding="utf-8"))) if d)
    shared = {d for d, n in counts.items() if n >= 3}
    # English text that 3 or more pages repeat (a credit line, a note on the layout) is no description of a page
    boiler = Counter(k for p in pages for k in {boiler_key(c) for c in english_chunks(p.read_text(encoding="utf-8"))})
    avoid = {k for k, n in boiler.items() if n >= 3}
    changed = sum(process(p, root, slug, work, order, titles, shared, avoid) for p in sorted(pages))
    restored = unique_titles(pages)
    if work and slug and not (root / "404.html").exists():
        error_page(root, slug, work)
    print(f"postbuild {slug or '(root)'}: {changed}/{len(pages)} pages updated", flush=True)
    if restored:
        print(f"  {restored} pages got a longer <title>: the short one was the same on 2 or more pages", flush=True)
    if work:  # a reader: marks of its source files that the build script left in the text (oskit.check.stray_marks)
        from oskit import check
        stray = [(p.relative_to(root).as_posix(), k, n, sample) for p in sorted(pages)
                 for k, n, sample in check.stray_marks(p.read_text(encoding="utf-8"))]
        for name, k, n, sample in stray[:8]:
            print(f"  WARNING {name}: source mark left in the text: {k}, {n} time{'s' if n > 1 else ''} "
                  f"(“{sample}”)", flush=True)
        if len(stray) > 8:
            print(f"  ... and {len(stray) - 8} more: python -m oskit.check {slug} <pages folder>", flush=True)
    if SEG_STATS:
        g = SEG_STATS.get
        print(f"  Talmud links to a segment: Bavli {g('bt segment', 0)}/{g('bt links', 0)}, "
              f"Yerushalmi {g('jt segment', 0)}/{g('jt links', 0)} (oskit.talmud_seg)", flush=True)
    return changed


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    run(argv[0], argv[1])


if __name__ == "__main__":
    main()
