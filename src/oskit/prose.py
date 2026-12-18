"""The standard builder of a prose reader: Hebrew from checked page files, English beside it, one row for each unit.

A reader that has this layout needs no build code of its own. Its scripts/build_site.py is:

    import sys
    from pathlib import Path
    ROOT = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(ROOT / "scripts"))
    import config as C  # noqa: E402
    from oskit import prose  # noqa: E402
    B = prose.Builder(ROOT, C)
    PARTS, parse_pages, read_blocks = B.PARTS, B.parse_pages, B.read_blocks  # for the reader's other scripts
    if __name__ == "__main__":
        B.run()

It writes docs/part-NN.html for each part, docs/index.html, docs/background.html (if BACKGROUND.md is there) and
docs/work.json, then runs the post-build pass.

The files of the reader:
  data/he/<stem>.txt        one checked page of the scan, line for line as printed, with marks:
                              '@ N'      the printed page number (first line)
                              '# text'   a heading, one unit each; '#+ text' the second printed line of a heading
                              blank line a paragraph break (paragraphs run on across pages)
                              '---'      the footnote rule: the lines after it are the page's footnotes, 'N) ...'
  data/en/part-NN.en.txt    one block for each Hebrew unit, blank lines between
  data/en/part-NN.fn.en.txt one block for each footnote ('N) ...'), in order
  data/en/part-NN.notes.json  the ⚠n marks of the English: {"n": {"he": ..., "note": ...}}
  data/en/part-NN.links.json  optional: links between keyed notes of the edition and rows (see note_links)
  data/seg/                 optional: the sentence view (oslib.seg_rows)
  docs/scans/<stem>.jpg     the page images

The settings, in scripts/config.py (a Python module, because scan_url is a function):
  SHORT, TITLE_HE, TITLE_HTML, SUBTITLE, EDITION, SCAN_NAME, NOTES_HEAD, REST, ABOUT, INDEX_BODY, WORK
  PARTS        {number: (title, subtitle, [page specs])}; 'p004-2' = the page up to its 2nd paragraph break,
               'p004+2' = the page from that break
  scan_url(stem)  the address of the page in the library's viewer
  PART_ABOUT   the paragraph "About this text" of a part page (HTML); {pages}, {edition} and {scan_name} are filled in
  FN_SEQ       optional: the parts whose footnotes are numbered through the part (the print starts at 1 on each page)
  STEM_RE      optional: the pattern of a page-file stem (default p\\d{3})
  CALL_RE      optional: the pattern of a footnote call in the Hebrew; group 1 is the number
"""
import html
import json
import re
import sys
from pathlib import Path

from . import cite, oslib

e = html.escape
# a call: a number and ')' right after a word or a full stop; it can also stand at the start of a printed line
# (it belongs to the last word of the line before)
CALL_RE = r"(?:^|(?<=[א-ת׳״'\"“”„),.?!]))\s?(\d{1,3})\)"


