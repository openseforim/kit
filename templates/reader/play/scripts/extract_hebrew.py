"""Make data/he_all.json, the blocks for oskit.play, from source/text.txt.   py -3.13 -I scripts/extract_hebrew.py

source/text.txt: one line of verse on each line; an empty line ends a stanza. Lines with a mark:
@TITLE t   @CAST t (one for each speaker)   @ACT t   @SCENE t   @SPEAKER t   @STAGE t   @PROSE t   @PAGE n (the next line begins page n)"""
import json
import sys
import unicodedata
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
blocks, act, scene, page, new = [], 0, 0, None, True
for raw in (ROOT / "source" / "text.txt").read_text(encoding="utf-8").splitlines():
    t = unicodedata.normalize("NFC", raw.strip())
    if not t:
        new = True
        continue
    kind = "verse"
    if t.startswith("@"):
        tag, _, t = t.partition(" ")
        kind = tag[1:].lower()
    if kind == "page":
        page = int(t)
        continue
    if kind == "act":
        act, scene = act + 1, 0
    if kind == "scene":
        scene += 1
    if new or not blocks or blocks[-1]["kind"] != kind or kind not in ("verse", "cast"):
        blocks.append({"kind": kind, "act": act, "scene": scene, "lines": [], "calls": [], "pages": []})
    new = False
    b = blocks[-1]
    if page:
        b["pages"].append([len(b["lines"]), page])
        page = None
    b["lines"].append(t)
(ROOT / "data").mkdir(exist_ok=True)
(ROOT / "data" / "he_all.json").write_text(json.dumps(blocks, ensure_ascii=False, indent=1), encoding="utf-8")
for f in ("ed_notes.he.json", "ed_notes.en.json"):
    if not (ROOT / "data" / f).exists():
        (ROOT / "data" / f).write_text("{}\n", encoding="utf-8")
print(len(blocks), "blocks,", sum(len(b["lines"]) for b in blocks if b["kind"] == "verse"), "lines of verse")
