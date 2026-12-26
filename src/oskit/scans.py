"""Page scans for the site: grey, without the black frame and the shadow of the gutter, straight, cropped to the print, 900 pixels
wide (made for Löw's *Flora*; the picture steps are the same, the source is now any folder, zip or PDF).

    py -3.13 -m oskit.scans SOURCE OUT [--pages 1-20,31] [--offset 14] [--name "p{page:03}.jpg"] [--foot 4.2] [--force]
    py -3.13 -m oskit.scans SOURCE --count

SOURCE  a folder of images, a zip of images (archive.org's ..._jp2.zip), or a PDF. Its images are counted from 1, in the order
        of their names (2 before 10); printed page p is image p + offset. --map pages.json gives the images of pages that do not
        follow the count: {"XII": 9, "45": 61}.
OUT     the folder of the finished pages (docs/scans). A page that is there is left alone, so a run that stopped goes on where it
        was; --force makes it again. A page that fails is reported, the others go on, and the exit status is 1.
--foot  the part of the height, in percent, that is cut from the foot of each image: the banner of a library (4.2 for the
        images of the Frankfurt library). Default 0.
--no-gutter   leave narrow columns beside the text alone (a table of contents: its page numbers are such a column).

Look at the first pages before you run a whole book. A source on the web is an adapter in the reader: Urls({page: address}, cache
folder, fetch), with the reader's own fetch function, and make(...). Needs numpy, scipy and Pillow; a PDF needs PyMuPDF:
pip install "oskit[scans]".
"""
import argparse
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

WIDTH, QUALITY = 900, 74
WHITE = 252             # the paper that is put in place of what is taken out
INK = 185               # a pixel darker than this is ink, on paper of at least PAPER
PAPER = 245             # darker paper is made brighter first (yellow and grey paper; a library scan is often pure white)
IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".jp2", ".bmp", ".webp"}


# --- the sources: images counted from 1 ------------------------------------------------------------------------------
def _natural(name):
    return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", str(name)) if x]


class Folder:
    def __init__(self, path):
        self.files = sorted((p for p in Path(path).iterdir() if p.suffix.lower() in IMAGES), key=lambda p: _natural(p.name))

    def __len__(self):
        return len(self.files)

    def open(self, n):
        from PIL import Image
        return Image.open(self.files[n - 1])


class Zip:
    """The images are read inside the zip; nothing is unpacked."""

    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.files = sorted((n for n in self.zip.namelist() if Path(n).suffix.lower() in IMAGES), key=_natural)

    def __len__(self):
        return len(self.files)

    def open(self, n):
        from PIL import Image
        return Image.open(io.BytesIO(self.zip.read(self.files[n - 1])))


class Pdf:
    """Each page as a picture, as wide as the largest image in it (at least 1600 pixels, at most 3000)."""

    def __init__(self, path):
        import pymupdf
        self.lib, self.doc = pymupdf, pymupdf.open(path)

    def __len__(self):
        return len(self.doc)

    def open(self, n):
        from PIL import Image
        page = self.doc[n - 1]
        wide = min(3000, max([1600] + [i[2] for i in page.get_images()]))
        zoom = wide / page.rect.width
        pix = page.get_pixmap(matrix=self.lib.Matrix(zoom, zoom), colorspace=self.lib.csGRAY, alpha=False)
        return Image.frombytes("L", (pix.width, pix.height), pix.samples)


class Urls:
    """Pages on a server. urls: {page: address}; fetch(address) -> bytes is the reader's own function (its pauses, its user
    agent, and whether this machine may use the network at all are its business). Each image is kept in the cache folder."""

    def __init__(self, urls, cache, fetch):
        self.urls, self.cache, self.fetch = urls, Path(cache), fetch

    def __len__(self):
        return len(self.urls)

    def open(self, page):
        from PIL import Image
        f = self.cache / f"{page}.img"
        if not f.exists():
            self.cache.mkdir(parents=True, exist_ok=True)
            tmp = f.with_suffix(".tmp")
            tmp.write_bytes(self.fetch(self.urls[page]))
            tmp.replace(f)
        return Image.open(f)


