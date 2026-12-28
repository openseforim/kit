"""Checks of a reader's built pages, run before a deploy (and locally after a build).

    python -m oskit.check <slug> <pages folder> [--live] [--allow-shrink] [--summary FILE] [--strict notes,scans]

Errors (exit code 1, the deploy stops):
- a page without a <title>, or with JSON-LD that does not parse;
- work.json missing or not valid JSON;
- a link or an image inside the reader (a relative path, or /<slug>/...) to a file that the build did not make;
- a link to /downloads/<slug>/... that is not in the site clone (checked only where the site clone has that folder);
- with --live: a page of the reader in the live sitemap that the build did not make (a page would vanish), or a
  page whose text is much shorter than the live page's (lost text), or a passage whose ID is gone or stands at
  another passage (oskit.ids: links and citations would break). --allow-shrink turns these into warnings, for a
  change that is meant.

Warnings (shown, no stop): an anchor (#id) that is not on the target page, a page with little text, a page without a
meta description or canonical link, an image without alt text, and marks of the source files that the build left in
the text of a page (see stray_marks). Also four kinds that --strict turns into errors (--strict all: every one):
- notes   a footnote that no mark in the text calls, or that two marks call (a mark with a wrong number);
- scans   a printed page between the first and the last of a page file that has no scan link;
- ids     an id that stands twice on a page, or a link inside a link;
- raw     code of the source files in the text: ^{1}, {tn:a}.
A reader whose pages are free of them publishes with --strict (oskit.publish has it as a setting).

--live reads https://openseforim.org (the sitemap and the live pages): use it in CI. Locally the laptop's policy may
forbid Python HTTP, so run it without --live there.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

from oskit import ids, paths

SITE = "https://openseforim.org"
USER_AGENT = "oskit-check (openseforim.org build kit)"
MIN_TEXT = 200          # characters of text below which a page is "thin" (warning)
SHRINK = 0.75           # a page whose text is below this share of the live page's is an error
IDS_STOP = False        # a lost or moved passage ID stops the deploy (False only for the first round, kit 0.34.0)
SHRINK_MIN_LIVE = 1000  # ... when the live page has at least this many characters


class Page(HTMLParser):
    """The facts of one page that the checks need."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self.ids = set()
        self.links = []          # (tag, attribute value)
        self.ld = []             # JSON-LD texts
        self.refresh = False
        self.desc = self.canonical = False
        self.noalt = 0
        self._skip = 0
        self._in_title = self._in_ld = False
        self._buf = []
        self.text = []
        self.id_count = Counter()
        self.calls = []          # targets of the links that have an id of their own (or stand first in a <sup id>)
        self.scans = []          # data-scan-label
        self.nested = 0          # links inside a link
        self._in_a = False
        self._call = False       # the last tag was a <sup> or <span> with an id

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ("id", "name") if tag == "a" else ("id",):
            if a.get(k):
                self.ids.add(a[k])
        if a.get("id"):
            self.id_count[a["id"]] += 1
        if tag == "a":
            self.nested += self._in_a
            self._in_a = True
            if (a.get("href") or "").startswith("#") and (a.get("id") or self._call):
                self.calls.append(a["href"][1:])
        self._call = tag in ("sup", "span") and bool(a.get("id"))
        if a.get("data-scan-label"):
            self.scans.append(a["data-scan-label"])
        if tag in ("a", "link") and a.get("href") is not None:
            if tag == "a" or a.get("rel") in ("stylesheet", "icon", "preload", "alternate"):
                self.links.append((tag, a["href"]))
            if tag == "link" and a.get("rel") == "canonical":
                self.canonical = True
        elif tag in ("img", "script", "source", "iframe") and a.get("src"):
            self.links.append((tag, a["src"]))
        if tag == "img" and "alt" not in a:
            self.noalt += 1
        if tag == "meta":
            if (a.get("http-equiv") or "").lower() == "refresh":
                self.refresh = True
            if a.get("name") == "description" and (a.get("content") or "").strip():
                self.desc = True
        if tag == "title":
            self._in_title, self._buf = True, []
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld, self._buf = True, []
        if tag in ("script", "style", "template"):
            self._skip += 1

    def handle_endtag(self, tag):
        self._call = False
        if tag == "a":
            self._in_a = False
        if tag == "title" and self._in_title:
            self.title = "".join(self._buf).strip()
            self._in_title = False
        if tag == "script" and self._in_ld:
            self.ld.append("".join(self._buf))
            self._in_ld = False
        if tag in ("script", "style", "template") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        self._call = self._call and not data.strip()
        if self._in_title or self._in_ld:
            self._buf.append(data)
        elif not self._skip:
            self.text.append(data)

    def text_len(self):
        return len(re.sub(r"\s+", " ", " ".join(self.text)).strip())


