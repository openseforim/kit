"""Build the @@SHORT@@ reader: docs/part-NN.html for each translated part, docs/index.html, docs/background.html
(if BACKGROUND.md is there), docs/work.json. The builder is the standard one of the build kit (openseforim/kit,
module oskit.prose: its first lines describe the files and the marks); the settings are in scripts/config.py.

  py -3.13 -I scripts/build_site.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import config as C  # noqa: E402
from oskit import prose  # noqa: E402

B = prose.Builder(ROOT, C)
PARTS, parse_pages, read_blocks = B.PARTS, B.parse_pages, B.read_blocks  # for the other scripts of this reader

if __name__ == "__main__":
    B.run()
