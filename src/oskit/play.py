"""The builder of a play in verse (Ramḥal's Ma'aseh Shimshon and Migdal Oz): one row is one line of verse; the
names of the speakers and the stage directions have rows of their own; the notes of the edition are at the end of
the page in Hebrew and English.

A reader's scripts/build_site.py:

    import sys
    from pathlib import Path
    ROOT = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(ROOT / "scripts"))
    import config as C  # noqa: E402
    from oskit import play  # noqa: E402
    B = play.Builder(ROOT, C)
    if __name__ == "__main__":
        B.run()

  py -3.13 -I scripts/build_site.py              the whole reader
  py -3.13 -I scripts/build_site.py --show NN    print the Hebrew of part NN as the build sees it
  py -3.13 -I scripts/build_site.py --check NN   check part NN (counts, note calls, ⚠ marks); writes no file
  MAXPART=9 py -3.13 -I scripts/build_site.py    only parts 1-9 (while later parts are in translation)

The files, in data/:
  he_all.json          the blocks of the Hebrew (kind, act, scene, lines, calls), from the reader's extract_hebrew.py;
                       optional in a block: "pages": [[line index, page that starts there], ...] (in place of PAGES)
  part-NN.en.txt       one English line for each Hebrew line; a blank line between blocks. The blocks of the list
                       of speakers are one block, and so are the paragraphs of a description.
                       Marks: [Judg 14:3] a Bible reference; ⚠n an uncertain rendering; {n} note n of the edition
  part-NN.notes.json   the notes for the marks ⚠n
  ed_notes.he.json, ed_notes.en.json   the notes of the edition, Hebrew and English
  part-NN.fixes.json   optional: {"fixes": [[wrong, right], ...], "pages": {"10": "first words of the row"}}
  part-NN.ed.en.json   optional: {"15": "English of note 15", ...}
The build stops if the English and Hebrew block or line counts do not agree, or if a note call has no note.

The settings, in scripts/config.py:
  SLUG, TITLE_HE, WORK, ABOUT, INDEX_BODY, PLAN
  SHORT, TITLE_HTML, SUBTITLE, BACKGROUND_BLURB   the names and lines of the pages
  PARTS       {number: (title, subtitle, (act, scene) first, (act, scene) last)}
  FIXES       [(wrong, right)]: typing faults of the Hebrew, each found once
  PAGES       {printed page: the first words of its first row}; SCAN (an address with {} for the page of the PDF,
              '' when no scan is compared) and PDF_OFFSET
  BY_ID, BY_ANCHORS   the text on Project Ben-Yehuda and the anchors of its acts and scenes
  ED_NOTE     the name of one note of the edition, with {n}: "the editor's note {n}"
  ED_HEAD     the heading of the notes of the edition
  SCAN_TITLE  optional: the title of a page link, with {page} (default: "page {page} of the 1927 edition: show the scan")
  SRC_LINK    optional: (address, words) of the link under the title of a part, in place of Project Ben-Yehuda
  SKIP_EMPTY  optional: True leaves out the heading of the uncertain renderings or of the notes in a part that has none
  CONTINUOUS  optional: True numbers the lines of verse through the whole play (default: from 1 in each part)
  PART_ABOUT  the paragraph "About this text" of a part page; {n} is the number of verse lines
A reader changes a label or adds a line in a subclass: verse_label, block_label, ed_lead.
"""
import html
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

from . import oslib

e = html.escape
HEADS = {"title", "act", "scene", "speaker", "stage"}


def nfc(s):
    return unicodedata.normalize("NFC", s)  # one order for the vowel points


