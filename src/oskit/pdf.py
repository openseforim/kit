"""The PDF of a whole work (since kit 0.17.0), from the units that oskit.export collects from the built pages.

Called by oskit.export (python -m oskit.export <slug> <pages> <out>): writes <out>/<file base>.pdf beside the TXT,
TEI and EPUB files. It reuses the EPUB's layout of a passage (the original first, set in with a rule at its side,
then the English), as one HTML document with a print stylesheet, and prints it with headless Chromium
(Google Chrome or Chromium: preinstalled on GitHub's Ubuntu runners; OSKIT_CHROME names another binary).
Chromium shapes Hebrew, Arabic and Syriac with HarfBuzz, as the site does in the browser.

Layout: A4; a title page (title, author, editor, licence, DOI, URL, date); the contents, with page numbers and PDF
bookmarks (filled in after the print with PyMuPDF, from the links of the contents page); then each part on a new
page: each passage the source above the English, the printed-page marks in brackets, footnote markers as
superscripts, and the part's notes at its end (Chromium has no CSS footnotes).

Fonts: the site's own WOFF2 fonts (openseforim-site/assets/fonts: Noto Serif, Noto Serif Hebrew), loaded by
@font-face; Arabic and Syriac from the system (Noto Naskh Arabic, Noto Sans Syriac: apt fonts-noto-core).

A work is left without a PDF, with a log line, when no Chromium is found, when the print fails or takes longer than
LIMIT_S, or when the file is larger than MAX_MB (then no bad or huge file is published).

Reuse (since kit 0.17.2): the print takes 13-171 s a work on CI, and most builds change no text. input_hash() is a
SHA-256 of what makes one PDF file: the HTML document that is printed (the text of its parts, the title page, the
print CSS; the date on the title page left out), the bytes of the WOFF2 fonts it loads, and this module's own code.
oskit.export keeps the hashes of a build in <base>.pdf-hash.json beside the PDFs; at the next build it reads the
live file (Live, below) and, where the hash of a file is the same, downloads the live PDF instead of printing it,
after checking its SHA-256. Anything else (no live file, a fetch that fails, another hash, another SHA-256) means
a normal print, so a reused file is never stale. Not in the hash: the Chrome and PyMuPDF versions and the system
fonts (Arabic, Syriac); a change of those shows in the next file that is printed anyway.
"""
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from oskit import paths, titles

LIMIT_S = 600
MAX_MB = 30
RTL = {"he", "yi", "syr", "ar"}

