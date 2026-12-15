"""Move the readers' imports from openseforim-site/tools (sys.path) to the installed kit, and delete the readers'
own copies of cite.py and mt_refs.py (the kit has the newest version). One-time step of 15-Dec-2026, kept as a
record and for a reader cloned later.

  py -3.13 -I scripts/migrate_readers.py [--dry-run]     (from the kit's folder)

Changes, in every .py under a reader's scripts/ (and build_site.py in the repo root):
  sys.path.insert(0, ... "openseforim-site" / "tools") + import oslib|toc   ->  from oskit import oslib|toc
  import cite                                                              ->  from oskit import cite
  runpy.run_path(... "openseforim-site" / "tools" / "verses.py" ...)       ->  runpy.run_module("oskit.verses" ...)
Prints each change, and each file that still names openseforim-site/tools afterwards.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JUDAICA = Path(__file__).resolve().parents[2]
DRY = "--dry-run" in sys.argv
SKIP = {"openseforim-site", "openseforim-kit", "ezrabrand-github-io", "openseforim-candidates",
        "openseforim-dotgithub", "talmud-nlp-indexer", "talmud-zoology-factcheck", "jewish-online-resources",
        "syriac-talmud-toponyms", "defus"}

TOOLS_IMPORT = re.compile(
    r'(?m)^([ \t]*)sys\.path\.insert\(0, str\([^\n]*?"openseforim-site" / "tools"\)\)\n[ \t]*import (oslib|toc)\b[^\n]*')
CITE_IMPORT = re.compile(r"(?m)^import cite\b[^\n]*")
VERSES_RUN = re.compile(r'runpy\.run_path\(str\([^\n]*"openseforim-site" / "tools" / "verses\.py"\), run_name="__main__"\)')


def sub_tools(m):
    noqa = "  # noqa: E402" if not m.group(1) else ""
    return f"{m.group(1)}from oskit import {m.group(2)}{noqa}  # the shared build kit (openseforim/kit, module oskit.{m.group(2)})"


def main():
    for repo in sorted(d for d in JUDAICA.iterdir() if (d / ".git").exists() and d.name not in SKIP):
        files = sorted((repo / "scripts").glob("*.py")) + [p for p in [repo / "build_site.py"] if p.is_file()]
        for f in files:
            if f.name in ("cite.py", "mt_refs.py"):
                continue
            t = f.read_text(encoding="utf-8")
            n = TOOLS_IMPORT.sub(sub_tools, t)
            n = CITE_IMPORT.sub("from oskit import cite  # noqa: E402  (citations -> Sefaria links: openseforim/kit, module oskit.cite)", n)
            n = VERSES_RUN.sub('runpy.run_module("oskit.verses", run_name="__main__")', n)
            if n != t:
                print(f"changed {f.relative_to(JUDAICA)}")
                if not DRY:
                    f.write_bytes(n.encode("utf-8"))
            left = re.findall(r"(?m)^.*openseforim-site.{0,8}tools.*$", n)
            left = [x for x in left if not x.lstrip().startswith(("#", '"""')) and "import" not in x.split("#")[0][:0]]
            if left:
                print(f"  still names openseforim-site/tools: {f.relative_to(JUDAICA)}: {left[0].strip()[:100]}")
        for name in ("cite.py", "mt_refs.py"):
            p = repo / "scripts" / name
            if p.is_file():
                print(f"remove {p.relative_to(JUDAICA)}")
                if not DRY:
                    subprocess.run(["git", "-C", str(repo), "rm", "-q", f"scripts/{name}"], check=True)


if __name__ == "__main__":
    main()
