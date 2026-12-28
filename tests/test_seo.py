"""Tests of what the kit does for search engines: page titles, JSON-LD, lastmod.json, the crawl's sitemap warning."""
import io
import json
import re
import tempfile
import unittest
import urllib.error
from pathlib import Path

from oskit import crawl, lastmod, postbuild

WORK = {"slug": "test-work", "title": "Naḥman Krochmal, *Moreh Nevukhei ha-Zeman*", "title_he": "מורה נבוכי הזמן",
        "author": "Naḥman Krochmal (1785–1840)", "kind": "translation", "repo": "https://github.com/openseforim/x",
        "summary": "A summary of the work."}
TEXT = "<p class=\"en\">" + "Some English text of the page. " * 10 + "</p>"


def page(title, h1, body=TEXT):
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>{title}</title>\n</head>\n'
            f'<body>\n<h1>{h1}</h1>\n{body}\n</body>\n</html>\n')


class TitleTest(unittest.TestCase):
    def build(self, titles):
        d = Path(self.tmp.name)
        (d / "work.json").write_text(json.dumps(WORK), encoding="utf-8")
        (d / "index.html").write_text(page("x", "Moreh"), encoding="utf-8")
        for i, t in enumerate(titles, 1):
            (d / f"part-{i:02d}.html").write_text(page(t + " — Krochmal, Moreh Nevukhei ha-Zeman", t), encoding="utf-8")
        postbuild.run("test-work", d)
        return [postbuild.TITLE_TAG.search((d / f"part-{i:02d}.html").read_text(encoding="utf-8")).group(1)
                for i in range(1, len(titles) + 1)], (d / "index.html").read_text(encoding="utf-8")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_closing_number_stays(self):
        got, _ = self.build([f"Gate 11: The inquiry of the fathers into the faith and its roots ({n})" for n in (1, 2, 3)]
                            + ["Letters from the East and the treatise of Sasportas against them (part 1)"])
        self.assertNotIn("(part 1)", got.pop())  # a title that is unique after the cut does not spend room on the mark
        self.assertEqual(len(set(got)), 3, got)
        for n, t in zip((1, 2, 3), got):
            self.assertIn(f"… ({n}) — Krochmal", t)
            self.assertLessEqual(len(t), 70)
        # a second pass gives the same titles
        postbuild.run("test-work", Path(self.tmp.name))
        again = [postbuild.TITLE_TAG.search(p.read_text(encoding="utf-8")).group(1)
                 for p in sorted(Path(self.tmp.name).glob("part-*.html"))]
        self.assertEqual(got, again[:3])

    def test_markdown_copy(self):
        d = Path(self.tmp.name)
        (d / "downloads" / "chapters").mkdir(parents=True)
        (d / "downloads" / "x.txt").write_text("x", encoding="utf-8")
        (d / "downloads" / "chapters" / "part-01.txt").write_text("x", encoding="utf-8")
        _, home = self.build(["A chapter", "A page that is no chapter"])
        link = '<link rel="alternate" type="text/markdown" href="https://openseforim.org/data/test-work/{}.md">'
        self.assertIn(link.format("index"), home)
        self.assertEqual((d / "part-01.html").read_text(encoding="utf-8").count(link.format("part-01")), 1)
        self.assertNotIn("text/markdown", (d / "part-02.html").read_text(encoding="utf-8"))

    def test_same_short_title_gets_the_full_one(self):
        long = "Chapter 6 (part 4, installment {}): Tisha b’Av and the mourning for Jerusalem in our days"
        got, _ = self.build([long.format(1), long.format(2), "A short title"])
        self.assertEqual(len(set(got)), 3, got)
        self.assertIn("installment 1): Tisha", got[0])
        self.assertIn("installment 2): Tisha", got[1])

    def test_search_titles(self):
        weiss = "Dor Dor ve-Dorshav: Weiss's History of the Oral Law in English"
        self.assertEqual(postbuild.home_title(dict(WORK, slug="weiss")), weiss)
        self.assertEqual(postbuild.home_title(dict(WORK, slug="weiss", page_title="Own")), "Own")
        self.assertIn("English translation", postbuild.home_title(dict(WORK, slug="new-work")))
        chosen = json.loads(postbuild.resources.files("oskit").joinpath("data/search-titles.json").read_text(encoding="utf-8"))
        self.assertEqual(len(set(chosen.values())), len(chosen))
        self.assertLessEqual(max(map(len, chosen.values())), 70)

    def test_wikidata_identities(self):
        def data(tag):
            return json.loads(tag.split(">", 1)[1].split("</script>")[0])

        site = data(postbuild.site_jsonld())
        self.assertIn("https://www.wikidata.org/wiki/Q143168280", site["publisher"]["sameAs"])
        for slug, (work_links, author_links) in postbuild.wikidata.IDENTITIES.items():
            with self.subTest(slug=slug):
                work = dict(WORK, slug=slug, doi="10.1234/example")
                if slug == "barhebraeus":
                    work["kind"] = "source"
                book = data(postbuild.jsonld(work, postbuild.SITE + "/" + slug + "/"))
                self.assertEqual(book["publisher"], site["publisher"])
                self.assertEqual(book["sameAs"], [WORK["repo"], "https://doi.org/10.1234/example", *work_links])
                author = book["author"]
                if slug == "mishnat-eretz-yisrael":
                    self.assertEqual(len(author), 3)
                    self.assertNotIn("sameAs", author[1])
                    chapter = data(postbuild.chapter_jsonld(work, slug, "u", "n"))
                    self.assertEqual([p["name"] for p in chapter["author"]], [p["name"] for p in author])
                    author = author[0]
                self.assertEqual(author["sameAs"], author_links)
                if work["kind"] == "translation":
                    self.assertEqual(book["translationOfWork"]["sameAs"], work_links)
        self.assertNotIn("glikl", postbuild.wikidata.IDENTITIES)

    def test_jsonld_and_tags(self):
        _, home = self.build(["One"])
        ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S)]
        book = next(x for x in ld if x["@type"] == "Book")
        self.assertEqual(book["name"], "Moreh Nevukhei ha-Zeman")
        self.assertEqual(book["author"]["name"], "Naḥman Krochmal")
        self.assertEqual(book["sameAs"], WORK["repo"])
        self.assertTrue(book["image"].endswith("/assets/og.png"))
        self.assertIn('property="og:locale" content="en_US"', home)


