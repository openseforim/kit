"""Test of oskit.crawl against a fake site (no network)."""
import unittest

from oskit import crawl

S = "https://example.org"
TEXT = "<p>" + "Some text. " * 40 + "</p>"


def page(url, body="", title="T"):
    return (f'<html><head><title>{title}</title><meta name="description" content="d">'
            f'<link rel="canonical" href="{url}"></head><body>{TEXT}{body}</body></html>')


SITE = {
    f"{S}/sitemap.xml": (200, f"<loc>{S}/</loc><loc>{S}/a/</loc><loc>{S}/old.html</loc><loc>{S}/gone.html</loc>"),
    f"{S}/": (200, page(f"{S}/", '<a href="/a/">a</a><img src="/a/scan.png" alt=""><a href="/missing.pdf">m</a>'
                                 '<a href="https://other.org/x">x</a>')),
    f"{S}/a/": (200, page(f"{S}/a/", '<a href="../a">a</a><a href="#top">t</a>', title="")),
    f"{S}/a": (301, ""),
    f"{S}/old.html": (301, ""),
    f"{S}/gone.html": (404, ""),
    f"{S}/a/scan.png": (200, ""),
}


def fake_get(url, method="GET"):
    s, body = SITE.get(url, (404, ""))
    return s, body, (f"{S}/a/" if url == f"{S}/a" else f"{S}/new.html" if s == 301 else None)


class CrawlTest(unittest.TestCase):
    def test_fake_site(self):
        errors, warnings, n = crawl.crawl(S, workers=2, get=fake_get)
        text = "\n".join(errors)
        self.assertIn("old.html: in the sitemap, but redirects", text)
        self.assertIn("gone.html: HTTP 404", text)
        self.assertIn("missing.pdf: HTTP 404", text)
        self.assertIn("/a/: no <title>", text)
        self.assertNotIn("scan.png", text)
        self.assertNotIn("other.org", text)
        self.assertNotIn(f"{S}/a: HTTP", text)       # /a -> /a/ redirect is followed for links
        self.assertEqual(len(errors), 4, errors)
        self.assertEqual(n["pages"], 4)


if __name__ == "__main__":
    unittest.main()