def open_source(path):
    path = Path(path)
    if path.is_dir():
        return Folder(path)
    if path.suffix.lower() == ".zip":
        return Zip(path)
    if path.suffix.lower() == ".pdf":
        return Pdf(path)
    raise SystemExit(f"{path}: not a folder, a zip or a PDF")


# --- the picture ---------------------------------------------------------------------------------------------------------
def _frame(gray):
    """Take out the black frame of the scanner: dark parts that touch the edge, or are very tall or very wide."""
    import numpy as np
    from scipy import ndimage
    h, w = gray.shape
    labeled, num = ndimage.label(gray < INK)
    if not num:
        return gray
    ey, ex = max(2, int(h * 0.035)), max(2, int(w * 0.035))
    drop = np.zeros(num + 1, dtype=bool)
    for i, (sy, sx) in enumerate(ndimage.find_objects(labeled), 1):
        ch, cw = sy.stop - sy.start, sx.stop - sx.start
        edge = sy.start < ey or sy.stop > h - ey or sx.start < ex or sx.stop > w - ex
        # a letter near the edge is not frame: a page can be printed 50 pixels from the edge of its scan
        letter = (0.004 * h < ch < 0.03 * h and cw < 0.05 * w and sy.start > 0.03 * h and sy.stop < 0.97 * h
                  and sx.start > 0.012 * w and sx.stop < w - 0.012 * w)
        drop[i] = (edge and not letter) or ch > 0.45 * h or cw > 0.80 * w
    if drop.any():
        gray = gray.copy()
        gray[drop[labeled]] = WHITE
    return gray


def skew(gray):
    """The angle (degrees) at which the lines are sharpest. The ink points are sheared, the image is not rotated: a rotation
    blurs every angle but 0, and 0 would always win."""
    import numpy as np
    h, w = gray.shape
    roi = gray[int(h * 0.05):int(h * 0.95), int(w * 0.05):int(w * 0.95)]
    if min(roi.shape) < 32:
        return 0.0
    ys, xs = np.nonzero(roi < INK)
    if len(ys) < 400:
        return 0.0
    line = 3.0 * w / 1600.0

    def score(angle):
        rows = ((ys - xs * np.tan(np.radians(angle))) / line).astype(np.int64)
        proj = np.bincount(rows - rows.min()).astype(np.float64)
        return float(np.dot(proj, proj))

    best = float(max(np.arange(-3.0, 3.01, 0.2), key=score))
    return float(max(np.arange(best - 0.25, best + 0.251, 0.05), key=score))


def _gutter(gray):
    """Blank the narrow strips beside the text (the shadow of the gutter, the edge of the next page). The text is the widest run
    of inked columns; an outer run narrower than 15% that stands apart from it (2% or more) is not text, nor is a narrow
    shadow over the full height that is close to it."""
    import numpy as np
    h, w = gray.shape
    ink = (gray[int(h * 0.03):int(h * 0.97)] < INK).sum(axis=0) >= max(4, int(round(8 * w / 1600.0)))
    cols = np.where(ink)[0]
    if not len(cols):
        return gray
    cuts = np.where(np.diff(cols) > 0.007 * w)[0]
    runs = list(zip([int(cols[0])] + [int(cols[i + 1]) for i in cuts], [int(cols[i]) + 1 for i in cuts] + [int(cols[-1]) + 1]))
    if max(b - a for a, b in runs) < 0.3 * w:
        return gray  # no clear text block: change nothing

    def shadow(run):
        a, b = run
        rows = np.where((gray[:, a:b] < INK).any(axis=1))[0]
        return b - a < 0.06 * w and len(rows) > 0.5 * h and rows[-1] - rows[0] > 0.85 * h

    # outwards from the widest run; what lies beyond a gap of 2% is judged together: a torn edge falls into several pieces
    lo = hi = max(range(len(runs)), key=lambda i: runs[i][1] - runs[i][0])
    while lo > 0 and not (shadow(runs[lo - 1]) or (runs[lo][0] - runs[lo - 1][1] > 0.02 * w
                                                  and runs[lo - 1][1] - runs[0][0] < 0.15 * w)):
        lo -= 1
    while hi < len(runs) - 1 and not (shadow(runs[hi + 1]) or (runs[hi + 1][0] - runs[hi][1] > 0.02 * w
                                                              and runs[-1][1] - runs[hi + 1][0] < 0.15 * w)):
        hi += 1
    pad, out = int(0.003 * w), gray.copy()
    out[:, :max(0, runs[lo][0] - pad)] = WHITE
    out[:, runs[hi][1] + pad:] = WHITE
    return out