class OwnDownloadsTest(unittest.TestCase):
    """A reader whose build made <pages>/downloads: the footer links and the pager use those files."""

    def test_links_and_pager(self):
        row = '<div class="row"><p class="he" lang="he">אבג</p><p class="en">' + "English text. " * 8 + "</p></div>"
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "work.json").write_text(json.dumps(WORK), encoding="utf-8")
            (d / "index.html").write_text(page("x", "Moreh", '<a href="part-01.html">1</a> <a href="part-02.html">2</a>'),
                                          encoding="utf-8")
            for n in (1, 2):
                (d / f"part-0{n}.html").write_text(page(f"Part {n} — Moreh", f"Part {n}", row), encoding="utf-8")
            postbuild.run("test-work", d)          # as in the reader's build: no download files yet
            self.assertNotIn("os-pager", (d / "part-01.html").read_text(encoding="utf-8"))
            (d / "downloads" / "chapters").mkdir(parents=True)
            (d / "downloads" / "moreh.txt").write_text("x", encoding="utf-8")
            for n in (1, 2):
                (d / "downloads" / "chapters" / f"part-0{n}.txt").write_text("x", encoding="utf-8")
                (d / "downloads" / "chapters" / f"part-0{n}.tei.xml").write_text("<x/>", encoding="utf-8")
            postbuild.run("test-work", d)          # the second pass, after oskit.export
            one = (d / "part-01.html").read_text(encoding="utf-8")
            self.assertIn('href="/test-work/downloads/moreh.txt"', one)
            self.assertIn('href="/test-work/downloads/chapters/part-01.txt" download rel="nofollow"', one)
            self.assertIn('<link rel="next" href="part-02.html">', one)
            self.assertIn("os-pager", one)
            self.assertNotIn('"/downloads/test-work', one)