CSS = """
@page{size:A4;margin:20mm 20mm 22mm 20mm;
  @bottom-center{content:counter(page);font:9pt "Noto Serif",serif;color:#6b665e}
  @bottom-left{content:"%(short)s";font:italic 8pt "Noto Serif",serif;color:#8a857c}}
@page :first{@bottom-center{content:none}@bottom-left{content:none}}
html{font:10.5pt/1.45 "Noto Serif","Times New Roman",serif;color:#1d1c1a}
body{margin:0}
.title{text-align:center;padding-top:40mm;break-after:page}
.title .au{font-size:15pt;color:#6b665e;margin:0 0 8mm}
.title h1{font-size:26pt;line-height:1.2;margin:0 0 6mm;font-weight:600}
.title .he{font:600 22pt "Frank Ruhl Libre","Noto Serif Hebrew",serif;color:#7a4b12;margin:0 0 10mm}
.title .sub{font-style:italic;font-size:13pt;margin:0 0 30mm}
.title .meta{font-size:9.5pt;color:#4a463f;line-height:1.7;text-align:center}
.title .meta a{color:inherit;text-decoration:none}
.toc{break-after:page}
.toc h2,.notes h2{font-size:14pt;font-weight:600;margin:0 0 5mm}
.toc ol{list-style:none;padding:0;margin:0}
.toc li{margin:0 0 1.4mm;padding-right:14mm;font-size:10pt}
.toc a{color:inherit;text-decoration:none}
.part{break-before:page}
.part>h1{font-size:16pt;line-height:1.25;font-weight:600;margin:0 0 6mm;padding-bottom:2mm;border-bottom:1px solid #e3d8c2}
.pair{margin:0 0 4.5mm}
.src{margin:0 0 1.6mm 6mm;padding:0 0 0 3mm;border-left:2px solid #b08a4e;font-size:.92em;color:#4a3d2c}
.src[dir=rtl]{margin:0 6mm 1.6mm 0;padding:0 3mm 0 0;border-left:0;border-right:2px solid #b08a4e;text-align:right;
  font-family:"Noto Serif Hebrew","Frank Ruhl Libre",serif;font-size:1.02em;line-height:1.6}
.src[lang=ar],[lang=ar]{font-family:"Noto Naskh Arabic","Traditional Arabic","Times New Roman",serif;font-size:1.12em}
.src{break-after:avoid}
.note{break-inside:avoid-page}
.src[lang=syr],[lang=syr]{font-family:"Noto Sans Syriac Eastern","Noto Sans Syriac","Segoe UI Historic","Estrangelo Edessa",serif;line-height:1.8;font-size:1.22em}
span[dir],bdi{unicode-bidi:isolate}
[lang=he],[lang=yi]{font-family:"Noto Serif Hebrew","Frank Ruhl Libre",serif}
.en{margin:0}
.pair p{margin:0}
a.ext{color:inherit;text-decoration:underline;text-decoration-color:#c9ae84;text-decoration-thickness:.5px;text-underline-offset:2px}
sup.fn{font-size:.68em;line-height:0;vertical-align:super;color:#7a4b12}
.pg{font-size:.78em;color:#8a7a60;white-space:nowrap;font-family:"Noto Serif",serif}
.notes{margin-top:8mm;padding-top:3mm;border-top:1px solid #e3d8c2;font-size:.88em}
.notes h2{font-size:12pt}
.note{margin:0 0 2.5mm;display:flex;gap:2.5mm}
.note .no{flex:0 0 7mm;text-align:right;color:#7a4b12;font-weight:600}
.note .body{flex:1}
.note .src{margin-top:1mm}
"""
# only in a work with pictures: a picture is kept on one page, with the row above it or its caption below it
FIG_CSS = """.fig{margin:0 0 4.5mm;text-align:center;break-inside:avoid;break-before:avoid}
.fig.below{margin:0 0 2mm;break-before:auto;break-after:avoid}
.fig.below+.pair{break-inside:avoid}
.fig img{max-width:75%;max-height:110mm}
.fig figcaption{font-size:.88em;color:#4a463f}
"""


def chrome():
    """The Chromium binary: OSKIT_CHROME, else google-chrome / chromium on the PATH, else the usual Windows place."""
    env = os.environ.get("OSKIT_CHROME")
    if env:
        return env
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(n)
        if p:
            return p
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"):
        if Path(p).is_file():
            return p
    return None


def font_rules():
    """[(@font-face rule with the url() left as FONT_URL, font file)] for the site's own WOFF2 files, or [] when
    the site clone is not found."""
    site = paths.site_root()
    d = site / "assets" / "fonts" if site else None
    if not d or not d.is_dir():
        return []
    css = (site / "assets" / "os.css").read_text(encoding="utf-8") if (site / "assets" / "os.css").is_file() else ""
    out = []
    for m in re.finditer(r"@font-face\{[^}]*\}", css):
        rule = m.group(0)
        f = re.search(r"url\(/assets/fonts/([^)]+)\)", rule)
        if f and (d / f.group(1)).is_file():
            out.append((rule.replace(f"url(/assets/fonts/{f.group(1)})", "url(FONT_URL)")
                        .replace("font-display:swap;", "font-display:block;"), d / f.group(1)))
    return out


def font_faces(rules=None):
    """@font-face rules for the site's own WOFF2 files (file: URLs), or "" when the site clone is not found."""
    return "\n".join(r.replace("FONT_URL", f.as_uri()) for r, f in (font_rules() if rules is None else rules))