class Builder:
    def __init__(self, root, config):
        self.root, self.C = Path(root), config
        self.docs = self.root / "docs"
        self.PARTS = config.PARTS
        self.tok = re.compile(r"\{page:(" + getattr(config, "STEM_RE", r"p\d{3}") + r")\}")
        self.call = re.compile(getattr(config, "CALL_RE", CALL_RE))
        self.CALLS = {}    # (page stem, printed call number) -> the number in the reader; filled by parse_pages
        self.PRINTED = {}  # page stem -> printed page number, from the first line '@ N' of the page file
        self.read_blocks = oslib.read_blocks

    # --- the Hebrew ---------------------------------------------------------------------------------------------
    def page_label(self, stem):
        return oslib.page_label(stem, self.PRINTED)

    def fmt_he(self, text):
        return oslib.fmt_he(text, self.tok, self.page_label, self.C.scan_url, self.C.SCAN_NAME)

    def parse_pages(self, stems, seq=False):
        """Units (('h'|'p', text)) and footnotes ((page stem, number, text)) of a run of checked pages.
        seq: number the footnotes through the run (the print numbers them from 1 on each page)."""
        units, notes, para = [], [], []
        count = 0
        cur = None  # a note may run on into the next page's footnote block
        self.CALLS.clear()
        for spec in stems:
            stem, mode, kth = oslib.split_spec(spec)
            local = {}
            lines = (self.root / "data" / "he" / f"{stem}.txt").read_text(encoding="utf-8").splitlines()
            if lines and lines[0].startswith("@"):
                self.PRINTED[stem] = lines[0][1:].strip()
                lines = lines[1:]
            body, fn = lines, []
            stripped = [l.strip() for l in lines]
            if "---" in stripped:
                k = stripped.index("---")
                body, fn = lines[:k], lines[k + 1:]
            if mode:
                # a part that ends or begins at the kth paragraph break (empty line after text) of the page
                breaks = [i for i, l in enumerate(body) if not l.strip() and any(x.strip() for x in body[:i])]
                cut = breaks[kth - 1]
                body = body[:cut] if mode == "-" else body[cut:]

            def num(m):
                nonlocal count
                count = count + 1 if seq else int(m.group(1))
                local[m.group(1)] = count
                self.CALLS[(stem, m.group(1))] = count
                return f"⟦{count}⟧"

            first = True
            for l in body:
                s = self.call.sub(num, l.strip())
                lead = re.match(r"⟦\d+⟧\s*", s)
                if lead and para:
                    # a call at the start of a line: join it to the line before, in front of a page mark
                    para[-1] += lead.group(0).strip()
                    s = s[lead.end():]
                if first and s:
                    s = f"{{page:{stem}}} " + s
                    first = False
                if not s:
                    if para:
                        units.append(("p", " ".join(para)))
                        para = []
                elif s.startswith("#+") and units and units[-1][0] == "h" and not para:
                    # the second printed line of a heading: one row with the line before
                    units[-1] = ("h", units[-1][1] + " " + s[2:].strip())
                elif s.lstrip("{}page:v_0123456789 ").startswith("#"):
                    if para:
                        units.append(("p", " ".join(para)))
                        para = []
                    tok = re.match(r"(\{page:[^}]+\}\s*)?#\s*(.*)", s)
                    units.append(("h", (tok.group(1) or "") + tok.group(2)))
                else:
                    para.append(s)
            for l in fn:
                s = l.strip()
                m = re.match(r"^(\d+)\)\s*(.*)", s)
                if m:
                    if m.group(1) not in local:
                        if mode:  # the call is in the other half of a split page
                            cur = None
                            continue
                        sys.exit(f"{stem}: footnote {m.group(1)} has no call in the text")
                    cur = [stem, str(local[m.group(1)]), m.group(2)]
                    notes.append(cur)
                elif cur and s and mode != "+":
                    cur[2] += " " + s
        if para:
            units.append(("p", " ".join(para)))
        return units, notes

    # --- the English --------------------------------------------------------------------------------------------
    def fmt_en(self, text, before=""):
        """English: italics, citations as Sefaria links (a.ref; /assets/os-verses.js shows the text in a popup),
        [translator's references], footnote calls, ⚠ marks. `before`: the earlier sentences of the same paragraph."""
        text = cite.link_outside_osv(oslib.italics(e(text, quote=False)), before)
        text = re.sub(r"\[([^\]]+)\]", r'<span class="ref">[\1]</span>', text)
        text = re.sub(r"\{(\d{1,3})\}", r'<sup class="fn" id="fnref-\1"><a href="#fn-\1">\1</a></sup>', text)
        return re.sub(r"\s*⚠(\d+)", r' <a class="warn" href="#n\1" id="r\1" title="uncertain rendering">⚠\1</a>', text)

    def note_links(self, num):
        """Links between the keyed notes of the edition and the rows of the text (data/en/part-NN.links.json, made
        by the reader's scripts/note_links.py): the links of this part's rows, and the notes on this part's rows."""
        links, back = {}, {}
        for f in sorted((self.root / "data" / "en").glob("part-*.links.json")):
            src = int(f.name[5:7])
            d = json.loads(f.read_text(encoding="utf-8"))
            if src == num:
                links = d
            for u, v in d.items():
                if v["part"] == num:
                    back.setdefault(v["row"], []).append(f"part-{src:02d}.html#{u}")
        return links, back

    # --- the pages ----------------------------------------------------------------------------------------------
    def part_page(self, num):
        C, en_dir = self.C, self.root / "data" / "en"
        title, subtitle, stems = self.PARTS[num]
        units, notes = self.parse_pages(stems, num in getattr(C, "FN_SEQ", ()))
        en = oslib.read_blocks(en_dir / f"part-{num:02d}.en.txt")
        fn_en = oslib.read_blocks(en_dir / f"part-{num:02d}.fn.en.txt")
        warn = json.loads((en_dir / f"part-{num:02d}.notes.json").read_text(encoding="utf-8"))
        if len(units) != len(en) or len(notes) != len(fn_en):
            sys.exit(f"part {num}: Hebrew {len(units)} units / {len(notes)} footnotes, English {len(en)} / {len(fn_en)}")
        page_stems = list(dict.fromkeys(oslib.split_spec(s)[0] for s in stems))
        for stem in page_stems:
            if not (self.docs / "scans" / f"{stem}.jpg").exists():
                sys.exit(f"part {num}: no page image docs/scans/{stem}.jpg; run scripts/make_scans.py")
        rows, cur = [], None
        segs = oslib.seg_rows(self.root, num)
        links, back = self.note_links(num)
        for i, ((kind, h), x) in enumerate(zip(units, en), 1):
            cls = "row head" if kind == "h" else "row"
            starts = [m.group(1) for m in self.tok.finditer(h)]
            pg = ([cur] if cur and not h.startswith("{page:") else []) + starts
            cur = starts[-1] if starts else cur
            nums = [self.page_label(p) for p in pg]
            lab = f"row {i}, " + (f"p. {nums[0]}" if len(nums) == 1 else f"pp. {nums[0]}–{nums[-1]}")
            sg = segs.get(f"u{i}")
            if sg and (sg["he"] != oslib.seg_hash(h) or sg["en"] != oslib.seg_hash(x)):
                print(f"part {num}: row u{i} changed since it was aligned; shown as one paragraph (run scripts/seg_align.py)")
                sg = None
            if sg:
                hp, ep = oslib.seg_split(h, sg["he_cuts"]), oslib.seg_split(x, sg["en_cuts"])
                he_html = " ".join(f'<span class="s" data-s="{k}">{self.fmt_he(s)}</span>' for k, s in enumerate(hp, 1))
                en_html = " ".join(f'<span class="s" data-s="{k}">{self.fmt_en(s, " ".join(ep[:k - 1]))}</span>'
                                   for k, s in enumerate(ep, 1))
                cls += " segd"
            else:
                he_html, en_html = self.fmt_he(h), self.fmt_en(x)
            if f"u{i}" in links:  # a keyed note of the edition: its key leads to the row of the text
                en_html = re.sub(r'\[(p\. \d+, line \d+)\]', lambda m: f'[<a href="{links[f"u{i}"]["href"]}" '
                                 f'title="To this place in the text">{m.group(1)}</a>]', en_html, count=1)
            for href in back.get(i, []):  # a row of the text that a note of the edition is on
                en_html += f' <span class="ref">[<a href="{href}">note of the 1840 edition</a>]</span>'
            rows.append(f'<div class="{cls}" id="u{i}" data-label="{lab}"><a class="ln" href="#u{i}">{i}</a>'
                        f'<p class="en">{en_html}</p><p class="he" lang="he" dir="rtl">{he_html}</p></div>')
        fnrows = []
        for (stem, n, h), x in zip(notes, fn_en):
            x = re.sub(r"^\d+\)\s*", "", x)
            fnrows.append(f'<div class="row fnrow" id="fn-{n}" data-label="note {n} (p. {self.page_label(stem)})"><a class="ln back" href="#fnref-{n}" title="Back to the text">{n}<span aria-hidden="true"> ↩</span></a>'
                          f'<p class="en">{self.fmt_en(x)} <a class="fnback" href="#fnref-{n}">↩ back to the text</a></p><p class="he" lang="he" dir="rtl">{e(h, quote=False)}'
                          f' <span class="fnpage">(p. {self.page_label(stem)})</span></p></div>')
        marks = set(re.findall(r"⚠(\d+)", " ".join(en + fn_en)))
        if marks - set(warn):
            sys.exit(f"part {num}: notes missing for ⚠{sorted(marks - set(warn))}")
        warn_rows = "\n".join(f'<li id="n{k}"><a href="#r{k}">⚠{k}</a> <span lang="he" dir="rtl" class="he-inline">{e(v["he"])}</span>'
                              f' — {cite.link(oslib.italics(e(v["note"], quote=False)))}</li>' for k, v in warn.items())
        about = (C.PART_ABOUT.replace("{pages}", ", ".join(self.page_label(s) for s in page_stems))
                 .replace("{edition}", C.EDITION).replace("{scan_name}", C.SCAN_NAME))
        page = oslib.HEAD.format(title=f"{e(title)} — {C.SHORT}") + f"""<header class="chapter">
<nav class="crumb" aria-label="Parts"><span><a href="index.html">All parts</a> · Part {num}</span></nav>
<p class="title-he" lang="he" dir="rtl">{C.TITLE_HE}</p>
<h1>{e(title)}</h1>
<p class="sub">{oslib.italics(e(subtitle))}</p>
<details class="about"><summary>About this text</summary>
<p class="meta">{about}</p>
</details>
</header>
<main class="prose">
{chr(10).join(rows)}
{(chr(10) + '<h2 class="fnhead">' + C.NOTES_HEAD + '</h2>' + chr(10) + chr(10).join(fnrows)) if fnrows else ""}
</main>
<footer id="notes">
{('<h2>Uncertain renderings</h2>' + chr(10) + '<ul class="notes">' + chr(10) + warn_rows + chr(10) + '</ul>') if warn_rows else ''}
<nav class="crumb foot" aria-label="Parts"><span><a href="index.html">All parts</a></span></nav>
</footer>
</body>
</html>
"""
        (self.docs / f"part-{num:02d}.html").write_text(page, encoding="utf-8")
        print(f"wrote docs/part-{num:02d}.html: {len(units)} units, {len(notes)} footnotes")
        return len(units)

    def main(self):
        """The pages, without the post-build pass."""
        self.docs.mkdir(exist_ok=True)
        for k in sorted(self.PARTS):
            self.part_page(k)
        oslib.index_page(self.root, self.docs, self.C, oslib.toc_parts(self.PARTS, self.C.REST))
        oslib.background_page(self.root, self.docs, self.C)
        oslib.work_json(self.docs, self.C.WORK)

    def run(self):
        sys.stdout.reconfigure(encoding="utf-8")
        self.main()
        oslib.postbuild(self.C.WORK["slug"], self.docs)