class LastmodTest(unittest.TestCase):
    def test_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "index.html").write_text(page("Home", "Home"), encoding="utf-8")
            (d / "part-01.html").write_text(page("One", "One"), encoding="utf-8")
            (d / "part-02.html").write_text(page("Two", "Two"), encoding="utf-8")
            (d / "404.html").write_text(page("Not found", "Not found"), encoding="utf-8")
            (d / "old.html").write_text('<html><head><meta http-equiv="refresh" content="0; url=part-01.html">'
                                        '</head><body></body></html>', encoding="utf-8")
            h = lastmod.sitemap_pages(d)
            self.assertEqual(sorted(h), ["", "part-01.html", "part-02.html"])
            # the footer of the kit and the <head> are not part of the hash
            t = (d / "part-01.html").read_text(encoding="utf-8")
            t2 = t.replace("<title>One</title>", "<title>Other</title>").replace(
                "</body>", "<!--os:foot-->\n<footer>Gates 1–14 of 17</footer>\n<!--/os:foot-->\n</body>")
            self.assertEqual(lastmod.page_hash(t), lastmod.page_hash(t2))
            self.assertNotEqual(lastmod.page_hash(t), lastmod.page_hash(t.replace("Some English", "Other English")))

            S = "https://example.org"

            def first(url):  # no lastmod.json yet: the sitemap's dates
                if url.endswith("lastmod.json"):
                    raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO())
                return (f"<url><loc>{S}/w/</loc><lastmod>2026-12-01</lastmod></url>"
                        f"<url><loc>{S}/w/part-01.html</loc><lastmod>2026-12-02</lastmod></url>")
            data, kept, was_first = lastmod.dates("w", h, fetch=first, site=S, today="2026-12-18")
            self.assertTrue(was_first)
            self.assertEqual({k: v["d"] for k, v in data["pages"].items()},
                             {"": "2026-12-01", "part-01.html": "2026-12-02", "part-02.html": "2026-12-18"})

            def later(url):  # the file of the last deploy: part 1 changed since
                old = json.loads(json.dumps(data))
                old["pages"]["part-01.html"]["h"] = "another"
                return json.dumps(old)
            data2, kept, was_first = lastmod.dates("w", h, fetch=later, site=S, today="2026-12-25")
            self.assertFalse(was_first)
            self.assertEqual(kept, 2)
            self.assertEqual({k: v["d"] for k, v in data2["pages"].items()},
                             {"": "2026-12-01", "part-01.html": "2026-12-25", "part-02.html": "2026-12-18"})

            def down(url):
                raise urllib.error.URLError("no network")
            with self.assertRaises(urllib.error.URLError):
                lastmod.dates("w", h, fetch=down, site=S)


class CrawlSitemapTest(unittest.TestCase):
    def test_page_not_in_the_sitemap(self):
        S = "https://example.org"
        ok = lambda u, body="": (f'<html><head><title>T</title><meta name="description" content="d">'  # noqa: E731
                                 f'<link rel="canonical" href="{u}"></head><body><p>{"Text. " * 60}</p>{body}</body></html>')
        site = {
            f"{S}/sitemap.xml": f"<loc>{S}/w/</loc><loc>{S}/w/part-01.html</loc>",
            f"{S}/w/": ok(f"{S}/w/", '<a href="part-01.html">1</a><a href="part-02.html">2</a><a href="index.html">c</a>'
                                     '<a href="old.html">o</a><a href="/downloads/w/w.txt">t</a>'),
            f"{S}/w/part-01.html": ok(f"{S}/w/part-01.html"),
            f"{S}/w/part-02.html": ok(f"{S}/w/part-02.html"),
            f"{S}/w/index.html": ok(f"{S}/w/"),
            f"{S}/w/old.html": '<html><head><title>Moved</title><meta http-equiv="refresh" content="0; url=part-01.html"></head></html>',
            f"{S}/downloads/w/w.txt": "text",
        }

        def get(url, method="GET"):
            return (200, site[url], None) if url in site else (404, "", None)
        errors, warnings, _ = crawl.crawl(S, workers=2, get=get)
        self.assertEqual(errors, [])
        unlisted = [w for w in warnings if "sitemap does not list" in w]
        self.assertEqual(len(unlisted), 1, warnings)
        self.assertIn("part-02.html", unlisted[0])


class SourceLangTest(unittest.TestCase):
    def test_codes_and_names(self):
        sl = postbuild.source_langs
        self.assertEqual(sl({"kind": "translation"}), ["he"])
        self.assertEqual(sl({"kind": "translation", "source_lang": "Hebrew and Aramaic"}), ["he", "arc"])
        self.assertEqual(sl({"kind": "translation", "source_lang": "Judeo-Arabic and Aramaic"}), ["jrb", "arc"])
        self.assertEqual(sl({"kind": "translation", "source_lang": "de"}), ["de"])
        self.assertEqual(sl({"kind": "source", "source_lang": "syr"}), ["syc"])
        self.assertEqual(sl({"kind": "translation", "source_lang": "yi"}), ["yi"])
        self.assertEqual(sl({"kind": "catalogue"}), [])
        self.assertEqual([postbuild.ISO3[c] for c in ("he", "de", "la", "arc", "ar", "jrb", "yi", "syc")],
                         ["heb", "deu", "lat", "arc", "ara", "jrb", "yid", "syc"])



