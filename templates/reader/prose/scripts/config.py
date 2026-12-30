"""Settings of the @@TITLE@@ reader, used by build_site.py (the names are explained in oskit.prose)."""
SLUG = "@@SLUG@@"
SHORT = "@@SHORT@@"
TITLE_HE = "@@TITLE_HE@@"
TITLE_HTML = "@@AUTHOR@@, <i>@@TITLE@@</i>"
SUBTITLE = "@@TITLE_EN@@: TODO, with an English translation"
EDITION = "TODO: place and year"
SCAN_NAME = "the scan of TODO"
NOTES_HEAD = ""
FN_SEQ = set()
PAGES_DIR = "data/pages"
SCAN_PDF = "@@SLUG@@/TODO.pdf"   # in openseforim-scans/scans/ (make_scans.py)
FIRST_PAGE, LAST_PAGE, SCAN_OFFSET = 1, 1, 0   # printed pages, and what to add for the page of the PDF


def scan_url(stem):
    """The page in the library's viewer; stem = the name of the page file, p012."""
    return f"TODO{int(stem[1:4])}"


# number: (title, subtitle, page files). 'p004-2' = the page up to its 2nd paragraph break; 'p004+2' = from it.
PARTS = {
    1: ("TODO: title", "TODO: what is in it", ["p001"]),
}
DONE, ALL = 0, 1                 # words of the source done, words of the whole work
PERCENT = round(100 * DONE / ALL)
REST = f"About {PERCENT}% of the work is done, counted in words."
ABOUT = """TODO: who wrote it, when, what it is, why it is worth reading."""
PART_ABOUT = """Pp. {pages} ({edition}). References in <span class="ref">[gray brackets]</span> are the translator's.
<a class="warn" href="#notes">⚠</a> marks a note. Boxes marked "p. N" show where a printed page begins; they link to {scan_name}."""
BACKGROUND_BLURB = ""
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
