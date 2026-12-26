"""Small tools for a batch of parts made by several agents at the same time: join their page files, check a part
before it goes to the reviewer, cut a piece of a page image.

    py -3.13 -I -m oskit.pagework join  <reader> <fragments folder> [--write] [--replace]
    py -3.13 -I -m oskit.pagework check <reader> NN [NN ...]
    py -3.13 -I -m oskit.pagework cut   <image> <left> <top> <right> <bottom> <out.png> [--zoom 2] [--width 1500]
    py -3.13 -I -m oskit.pagework view  <out folder> <image or file.pdf#page> ... [--y 40-43 --x 20-60 --zoom 5]

join   Two parts often share a page, and each agent writes only its own lines, in a fragment pNNN.<part>.txt. The
       fragments of one page are joined in the order of the parts, with a blank line between them, into
       data/he/pNNN.txt. Notes after a line '---' go to the foot of the page and are numbered again over the page;
       note lines before the first 'N)' (a note that runs on from the page before) stay first. A first line '@ N' of
       a fragment, or of the page file that is there, is kept. Without --write it only shows what it would do. A page
       file that has text already is not changed unless --replace is given: a reviewer may have corrected it.
       When data/he_raw/pNNN.txt is there, the word counts are printed side by side (a lost line shows there).
check  For a reader whose scripts/build_site.py has PARTS and parse_pages (the readers of oskit.prose and those on
       oskit.seg): the number of source units and English blocks, footnotes and their English, the notes files, and
       that each lettered translator's note (part-NN.tn.json) has its words exactly one time in its row, with no
       *italic* marks in them. Then the rules of oskit.lint for the part. Exit status 1 when a count or an anchor is
       wrong; a finding of the lint is only a warning.
cut    The place is in percent of the page (as in the readers' crop.py): '50 0 100 27' is the top right quarter. For
       a two-column zone cut each column by itself. Needs Pillow.
view   To read a scan: each page in 4 strips that overlap a little, or with --y (more than one is possible) and --x only
       these lines, enlarged. Percent of the page without its empty margins (of the whole page for a PDF). Prints the paths of
       the pictures. A page of a PDF, counted from 1, is written book.pdf#113 (needs PyMuPDF).
"""
import argparse
import importlib
import json
import re
import sys
from pathlib import Path

from . import lint, oslib

NOTE = re.compile(r"^\s*(\d{1,2})\)")
CALL = re.compile(r"(?<!\d)(\d{1,2})\)")
FRAGMENT = re.compile(r"(p\d{3})\.(\d+)\.txt$")