def esc(s):
    return html.escape(s or "", quote=True)


def ital(s):
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", esc(s))


def para(h):
    """A unit's inline HTML, paragraph breaks kept."""
    return re.sub(r"(\s*<br\s*/?>\s*){2,}", "<br/>", h)


def pair(u, cls="pair"):
    lang = u["lang"]
    d = ' dir="rtl"' if lang in RTL else ""
    s = f'<div class="src" lang="{lang}"{d}>{para(u["src_html"])}</div>' if u.get("src") else ""
    e = f'<div class="en" lang="en">{para(u["en_html"])}</div>' if u.get("en") else ""
    return f'<div class="{cls}">{s}{e}</div>'


def figure(p, src, below=False):
    return (f'<figure class="fig{" below" if below else ""}"><img src="{esc(src(p))}" alt="{esc(p["alt"])}">' +
            (f"<figcaption>{esc(p['cap'])}</figcaption>" if p["cap"] else "") + "</figure>")


def note_no(u):
    m = re.search(r"fn-?(\w+)", u["id"])
    return m.group(1) if m else ""


def document(w, chs, title, author, subtitle, today=None, fonts=None, picture=lambda p: p["path"].as_uri()):
    """The HTML that is printed. picture: the address of a picture of the text (oskit.export.pictures)."""
    lic = w.get("licence", {})
    he = w.get("title_he")
    today = today or datetime.date.today().strftime("%d %b %Y").lstrip("0")
    meta = [f"Edited and translated by Ezra Brand" if w.get("kind") != "source" else "Edited by Ezra Brand",
            "Open Seforim", f'<a href="{esc(w["url"])}">{esc(w["url"])}</a>']
    if w.get("doi"):
        meta.append(f'DOI: <a href="https://doi.org/{esc(w["doi"])}">{esc(w["doi"])}</a>')
    be = w.get("base_edition", {}).get("label")
    if be:
        meta.append("Source text: " + ital(be))
    credit = w.get("text_credit") or {}     # the credit of the source text with its address (see export.text_credit)
    if credit.get("label"):
        meta.append(esc(credit["label"]) + (f', <a href="{esc(credit["url"])}">{esc(credit["url"])}</a>' if credit.get("url") else ""))
    if lic.get("name"):
        meta.append("Licence: " + esc(lic["name"]) + (f' ({esc(lic["url"])})' if lic.get("url") else ""))
    meta.append(f"This PDF: {today}")
    out = ['<section class="title">',
           f'<p class="au">{esc(author)}</p>' if author else "",
           f"<h1>{esc(title)}</h1>",
           f'<p class="he" lang="he" dir="rtl">{esc(he)}</p>' if he else "",
           f'<p class="sub">{esc(titles.english(w)[1])}</p>' if titles.english(w)[1] else "",
           f'<p class="sub">{esc(subtitle)}</p>',
           '<div class="meta">' + "<br/>".join(meta) + "</div></section>",
           '<nav class="toc"><h2>Contents</h2><ol>']
    out += [f'<li><a href="#c{i}">{esc(c["title"])}</a></li>' for i, c in enumerate(chs, 1)]
    out.append("</ol></nav>")
    for i, c in enumerate(chs, 1):
        body = [u for u in c["units"] if not u.get("note")]
        notes = [u for u in c["units"] if u.get("note")]
        out.append(f'<section class="part" id="c{i}"><h1>{esc(c["title"])}</h1>')
        for u in body:
            out += [figure(p, picture, True) for p in u.get("pics_before", [])] + [pair(u)]
            out += [figure(p, picture) for p in u.get("pics", [])]
        if notes:
            out.append("<section class=\"notes\"><h2>Notes</h2>")
            for u in notes:
                out.append(f'<div class="note"><span class="no">{esc(note_no(u))}</span>'
                           f'<div class="body">{pair(u, "npair")}</div></div>')
            out.append("</section>")
        out.append("</section>")
    short = (w.get("short_title") or title).replace("*", "").replace('"', "'")
    css = (font_faces() if fonts is None else fonts) + CSS.replace("%(short)s", short.replace("\\", ""))
    if any(u.get("pics") or u.get("pics_before") for c in chs for u in c["units"]):
        css += FIG_CSS
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
            f"<style>{css}</style></head><body>" + "\n".join(x for x in out if x) + "</body></html>\n")