class StructuredData(unittest.TestCase):
    """The data for search engines (0.27.0): breadcrumb on the home page, Chapter on a page of the text, hidden h2."""

    def ld(self, f):
        return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', f.read_text(encoding="utf-8"))]

    def test_home_and_chapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "work.json").write_text(json.dumps(WORK), encoding="utf-8")
            nav = '<nav class="os-toc" aria-label="Contents">\n<h3>Book One</h3><ol><li><a href="part-01.html">One</a></li></ol></nav>'
            (d / "index.html").write_text(page("x", "Moreh").replace("</body>", nav + "</body>"), encoding="utf-8")
            (d / "part-01.html").write_text(page("Gate 1", "Gate 1"), encoding="utf-8")
            (d / "notes.html").write_text(page("Background", "Background"), encoding="utf-8")
            (d / "downloads" / "chapters").mkdir(parents=True)
            (d / "downloads" / "x.txt").write_text("x", encoding="utf-8")
            (d / "downloads" / "chapters" / "part-01.txt").write_text("x", encoding="utf-8")
            postbuild.run("test-work", d)
            first = (d / "index.html").read_text(encoding="utf-8")
            postbuild.run("test-work", d)
            self.assertEqual(first, (d / "index.html").read_text(encoding="utf-8"))  # a second pass changes nothing
            self.assertEqual([x["@type"] for x in self.ld(d / "index.html")], ["Book", "BreadcrumbList"])
            self.assertEqual(first.count('<h2 class="vh">Contents</h2>'), 1)
            crumb, ch = self.ld(d / "part-01.html")
            self.assertEqual((crumb["@type"], ch["@type"], ch["name"]), ("BreadcrumbList", "Chapter", "Gate 1"))
            self.assertEqual(ch["isPartOf"]["url"], "https://openseforim.org/test-work/")
            self.assertEqual([x["@type"] for x in self.ld(d / "notes.html")], ["BreadcrumbList"])

    def test_no_second_h2(self):
        body = '<h1>x</h1><h2>Contents</h2><nav class="os-toc"><h3>a</h3></nav>'
        self.assertEqual(postbuild.contents_heading(body), body)
        body = '<h1>x</h1><nav class="os-toc"><ol></ol></nav>'
        self.assertEqual(postbuild.contents_heading(body), body)

    def test_search_descriptions_fit(self):
        t = json.loads((Path(postbuild.__file__).parent / "data" / "descriptions.json").read_text(encoding="utf-8"))
        self.assertEqual([k for k, v in t.items() if len(v) > 160], [])


class Stage2Test(unittest.TestCase):
    """Kit 0.33.0: the true language, the main landmark, the error page."""

    def test_true_langs(self):
        from oskit import postbuild as pb
        row = '<p class="he" lang="he" dir="rtl">%s</p>'
        out = pb.true_langs(row % "דען דער גרושי גאט" + row % 'einzelweise <span class="fnpage">(p. 6)</span>', {"source_lang": "yi"})
        self.assertIn('<p class="he" lang="yi" dir="rtl">דען', out)
        self.assertIn('<p class="he" lang="de" dir="ltr">einzelweise', out)
        self.assertEqual(pb.true_langs(out, {"source_lang": "yi"}), out)
        self.assertEqual(pb.true_langs(row % "שלום", {"source_lang": "Hebrew"}), row % "שלום")
        self.assertEqual(pb.true_langs('<div class="cell de">German (Löw)</div>', {"source_lang": "de"}), '<div class="cell de">German (Löw)</div>')
        self.assertEqual(pb.true_langs('<div class="cell de" id="a">x</div><div class="cell de" lang="de">y</div>', {"source_lang": "la"}),
                         '<div class="cell de" lang="la" id="a">x</div><div class="cell de" lang="de">y</div>')

    def test_main_landmark(self):
        from oskit import postbuild as pb
        self.assertEqual(pb.main_landmark("<article><p>x</p></article>"), '<article role="main"><p>x</p></article>')
        self.assertEqual(pb.main_landmark('<div class="wrap home1">x</div>'), '<div role="main" class="wrap home1">x</div>')
        for same in ("<main><article>x</article></main>", "<article>a</article><article>b</article>", '<article role="main">x</article>'):
            self.assertEqual(pb.main_landmark(same), same)

    def test_error_page(self):
        import tempfile
        from pathlib import Path
        from oskit import postbuild as pb
        with tempfile.TemporaryDirectory() as d:
            pb.error_page(Path(d), "glikl", {"title": "Glikl, *Zikhroynes*"})
            page = (Path(d) / "404.html").read_text(encoding="utf-8")
        self.assertIn('href="/glikl/"', page)
        self.assertIn("<i>Zikhroynes</i>", page)
        self.assertIn("noindex", page)


if __name__ == "__main__":
    unittest.main()
