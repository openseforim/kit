"""Local preview of this reader at its live path, with the shared files of openseforim-site; also before the work is on the site's list.
py -3.13 scripts/serve_preview.py [port]"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "openseforim-site" / "tools"))
from serve_reader import serve  # noqa: E402

serve("@@SLUG@@", ROOT / "docs", int(sys.argv[1]) if len(sys.argv) > 1 else @@PORT@@)