# --- join ----------------------------------------------------------------------------------------------------------
def _trim(lines):
    lines = list(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return [l.rstrip() for l in lines]


def join_page(texts, label=None):
    """The text of one page from its fragments (in order); `label` is the '@ N' line, if there is one."""
    bodies, notes, shift, blank_top = [], [], 0, False
    for i, text in enumerate(texts):
        lines = text.lstrip("\ufeff").splitlines()
        if lines and lines[0].startswith("@"):
            label = label or lines[0].rstrip()
            lines = lines[1:]
        if i == 0:
            blank_top = bool(lines) and not lines[0].strip()
        cut = next((k for k, l in enumerate(lines) if l.strip() == "---"), len(lines))
        body, foot = _trim(lines[:cut]), _trim(lines[cut + 1:])
        own = {int(m[1]) for m in map(NOTE.match, foot) if m}
        if shift:
            # only a number that is a note of this fragment is a call: "(12)" or "כ"ח 5)" stays as it is
            body = [CALL.sub(lambda m: f"{int(m[1]) + shift})" if int(m[1]) in own else m[0], l) for l in body]
            foot = [NOTE.sub(lambda m: f"{int(m[1]) + shift})", l) for l in foot]
        shift += len(own)
        bodies.append(body)
        notes += foot
    out = [label] if label else []
    if blank_top:
        out.append("")
    for i, body in enumerate(bodies):
        out += ([""] if i else []) + body
    if notes:
        out += ["---"] + notes
    return "\n".join(out) + "\n"


def join(root, folder, write=False, replace=False):
    """Join every page of the folder. Returns the pages that were left alone because they have text already."""
    pages = {}
    for f in Path(folder).glob("p*.txt"):
        m = FRAGMENT.match(f.name)
        if m:
            pages.setdefault(m[1], []).append((int(m[2]), f))
    kept = []
    for stem, frags in sorted(pages.items()):
        frags.sort()
        target = Path(root) / "data" / "he" / f"{stem}.txt"
        old = target.read_text(encoding="utf-8") if target.exists() else ""
        first = old.split("\n", 1)[0]
        text = join_page([f.read_text(encoding="utf-8") for _, f in frags],
                         first.rstrip() if first.startswith("@") else None)
        raw = Path(root) / "data" / "he_raw" / f"{stem}.txt"
        note = f", OCR draft {len(raw.read_text(encoding='utf-8').split())}" if raw.exists() else ""
        has_text = bool(old.split("\n", 1)[1].strip()) if first.startswith("@") and "\n" in old else bool(old.strip())
        if old == text:
            state = "no change"
        elif has_text and not replace:
            state = "NOT WRITTEN: the page file has other text (--replace to overwrite)"
            kept.append(stem)
        elif write:
            target.write_text(text, encoding="utf-8", newline="\n")
            state = "written"
        else:
            state = "would be written (--write)"
        print(f"{stem}: parts {', '.join(str(n) for n, _ in frags)}; {len(text.split())} words{note}; {state}")
    return kept


# --- check ---------------------------------------------------------------------------------------------------------
def anchor_faults(tn, blocks):
    """Faults of the lettered notes: {letter: {"row": n, "after": words}} against the English blocks (row 1 first)."""
    out = []
    for k, v in tn.items():
        row, after = v.get("row"), v.get("after", "")
        if not isinstance(row, int) or not 1 <= row <= len(blocks):
            out.append(f"note {k}: there is no row {row}")
        elif not after or ("*" in after and "[" not in after):  # with a bracket the build formats the words too
            out.append(f"note {k}: 'after' is empty or has an italic mark (*): {after!r}")
        else:
            n = blocks[row - 1].count(after)  # words that run into an *italic* title do not match, as in the build
            if n != 1:
                out.append(f"note {k}: {after!r} stands {n} times in row {row}")
    return out


def check_part(root, B, num):
    """The faults of one part (a list of texts); prints the counts."""
    root, faults = Path(root), []
    en_dir = root / "data" / "en"
    try:
        units, foot = B.parse_pages(B.PARTS[num][2])
    except FileNotFoundError as ex:
        return [f"page file missing: {ex.filename}"]
    en_file = en_dir / f"part-{num:02d}.en.txt"
    if not en_file.exists():
        return [f"{en_file.name} is missing"]
    en = oslib.read_blocks(en_file)
    fn_file = en_dir / f"part-{num:02d}.fn.en.txt"
    fn = oslib.read_blocks(fn_file) if fn_file.exists() else []
    print(f"part {num}: {len(units)} source units, {len(en)} English blocks; {len(foot)} footnotes, {len(fn)} in English")
    if len(units) != len(en):
        faults.append(f"{len(units)} source units but {len(en)} English blocks")
        for i in range(max(len(units), len(en))):
            h = re.sub(r"\{page:[^}]*\}\s*", "", units[i][1])[:40] if i < len(units) else "-"
            print(f"   {i + 1:3} {h}  |  {en[i][:50] if i < len(en) else '-'}")
    if len(foot) != len(fn):
        faults.append(f"{len(foot)} footnotes but {len(fn)} in English")
    for name, use in (("notes", None), ("tn", en)):
        f = en_dir / f"part-{num:02d}.{name}.json"
        if not f.exists():
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as ex:
            faults.append(f"{f.name} cannot be read: {ex}")
            continue
        if use is not None:
            faults += anchor_faults(data, use)
    return faults


def check(root, nums):
    root = Path(root).resolve()
    sys.path.insert(0, str(root / "scripts"))
    B = importlib.import_module("build_site")
    B = getattr(B, "B", B)
    if not hasattr(B, "parse_pages") or not hasattr(B, "PARTS"):
        sys.exit("this reader's build_site.py has no PARTS and parse_pages")
    bad = 0
    for num in nums:
        if num not in B.PARTS:
            sys.exit(f"part {num} is not in PARTS (scripts/config.py)")
        faults = check_part(root, B, num)
        bad += len(faults)
        for x in faults:
            print(f"   FAULT {x}")
        for x in lint.lint(root, part=num):
            print(f"   look  {x}")
    print("no faults" if not bad else f"{bad} fault(s)")
    return bad


# --- cut -----------------------------------------------------------------------------------------------------------
def cut(image, box, out, zoom=None, width=None):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    l, t, r, b = box
    if not (0 <= l < r <= 100 and 0 <= t < b <= 100):
        sys.exit("the place is in percent: left < right, top < bottom, each from 0 to 100")
    im = Image.open(image).convert("L")
    w, h = im.size
    c = im.crop((round(l * w / 100), round(t * h / 100), round(r * w / 100), round(b * h / 100)))
    if width or zoom:
        k = width / c.width if width else zoom
        c = c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), Image.LANCZOS)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    c.save(out)
    print(out, c.size)
    return c.size


