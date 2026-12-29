"""Check the download files of a reader: every EPUB and every TEI file must be well formed and complete.

  python -m oskit.validate <downloads folder>        (exit code 1 when a file has an error)

Run by the reader's build on GitHub Actions after oskit.export, before the deploy. It needs no other program
(no Java, no network): it is a check of the structure, not a full epubcheck or a TEI schema validation.

An EPUB must have:
  - `mimetype` as the first entry of the zip, not compressed, with the text application/epub+zip;
  - META-INF/container.xml that names a package file, and that file in the zip;
  - in the package: the unique identifier, a title, a language, the dcterms:modified date; each manifest item is a
    file in the zip, with an id of its own; each file of the book is in the manifest; one navigation document;
    each spine item is in the manifest; the cover image, when one is named; each picture of the type that it says;
  - each XHTML page well formed, with no id twice, and each of its links and images inside the book.
A PDF (since kit 0.17.0) must open with PyMuPDF, not be encrypted, and have pages with text; each bookmark must
point to a page. A CSV must be UTF-8 with a BOM, with its header row and the same number of columns in each row.
A TEI file must be well formed, with the root TEI in the TEI namespace, a title in the header, a publication
statement, a source description, a body with content, and no xml:id twice.
"""
import posixpath
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

OPF = "{http://www.idpf.org/2007/opf}"
DC = "{http://purl.org/dc/elements/1.1/}"
CONT = "{urn:oasis:names:tc:opendocument:xmlns:container}"
XH = "{http://www.w3.org/1999/xhtml}"
TEI = "{http://www.tei-c.org/ns/1.0}"
MAGIC = {"image/png": b"\x89PNG", "image/jpeg": b"\xff\xd8\xff", "image/gif": b"GIF8", "image/webp": b"RIFF"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def _parse(data, name, errors):
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        errors.append(f"{name}: not well-formed XML ({e})")
        return None


def _twice(values):
    seen, twice = set(), []
    for v in values:
        if v in seen and v not in twice:
            twice.append(v)
        seen.add(v)
    return twice


def check_epub(path):
    """The errors of an EPUB file, as a list of sentences (empty = no error found)."""
    errors = []
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        return [f"not a zip file ({e})"]
    with z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if not infos or infos[0].filename != "mimetype":
            errors.append("mimetype is not the first entry of the zip")
        elif infos[0].compress_type != zipfile.ZIP_STORED:
            errors.append("mimetype is compressed")
        elif z.read("mimetype") != b"application/epub+zip":
            errors.append("mimetype does not say application/epub+zip")
        for n in _twice(names):
            errors.append(f"{n}: in the zip twice")
        if "META-INF/container.xml" not in names:
            return errors + ["META-INF/container.xml is missing"]
        c = _parse(z.read("META-INF/container.xml"), "META-INF/container.xml", errors)
        rf = c.find(f"{CONT}rootfiles/{CONT}rootfile") if c is not None else None
        opf_name = rf.get("full-path") if rf is not None else None
        if not opf_name or opf_name not in names:
            return errors + [f"the package file {opf_name or '(not named)'} is missing"]
        pkg = _parse(z.read(opf_name), opf_name, errors)
        if pkg is None:
            return errors
        base = posixpath.dirname(opf_name)
        md = pkg.find(f"{OPF}metadata")
        uid = pkg.get("unique-identifier")
        ids = {e.get("id"): (e.text or "").strip() for e in (md.findall(f"{DC}identifier") if md is not None else [])}
        if not uid or not ids.get(uid):
            errors.append("package: the unique identifier is missing or empty")
        for tag in ("title", "language"):
            if md is None or not any((e.text or "").strip() for e in md.findall(f"{DC}{tag}")):
                errors.append(f"package: dc:{tag} is missing or empty")
        if md is None or not any(m.get("property") == "dcterms:modified" and (m.text or "").strip()
                                 for m in md.findall(f"{OPF}meta")):
            errors.append("package: the dcterms:modified date is missing")
        items = pkg.findall(f"{OPF}manifest/{OPF}item")
        for i in _twice([it.get("id") for it in items]):
            errors.append(f"manifest: the id {i} is there twice")
        by_id, files = {}, {}
        for it in items:
            href = posixpath.normpath(posixpath.join(base, unquote(it.get("href") or "")))
            by_id[it.get("id")] = it
            files[href] = it
            if href not in names:
                errors.append(f"manifest: {it.get('href')} is not in the zip")
        for n in names:
            if n != "mimetype" and not n.startswith("META-INF/") and n != opf_name and not n.endswith("/") \
                    and n not in files:
                errors.append(f"{n}: in the zip but not in the manifest")
        for href, it in files.items():  # a picture is what the manifest says it is
            kind = it.get("media-type") or ""
            if kind in MAGIC and href in names and not z.read(href).startswith(MAGIC[kind]):
                errors.append(f"manifest: {it.get('href')} is not {kind}")
        navs = [it for it in items if "nav" in (it.get("properties") or "").split()]
        if len(navs) != 1:
            errors.append(f"manifest: {len(navs)} navigation documents (there must be one)")
        covers = [it for it in items if "cover-image" in (it.get("properties") or "").split()]
        for it in covers:
            if not (it.get("media-type") or "").startswith("image/"):
                errors.append(f"manifest: the cover {it.get('href')} is not an image")
        spine = pkg.findall(f"{OPF}spine/{OPF}itemref")
        if not spine:
            errors.append("spine: empty")
        for ref in spine:
            if ref.get("idref") not in by_id:
                errors.append(f"spine: {ref.get('idref')} is not in the manifest")
        # the pages
        docs, links = {}, []
        for href, it in files.items():
            if it.get("media-type") != "application/xhtml+xml" or href not in names:
                continue
            root = _parse(z.read(href), href, errors)
            if root is None:
                continue
            if root.tag != f"{XH}html":
                errors.append(f"{href}: the root is not html in the XHTML namespace")
            found = [e.get("id") for e in root.iter() if e.get("id")]
            for i in _twice(found):
                errors.append(f"{href}: the id {i} is there twice")
            docs[href] = set(found)
            for e in root.iter():
                for attr in ("href", "src"):
                    v = e.get(attr)
                    if v:
                        links.append((href, v))
        for src, v in links:
            u = urlsplit(v)
            if u.scheme or u.netloc:
                if u.scheme not in ("http", "https", "mailto"):
                    errors.append(f"{src}: link with the scheme {u.scheme}: {v}")
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(src), unquote(u.path))) if u.path else src
            if target not in names:
                errors.append(f"{src}: link to {v}, which is not in the book")
            elif u.fragment and target in docs and unquote(u.fragment) not in docs[target]:
                errors.append(f"{src}: link to {v}, but that page has no such id")
        if navs:
            nav_href = posixpath.normpath(posixpath.join(base, unquote(navs[0].get("href") or "")))
            if nav_href in names:
                nav = _parse(z.read(nav_href), nav_href, [])
                if nav is None or not any(e.get("{http://www.idpf.org/2007/ops}type") == "toc"
                                          for e in nav.iter(f"{XH}nav")):
                    errors.append(f"{nav_href}: no <nav epub:type=\"toc\">")
    return errors


