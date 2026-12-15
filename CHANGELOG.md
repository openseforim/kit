# Changelog

## 0.2.2 (15-Dec-2026)

- Workflow input `compare` (default true): off for a reader whose built pages are no longer committed.

## 0.2.1 (15-Dec-2026)

- The ?v= stamp of a work's own CSS/JS is the hash of the file with line ends normalised, so a Windows checkout
  (CRLF) and a CI checkout (LF) give the same pages. Found by the first CI build of Even Boḥan (only difference).

## 0.2.0 (15-Dec-2026)

- CI builds (architecture item 1, pilot): reusable workflow `.github/workflows/build-reader.yml` (build a reader,
  compare with the committed pages, optional deploy to GitHub Pages); `oskit.corpus_fetch` fetches the Sefaria
  corpora from Sefaria's public bucket by `oskit/data/sefaria_manifest.json` (559 files, 306 MB; made by
  `scripts/make_corpus_manifest.py`), cached by the workflow; `scripts/trace_inputs.py` lists what a build reads.

## 0.1.0 (15-Dec-2026)

- First version. Moved from `openseforim-site/tools/`: `oslib.py`, `postbuild.py`, `toc.py`, `verses.py`.
  Moved from the readers' `scripts/`: `cite.py` and `mt_refs.py` (8 and 7 copies in 3 and 1 versions; the kit has
  the newest, which links Mishneh Torah citations and the short Bible book names outside brackets).
- New `oskit.paths`: the site clone and the corpora are found by environment variable or by a search upward, not by
  a fixed offset from the module's file.
- `postbuild.run(slug, root)` for a call in the same process; `main()` reads the command line.
- 21 readers moved to `from oskit import ...`; the old files in `openseforim-site/tools/` load the kit.

Next: a GitHub Action per reader that installs a pinned kit version and builds the pages (architecture item 1).
For that, the citation check needs the corpora in CI, or a cached list of the checked references.