def parse(html):
    p = Page()
    p.feed(html)
    p.close()
    return p


def visible_text_len(html):
    return parse(html).text_len()


def _target(href, page_name, slug):
    """(kind, path within the reader or the site, fragment) for a link to check, or None to skip it.
    kind: "reader" (a file of the pages folder) or "downloads" (a file of the site's downloads/<slug>)."""
    href = href.strip()
    if not href or href.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return None
    u = urllib.parse.urlsplit(href)
    path = urllib.parse.unquote(u.path)
    if u.scheme or u.netloc:
        if u.netloc not in ("openseforim.org", "www.openseforim.org"):
            return None
    elif not path:                      # "#id": this page
        return ("reader", page_name, u.fragment)
    elif not path.startswith("/"):      # relative to the page (pages are flat in the folder, or in a subfolder)
        base = urllib.parse.urljoin(f"/{slug}/{page_name}", path)
        path = base
    if path.startswith(f"/{slug}/") or path == f"/{slug}":
        rest = path[len(slug) + 2:]
        return ("reader", rest or "index.html", u.fragment)
    if path.startswith(f"/downloads/{slug}/"):
        return ("downloads", path[len("/downloads/"):], "")
    return None                         # another work or the site's assets: the live crawl checks those


# Marks of the readers' source files (data/*.txt) that a build must turn into HTML or take out. One that is still
# in the text of a page is a fault of the build script (Krochmal, 17-Dec-2026: every continuation row began "+ ").
_BLOCK = re.compile(r"<(p|li|h[1-6]|td|dd|blockquote)\b[^>]*>(.*?)</\1>", re.S | re.I)
_DROP = re.compile(r"<(script|style|code|pre|kbd|samp)\b.*?</\1>", re.S | re.I)
STRAY = [
    ("a row mark at the start of a paragraph (+, > or #)", re.compile(r"^(?:\+|>|#{1,3}) (?=\S)")),
    # a pair of marks around words; a lone * or ** is a sign of the print (a footnote sign: "Anm. **", "*)")
    ("**...** (bold)", re.compile(r"\*\*[^\s*][^*]{0,150}\*\*")),
    ("*...* (italics)", re.compile(r"(?<![\w*])\*[^\W\d_](?:[^*]{0,150}[^\s*])?\*(?![\w*])")),
    ("[^n] (a note call)", re.compile(r"\[\^\w+\]")),
    ("{page:...} or ⟦n⟧ (a token)", re.compile(r"\{page:[^}]*\}|⟦\d+⟧")),
    # (⚠1 is not here: several readers show the mark with its number)
]


def stray_marks(html):
    """[(kind, count, sample)] of the source marks left in the text of the paragraphs, list items, headings and
    table cells of a page. Text in <code>, <pre>, <script> and <style> is not looked at."""
    import html as _html
    found = {}
    for m in _BLOCK.finditer(_DROP.sub(" ", html)):
        text = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))).strip()
        for kind, rx in STRAY:
            hits = rx.findall(text)
            if hits:
                k = rx.search(text).start()
                n, sample = found.get(kind, (0, None))
                found[kind] = (n + len(hits), sample or text[max(0, k - 20):k + 40])
    return [(kind, n, sample) for kind, (n, sample) in found.items()]


KINDS = ("notes", "scans", "ids", "raw")
RAW = re.compile(r"[\^_]\{\d+\}|\{(?:tn|warn|fn|note):\w+\}")