def check_tei(path):
    """The errors of a TEI file, as a list of sentences (empty = no error found)."""
    errors = []
    root = _parse(Path(path).read_bytes(), "file", errors)
    if root is None:
        return errors
    if root.tag != f"{TEI}TEI":
        return [f"the root is {root.tag}, not TEI in the TEI namespace"]
    fd = root.find(f"{TEI}teiHeader/{TEI}fileDesc")
    if fd is None:
        errors.append("teiHeader/fileDesc is missing")
    else:
        t = fd.find(f"{TEI}titleStmt/{TEI}title")
        if t is None or not "".join(t.itertext()).strip():
            errors.append("the title in titleStmt is missing or empty")
        for tag in ("publicationStmt", "sourceDesc"):
            if fd.find(f"{TEI}{tag}") is None:
                errors.append(f"{tag} is missing")
    body = root.find(f"{TEI}text/{TEI}body")
    if body is None:
        errors.append("text/body is missing")
    elif not len(body) or not "".join(body.itertext()).strip():
        errors.append("the body is empty")
    for fig in root.iter(f"{TEI}figure"):
        g = fig.find(f"{TEI}graphic")
        if g is None or not (g.get("url") or "").startswith("https://"):
            errors.append("a figure has no graphic with a full address")
    for i in _twice([e.get(XML_ID) for e in root.iter() if e.get(XML_ID)]):
        errors.append(f"the xml:id {i} is there twice")
    return errors


