"""List the files outside a reader's repo that its build reads (Python's audit hook on 'open').

  py -3.13 scripts/trace_inputs.py <reader folder> [build script, default scripts/build_site.py]

Prints the corpus files (paths under corpora/sefaria, relative to it) and any other outside file, one per line.
The post-build pass runs in a child process and is not traced; it reads only <site>/downloads/<slug>/.
Used to find what a CI build must fetch (scripts/corpus_files.py).
"""
import os
import runpy
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
repo = Path(sys.argv[1]).resolve()
script = repo / (sys.argv[2] if len(sys.argv) > 2 else "scripts/build_site.py")
seen = set()


def hook(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        try:
            p = Path(os.fsdecode(args[0])).resolve()
        except (OSError, ValueError):
            return
        seen.add(p)


os.chdir(repo)
sys.path.insert(0, str(script.parent))
sys.argv = [str(script)]
sys.addaudithook(hook)
out = sys.stdout
sys.stdout = open(os.devnull, "w", encoding="utf-8")
try:
    runpy.run_path(str(script), run_name="__main__")
finally:
    sys.stdout = out
skip = (repo, Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve())
corpus, other = [], []
for p in sorted(seen):
    if any(p.is_relative_to(s) for s in skip) or "site-packages" in p.parts or "oskit" in p.parts:
        continue
    parts = p.parts
    if "corpora" in parts and "sefaria" in parts:
        i = parts.index("sefaria")
        corpus.append("/".join(parts[i + 1:]))
    elif p.is_file():
        other.append(str(p))
for c in corpus:
    print("corpus", c)
for o in other:
    print("other ", o)
print(f"{len(corpus)} corpus files, {len(other)} other outside files", file=sys.stderr)
