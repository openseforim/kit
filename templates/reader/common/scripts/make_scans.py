"""Page images for the scan panel: docs/scans/pNN.jpg (NN = printed page, 900 px wide, greyscale) from the PDF of the scan
(SCAN_PDF, FIRST_PAGE, LAST_PAGE and SCAN_OFFSET in config.py).   py -3.13 scripts/make_scans.py   (existing files are kept)"""
import io
import sys
from pathlib import Path

import pymupdf
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import config as C  # noqa: E402

PDF = ROOT.parent / "openseforim-scans" / "scans" / C.SCAN_PDF
OUT = ROOT / "docs" / "scans"
OUT.mkdir(parents=True, exist_ok=True)
doc = pymupdf.open(PDF)
for printed in range(C.FIRST_PAGE, C.LAST_PAGE + 1):
    out = OUT / f"p{printed:02d}.jpg"
    if out.exists():
        continue
    page = doc[printed + C.SCAN_OFFSET - 1]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(1800 / page.rect.width, 1800 / page.rect.width), colorspace=pymupdf.csGRAY)
    im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
    im = im.resize((900, round(im.height * 900 / im.width)), Image.LANCZOS)
    im.save(out, quality=70, optimize=True, progressive=True)
    print(out.name, im.size, f"{out.stat().st_size // 1024} KB", flush=True)
