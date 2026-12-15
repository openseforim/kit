"""Shared contents list for the readers' home pages (the layout first used for Weiss, 01-Dec-2026).

A reader's build script imports it from the kit:

    from oskit import toc
    html = toc.render(groups, extras=..., note=...)

groups: a list of dicts, in order:
    {"title": "Volume 1",                # shown as a heading that opens and closes; None for a flat list
     "desc": "From the beginnings ...",  # one line under the title (optional)
     "open": True,                       # open at first (default: the first group only)
     "sections": [                       # small grey labels inside the group, in order
         {"label": "Book One",           # optional; None or "" for no label
          "items": [{"href": "part-01.html", "n": "1", "title": "The first traces ...",   # title is HTML (escape it)
                     "he": "..."}]}]}    # optional Hebrew title (plain text), shown muted after the title
extras: (label, [(href, title_html)]) for title pages, indexes and the like, in one closed item at the end.
note:   one quiet line at the end (plain text), e.g. "Volumes 4–5 are not yet translated."

The styles are in assets/os.css (.os-toc). os.js marks the links of pages already read (✓) and opens the group of
the last page read. Keep chapter titles short: the number and the title, one line each.
"""
import html

e = html.escape


def _items(items):
    out = []
    for it in items:
        he = f' <span class="he" lang="he" dir="rtl">{e(it["he"])}</span>' if it.get("he") else ""
        n = f'<span class="n">{e(str(it["n"]))}</span>' if it.get("n") not in (None, "") else '<span class="n"></span>'
        out.append(f'<li><a href="{e(it["href"])}">{n}<span class="t">{it["title"]}</span>{he}</a></li>')
    return "\n".join(out)


def _sections(sections):
    out = []
    for s in sections:
        if s.get("label"):
            out.append(f'<h3>{e(s["label"])}</h3>')
        out.append(f'<ol class="ch">\n{_items(s["items"])}\n</ol>')
    return "\n".join(out)


def render(groups, extras=None, note=None, label="Contents"):
    parts = []
    for i, g in enumerate(groups):
        body = _sections(g["sections"])
        if not g.get("title"):
            parts.append(f'<div class="grp flat">\n{body}\n</div>')
            continue
        is_open = g.get("open", i == 0)
        desc = f'<span class="vs">{e(g["desc"])}</span>' if g.get("desc") else ""
        parts.append(f'<details class="grp"{" open" if is_open else ""}><summary><span class="vt">{e(g["title"])}</span>{desc}</summary>\n'
                     f'{body}\n</details>')
    if note:
        parts.append(f'<p class="toc-note">{e(note)}</p>')
    if extras and extras[1]:
        lis = "".join(f'<li><a href="{e(h)}">{t}</a></li>' for h, t in extras[1])
        parts.append(f'<details class="toc-extra"><summary>{e(extras[0])}</summary><ul>{lis}</ul></details>')
    return f'<nav class="os-toc" aria-label="{e(label)}">\n' + "\n".join(parts) + "\n</nav>"
