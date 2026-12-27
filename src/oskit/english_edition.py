"""An English-only EPUB of a work, as a book for a store (since kit 0.25.0; first for *Ari Nohem*).

  py -3.13 -m oskit.english_edition <slug> <docs folder> <edition.json> <out folder>

The text is the English of the built pages, with the notes as popups (oskit.export.book_body). edition.json says what a book needs more:
  about       [paragraphs, HTML]                    under the title, on the title page; the citation with the DOI is added
  description the text for the store (else the summary of work.json)
  groups      [[title, first chapter, last chapter]]    the parts of the book in the contents; a chapter outside them is left out
  titles      {number of a chapter: its title}       (optional) another title than on the site
  front, back [[title, Markdown file]]               pages before and after the text (introduction, glossary, works cited); the
                                                     files stand beside edition.json
The book is not a download of the site: it is made by hand, checked, and uploaded by the owner."""
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

from oskit import export


def md_page(path: Path) -> str:
    """A Markdown file as XHTML; its first '# ' line is the title and is left out."""
    import markdown
    md = re.sub(r"\A# .*\n", "", path.read_text(encoding="utf-8"))
    soup = BeautifulSoup(markdown.markdown(md, extensions=["extra"], output_format="xhtml"), "lxml")
    for a in soup.select("a[href]"):
        if not a["href"].startswith("http"):
            a.unwrap()  # a link inside the site
    for el in soup.select("[style], [align]"):
        el.attrs.pop("style", None), el.attrs.pop("align", None)
    h = "".join(str(e) for e in soup.body.contents) if soup.body else ""
    return re.sub("(?<![\\u0590-\\u05ff])" + export.HEB_RUN.pattern, lambda m: f'<span lang="he" dir="rtl">{m[0]}</span>', h)


def main(argv=None) -> int:
    slug, docs, ed, out = argv or sys.argv[1:]
    docs, ed, out = Path(docs).resolve(), Path(ed), Path(out)
    w = json.loads((docs / "work.json").read_text(encoding="utf-8"))
    e = json.loads(ed.read_text(encoding="utf-8"))
    chs = export.collect(slug, docs)
    export.set_langs(w, chs)
    for n, t in (e.get("titles") or {}).items():
        chs[int(n) - 1]["title"] = t

    def extra(pairs):
        return [{"title": t, "html": md_page(ed.parent / f), "units": [], "notes": {}} for t, f in pairs]
    front, back = extra(e.get("front", [])), extra(e.get("back", []))
    book, entries = list(front), [("item", i, "", c["title"], "", "") for i, c in enumerate(front, 1)]
    for name, a, b in e["groups"]:
        entries.append(("group", name, ""))
        for c in chs[a - 1:b]:
            book.append(c)
            entries.append(("item", len(book), "", c["title"], "", ""))
    if back:
        entries.append(("group", e.get("back_title", "For reference"), ""))
        for c in back:
            book.append(c)
            entries.append(("item", len(book), "", c["title"], "", ""))
    out.mkdir(parents=True, exist_ok=True)
    path = out / export.epub_name(w).replace(".epub", " - English.epub")
    export.write_epub(w, book, path, slug, entries, edition={"about": e["about"], "first": len(front) + 1, "description": e.get("description")})
    words = sum(len(u["en"].split()) for c in book for u in c["units"])
    print(f"{path.name}: {len(book)} chapters, {words:,} words of the text and its notes, {path.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
