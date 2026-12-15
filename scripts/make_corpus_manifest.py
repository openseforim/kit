"""Write src/oskit/data/sefaria_manifest.json: each file of the local corpora/sefaria with its address in Sefaria's
public bucket, so a CI build can fetch the same files (oskit.corpus_fetch).

  gcloud storage ls "gs://sefaria-export/json/**/Hebrew/merged.json" > sefaria_ls.txt     (anonymous, ~1 min)
  py -3.13 scripts/make_corpus_manifest.py sefaria_ls.txt

A local file is <folder>/<title>.json; its bucket file is json/<category path>/<title>/Hebrew/merged.json. The title
is matched to the folder name before /Hebrew/; when two bucket paths have one title, the one whose category path
contains the local folder's name wins. Run again after the corpora get new files.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
KIT = Path(__file__).resolve().parents[1]
COR = KIT.parent / "corpora" / "sefaria"
PREFIX = "gs://sefaria-export/json/"

by_title = defaultdict(list)
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line.startswith(PREFIX) and line.endswith("/Hebrew/merged.json"):
        path = line[len(PREFIX):-len("/Hebrew/merged.json")]
        by_title[path.rsplit("/", 1)[1]].append(path)

out, missing, ambiguous = {}, [], []
for f in sorted(COR.rglob("*.json")):
    rel = f.relative_to(COR).as_posix()
    folder, title = rel.rsplit("/", 1)[0], f.stem
    cands = by_title.get(title, [])
    if len(cands) > 1:
        words = folder.lower().split()
        best = [c for c in cands if any(w in c.lower() for w in words)] or cands
        if len(best) > 1:
            ambiguous.append((rel, best))
        cands = best[:1]
    if not cands:
        missing.append(rel)
        continue
    out[rel] = {"path": cands[0], "bytes": f.stat().st_size}

dest = KIT / "src" / "oskit" / "data" / "sefaria_manifest.json"
dest.parent.mkdir(exist_ok=True)
dest.write_text(json.dumps({"bucket": "sefaria-export", "prefix": "json/", "suffix": "/Hebrew/merged.json",
                            "export_date": (COR / "export_date.txt").read_text(encoding="utf-8").strip(),
                            "files": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{len(out)} files in the manifest ({sum(v['bytes'] for v in out.values()) / 1e6:.0f} MB); "
      f"not in the bucket: {len(missing)}; ambiguous (first taken): {len(ambiguous)}")
for m in missing:
    print("  missing:", m)
for rel, c in ambiguous[:20]:
    print("  ambiguous:", rel, c[:3])