def finish(pdf, chs, title, author):
    """Page numbers in the contents and PDF bookmarks, from the links of the contents page (PyMuPDF)."""
    try:
        import pymupdf
    except ImportError:
        print("  pdf: PyMuPDF not installed: no page numbers in the contents", flush=True)
        return
    doc = pymupdf.open(pdf)
    toc, seen = [], set()
    for pno in range(1, min(len(doc), 2 + len(chs) // 20 + 2)):
        page = doc[pno]
        for ln in page.get_links():
            if ln.get("kind") not in (pymupdf.LINK_GOTO, pymupdf.LINK_NAMED) or ln.get("page", -1) < 0:
                continue
            r = ln["from"]
            key = (pno, round(r.y1))
            if key in seen:
                continue
            seen.add(key)
            num = str(ln["page"] + 1)
            x = page.rect.width - 20 / 25.4 * 72 - pymupdf.get_text_length(num, "tiro", 10)
            page.insert_text((x, r.y1 - 2.6), num, fontname="tiro", fontsize=10, color=(0.29, 0.27, 0.25))
            toc.append(ln["page"] + 1)
    marks = [[1, c["title"], p] for c, p in zip(chs, toc)]
    if len(marks) == len(chs):
        doc.set_toc(marks)
    else:
        print(f"  pdf: {len(toc)} contents links for {len(chs)} parts: no bookmarks", flush=True)
    doc.set_metadata({"title": title, "author": author or "", "subject": "Open Seforim edition, ed. Ezra Brand",
                      "creator": "Open Seforim (oskit)", "producer": "Chromium; PyMuPDF"})
    tmp = Path(str(pdf) + ".tmp")
    doc.save(tmp, garbage=3, deflate=True, use_objstms=1)  # a book with thousands of links: half the size
    doc.close()
    tmp.replace(pdf)


def write_pdf(w, chs, path, title, author, subtitle):
    """Write the PDF; return True when it was written, "big" when it is over MAX_MB (the caller may cut the
    chapters in two), False (with a log line) when the work has none."""
    exe = chrome()
    if not exe:
        print("  pdf: no Chromium found (set OSKIT_CHROME): no PDF", flush=True)
        return False
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "book.html"
        src.write_text(document(w, chs, title, author, subtitle), encoding="utf-8")
        out = Path(tmp) / "book.pdf"
        cmd = [exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run", "--disable-extensions",
               f"--user-data-dir={Path(tmp) / 'profile'}", "--no-pdf-header-footer",
               "--run-all-compositor-stages-before-draw", "--virtual-time-budget=20000",
               f"--print-to-pdf={out}", src.as_uri()]
        log = Path(tmp) / "chrome.log"
        # output to a file, not a pipe: Chrome's child processes can hold a pipe open after a timeout
        with open(log, "w", encoding="utf-8", errors="replace") as lf:
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=lf)
            try:
                rc = proc.wait(timeout=LIMIT_S)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                print(f"  pdf: the print took longer than {LIMIT_S} s: no PDF", flush=True)
                return False
        if not out.is_file() or out.stat().st_size < 1000:
            err = log.read_text(encoding="utf-8", errors="replace").strip()[-300:]
            print(f"  pdf: Chromium made no PDF (exit {rc}): {err}", flush=True)
            return False
        finish(out, chs, title, author)
        mb = out.stat().st_size / 1e6
        if mb > MAX_MB:
            print(f"  pdf: {mb:.1f} MB is more than {MAX_MB} MB", flush=True)
            return "big"
        shutil.copyfile(out, path)
    print(f"  pdf: {path.name} {path.stat().st_size // 1024} KB in {time.time() - t0:.0f} s", flush=True)
    return True


def code_hash():
    """SHA-256 of this module's code (line ends made LF): a change of the PDF code prints every PDF again."""
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def input_hash(w, chs, title, author, subtitle):
    """SHA-256 of the inputs of one PDF file: this module's code, the printed HTML document (with the print CSS;
    the title page's date and the fonts' local paths left out), the bytes of its pictures and of the fonts it loads."""
    rules = font_rules()
    h = hashlib.sha256(code_hash().encode())
    doc = document(w, chs, title, author, subtitle, today="-", fonts="\n".join(r.replace("FONT_URL", f.name)
                                                                               for r, f in rules),
                   picture=lambda p: sha256_file(p["path"]))
    h.update(doc.encode("utf-8"))
    for _, f in sorted(rules, key=lambda rf: rf[1].name):
        h.update(f"\n{f.name}:".encode() + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Live:
    """The PDFs of the published build, to reuse where their inputs did not change.

    The source: OSKIT_PDF_REUSE (a base URL, or a local folder for a test; "0" turns reuse off); else, on GitHub
    Actions only, https://openseforim.org/<slug>/downloads. On the owner's laptop no request is made (org policy)
    unless OSKIT_PDF_REUSE names a source. Every failure is logged and means "nothing to reuse"."""

    def __init__(self, slug, base):
        self.base = base
        env = os.environ.get("OSKIT_PDF_REUSE", "")
        if env == "0":
            self.src = None
        elif env:
            self.src = env.rstrip("/")
        elif os.environ.get("GITHUB_ACTIONS") == "true":
            self.src = f"https://openseforim.org/{slug}/downloads"
        else:
            self.src = None
        self.entries = {}
        if not self.src:
            return
        raw = self.fetch(f"{base}.pdf-hash.json")
        if raw is None:
            print(f"  pdf: no live {base}.pdf-hash.json: every PDF is printed", flush=True)
            return
        try:
            data = json.loads(raw.decode("utf-8"))
            self.entries = data.get("entries", {}) if isinstance(data, dict) else {}
        except ValueError as e:
            print(f"  pdf: the live {base}.pdf-hash.json is not read ({e}): every PDF is printed", flush=True)

    def fetch(self, name):
        """The bytes of a file of the live downloads, or None."""
        if not self.src:
            return None
        try:
            if re.match(r"https?://", self.src):
                import urllib.request
                from urllib.parse import quote
                req = urllib.request.Request(f"{self.src}/{quote(name)}", headers={"User-Agent": "oskit"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    return r.read()
            p = Path(self.src) / name
            return p.read_bytes() if p.is_file() else None
        except Exception as e:  # noqa: BLE001 (any failure: print instead)
            print(f"  pdf: could not fetch the live {name} ({type(e).__name__}: {e})", flush=True)
            return None

    def reuse(self, h, part, out):
        """When the live build has a PDF (or a PDF cut in halves) with the input hash h: download it into out and
        return {file name: the chapters of part in it}; else None. Each file must match its recorded SHA-256."""
        e = self.entries.get(h)
        if not isinstance(e, dict) or not e.get("files"):
            return None
        got = {}
        for name, info in sorted(e["files"].items()):
            lo, hi = (info.get("chapters") or [None, None])[:2]
            if not (re.fullmatch(r"[\w.\-]+\.pdf", name) and name.startswith(self.base)
                    and isinstance(lo, int) and isinstance(hi, int) and 0 <= lo <= hi < len(part)):
                print(f"  pdf: the live entry of {name} is not valid: printed", flush=True)
                return None
            data = self.fetch(name)
            if data is None or not data.startswith(b"%PDF") or hashlib.sha256(data).hexdigest() != info.get("sha256"):
                print(f"  pdf: the live {name} is missing or not the file of the hash: printed", flush=True)
                return None
            got[name] = (data, part[lo:hi + 1])
        for name, (data, _) in got.items():
            (Path(out) / name).write_bytes(data)
        return {name: chs for name, (_, chs) in got.items()}
