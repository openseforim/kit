"""The day each page of a reader last changed, for the site's sitemap: writes <pages folder>/lastmod.json.

    python -m oskit.lastmod <slug> <pages folder>

Run on GitHub Actions after the build, before the deploy (build-reader.yml). The pages of a reader are not in git,
so the site build could give every page only the date of the reader's last commit: 148 pages looked new when one
had changed, and a search engine then stops trusting <lastmod>. This step compares each built page with what is
live:

- the text of the page (without <head> and without the footer that the kit writes) gets a short hash;
- the live https://openseforim.org/<slug>/lastmod.json (from the last deploy) has the hash and the date of each
  page: the same hash keeps its date, another hash or a new page gets today's date (UTC);
- the first time (no live file yet) each page keeps the date that the live sitemap has for it.

The file lists the pages that belong in the sitemap (no 404.html, no redirect page, no noindex page):
{"slug": ..., "pages": {"": {"d": "2026-12-18", "h": "..."}, "part-02.html": {...}}}; the key is the path under
/<slug>/ ("" for the home page). The site's daily workflow (build.py --home) reads it and writes sitemap.xml.

It needs the network. When the live site cannot be read, no file is written (the site keeps its sitemap lines) and
the exit code is still 0: this step never stops a deploy.
"""
import hashlib
import json
import re
import sys
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

from oskit import check
from oskit.postbuild import FOOT_BLOCK, SKIP_DIRS

SITE = check.SITE


def page_hash(html):
    """A hash of the page's own text: no <head>, no kit footer (a new status label is not a change of the page)."""
    body = FOOT_BLOCK.sub("\n", html.split("</head>", 1)[-1])
    text = re.sub(r"\s+", " ", " ".join(check.parse(body).text)).strip()
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def sitemap_pages(pages):
    """{path under /<slug>/: hash} of the pages that belong in the sitemap."""
    pages = Path(pages)
    out = {}
    for f in sorted(pages.rglob("*.html")):
        rel = f.relative_to(pages).as_posix()
        if SKIP_DIRS & set(rel.split("/")[:-1]) or f.name == "404.html":
            continue
        html = f.read_text(encoding="utf-8", errors="replace")
        head = html[:html.find("</head>")] if "</head>" in html else html[:3000]
        if re.search(r'(?i)<meta\s+http-equiv="refresh"', head) or \
                re.search(r'(?i)<meta\s+name="robots"\s+content="[^"]*noindex', head):
            continue
        key = "" if rel == "index.html" else rel.removesuffix("index.html")
        out[key] = page_hash(html)
    return out


def dates(slug, hashes, fetch=check._fetch, site=SITE, today=None):
    """The lastmod.json content for the built pages, from what is live. Raises when the live site cannot be read."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    try:
        old = json.loads(fetch(f"{site}/{slug}/lastmod.json")).get("pages", {})
        first = False
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        old, first = {}, True
    except ValueError:
        old, first = {}, True
    from_map = {}
    if first:  # no file yet: the dates of the live sitemap
        pre = f"{site}/{slug}/"
        from_map = {u[len(pre):]: d for u, d in
                    re.findall(r"<loc>\s*([^<\s]+)\s*</loc>\s*<lastmod>\s*([^<\s]+)", fetch(f"{site}/sitemap.xml"))
                    if u.startswith(pre)}
    out, kept = {}, 0
    for key, h in hashes.items():
        o = old.get(key)
        if isinstance(o, dict) and o.get("h") == h and re.fullmatch(r"\d{4}-\d\d-\d\d", str(o.get("d"))):
            d, kept = o["d"], kept + 1
        elif first and key in from_map:
            d, kept = from_map[key][:10], kept + 1
        else:
            d = today
        out[key] = {"d": d, "h": h}
    return {"slug": slug, "pages": out}, kept, first


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    slug, pages = argv[0], Path(argv[1])
    hashes = sitemap_pages(pages)
    if "" not in hashes:
        print(f"oskit.lastmod: {pages} has no home page for the sitemap; no file written")
        return 0
    try:
        data, kept, first = dates(slug, hashes)
    except Exception as e:  # noqa: BLE001  (network: the site keeps its sitemap lines)
        print(f"oskit.lastmod: the live site was not read ({type(e).__name__}: {e}); no file written")
        return 0
    (pages / "lastmod.json").write_text(json.dumps(data, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    new = sorted(k or "(home)" for k, v in data["pages"].items() if v["d"] == max(x["d"] for x in data["pages"].values()))
    print(f"oskit.lastmod: {len(hashes)} pages; {kept} keep their date"
          + (" (first run: dates of the live sitemap)" if first else "")
          + f"; {len(hashes) - kept} new or changed: {', '.join(new[:12]) if len(hashes) - kept else '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
