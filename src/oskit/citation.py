"""CITATION.cff (GitHub "Cite this repository") and .zenodo.json (DOI metadata) of a reader, from its work.json.

  python -m oskit.citation <slug> <work.json> <repo folder>     (writes the two files; prints "changed" or not)

Since kit 0.17.0 the reader's build on GitHub Actions (build-reader.yml) runs it after the build and commits the two
files back to the reader's repo when they changed ("Citation files (CI) [skip ci]"). So a change of the keywords or
of a summary needs only a kit release and the next build of each reader. Before, the site's tools/citation_files.py
wrote them on the owner's laptop, one clone after another (it is now a thin wrapper of this module).

Subject keywords: data/keywords.json of the kit ("works": slug -> 3-6 keywords; "generic": the ones of every work),
the one place for them, added to the work.json "keywords" of a work that has them (Defus).
Languages: English is the main language (Zenodo takes one "language"); the source language(s) of work.json
"source_lang" go into CITATION.cff "languages", into the Zenodo keywords (by name) and into a line of the Zenodo
description. A source edition (kind "source", Barhebraeus) has its source language as the main language. The codes
come from oskit.postbuild.source_langs, which also writes the citation_language tags.
"""
import json
import sys
from functools import lru_cache
from importlib import resources
from pathlib import Path

from oskit.postbuild import ISO3, LANG_LABELS, source_langs

LIC = {"CC BY-SA 4.0": ("CC-BY-SA-4.0", "cc-by-sa-4.0")}


@lru_cache(maxsize=None)
def _keywords():
    return json.loads(resources.files("oskit").joinpath("data/keywords.json").read_text(encoding="utf-8"))


def generic():
    return list(_keywords()["generic"])


def keywords(slug):
    """The subject keywords of a work (data/keywords.json), [] when it has none."""
    return list(_keywords()["works"].get(slug, []))


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def files(slug, w):
    """(CITATION.cff text, .zenodo.json text) of one work.json."""
    title = w["title"].replace("*", "")
    full = title if w.get("kind") == "catalogue" else f"{title}: reading edition with English translation"
    if w.get("kind") == "source":
        full = f"{title}: reading edition"
    summary = (w.get("summary") or "").replace("*", "")
    abstract = summary + (" " + w["method"] if w.get("method") else "")
    spdx, zen = LIC["CC BY-SA 4.0"]
    src = source_langs(w)  # [] for a catalogue
    names = [LANG_LABELS[c] for c in src]
    kws = []
    for k in generic() + keywords(slug) + w.get("keywords", []) + names:
        if k.lower() not in {x.lower() for x in kws}:
            kws.append(k)
    langs = [ISO3[c] for c in src] if w.get("kind") == "source" else ["eng"] + [ISO3[c] for c in src]
    cff = ["cff-version: 1.2.0",
           'message: "If you use this edition, please cite it as below."',
           f"title: {q(full)}",
           "type: dataset",
           "authors:",
           "  - family-names: Brand",
           "    given-names: Ezra",
           f"abstract: {q(abstract)}",
           f"license: {spdx}",
           f"url: {q(w['url'])}",
           f"repository-code: {q(w['repo'])}",
           "languages:"] + [f"  - {c}" for c in langs] + ["keywords:"] + [f"  - {q(k)}" for k in kws]
    if w.get("doi"):
        cff.append(f"doi: {q(w['doi'])}")
    lang_line = ""
    if names:
        joined = " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + " and " + names[-1]
        lang_line = (f"<p>Language: {joined} text" + ("" if w.get("kind") == "source" else " with an English translation")
                     + f" (ISO 639-3: {', '.join(langs[1:] + langs[:1])}).</p>")
    zj = {"title": full, "upload_type": "publication", "publication_type": "book" if w.get("kind") != "catalogue" else "other",
          "description": f"<p>{summary}</p><p>{w.get('method', '')}</p>{lang_line}<p>Read online: <a href=\"{w['url']}\">{w['url']}</a></p>",
          "creators": [{"name": "Brand, Ezra"}], "license": zen, "access_right": "open", "keywords": kws,
          "language": langs[0],
          "related_identifiers": [{"identifier": w["url"], "relation": "isDocumentedBy", "resource_type": "publication-other"}]}
    if w.get("base_edition", {}).get("scan_url"):
        zj["related_identifiers"].append({"identifier": w["base_edition"]["scan_url"], "relation": "isDerivedFrom",
                                          "resource_type": "publication-book"})
    return "\n".join(cff) + "\n", json.dumps(zj, ensure_ascii=False, indent=2) + "\n"


def write(slug, w, dest):
    """Write CITATION.cff and .zenodo.json into dest; return the names of the files whose text changed."""
    dest = Path(dest)
    changed = []
    for name, text in zip(("CITATION.cff", ".zenodo.json"), files(slug, w)):
        f = dest / name
        if not f.is_file() or f.read_text(encoding="utf-8") != text:
            f.write_bytes(text.encode("utf-8"))
            changed.append(name)
    return changed


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3:
        sys.exit(__doc__)
    slug, wj, dest = argv
    w = json.loads(Path(wj).read_text(encoding="utf-8"))
    changed = write(slug, w, dest)
    if not keywords(slug):
        print(f"citation {slug}: no subject keywords in oskit/data/keywords.json", flush=True)
    print(f"citation {slug}: " + (f"changed: {', '.join(changed)}" if changed else "no change"), flush=True)


if __name__ == "__main__":
    main()