def _crop(gray):
    """Cut to the printed text, with a margin for reading; specks of dust do not count."""
    import numpy as np
    from scipy import ndimage
    h, w = gray.shape
    mask = gray < INK
    my, mx = max(1, int(h * 0.025)), max(1, int(w * 0.025))
    mask[:my] = mask[h - my:] = False
    mask[:, :mx] = mask[:, w - mx:] = False
    labeled, num = ndimage.label(mask)
    if not num:
        return gray
    scale = w / 1600.0
    keep = np.bincount(labeled.ravel()) >= max(4, int(round(12 * scale ** 2)))
    keep[0] = False
    clean = keep[labeled]
    least = max(6, int(round(18 * scale)))
    ys, xs = np.where(clean.sum(axis=1) >= least)[0], np.where(clean.sum(axis=0) >= least)[0]
    if not len(ys) or not len(xs):
        return gray
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    snap = max(4, int(round(18 * scale)))  # the tips of the letters just outside
    near = np.where(clean[:, max(0, x0 - snap):min(w, x1 + snap)].sum(axis=1) > 0)[0]
    lo, hi = near[near >= max(0, y0 - snap)], near[near <= min(h - 1, y1 + snap)]
    y0, y1 = int(lo.min()) if len(lo) else y0, int(hi.max()) + 1 if len(hi) else y1
    if x1 - x0 < 0.15 * w or y1 - y0 < 0.08 * h:  # too small to be a page of text: only a little of the margin goes
        ty, tx = int(h * 0.04), int(w * 0.04)
        return gray[ty:h - ty, tx:w - tx]
    px = max(int(round(48 * scale)), int(round(0.05 * (x1 - x0))))
    py = max(int(round(48 * scale)), int(round(0.045 * (y1 - y0))))
    return gray[max(0, y0 - py):min(h, y1 + py), max(0, x0 - px):min(w, x1 + px)]


def _contrast(gray):
    import numpy as np
    lo, hi = np.percentile(gray, [1, 92])
    if hi - lo < 40:
        return gray
    hi, lo = max(hi, 210.0), min(lo, 60.0)
    return np.clip((gray.astype(np.float32) - lo) * 234.0 / (hi - lo) + 18.0, 0, 255).astype(np.uint8)


def process(img, width=WIDTH, foot=0.0, gutter=True):
    """(finished picture, the angle that was corrected)"""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    gray = np.array(img.convert("L"), dtype=np.uint8)
    gray = gray[:int(round(gray.shape[0] * (1 - foot / 100)))]
    paper = float(np.median(gray))
    if 60 < paper < PAPER:  # or the shadows count as ink, and what is blanked shows as a white strip
        gray = np.clip(gray.astype(np.float32) * (251 / paper), 0, 255).astype(np.uint8)
    gray = _frame(gray)
    angle = skew(gray)
    if 0.08 <= abs(angle) <= 3.5:
        gray = np.clip(ndimage.rotate(gray, angle, reshape=False, order=3, mode="constant", cval=WHITE), 0, 255).astype(np.uint8)
    if gutter:
        gray = _gutter(gray)
    out = Image.fromarray(_contrast(_crop(gray)))
    if out.width > width:
        out = out.resize((width, int(round(out.height * width / out.width))), Image.Resampling.LANCZOS)
    return out, angle


