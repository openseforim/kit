r"""Open Seforim: the shared build library of the readers. The first sections are for the prose readers (pages of a
scan, two columns, a row per paragraph); the section "line-aligned readers" at the end is for the verse readers
(immanuel, tahkemoni, maaseh-shimshon: one row for each line).

A reader's scripts/build_site.py imports it from the installed kit (openseforim/kit):

    from oskit import oslib

(The old way, sys.path to openseforim-site/tools and `import oslib`, still works: tools/oslib.py there loads this.)

What is here was the same code in several readers (even-bohan, frankel-darkhe, frankel-mevo, glikl, weiss). What
differs from work to work stays in the reader: the parsing of the checked pages, the English formatting, the part
page. A function takes the reader's own things (its root folder, its config module, its table of printed page
numbers) as arguments; nothing here is global to one work.

Rule for a change: the built pages of every reader that uses the function must stay the same, byte for byte,
unless the change is meant. Build each reader (py -3.13 -I scripts/build_site.py) and look at `git status`.
Standard library only (background_page also needs the `markdown` package, as before).
Moved from openseforim-site/tools/oslib.py to the kit on 15-Dec-2026, with no change of output.
"""
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
e = html.escape

_HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,600;1,400&family=Noto+Serif+Hebrew:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/reader.css">
OWN<link rel="stylesheet" href="/assets/os.css">
<script src="/assets/os.js" defer></script>
</head>
<body>
"""
# the head of a page, to use as HEAD.format(title=...): the shared reader.css, then os.css and os.js
HEAD = _HEAD.replace("OWN", "")
# the same for a work that has rules of its own in docs/style.css
HEAD_OWN_CSS = _HEAD.replace("OWN", '<link rel="stylesheet" href="style.css">\n')


# ---- text files ----

def read_blocks(path):
    """The blocks of a text file: lines joined by a space, a blank line between two blocks."""
    blocks, cur = [], []
    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.strip()
        if line:
            cur.append(line)
        elif cur:
            blocks.append(" ".join(cur)); cur = []
    if cur:
        blocks.append(" ".join(cur))
    return blocks


def split_spec(spec):
    """'p023' -> ('p023', '', 0); 'p023-1' -> the page up to its 1st break; 'p023+1' -> the page from that break.
    What a break is (a heading, a paragraph break) is the reader's choice."""
    m = re.match(r"(p\d{3})(?:([+-])(\d+))?$", spec)
    return m.group(1), m.group(2) or "", int(m.group(3) or 0)


# ---- sentence alignment (data/seg/part-NN.seg.json, made by a reader's scripts/seg_align.py) ----