def page_faults(p):
    """[(kind, text)] of one parsed page; the kinds are in the head of this module."""
    out, calls = [], Counter(p.calls)
    # a family of notes: the ids with one prefix (en-n12, fn-3, tn-b) of which at least one is called by a mark
    families = {m[1] for t in calls if t in p.ids and (m := re.fullmatch(r"(.*?)\d+|(.*-)[a-z]{1,2}", t)) and m[1]}
    families |= {m[1] for t in calls if t in p.ids and (m := re.fullmatch(r"(tn-)[a-z]{1,2}", t))}
    called = calls + Counter(h[1:] for t, h in p.links if t == "a" and h.startswith("#"))
    for f in sorted(families):
        own = [i for i in p.id_count if re.fullmatch(re.escape(f) + (r"[a-z]{1,2}" if f == "tn-" else r"\d+"), i)]
        lost, twice = [i for i in own if not called[i]], [i for i in own if calls[i] > 1]
        if lost:
            out.append(("notes", f"no mark calls the note {_few(lost)}"))
        if twice:
            out.append(("notes", f"two marks call the note {_few(twice)}"))
    volumes = {}
    for label in p.scans:
        m = re.fullmatch(r"(.*?)(\d+)", label.strip())
        if m:
            volumes.setdefault(m[1], set()).add(int(m[2]))
    for head, nums in volumes.items():
        gap = sorted(set(range(min(nums), max(nums))) - nums)
        if gap:
            out.append(("scans", f"no scan link for {head}{', '.join(map(str, gap[:8]))}" + (" ..." if len(gap) > 8 else "")))
    double = [i for i, n in p.id_count.items() if n > 1]
    if double:
        out.append(("ids", f"id twice: {_few(double)}"))
    if p.nested:
        out.append(("ids", f"{p.nested} links inside a link"))
    raw = RAW.findall(" ".join(p.text))
    if raw:
        out.append(("raw", f"code left in the text, {len(raw)} times: {_few(raw)}"))
    return out


def check_pages(slug, pages, site=None, strict=(), allow=()):
    """Check the built pages offline. Returns (errors, warnings, facts); facts = {name: Page} of the HTML pages.
    strict: the kinds of page_faults that are errors; allow: pages with a known fault, where they stay warnings."""
    pages = Path(pages)
    errors, warnings = [], []
    site = paths.site_root(pages) if site is None else site
    dl_dir = site / "downloads" / slug if site else None
    facts, stray = {}, []
    for f in sorted(pages.rglob("*.html")):
        name = f.relative_to(pages).as_posix()
        if name == "404.html":  # the error page of the work (oskit.postbuild): no page of the text
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{name}: not UTF-8")
            continue
        facts[name] = parse(text)
        facts[name].marks = ids.marks(text)
        stray += [f"{name}: source mark left in the text: {kind}, {n} time{'s' if n > 1 else ''} (“{sample}”)"
                  for kind, n, sample in stray_marks(text)]
    if not facts:
        errors.append(f"no HTML pages in {pages}")
    wj = pages / "work.json"
    if not wj.is_file():
        errors.append("work.json is missing")
    else:
        try:
            w = json.loads(wj.read_text(encoding="utf-8"))
            if w.get("slug") not in (None, slug):
                errors.append(f"work.json: slug {w.get('slug')!r}, expected {slug!r}")
        except ValueError as e:
            errors.append(f"work.json does not parse: {e}")
    bad_links, bad_anchors = {}, {}
    for name, p in facts.items():
        if not p.title:
            errors.append(f"{name}: no <title>")
        for s in p.ld:
            try:
                json.loads(s)
            except ValueError:
                errors.append(f"{name}: JSON-LD does not parse")
        if p.refresh:
            continue
        if p.text_len() < MIN_TEXT:
            warnings.append(f"{name}: little text ({p.text_len()} characters)")
        if not p.desc:
            warnings.append(f"{name}: no meta description")
        if not p.canonical:
            warnings.append(f"{name}: no canonical link")
        for kind, text in page_faults(p):
            stop = (kind in strict or "all" in strict) and name not in allow
            (errors if stop else warnings).append(f"{name}: {text}")
        if p.noalt:
            warnings.append(f"{name}: {p.noalt} images without alt text")
        for tag, href in p.links:
            t = _target(href, name, slug)
            if not t:
                continue
            kind, rel, frag = t
            if kind == "downloads":
                if dl_dir and dl_dir.is_dir() and not (site / "downloads" / rel).is_file():
                    bad_links.setdefault(f"/downloads/{rel}", []).append(name)
                continue
            if rel.endswith("/"):
                rel += "index.html"
            if not (pages / rel).is_file():
                bad_links.setdefault(rel, []).append(name)
            elif frag and rel in facts and frag not in facts[rel].ids:
                bad_anchors.setdefault(f"{rel}#{frag}", []).append(name)
    for target, srcs in sorted(bad_links.items()):
        errors.append(f"link to a missing file {target} (from {_few(srcs)})")
    for target, srcs in sorted(bad_anchors.items()):
        warnings.append(f"anchor not found: {target} (from {_few(srcs)})")
    warnings[:0] = stray     # first: these are faults of the build script, and the list of warnings is cut short
    return errors, warnings, facts


