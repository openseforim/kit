"""Crawl the live site: every page of the sitemap, and every file those pages link to on the same site.

    python -m oskit.crawl [https://openseforim.org] [--summary FILE] [--report FILE.json] [--workers 16]

Run weekly by the site repo's workflow (.github/workflows/crawl.yml); it needs the network (not on the laptop).

Errors (exit code 1): a sitemap page that does not answer 200 (after one retry), a sitemap page that redirects, a
page without a <title>, JSON-LD that does not parse, a link or image on the site that answers 4xx or 5xx (after one
retry). Warnings: a canonical link that is not the page's own URL, no meta description, more than one <h1>, a page
with little text, and a page that the site links to (an .html file that answers 200, not a redirect page) but that
the sitemap does not list (a reader published a new page and the sitemap did not follow).
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from oskit import check

USER_AGENT = "oskit-crawl (openseforim.org build kit; weekly link check)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def fetch(url, method="GET", timeout=60):
    """(status, body text or "", Location header). Redirects are not followed. Network errors -> status 0."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    try:
        with _open(req, timeout=timeout) as r:
            body = r.read().decode("utf-8", "replace") if method == "GET" else ""
            return r.status, body, None
    except urllib.error.HTTPError as e:
        return e.code, "", e.headers.get("Location")
    except Exception as e:  # noqa: BLE001
        return 0, str(e), None


def fetch_retry(url, method="GET"):
    s, b, loc = fetch(url, method)
    if s == 0 or s >= 500 or (s == 405 and method == "HEAD"):
        time.sleep(3)
        s, b, loc = fetch(url, "GET" if s == 405 else method)
    return s, b, loc


def _norm(url):
    u = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path or "/", u.query, ""))


def crawl(site, workers=16, get=fetch_retry):
    site = site.rstrip("/")
    host = urllib.parse.urlsplit(site).netloc
    s, sm, _ = get(f"{site}/sitemap.xml")
    if s != 200:
        return [f"sitemap.xml: HTTP {s}"], [], {"pages": 0, "links": 0}
    pages = sorted(set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sm)))
    errors, warnings = [], []
    found = {}   # link target -> a page that links to it

    def one(url):
        st, body, loc = get(url)
        return url, st, body, loc

    with ThreadPoolExecutor(workers) as ex:
        for url, st, body, loc in ex.map(one, pages):
            if st in (301, 302, 303, 307, 308):
                errors.append(f"{url}: in the sitemap, but redirects to {loc}")
                continue
            if st != 200:
                errors.append(f"{url}: HTTP {st}")
                continue
            p = check.parse(body)
            if p.refresh:
                warnings.append(f"{url}: a redirect page (meta refresh) in the sitemap")
                continue
            if not p.title:
                errors.append(f"{url}: no <title>")
            for x in p.ld:
                try:
                    json.loads(x)
                except ValueError:
                    errors.append(f"{url}: JSON-LD does not parse")
            if not p.desc:
                warnings.append(f"{url}: no meta description")
            canon = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', body)
            if canon and _norm(canon.group(1)) != _norm(url):
                warnings.append(f"{url}: canonical is {canon.group(1)}")
            if body.count("<h1") > 1:
                warnings.append(f"{url}: {body.count('<h1')} <h1> elements")
            if p.text_len() < check.MIN_TEXT:
                warnings.append(f"{url}: little text ({p.text_len()} characters)")
            for _, href in p.links:
                t = urllib.parse.urljoin(url, href.strip())
                u = urllib.parse.urlsplit(t)
                if u.scheme in ("http", "https") and u.netloc == host:
                    found.setdefault(_norm(t), url)
    done = {_norm(u) for u in pages}
    done |= {u + "index.html" for u in done if u.endswith("/")}
    targets = sorted(t for t in found if t not in done)

    def is_page(t):
        path = urllib.parse.urlsplit(t).path
        return (path.endswith(".html") or path.endswith("/")) and not path.endswith("/404.html")

    def head(t):
        st, _, loc = get(t, "HEAD")
        if st in (301, 302, 307, 308) and loc:     # GitHub Pages: /dir -> /dir/
            st, _, _ = get(urllib.parse.urljoin(t, loc), "HEAD")
        unlisted = False
        if st == 200 and is_page(t):  # a page of the site that the sitemap does not have?
            s2, body, _ = get(t)
            unlisted = s2 == 200 and not check.parse(body).refresh and not re.search(
                r'(?i)<meta\s+name="robots"\s+content="[^"]*noindex', body)
        return t, st, unlisted

    with ThreadPoolExecutor(workers) as ex:
        for t, st, unlisted in ex.map(head, targets):
            if st >= 400 or st == 0:
                errors.append(f"{t}: HTTP {st} (linked from {found[t]})")
            elif unlisted:
                warnings.append(f"{t}: a page of the site that the sitemap does not list (linked from {found[t]})")
    return errors, warnings, {"pages": len(pages), "links": len(targets)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("site", nargs="?", default="https://openseforim.org")
    ap.add_argument("--summary", help="append a Markdown report to this file (CI: $GITHUB_STEP_SUMMARY)")
    ap.add_argument("--report", help="write the full lists as JSON")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--max-lines", type=int, default=60)
    a = ap.parse_args(argv)
    t0 = time.time()
    errors, warnings, n = crawl(a.site, a.workers)
    m = a.max_lines
    lines = [f"### Crawl of {a.site}", "",
             f"{n['pages']} sitemap pages and {n['links']} other linked files on the site, in "
             f"{time.time() - t0:.0f} s: {len(errors)} errors, {len(warnings)} warnings."]
    if errors:
        lines += ["", "**Errors**" + (f" (first {m})" if len(errors) > m else ""), ""] + [f"- {e}" for e in errors[:m]]
    if warnings:
        lines += ["", "Warnings" + (f" (first {m})" if len(warnings) > m else ""), ""] + [f"- {w}" for w in warnings[:m]]
    report = "\n".join(lines) + "\n"
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(report)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as fh:
            json.dump({"site": a.site, "counts": n, "errors": errors, "warnings": warnings}, fh, indent=1,
                      ensure_ascii=False)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
