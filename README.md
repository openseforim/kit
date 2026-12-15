# oskit: the Open Seforim build kit

The code that the [openseforim.org](https://openseforim.org/) readers share. Each reader is its own repository
(its own DOI, citation and issues); what their build scripts have in common is here, in one copy.

| Module | What it does |
|---|---|
| `oskit.oslib` | Shared build library: page head, `read_blocks`, sentence alignment helpers, page labels, the Hebrew column, contents list, home page, background page, `work.json`, and the call of the post-build pass. A section for the line-aligned readers (Immanuel, Taḥkemoni, the Luzzatto plays) |
| `oskit.postbuild` | The post-build pass over a work's built pages: SEO block (canonical, Open Graph, JSON-LD), descriptions, `lang` on right-to-left text, footer with citation and downloads, prev/next pager. Safe to run again |
| `oskit.toc` | The shared contents layout of the home pages |
| `oskit.cite` | Citations in the English (Bible, Mishnah, Talmud, Midrash, ...) → Sefaria links, each checked against the Sefaria texts on disk |
| `oskit.mt_refs` | Mishneh Torah citations ("Hilkhot Teshuvah 3:5") → Sefaria links, checked |
| `oskit.verses` | Check Bible references against the Tanakh on disk: `show`, `find`, `check` |
| `oskit.paths` | Finds the site clone (`OSKIT_SITE_ROOT`) and the Sefaria corpora (`OSKIT_CORPORA`); without the variables, a search upward from the reader's folder |

## Install

Local (the clones side by side in one folder, as now):

```
py -3.13 -m pip install --no-build-isolation -e openseforim-kit
```

An editable install: every local build uses the kit as it is on disk. It needs `markdown` (already installed).

A pinned version, for CI (planned, see `CHANGELOG.md`):

```
pip install "oskit @ git+https://github.com/openseforim/kit@v0.1.0"
```

## Use

```python
from oskit import oslib, cite, toc
oslib.postbuild(slug, docs)        # at the end of a build
```

```
py -3.13 -m oskit.postbuild <slug> <site_dir>
py -3.13 -m oskit.verses check data/part-01.en.txt
```

The old way still works for builds that have not moved: `openseforim-site/tools/oslib.py`, `postbuild.py`,
`toc.py` and `verses.py` are now small files that load the kit (and fall back to `../openseforim-kit/src` when the
kit is not installed).

## Rule for a change

The built pages of every reader must stay the same, byte for byte, unless the change is meant. Check:

```
py -3.13 scripts/rebuild_readers.py        # rebuilds every reader on disk, lists the changed files per reader
py -3.13 -m unittest discover -s tests
```

Then raise the version in `pyproject.toml` and `src/oskit/__init__.py`, add a line to `CHANGELOG.md`, and tag
`vX.Y.Z`.

## Licence

MIT (the code). The texts and translations of the readers are CC BY-SA 4.0, in their own repositories.