def seg_hash(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def seg_rows(root, num):
    """The sentence alignment of part `num`; {} if the part has none."""
    f = root / "data" / "seg" / f"part-{num:02d}.seg.json"
    return json.loads(f.read_text(encoding="utf-8"))["rows"] if f.exists() else {}


def seg_split(text, cs):
    b = [0] + cs + [len(text)]
    return [text[b[k]:b[k + 1]].strip() for k in range(len(b) - 1)]


# ---- formatting ----

def italics(text):
    """*word* (as the agents write titles and transliterations) becomes <i>word</i>."""
    return re.sub(r"\*([^*\n]+)\*", r"<i>\1</i>", text)


def page_label(stem, printed):
    """The printed page number of a page file ('p023'): from the table of '@ N' first lines, else the file's number."""
    return printed.get(stem) or str(int(stem[1:]))


def fmt_he(text, tok, label, scan_url, scan_name):
    """Hebrew of a row: the page tokens ({page:p023}, matched by `tok`) become boxes that link to the scan and
    give the Scan panel its image (docs/scans/<stem>.jpg); ⟦n⟧ becomes a footnote call.
    `label(stem)` gives the printed page number, `scan_url(stem)` the address at the library."""
    out = e(text, quote=False)

    def box(m):
        stem = m.group(1)
        return (f'<a class="scanlink" href="{scan_url(stem)}" data-scan-img="scans/{stem}.jpg" '
                f'data-scan-label="p. {label(stem)}" title="Page {label(stem)} ({scan_name})">p. {label(stem)}</a>')
    out = tok.sub(box, out)
    return re.sub(r"⟦(\d+)⟧", lambda m: f'<sup class="fn"><a href="#fn-{m.group(1)}">{m.group(1)}</a></sup>', out)


# ---- pages that are the same in every config-driven reader ----
# C is the reader's scripts/config.py: SHORT, TITLE_HE, TITLE_HTML, SUBTITLE, ABOUT, INDEX_BODY, REST, WORK, PARTS

def toc():
    """The module of the shared contents layout (oskit.toc)."""
    from oskit import toc as t
    return t


def toc_parts(parts, rest):
    """The contents of a work with one flat list of parts: one line per translated part; `rest` names what is
    not translated yet (None or '' for a complete work)."""
    items = [{"href": f"part-{k:02d}.html", "n": k, "title": e(parts[k][0])} for k in sorted(parts)]
    return toc().render([{"title": None, "sections": [{"label": "", "items": items}]}],
                        note=f"{rest}: not yet translated." if rest else None)


def index_page(root, docs, C, toc_html):
    """docs/index.html: the title, the link to the background page (if BACKGROUND.md is there), the contents."""
    bg = ('<p class="about-link"><a href="background.html">Background for the reader →</a></p>'
          if (root / "BACKGROUND.md").exists() else "")
    src = getattr(C, "SRC_NAME", "Hebrew")   # a reader with a source text in Latin letters sets SRC_NAME and LANGS
    orig = (f'<span lang="he" dir="rtl">{C.TITLE_HE}</span>' if src == "Hebrew" else f"<i>{C.TITLE_HE}</i>")
    page = HEAD.format(title=f"{C.SHORT}: {getattr(C, 'LANGS', 'Hebrew and English')}") + f"""<header class="home">
<h1>{C.TITLE_HTML}</h1>
<p class="sub">{C.SUBTITLE} · {orig}</p>
</header>
<article>
{bg}
{toc_html}

<details class="os-edition"><summary>About this book and edition: the author, the {src} text, the method, other translations</summary>
<p>{C.ABOUT}</p>
{C.INDEX_BODY}
</details>
</article>
</body>
</html>
"""
    (docs / "index.html").write_text(page, encoding="utf-8")
    print("wrote docs/index.html")


def background_page(root, docs, C):
    """docs/background.html from BACKGROUND.md (Markdown; its first '# ' line is replaced by the page's h1)."""
    if not (root / "BACKGROUND.md").exists():
        return
    import markdown
    md = re.sub(r"^# .*\n", "", (root / "BACKGROUND.md").read_text(encoding="utf-8"), count=1)
    page = HEAD.format(title=f"Background for the reader — {C.SHORT}") + f"""<header class="chapter">
<nav class="crumb" aria-label="Parts"><span><a href="index.html">All parts</a> · Background</span></nav>
{'<p class="title-he" lang="he" dir="rtl">' if getattr(C, "SRC_NAME", "Hebrew") == "Hebrew" else '<p class="title-he src" dir="ltr">'}{C.TITLE_HE}</p>
<h1>Background for the reader</h1>
</header>
<article class="bgnote">
{markdown.markdown(md, extensions=["extra"])}
</article>
</body>
</html>
"""
    (docs / "background.html").write_text(page, encoding="utf-8")
    print("wrote docs/background.html")


def work_json(docs, work):
    (docs / "work.json").write_text(json.dumps(work, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---- the end of every build ----

def postbuild(slug, docs):
    """The shared post-build pass (oskit.postbuild) over the built pages: head tags, footer, downloads."""
    subprocess.run([sys.executable, "-m", "oskit.postbuild", slug, str(docs)], check=True)


# ---- line-aligned readers (one row for each line of verse or rhymed prose) ----
# Used by immanuel, tahkemoni and maaseh-shimshon. A part has: the source blocks (each a list of lines), an English
# text file with one line for each source line and a blank line between blocks, and a JSON file of the ⚠ notes.

# the head of a page of a reader that has its own docs/style.css and not the shared reader.css
HEAD_LINES = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,600;1,400&family=Noto+Serif+Hebrew:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="/assets/os.css">
<script src="/assets/os.js" defer></script>
</head>
<body>
"""


def read_lines(path):
    """The blocks of an English file: each block a list of its lines (not joined, as read_blocks does)."""
    blocks, cur = [], []
    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.strip()
        if line:
            cur.append(line)
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    return blocks


def fmt_ref(text):
    """Escape a line of English; [Judg 14:3] becomes a gray reference that the verse panel reads."""
    return re.sub(r"\[([^\]]+)\]", r'<span class="ref">[\1]</span>', e(text, quote=False))


def fmt_warn(text):
    """⚠n becomes the call of note n at the end of the page. Use after fmt_ref (and after a reader's own marks)."""
    return re.sub(r"\s*⚠(\d+)", r'<a class="warn" href="#n\1" id="r\1" title="uncertain rendering">⚠\1</a>', text)


def count_check(he_blocks, en_blocks, kinds=None):
    """True if the two sides do not agree in the number of blocks or of lines in a block (each fault is printed).
    he_blocks, en_blocks: a list of lists of lines; kinds: an optional name for each block, for the message."""
    bad = len(he_blocks) != len(en_blocks)
    if bad:
        print(f"block count: Hebrew {len(he_blocks)}, English {len(en_blocks)}")
    for i, (h, x) in enumerate(zip(he_blocks, en_blocks)):
        if len(h) != len(x):
            bad = True
            kind = f" ({kinds[i]})" if kinds else ""
            print(f"block {i}{kind}: Hebrew {len(h)} lines, English {len(x)} lines: {x[0][:50] if x else ''}")
    return bad


def warn_check(en_blocks, notes):
    """True if the ⚠ marks of the English and the numbers of the notes file differ (the fault is printed)."""
    marks = re.findall(r"⚠(\d+)", "\n".join(l for x in en_blocks for l in x))
    if sorted(marks) != sorted(notes):
        print(f"⚠ marks {marks} and notes {list(notes)} differ")
        return True
    return False


def warn_rows(notes, label=False):
    """The list items of the ⚠ notes ({n: {"he": ..., "note": ...}}); label=True adds data-label for the passage bar."""
    return "\n".join(
        f'<li id="n{k}"' + (f' data-label="note ⚠{k}"' if label else "") +
        f'><a href="#r{k}">⚠{k}</a> <span lang="he" dir="rtl" class="he-inline">{e(v["he"])}</span>'
        f' — {re.sub(r"\*([^*\n]+)\*", r"<i>\1</i>", e(v["note"], quote=False))}</li>' for k, v in notes.items())


def pager(keys, num, href, label):
    """The span with the links to the page before and the page after `num` in `keys` ('' if there is neither).
    href(k) gives the file name of page k, label(k) its short name ("Gate 4")."""
    i = keys.index(num)
    prev = f'<a href="{href(keys[i - 1])}" rel="prev">← {label(keys[i - 1])}</a>' if i > 0 else ""
    nxt = f'<a href="{href(keys[i + 1])}" rel="next">{label(keys[i + 1])} →</a>' if i + 1 < len(keys) else ""
    return f'<span class="pn">{prev}{nxt}</span>' if prev or nxt else ""


def background_lines(root, docs, short, title_he, sub, units="Parts"):
    """docs/background.html of a line-aligned reader, from BACKGROUND.md (nothing if the file is not there).
    short: "al-Ḥarizi, Taḥkemoni"; sub: the line under the heading (HTML); units: "Parts", "Gates"."""
    if not (root / "BACKGROUND.md").exists():
        return
    import markdown
    md = re.sub(r"^# .*\n", "", (root / "BACKGROUND.md").read_text(encoding="utf-8"), count=1)
    body = markdown.markdown(md, extensions=["extra"])
    all_ = f"All {units.lower()}"
    page = HEAD_LINES.format(title=f"Background for the reader — {short}") + f"""<header class="chapter">
<nav class="crumb" aria-label="{units}"><span><a href="index.html">{all_}</a> · Background</span></nav>
<p class="title-he" lang="he" dir="rtl">{title_he}</p>
<h1>Background for the reader</h1>
<p class="sub">{sub}</p>
</header>
<article class="bgnote">
{body}
</article>
<footer><nav class="crumb foot" aria-label="{units}"><span><a href="index.html">{all_}</a></span></nav></footer>
</body>
</html>
"""
    (docs / "background.html").write_text(page, encoding="utf-8")
    print("wrote docs/background.html")


def toc_flat(items, note=None):
    """The contents of a work with one flat list: items = [{"href", "n", "title"}], note = what is not translated yet."""
    return toc().render([{"title": None, "sections": [{"label": "", "items": items}]}], note=note)