class Builder:
    def __init__(self, root, config):
        self.root, self.C = Path(root), config
        self.data, self.docs = self.root / "data", self.root / "docs"
        self.extra = self.load_extra()

    def load_extra(self):
        """The files that the translator of a part writes beside its English (fixes.json, ed.en.json)."""
        extra = {"fixes": [], "pages": {}, "ed": {}}
        for f in sorted(self.data.glob("part-*.fixes.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            extra["fixes"] += [tuple(x) for x in d.get("fixes", [])]
            extra["pages"].update({int(k): v for k, v in d.get("pages", {}).items()})
        for f in sorted(self.data.glob("part-*.ed.en.json")):
            extra["ed"].update(json.loads(f.read_text(encoding="utf-8")))
        return extra

    # --- what a reader can change in a subclass -----------------------------------------------------------------
    def verse_label(self, h, n, page):
        """The label of a line of verse (shown by "Copy citation")."""
        return f"Act {h['act']}, scene {h['scene']}, line {n} (p. {page})"

    def block_label(self, h, kind, page):
        """The label of a row that is not verse (a heading, a speaker, a stage direction)."""
        return f"Act {h['act']}, scene {h['scene']}, {kind} (p. {page})" if h["act"] else f"The speakers (p. {page})"

    def ed_lead(self, calls):
        """A paragraph (HTML) above the notes of the edition of a part; calls: the numbers of its notes."""
        return None

    # --- the Hebrew ---------------------------------------------------------------------------------------------
    def hebrew_blocks(self, first, last):
        """The blocks of a part, with the typing faults corrected; the speakers' list and the description as one
        block each."""
        raw = nfc(json.dumps(json.loads((self.data / "he_all.json").read_text(encoding="utf-8")), ensure_ascii=False))
        for wrong, right in self.C.FIXES + self.extra["fixes"]:
            wrong, right = nfc(wrong), nfc(right)
            if raw.count(wrong) != 1:
                sys.exit(f"fix not found once ({raw.count(wrong)} times): {wrong}")
            raw = raw.replace(wrong, right)
        out = []
        for b in json.loads(raw):
            if not first <= (b["act"], b["scene"]) <= last:
                continue
            if out and b["kind"] in ("cast", "prose") and out[-1]["kind"] == b["kind"]:
                out[-1]["calls"] += [[len(out[-1]["lines"]) + i, c] for i, c in b["calls"]]
                if b.get("pages"):
                    out[-1].setdefault("pages", []).extend([len(out[-1]["lines"]) + i, p] for i, p in b["pages"])
                out[-1]["lines"] += b["lines"]
            else:
                out.append(b)
        return out

    def show_part(self, num):
        """Print the Hebrew of a part as the builder sees it: one block after the other, verse lines numbered."""
        n = 0
        for i, h in enumerate(self.hebrew_blocks(*self.C.PARTS[num][2:])):
            calls = f"   editor's note calls (line index, note): {h['calls']}" if h["calls"] else ""
            print(f"--- block {i}: {h['kind']}, act {h['act']} scene {h['scene']}, {len(h['lines'])} line(s){calls}")
            for t in h["lines"]:
                if h["kind"] == "verse":
                    n += 1
                    print(f"{n:4d}  {t}")
                else:
                    print(f"      {t}")

    def page_of(self, text):
        text = nfc(text)
        for p, start in list(self.C.PAGES.items()) + list(self.extra["pages"].items()):
            if text.startswith(nfc(start)):
                return p
        return None

    def page_at(self, block, i, line):
        """The printed page that starts on line i of a block, or None."""
        return dict(block.get("pages", [])).get(i) or self.page_of(line)

    def fmt_en(self, text):
        text = oslib.fmt_ref(text)
        text = re.sub(r"\s*\{(\d+)\}", lambda m: (
            f'<a class="ed" href="#e{m.group(1)}" id="c{m.group(1)}" '
            f'title="{e(self.C.ED_NOTE.replace("{n}", m.group(1)))}">{m.group(1)}</a>'), text)
        return oslib.fmt_warn(text)

    # --- the pages ----------------------------------------------------------------------------------------------
    def part_page(self, num, ed_he, ed_en, write=True):
        C = self.C
        title, subtitle, first, last = C.PARTS[num]
        stem = f"part-{num:02d}"
        hb = self.hebrew_blocks(first, last)
        en = oslib.read_lines(self.data / f"{stem}.en.txt")
        notes = json.loads((self.data / f"{stem}.notes.json").read_text(encoding="utf-8"))
        bad = oslib.count_check([h["lines"] for h in hb], en, [h["kind"] for h in hb])
        text = "\n".join(l for x in en for l in x)
        he_calls = sorted(c for h in hb for _, c in h["calls"])
        en_calls = sorted(int(c) for c in re.findall(r"\{(\d+)\}", text))
        if he_calls != en_calls:
            bad = True
            print(f"editor's note calls differ: Hebrew {he_calls}, English {en_calls}")
        for c in he_calls:
            if str(c) not in ed_he or str(c) not in ed_en:
                bad = True
                print(f"editor's note {c}: no Hebrew or no English")
        bad = oslib.warn_check(en, notes) or bad
        if bad:
            sys.exit("alignment errors; no page written")

        rows, page = [], None
        scan_title = getattr(C, "SCAN_TITLE", "page {page} of the 1927 edition: show the scan")
        # the printed page on which this part starts: the last page start before its first block
        before = self.hebrew_blocks((0, 0), C.PARTS[num][3])
        before = before[:len(before) - len(hb)]
        n = n0 = sum(len(b["lines"]) for b in before if b["kind"] == "verse") if getattr(C, "CONTINUOUS", False) else 0
        for b in before:
            for i, hl in enumerate(b["lines"]):
                page = self.page_at(b, i, hl) or page
        first_row = True
        for h, x in zip(hb, en):
            kind = h["kind"]
            calls = {}
            for i, c in h["calls"]:
                calls.setdefault(i, []).append(c)
            if kind == "scene":
                rows.append(f'<span id="a{h["act"]}s{h["scene"]}"></span>')
            rows.append(f'<section class="blk {kind}{" head" if kind in HEADS else ""}">')
            for i, (hl, xl) in enumerate(zip(h["lines"], x)):
                p = self.page_at(h, i, hl)
                pg = by = ""
                if p:
                    page = p
                if C.SCAN and (p or (first_row and page)):
                    pg = (f'<a class="pg" href="{C.SCAN.format(page + C.PDF_OFFSET)}" data-scan-img="scans/p{page:02d}.jpg" '
                          f'data-scan-label="p. {page}" title="{scan_title.replace("{page}", str(page))}">p. {page}</a> ')
                first_row = False
                if kind in ("act", "scene") and i == 0 and (h["act"], h["scene"]) in C.BY_ANCHORS:
                    what = "scene" if kind == "scene" else "act"
                    by = (f'<a class="by self" href="https://benyehuda.org/read/{C.BY_ID}#ch{C.BY_ANCHORS[(h["act"], h["scene"])]}" '
                          f'title="this {what} on Project Ben-Yehuda">Ben-Yehuda ↗</a>')
                hcall = "".join(f'<a class="ed" href="#e{c}">{c}</a>' for c in calls.get(i, []))
                if kind == "verse":
                    n += 1
                    rid, ln = f"l{n}", f'<a class="ln" href="#l{n}">{n}</a>'
                    label = self.verse_label(h, n, page)
                else:
                    rid = f"h{len(rows)}"
                    ln = '<span class="ln"></span>'
                    label = self.block_label(h, kind, page)
                rows.append(f'<div class="row" id="{rid}" data-label="{e(label)}">{ln}'
                            f'<p class="en">{self.fmt_en(xl)}</p>'
                            f'<p class="he" lang="he" dir="rtl">{pg}{e(hl, quote=False)}{hcall}{by}</p></div>')    # the scan label stands before the line
            rows.append("</section>")
        note_rows = oslib.warn_rows(notes, label=True)
        ed_lead = self.ed_lead(he_calls)
        ed_rows = "\n".join(
            f'<li id="e{c}" data-label="{e(C.ED_NOTE.replace("{n}", str(c)), quote=False)}"><a class="back" href="#c{c}" title="back to the text"><b>{c}</b> ↑</a>'
            f'<p class="ed-he" lang="he" dir="rtl">{e(ed_he[str(c)], quote=False)}</p>'   # the source text first
            f'<p class="ed-en">{e(ed_en[str(c)], quote=False)}</p></li>' for c in he_calls)
        a0 = C.BY_ANCHORS.get(tuple(C.PARTS[num][2]))
        by_start = f"#ch{a0}" if a0 else ""
        src, src_words = getattr(C, "SRC_LINK", None) or (f"https://benyehuda.org/read/{C.BY_ID}{by_start}",
                                                          "The Hebrew text of this part on Project Ben-Yehuda")
        skip = getattr(C, "SKIP_EMPTY", False)
        warn_part = "" if skip and not notes else f"""<h2>Uncertain renderings</h2>
<ul class="notes">
{note_rows}
</ul>
"""
        ed_part = "" if skip and not he_calls else f"""<h2>{C.ED_HEAD}</h2>
{ed_lead + chr(10) if ed_lead is not None else ""}<ul class="notes ednotes">
{ed_rows}
</ul>
"""
        pn = oslib.pager(sorted(C.PARTS), num, lambda k: f"part-{k:02d}.html", lambda k: f"Part {k}")
        page_html = oslib.HEAD_LINES.format(title=f"{e(title)} — {C.SHORT}") + f"""<header class="chapter">
<nav class="crumb" aria-label="Parts"><span><a href="index.html">All parts</a> · Part {num}</span>{pn}</nav>
<p class="title-he" lang="he" dir="rtl">{C.TITLE_HE}</p>
<h1>{e(title)}</h1>
<p class="sub">{e(subtitle)}</p>
<p class="srclink"><a href="{src}">{src_words} ↗</a></p>
<details class="about"><summary>About this text</summary>
<p class="meta">{C.PART_ABOUT.replace("{n}", str(n - n0))}</p>
</details>
</header>
<main>
{chr(10).join(rows)}
</main>
<footer id="notes">
{warn_part}{ed_part}<nav class="crumb foot" aria-label="Parts"><span><a href="index.html">All parts</a></span>{pn}</nav>
</footer>
</body>
</html>
"""
        if write:
            (self.docs / f"{stem}.html").write_text(page_html, encoding="utf-8")
        print(f"{'wrote' if write else 'checked, not written:'} docs/{stem}.html: {len(hb)} blocks, {n - n0} lines of verse, {len(notes)} ⚠ notes, "
              f"{len(he_calls)} editor's notes")
        return n - n0

    def index_page(self):
        C = self.C
        items = [{"href": f"part-{k:02d}.html", "n": k, "title": e(v[0])} for k, v in sorted(C.PARTS.items())]
        contents = oslib.toc_flat(items, C.PLAN or None)
        plain = re.sub(r"<[^>]+>", "", C.TITLE_HTML)
        page = oslib.HEAD_LINES.format(title=f"{plain}: Hebrew and English") + f"""<header class="home">
<h1>{C.TITLE_HTML}</h1>
<p class="sub">{C.SUBTITLE} · <span lang="he" dir="rtl">{C.TITLE_HE}</span></p>
</header>
<article>
{'<p class="about-link"><a href="background.html">Background for the reader →</a></p>' if (self.root / "BACKGROUND.md").exists() else ""}
{contents}

<details class="os-edition"><summary>About this edition: the work, the Hebrew text, the method</summary>
<p class="meta">{C.ABOUT}</p>
{C.INDEX_BODY}
</details>
</article>
</body>
</html>
"""
        (self.docs / "index.html").write_text(page, encoding="utf-8")
        print("wrote docs/index.html")

    def run(self, argv=None):
        sys.stdout.reconfigure(encoding="utf-8")
        argv = sys.argv[1:] if argv is None else argv
        C = self.C
        self.docs.mkdir(exist_ok=True)
        ed_he = json.loads((self.data / "ed_notes.he.json").read_text(encoding="utf-8"))
        ed_en = json.loads((self.data / "ed_notes.en.json").read_text(encoding="utf-8"))
        ed_en.update(self.extra["ed"])
        if len(argv) > 1 and argv[0] == "--show":
            return self.show_part(int(argv[1]))
        if len(argv) > 1 and argv[0] == "--check":  # one part only: counts, note calls; writes no file
            return self.part_page(int(argv[1]), ed_he, ed_en, write=False)
        oslib.background_lines(self.root, self.docs, C.SHORT, C.TITLE_HE, C.BACKGROUND_BLURB)
        for k in list(C.PARTS):
            if (self.data / f"part-{k:02d}.en.txt").exists() and k <= int(os.environ.get("MAXPART", 99)):
                self.part_page(k, ed_he, ed_en)
            else:
                print(f"part {k}: no English yet, left out")
                del C.PARTS[k]
        self.index_page()
        oslib.work_json(self.docs, C.WORK)
        oslib.postbuild(C.SLUG, self.docs)