# --- view ----------------------------------------------------------------------------------------------------------
def text_block(im):
    """The page without its empty margins; the dark edges of the scan do not count."""
    import numpy as np
    a = np.asarray(im) < 140
    h, w = a.shape
    a = a.copy()
    a[:, :int(w * .06)] = a[:, int(w * .94):] = False
    rows = np.where((a.sum(axis=1) > 6) & (a.sum(axis=1) < w * .6))[0]
    cols = np.where(a[int(h * .05):int(h * .95)].sum(axis=0) > 12)[0]
    if len(rows) < 50 or len(cols) < 50:
        return im
    return im.crop((max(0, cols[0] - 25), max(0, rows[0] - 20), min(w, cols[-1] + 25), min(h, rows[-1] + 20)))


def view(out, pages, ys=None, x=(0, 100), zoom=None):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    out, made = Path(out), []
    out.mkdir(parents=True, exist_ok=True)
    for page in pages:
        name, _, number = str(page).rpartition("#")
        if name.lower().endswith(".pdf") and number.isdigit():
            from . import scans
            pdf = scans.Pdf(name)
            if not 1 <= int(number) <= len(pdf):
                sys.exit(f"{name} has {len(pdf)} pages")
            im, stem = pdf.open(int(number)), f"{Path(name).stem}_{number}"
        else:
            im, stem = text_block(Image.open(page).convert("L")), Path(page).stem
        w, h = im.size
        for k, (lo, hi) in enumerate(ys or [(max(0, 25 * k - 1), min(100, 25 * k + 26)) for k in range(4)], 1):
            c = im.crop((int(x[0] * w / 100), int(lo * h / 100), int(x[1] * w / 100), int(hi * h / 100)))
            z = min(zoom or (2 if ys else 1.25), 2400 / c.width)
            f = out / (f"{stem}_y{lo:g}-{hi:g}_x{x[0]:g}-{x[1]:g}.png" if ys else f"{stem}_{k}.png")
            c.resize((max(1, round(c.width * z)), max(1, round(c.height * z))), Image.LANCZOS).save(f)
            print(f)
            made.append(f)
    return made


def _span(s):
    a, b = map(float, s.split("-"))
    if not 0 <= a < b <= 100:
        raise ValueError(s)
    return a, b


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m oskit.pagework", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("join", help="join the page fragments of several agents")
    j.add_argument("reader")
    j.add_argument("folder")
    j.add_argument("--write", action="store_true")
    j.add_argument("--replace", action="store_true", help="also overwrite a page file that has text")
    c = sub.add_parser("check", help="check the counts and the notes of a part")
    c.add_argument("reader")
    c.add_argument("parts", nargs="+", type=int)
    k = sub.add_parser("cut", help="cut a piece of a page image (percent of the page)")
    k.add_argument("image")
    k.add_argument("box", nargs=4, type=float, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    k.add_argument("out")
    k.add_argument("--zoom", type=float)
    k.add_argument("--width", type=int)
    v = sub.add_parser("view", help="a page of a scan or a PDF in strips, or some lines of it enlarged")
    v.add_argument("out")
    v.add_argument("pages", nargs="+", metavar="IMAGE|PDF#PAGE")
    v.add_argument("--y", action="append", type=_span, metavar="A-B")
    v.add_argument("--x", type=_span, default=(0, 100), metavar="A-B")
    v.add_argument("--zoom", type=float)
    a = ap.parse_args(argv)
    if a.cmd == "view":
        view(a.out, a.pages, a.y, a.x, a.zoom)
        return 0
    if a.cmd == "join":
        return 1 if join(a.reader, a.folder, a.write, a.replace) else 0
    if a.cmd == "check":
        return 1 if check(a.reader, a.parts) else 0
    cut(a.image, a.box, a.out, a.zoom, a.width)
    return 0


if __name__ == "__main__":
    sys.exit(main())