def check_pdf(path):
    """The errors of a PDF file (since kit 0.17.0): it opens with PyMuPDF, is not encrypted, has a title page, a
    contents page and at least one page of text, the title page has text, and every bookmark points to a page."""
    try:
        import pymupdf
    except ImportError:
        return ["PyMuPDF is not installed (pip install pymupdf): the PDF cannot be checked"]
    try:
        doc = pymupdf.open(path)
    except Exception as e:  # noqa: BLE001 (any failure to open is the error to report)
        return [f"does not open as a PDF ({e})"]
    errors = []
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            errors.append("the PDF is encrypted")
        if doc.page_count < 3:
            errors.append(f"only {doc.page_count} page(s): a title page, the contents and the text need 3 or more")
        elif not doc[0].get_text().strip():
            errors.append("the title page has no text")
        elif not doc[doc.page_count - 1].get_text().strip() and not doc[doc.page_count - 2].get_text().strip():
            errors.append("the last pages have no text")
        for level, title, page in doc.get_toc():
            if not 1 <= page <= doc.page_count:
                errors.append(f"the bookmark {title!r} points to page {page} of {doc.page_count}")
    return errors


def check_csv(path):
    """The errors of a CSV download: UTF-8 with a BOM, the header row, the same number of columns in each row."""
    import csv, io
    data = Path(path).read_bytes()
    if not data.startswith(b"\xef\xbb\xbf"):
        return ["no UTF-8 byte-order mark (Excel would show the letters wrongly)"]
    try:
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error) as e:
        return [f"not a readable UTF-8 CSV ({e})"]
    if not rows or rows[0][:3] != ["part", "unit", rows[0][2]] or "source" not in rows[0] or "english" not in rows[0]:
        return ["the header row is missing or wrong"]
    bad = [i + 1 for i, r in enumerate(rows) if len(r) != len(rows[0])]
    return [f"row {i} has another number of columns than the header" for i in bad[:5]] + (
        ["no rows under the header"] if len(rows) < 2 else [])


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        sys.exit(__doc__)
    folder = Path(argv[0])
    files = sorted(folder.rglob("*.epub")) + sorted(folder.rglob("*.tei.xml"))
    if not files:
        sys.exit(f"validate: no EPUB or TEI file in {folder}")
    files += sorted(folder.glob("*.pdf")) + sorted(folder.glob("*.csv"))
    check = {".epub": check_epub, ".pdf": check_pdf, ".csv": check_csv}
    bad = 0
    for f in files:
        errors = check.get(f.suffix, check_tei)(f)
        if errors:
            bad += 1
            print(f"{f.relative_to(folder).as_posix()}: {len(errors)} error(s)", flush=True)
            for e in errors[:20]:
                print(f"  {e}")
            if len(errors) > 20:
                print(f"  ... and {len(errors) - 20} more")
    n = {s: sum(f.suffix == s for f in files) for s in (".epub", ".pdf", ".csv")}
    print(f"validate: {n['.epub']} EPUB, {len(files) - sum(n.values())} TEI, {n['.pdf']} PDF and {n['.csv']} CSV "
          f"files checked, {bad} with errors")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
