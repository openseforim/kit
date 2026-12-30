"""Search index of a work, for the search box in the strip (the site's assets/os.js).

    python -m oskit.search_index <slug> <pages folder> <out file>

Writes {"v": 1, "ch": [[page, title], ...], "u": [[chapter index, anchor id, English, source text, n], ...]}:
one record for each aligned unit (a line in Immanuel, a paragraph in Weiss), the same units as the downloads
(oskit.export.collect). The text is as it is shown, with vowels: os.js removes the points and the accents when it
compares. "n" is the place of the unit in its chapter (1-based), shown when the unit has no anchor id.

A reader's build on GitHub Actions writes <pages folder>/search.json (published at /<slug>/search.json); os.js reads
that, and /search/<slug>.json of the site repo for a reader that is not built there. The build makes it with the
downloads, from one reading of the pages (oskit.export ... --search <out file>); this command makes it alone.
"""
import json
import re
import sys
from pathlib import Path

from oskit import export

MARK = re.compile("[\ue000-\uf8ff]")       # export's private-use marks of footnote numbers and page marks


def clean(s):
    return " ".join(MARK.sub(" ", s or "").split())


def one(slug, site, chs=None):
    if chs is None:
        chs = export.collect(slug, Path(site).resolve())
    out = {"v": 1, "ch": [], "u": []}
    for i, c in enumerate(chs):
        page = c["url"].split(f"/{slug}/", 1)[1]
        out["ch"].append([page, clean(c["title"])])
        for n, u in enumerate(c["units"], 1):
            en, src = clean(u["en"]), clean(u["src"])
            if en or src:
                out["u"].append([i, u["id"], en, src, n])
    return out


def write(slug, site, dest, chs=None):
    """Write the index; returns the dict, or None (and writes nothing) for a work with no units."""
    d = one(slug, site, chs)
    if not d["u"]:
        print(f"{slug}: no units, no search index", flush=True)
        return None
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ids = sum(1 for u in d["u"] if u[1])
    print(f"search index {slug}: {len(d['ch'])} pages, {len(d['u'])} units ({ids} with an anchor), "
          f"{dest.stat().st_size / 1e6:.2f} MB", flush=True)
    return d


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    write(argv[0], argv[1], argv[2])


if __name__ == "__main__":
    main()
