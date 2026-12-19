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
"""
import datetime
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from oskit import paths

LIMIT_S = 600
MAX_MB = 30
RTL = {"he", "syr", "ar"}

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
[lang=he]{font-family:"Noto Serif Hebrew","Frank Ruhl Libre",serif}
.en{margin:0}
.pair p{margin:0}
sup.fn{font-size:.68em;line-height:0;vertical-align:super;color:#7a4b12}
.pg{font-size:.78em;color:#8a7a60;white-space:nowrap;font-family:"Noto Serif",serif}
.notes{margin-top:8mm;padding-top:3mm;border-top:1px solid #e3d8c2;font-size:.88em}
.notes h2{font-size:12pt}
.note{margin:0 0 2.5mm;display:flex;gap:2.5mm}
.note .no{flex:0 0 7mm;text-align:right;color:#7a4b12;font-weight:600}
.note .body{flex:1}
.note .src{margin-top:1mm}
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


def font_faces():
    """@font-face rules for the site's own WOFF2 files (file: URLs), or "" when the site clone is not found."""
    site = paths.site_root()
    d = site / "assets" / "fonts" if site else None
    if not d or not d.is_dir():
        return ""
    css = (site / "assets" / "os.css").read_text(encoding="utf-8") if (site / "assets" / "os.css").is_file() else ""
    out = []
    for m in re.finditer(r"@font-face\{[^}]*\}", css):
        rule = m.group(0)
        f = re.search(r"url\(/assets/fonts/([^)]+)\)", rule)
        if f and (d / f.group(1)).is_file():
            out.append(rule.replace(f"url(/assets/fonts/{f.group(1)})", f"url({(d / f.group(1)).as_uri()})")
                       .replace("font-display:swap;", "font-display:block;"))
    return "\n".join(out)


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


def note_no(u):
    m = re.search(r"fn-?(\w+)", u["id"])
    return m.group(1) if m else ""


def document(w, chs, title, author, subtitle):
    lic = w.get("licence", {})
    he = w.get("title_he")
    today = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    meta = [f"Edited and translated by Ezra Brand" if w.get("kind") != "source" else "Edited by Ezra Brand",
            "Open Seforim", f'<a href="{esc(w["url"])}">{esc(w["url"])}</a>']
    if w.get("doi"):
        meta.append(f'DOI: <a href="https://doi.org/{esc(w["doi"])}">{esc(w["doi"])}</a>')
    be = w.get("base_edition", {}).get("label")
    if be:
        meta.append("Source text: " + ital(be))
    if lic.get("name"):
        meta.append("Licence: " + esc(lic["name"]) + (f' ({esc(lic["url"])})' if lic.get("url") else ""))
    meta.append(f"This PDF: {today}")
    out = ['<section class="title">',
           f'<p class="au">{esc(author)}</p>' if author else "",
           f"<h1>{esc(title)}</h1>",
           f'<p class="he" lang="he" dir="rtl">{esc(he)}</p>' if he else "",
           f'<p class="sub">{esc(subtitle)}</p>',
           '<div class="meta">' + "<br/>".join(meta) + "</div></section>",
           '<nav class="toc"><h2>Contents</h2><ol>']
    out += [f'<li><a href="#c{i}">{esc(c["title"])}</a></li>' for i, c in enumerate(chs, 1)]
    out.append("</ol></nav>")
    for i, c in enumerate(chs, 1):
        body = [u for u in c["units"] if not u.get("note")]
        notes = [u for u in c["units"] if u.get("note")]
        out.append(f'<section class="part" id="c{i}"><h1>{esc(c["title"])}</h1>')
        out += [pair(u) for u in body]
        if notes:
            out.append("<section class=\"notes\"><h2>Notes</h2>")
            for u in notes:
                out.append(f'<div class="note"><span class="no">{esc(note_no(u))}</span>'
                           f'<div class="body">{pair(u, "npair")}</div></div>')
            out.append("</section>")
        out.append("</section>")
    short = (w.get("short_title") or title).replace("*", "").replace('"', "'")
    css = font_faces() + CSS.replace("%(short)s", short.replace("\\", ""))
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
    doc.save(tmp, garbage=3, deflate=True)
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
