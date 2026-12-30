"""Settings of the @@TITLE@@ reader, used by build_site.py (the names are explained in oskit.play)."""
SLUG = "@@SLUG@@"
TITLE_HE = "@@TITLE_HE@@"
BY_ID, BY_ANCHORS = 0, {}        # the number on Project Ben-Yehuda and the anchors of its scenes, if the text is there
SRC_LINK = ("TODO", "TODO: the link under the title of a part")
SCAN = "TODO{}"                  # the address of a page of the scan, with {} for the page
SCAN_TITLE = "page {page} of the print: show the scan"
PDF_OFFSET = 0                   # what to add to the printed page for SCAN
SCAN_PDF = "@@SLUG@@/TODO.pdf"   # in openseforim-scans/scans/ (make_scans.py)
FIRST_PAGE, LAST_PAGE, SCAN_OFFSET = 1, 1, 0   # printed pages, and what to add for the page of the PDF
SKIP_EMPTY = True
PAGES, FIXES = {}, []            # the page starts are in data/he_all.json
PARTS = {
    1: ("TODO: title", "TODO: what happens in it", (0, 0), (1, 1)),
}
DONE, ALL = 0, 1                 # lines of verse done, lines of the whole work
PERCENT = round(100 * DONE / ALL)
PLAN = f"About {PERCENT}% of the work is done, counted in lines."
ABOUT = """TODO: who wrote it, when, what it is, why it is worth reading."""
BEFORE = """TODO: what a new reader must know before the first page: the story and its source, the names, the form."""
INDEX_BODY = """<h2>The text</h2>
<ul>
<li>TODO: the edition or manuscript of the text, with a link; the scans.</li>
</ul>
<h2>The translation</h2>
<ul>
<li><b>English.</b> Natural and close.</li>
<li><b>References</b> in gray brackets identify the phrases of the Bible and the rabbis; each was checked against the source.</li>
<li><b>Notes.</b> The mark ⚠ leads to a note on a word play, a source or an uncertain rendering.</li>
<li><b>Translator.</b> The translation is by Claude (Anthropic), directed and reviewed by Ezra Brand.</li>
</ul>"""
WORK = {"schema": 1, "slug": SLUG, "order": @@ORDER@@, "kind": "translation", "title": "@@AUTHOR@@, *@@TITLE@@*", "short_title": "*@@TITLE@@*",
        "title_he": TITLE_HE, "author": "@@AUTHOR_LONG@@", "source_lang": "@@LANG@@", "status_label": f"In progress · about {PERCENT}%",
        "start": "part-01.html", "start_label": "TODO: the title of part 1",
        "summary": "@@SUMMARY@@",
        "base_edition": {"label": "TODO: the edition", "scan_url": "TODO"},
        "method": "TODO: one sentence.",
        "cite": "@@AUTHOR@@, *@@TITLE@@*, @@LANG@@ text with English translation, ed. Ezra Brand. Open Seforim",
        "url": "https://openseforim.org/@@SLUG@@/", "repo": "https://github.com/openseforim/@@SLUG@@",
        "licence": {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0/"}}
SHORT = "@@SHORT@@"
TITLE_HTML = "@@AUTHOR@@, <i>@@TITLE@@</i>"
SUBTITLE = "@@TITLE_EN@@: TODO, with an English translation line by line"
BACKGROUND_BLURB = ""
ED_NOTE = "note {n} on the text"
ED_HEAD = "Notes on the text"
PART_ABOUT = """{n} lines of verse. TODO: the source of the text. References in <span class="ref">[gray brackets]</span> are the translator's identifications
of biblical and rabbinic phrases, each checked against the source. <a class="warn" href="#notes">⚠</a> marks a note. "p. 6" is the start of a page of the print."""