# --- the run -------------------------------------------------------------------------------------------------------------
def parse_pages(spec):
    """'3-5,9' -> [3, 4, 5, 9]; other labels (XII) stay as they are"""
    pages = []
    for part in filter(None, (p.strip() for p in spec.split(","))):
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        pages += range(int(m[1]), int(m[2]) + 1) if m else [int(part) if part.isdigit() else part]
    return list(dict.fromkeys(pages))


def file_name(pattern, page):
    """'III_p{page:03}.jpg' for 7 -> III_p007.jpg, for 'XII' -> III_pXII.jpg"""
    return pattern.format(page=page) if isinstance(page, int) else re.sub(r"\{page[^}]*\}", str(page), pattern)


def make(source, out, pages, name="p{page:03}.jpg", image_of=None, force=False, quality=QUALITY, **settings):
    """Make the pages; image_of(page) -> the number (or the key) of the image. Returns the pages that failed."""
    out, failed, made, kept = Path(out), [], 0, 0
    out.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(pages, 1):
        target = out / file_name(name, page)
        if target.exists() and not force:
            kept += 1
            continue
        try:
            n = image_of(page) if image_of else page
            if isinstance(n, int) and not isinstance(source, Urls) and not 1 <= n <= len(source):
                raise IndexError(f"image {n} of {len(source)}")
            with source.open(n) as img:
                pic, angle = process(img, **settings)
            tmp = target.with_name(target.name + ".tmp")
            pic.save(tmp, "JPEG", quality=quality, optimize=True, progressive=True)
            os.replace(tmp, target)
        except Exception as ex:  # noqa: BLE001  one bad image does not stop a book
            failed.append(page)
            print(f"{i}/{len(pages)} {target.name}: FAILED {type(ex).__name__}: {ex}", flush=True)
            continue
        made += 1
        print(f"{i}/{len(pages)} {target.name}: {pic.width}x{pic.height}, turned {angle:+.2f}°, "
              f"{target.stat().st_size / 1024:.0f} KB", flush=True)
    print(f"{made} made, {kept} were there, {len(failed)} failed" + (f": {failed}" if failed else ""), flush=True)
    return failed


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m oskit.scans", description=__doc__.split("\n\n")[0])
    ap.add_argument("source")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--count", action="store_true", help="only say how many images the source has")
    ap.add_argument("--pages", help="printed pages: 1-20,31 (default: every image)")
    ap.add_argument("--offset", type=int, default=0, help="image number minus printed page")
    ap.add_argument("--map", help="JSON file {page: image number} for the pages that do not follow the offset")
    ap.add_argument("--name", default="p{page:03}.jpg")
    ap.add_argument("--width", type=int, default=WIDTH)
    ap.add_argument("--foot", type=float, default=0.0, help="percent of the height to cut from the foot")
    ap.add_argument("--no-gutter", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    source = open_source(a.source)
    if a.count or not a.out:
        print(f"{len(source)} images")
        return 0
    table = {str(k): v for k, v in json.loads(Path(a.map).read_text(encoding="utf-8")).items()} if a.map else {}
    pages = parse_pages(a.pages) if a.pages else [n - a.offset for n in range(max(1, 1 + a.offset), len(source) + 1)]

    def image_of(page):
        if str(page) in table:
            return table[str(page)]
        if not isinstance(page, int):
            raise KeyError(f"page {page} is not in --map")
        return page + a.offset

    return 1 if make(source, a.out, pages, a.name, image_of, a.force, width=a.width, foot=a.foot, gutter=not a.no_gutter) else 0


if __name__ == "__main__":
    sys.exit(main())