def _few(xs):
    xs = sorted(set(xs))
    return ", ".join(xs[:3]) + (f" and {len(xs) - 3} more" if len(xs) > 3 else "")


def _fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def check_live(slug, facts, fetch=_fetch, site=SITE):
    """Compare the build with the live site. Returns (errors, notes). errors: live pages that the build lacks, pages
    whose text shrank. notes: counts for the summary."""
    sm = fetch(f"{site}/sitemap.xml")
    live = sorted({u for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm) if u.startswith(f"{site}/{slug}/")})
    errors = []

    def name_of(u):
        rest = u[len(f"{site}/{slug}/"):]
        return rest + "index.html" if rest == "" or rest.endswith("/") else rest

    missing = [name_of(u) for u in live if name_of(u) not in facts]
    for n in missing:
        errors.append(f"{n}: in the live sitemap, but the build did not make it")
    pairs = [(name_of(u), u) for u in live if name_of(u) in facts and not facts[name_of(u)].refresh]

    def one(pair):
        n, u = pair
        try:
            text = fetch(u)
            built = getattr(facts[n], "marks", None)
            lost, moved = ids.compare(ids.marks(text), built, facts[n].ids) if built is not None else ([], [])
            return n, (visible_text_len(text), lost, moved), None
        except Exception as e:  # noqa: BLE001
            return n, None, str(e)

    shrunk, failed, idnotes = [], [], []
    with ThreadPoolExecutor(8) as ex:
        for n, old, err in ex.map(one, pairs):
            if err:
                failed.append(f"{n}: {err}")
                continue
            old, lost, moved = old
            if lost:
                (errors if IDS_STOP else idnotes).append(f"{n}: {len(lost)} passage IDs of the live page are gone: {', '.join(lost[:6])} (oskit.ids)")
            if moved:
                (errors if IDS_STOP else idnotes).append(f"{n}: {len(moved)} passage IDs stand at another passage now: "
                              + ", ".join(f"{a} (its text is at {b})" for a, b in moved[:4]) + " (oskit.ids map)")
            new = facts[n].text_len()
            if old >= SHRINK_MIN_LIVE and new < SHRINK * old:
                shrunk.append(n)
                errors.append(f"{n}: text {new} characters, live {old} ({new / old:.0%})")
    notes = [f"live sitemap: {len(live)} pages of /{slug}/; built: {len(facts)} HTML pages; compared text: "
             f"{len(pairs) - len(failed)}"]
    notes += [f"could not read the live page {x}" for x in failed] + ["WARNING " + x for x in idnotes]
    return errors, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slug")
    ap.add_argument("pages")
    ap.add_argument("--live", action="store_true", help="compare with the live site (CI)")
    ap.add_argument("--allow-shrink", action="store_true", help="vanished or shorter pages: warn, do not fail")
    ap.add_argument("--strict", default="", help=f"kinds of warnings that are errors: {', '.join(KINDS)}, or all")
    ap.add_argument("--allow", default="", help="pages whose --strict findings stay warnings: part-05.html,part-09.html")
    ap.add_argument("--summary", help="append a Markdown report to this file (CI: $GITHUB_STEP_SUMMARY)")
    ap.add_argument("--max-warnings", type=int, default=30, help="how many warnings to list")
    a = ap.parse_args(argv)
    strict = [k.strip() for k in a.strict.split(",") if k.strip()]
    if set(strict) - {*KINDS, "all"}:
        ap.error(f"--strict: {', '.join(KINDS)}, or all")
    errors, warnings, facts = check_pages(a.slug, a.pages, strict=strict, allow=a.allow.split(","))
    notes = []
    if a.live:
        try:
            live_err, notes = check_live(a.slug, facts)
        except Exception as e:  # noqa: BLE001
            live_err, notes = [], [f"live comparison skipped: {e}"]
        if a.allow_shrink:
            warnings += live_err
        else:
            errors += live_err
    lines = [f"### {a.slug}: check of the built pages", "",
             f"{len(facts)} HTML pages, {len(errors)} errors, {len(warnings)} warnings."]
    lines += [f"- {n}" for n in notes]
    if errors:
        lines += ["", "**Errors**", ""] + [f"- {e}" for e in errors]
    if warnings:
        lines += ["", "Warnings" + (f" (first {a.max_warnings})" if len(warnings) > a.max_warnings else ""), ""]
        lines += [f"- {w}" for w in warnings[:a.max_warnings]]
    report = "\n".join(lines) + "\n"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(report)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
