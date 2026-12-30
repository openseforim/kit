# oskit: the Open Seforim build kit

The code that the [openseforim.org](https://openseforim.org/) readers share. Each reader is its own repository
(its own DOI, citation and issues); what their build scripts have in common is here, in one copy.

![How an Open Seforim page is made: the reader repo, this kit and Sefaria's texts feed a GitHub Actions build, which checks the pages and publishes them to openseforim.org; a weekly crawl checks the live site](docs/how-it-works.svg)

Inside the build, one reader goes through these parts of the kit:

![How the kit makes one reader: the reader repository holds the source text, the English, a config and the alignment files; a builder (prose or play) with the helper modules makes the part pages; the post-build pass adds the shared header and footer; then come the downloads, the search index and the check before the deploy](docs/reader-pipeline.svg)

| Module | What it does |
|---|---|
| `oskit.oslib` | Shared build library: page head, `read_blocks`, sentence alignment helpers, page labels, the Hebrew column, contents list, home page, background page, `work.json`, and the call of the post-build pass. A section for the line-aligned readers (Immanuel, Taḥkemoni, the Luzzatto plays) |
| `oskit.postbuild` | The post-build pass over a work's built pages: SEO block (canonical, Open Graph, JSON-LD), descriptions, `lang` on right-to-left text, footer with citation and downloads, prev/next pager. Safe to run again |
| `oskit.toc` | The shared contents layout of the home pages |
| `oskit.cite` | Citations in the English → Sefaria links, each checked against the Sefaria texts on disk: Bible, Mishnah, Tosefta, both Talmuds, Midrash Rabbah (Torah and the five scrolls, English or Hebrew name), Sifrei, *Avot de-Rabbi Natan*. What is not linked yet is listed in the module's docstring |
| `oskit.talmud_seg` | Bavli and Yerushalmi links in the rows → the Sefaria segment of the quotation, where the row's Hebrew matches one segment clearly (run by `oskit.postbuild`) |
| `oskit.dicta_refs` | References by number to four works that Sefaria does not have → a link with a popup, with the text of the Dicta library (run by `oskit.postbuild`; the list of numbers is made by `scripts/dicta_sections.py` of `openseforim/texts`) |
| `oskit.mt_refs` | Mishneh Torah citations ("Hilkhot Teshuvah 3:5") → Sefaria links, checked |
| `oskit.verses` | Check Bible references against the Tanakh on disk: `show`, `find`, `check` |
| `oskit.check` | The check of a reader's built pages before a deploy (see "Automatic checks") |
| `oskit.crawl` | The weekly crawl of the live site |
| `oskit.prose` | The standard builder of a prose reader (Hebrew from checked page files, English beside it, footnotes, scan links, sentence view): `prose.Builder(ROOT, config).run()`. A reader with this layout has only `scripts/config.py` and a `build_site.py` of some 10 lines; the module's first lines list the files and the settings |
| `oskit.play` | The builder of a play in verse (one row is one line; speakers and stage directions have rows of their own; the notes of the edition in Hebrew and English): `play.Builder(ROOT, config).run()`. Used by *Ma'aseh Shimshon* and *Migdal Oz*. |
| `oskit.seg` | Sentence alignment of a part for the sentence view: a reader's `scripts/seg_align.py` is a small subclass of `seg.Aligner`; commands `dump`, `check`, `apply`, `refjobs`, `refapply`. |
| `oskit.german` | The builder of a German scholarly work with notes, German beside English (0.24.0): a reader sets the facts of the work in a small subclass; its docstring lists the data files. Example: `krauss-archaeologie/scripts/build_site.py` |
| `oskit.export` | The download files of a work, from its built pages: plain text, TEI and EPUB of the whole work, and plain text and TEI of each chapter. Needs `pip install "oskit[export]"` (beautifulsoup4, lxml, Pillow) |
| `oskit.english_edition` | An English-only EPUB as a book for a store (0.25.0): `py -3.13 -m oskit.english_edition <slug> <docs> <edition.json> <out>`; example: `ari-nohem/edition/` |
| `oskit.pagework` | For a batch of parts made by several agents: `join` page fragments, `check` a part before its review (counts, footnotes, note anchors, lint), `cut` a piece of a page image, `view` a page of a scan or PDF in strips or enlarged. The rules for the English that go with it: [docs/TRANSLATION-RULES.md](docs/TRANSLATION-RULES.md) |
| `oskit.pieces` | A long work by many agents: cut a section into pieces, check a piece, merge the pieces with the list of corrections and the translator's notes into the finished entry, compare footnote marks with notes. For sections, chapters or dictionary entries (see "A long work by many agents") |
| `oskit.scans` | Page scans for the site from a folder, a zip or a PDF: grey, frame and gutter taken out, straight, cropped, 900 pixels wide. Needs `pip install "oskit[scans]"` (numpy, scipy, Pillow, PyMuPDF) |
| `oskit.publish` | Publish a block of finished chapters: build, check, build again in a clean worktree from the listed files only, commit, and with `--push` push, wait for CI, bring the folder up to date |
| `oskit.edit` | Publish an edit of an English that is already published, from a list of approved changes: text, notes, sentence pairs, kept passage IDs, names index, build, comparison with the old pages. `py -3.13 -m oskit.edit <reader> <edit folder>` is a dry run; `--publish "<message>"` commits and pushes; `--check` only checks the list. The form of `edit.json` is in its docstring |
| `oskit.translit` | Transliteration that shows when the reader points at a word or taps it: Greek, Arabic, Persian, Ethiopic and Coptic in Latin letters, Syriac and Samaritan in Hebrew letters. `translit(word)`, `span(word)`, `mark_html(page)`, `CSS`. A new reader with foreign scripts: `page = translit.mark_html(page)` before it is written, and `translit.CSS` in its style. |
| `oskit.lint` | Warnings on a reader's sources before a review: unmodernized terms in the English (Ishmael, Edom, Hagar, "era of contracts", "holy tongue"), "thus far [his words]" after a closing quotation mark, a Jewish year or "the fifth millennium" with no common-era bracket, a catchword kept twice across `data/he` pages, ⚠ marks against `part-NN.notes.json`: `py -3.13 -m oskit.lint <reader>` (`--part N`, `--rule R`, `--strict`) |
| `oskit.validate` | Checks the EPUB and TEI files of the downloads (structure, well-formed pages, links inside the book); the reader workflow stops on an error |
| `oskit.epubcheck` | Runs EPUBCheck, the official checker of the W3C, on the EPUB of the downloads (0.22.0; needs Java); the reader workflow stops on an error |
| `oskit.search_index` | The search index of a work (`search.json`), from the same units as the downloads |
| `oskit.lastmod` | CI only: writes `lastmod.json` beside the built pages, the day each page's text last changed (compared with the live site); the site's sitemap reads it |
| `oskit.sefaria` | Calls of the Sefaria API with the project's key (see "Sefaria API key") |
| `oskit.corpus_fetch` | CI only: fetches the Sefaria texts of `data/sefaria_manifest.json` from Sefaria's public bucket |
| `oskit.paths` | Finds the site clone (`OSKIT_SITE_ROOT`) and the Sefaria corpora (`OSKIT_CORPORA`); without the variables, a search upward from the reader's folder |

## Install

Local (the clones side by side in one folder, as now):

```
py -3.13 -m pip install --no-build-isolation -e openseforim-kit
```

An editable install: every local build uses the kit as it is on disk. It needs `markdown` (already installed).

A pinned version, as CI installs it (the tag is the `kit-ref` input of a reader's `build.yml`):

```
pip install "oskit @ git+https://github.com/openseforim/kit@v0.9.0"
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

## A long work by many agents

The method is in the site's `NEW_READER.md`, section 5; the parts for it are here (made from Löw's *Flora*, `loew`).

1. **The source.** Write `scripts/pieces.py` in the reader: a function `source(key)` that gives the paragraphs and the footnotes of one section, and
   `WORK = Work(ROOT, source)` (some 20 lines; the head of `src/oskit/pieces.py` shows it). A dictionary gives each paragraph the `id` of
   its entry, and is never cut inside an entry; there a key can be a range of entries.
2. **The rules.** Copy `docs/agent-rules/` to `data/pieces/` and fill the places marked `«...»`. The prompts: `PROMPT-TEMPLATE.md` there.
3. **The scans.** `py -3.13 -m oskit.scans book_jp2.zip docs/scans --pages 1-3 --offset 14`; look at them; then the whole book.
4. **The work:**

```
py -3.13 scripts/pieces.py plan 87 88                       # words, notes, unclear places, faults of the marks, cuts
py -3.13 scripts/pieces.py split 87@105-150:punicaceae-2 --auto
     (a translator for each piece, then a reviewer for the chapter)
py -3.13 scripts/pieces.py check punicaceae-2.1 punicaceae-2.2
py -3.13 scripts/pieces.py merge punicaceae-2 ranunculaceae --dry      # then without --dry
py -3.13 scripts/pieces.py check punicaceae-2 ranunculaceae
py -3.13 -m oskit.publish . "Vol. III, pp. 88-120" --entries punicaceae-2,ranunculaceae --scans III:88-120
     (look at the list, then the same command with --push)
```

Settings of `oskit.publish`, in the reader's `scripts/config.py`:

```python
PUBLISH = {"scan": "docs/scans/{vol}_p{page:03}.jpg",      # the files of --scans
           "before": ["python scripts/status.py"],         # runs first: the status label, the README
           "allow": ["part-05.html"]}                      # pages with a known fault that oskit.check --strict would stop
```

## Build a reader on GitHub Actions

`.github/workflows/build-reader.yml` is a reusable workflow: it checks out the reader and `downloads/<slug>/` of the
site repo, installs a pinned kit, restores the Sefaria corpora from the Actions cache (or fetches them from
Sefaria's public bucket by `oskit/data/sefaria_manifest.json`), builds, and deploys to GitHub Pages. Free for public
repos. On it: every reader (29 on 18-Dec-2026; `even-bohan` was the pilot). Not on it: Defus (a catalogue with its
own build).

**A reader with no build step** (Emden, Hyman, Bochart, Me'or Einayim, Barhebraeus: finished works, their pages are
committed in the repository) uses the same workflow with `build: "true"` (a command that does nothing) and its
`pages:` folder. The workflow then takes the committed pages, runs the post-build pass, makes the downloads and the
search index, checks and publishes. So these readers also get each new version of the kit's head and footer.

**The readers follow the moving tag `v0`** (since 18-Dec-2026): a reader's `build.yml` names `@v0` and
`kit-ref: v0`, and a release moves that tag (see "Release" below). So a release needs no commit in any reader: each
reader builds with the new kit at its next build (a push, or its daily run), or at once with
`py -3.13 -I scripts/start_builds.py` (it starts every reader's build on GitHub; no clone is needed).

Move a reader, in two steps:

1. **Check.** Add `.github/workflows/build.yml` to the reader (copy it from `even-bohan`) with `deploy: false`,
   `compare: true`. Push. The run's summary lists the built files that differ from the committed ones (the diff is
   an artifact). Fix the kit or the reader until "No difference". Builds of families C and D may need a `build:`
   or `pages:` input.
2. **Switch.** In the reader: add the built files to `.gitignore` (for even-bohan: `docs/*.html`, `docs/work.json`;
   static files such as scans and `style.css` stay in git), `git rm --cached` them, set `deploy: true`,
   take the `compare` line out, add the weekly `schedule`, and a README line. Set the Pages source:
   `gh api -X PUT repos/openseforim/<repo>/pages -f build_type=workflow`. Push, and compare the live files with a
   local build.

   Before the switch, delete the built files and build once locally: every tracked `docs/*.html` must come back,
   or a hand-written page would vanish from the site. A file that the build reads but does not make (`work.json` of
   Lewysohn, Löw, Taḥkemoni; Immanuel's `index.html`) stays in git: list only the built files in `.gitignore`.

   Faults found while moving the readers, to look for in the next one:
   - a path built from the repo's folder name (`parents[1] / "lewysohn-zoologie" / "docs"`): CI checks the repo
     out as `reader`; use `Path(__file__).parent`;
   - a fixed path to the corpora or the scans (`ROOT.parent / "corpora"`): use `oskit.paths.corpus()`; skip a
     copy whose result is already in git (Meiri's scans);
   - output that depends on which files are already in `docs/` (Immanuel's next links): a check run cannot see
     it while the pages are still committed; build once from an empty `docs/` before the switch;
   - an import that needs a package (`requests` through a fetch script): workflow input `pip`; a download cache
     that the build reads (IIIF manifests): commit it.

The daily run picks up new download files in the site repo (footer links, chapter pager). The site's `build.py`
dates a reader's sitemap lines by the reader's last content commit when its pages are not in git.
Run `scripts/trace_inputs.py <reader>` to see which outside files a build reads; after new corpora files, run
`scripts/make_corpus_manifest.py` (see its docstring) and release a new kit version.

## Downloads

Each reader's build on GitHub Actions makes the download files from the built pages (`oskit.export`) and publishes
them at `/<slug>/downloads/`. The file base is a descriptive name from the title (`file_base`, for example
`i-h-weiss-dor-dor-ve-dorshav`); the export deletes every other name in the folder.

| File | Content |
|---|---|
| `<base>.txt`, `<base>.tei.xml`, `<base>.epub` | the whole work (the EPUB has the notes as popups since 0.23.0); `chapters/<page>.txt` and `.tei.xml` for each page |
| `<English title> (<Title>) - <Author>.epub` (0.17.0; the English title, from `data/titles.json`, since 0.21.0) | the same EPUB under a readable name, for Send to Kindle (which takes the title from the file name); the footer links this one. The EPUB has a contents page, links on its title page, and the printed pages as a page list |
| `<base>.pdf` (0.17.0) | the whole work, A4: title page (title, author, editor, licence, DOI, URL, date), contents with page numbers and PDF bookmarks, then each part on a new page: for each passage the original above the English (the EPUB's layout), printed-page marks in brackets, footnote markers as superscripts, the part's notes at its end |
| `<base>-aligned.csv` (0.17.0) | one row per paragraph, notes left out: `part, unit, page, source, english, url` (url = the page with the unit's anchor); UTF-8 with a BOM, for Excel. A reader with one language leaves a column empty |
| `<base>-sentences.csv` (0.17.0) | only for a reader aligned by `oskit.seg` (the pages mark the pairs `span.s[data-s]`): one row per sentence pair, `part, unit, sentence, page, source, english, url` |

**Pictures** (0.37.0): each `<img>` of a `<figure class="fig">` in a page goes into the EPUB (`OEBPS/img/`), the PDF and the TEI (its address), with
its `alt`. It stays with the row above it, or with its caption ("Fig. 3. ...") below it. Other images of a page are not exported.

**The PDF** (`oskit.pdf`) is one HTML document with a print stylesheet, printed by headless Chrome (preinstalled on
the Ubuntu runners; `OSKIT_CHROME` names another binary; locally the installed Chrome). Chrome shapes Hebrew, Arabic
and Syriac with HarfBuzz, as the browser does on the site. WeasyPrint was not chosen: it needs Pango, which is not on
the owner's Windows laptop, so its output could not be checked locally; Chrome needs nothing more on either side.
Chrome has no CSS footnotes, hence the notes at the end of each part. Fonts: the site's own WOFF2 files (Noto Serif,
Noto Serif Hebrew; the site repo's `assets/fonts/`, checked out by the workflow), and from the system Noto Naskh
Arabic and Noto Sans Syriac (`fonts-noto-core`). After the print, PyMuPDF writes the page numbers into the contents
(from the links of the contents page) and the bookmarks. A work gets no PDF, with a log line, when Chrome is missing,
the print takes more than 10 minutes, or the file is over 30 MB (a work of more than 4.5 million characters is printed as one PDF per volume, `<base>-vol1.pdf` ..., by the volume groups of its contents page; `<base>.pdf-map.json` names the PDF of each page); work.json `"pdf": false` or the workflow input
`pdf: false` leaves it out on purpose.

`oskit.validate` checks every EPUB, TEI, PDF (opens with PyMuPDF, pages with text, bookmarks inside the document)
and CSV (BOM, header, same number of columns) before the deploy. The post-build pass runs again after the export: it
lists the files in the footer ("PDF", "CSV (paragraphs)", "CSV (sentences)") and adds the Google Scholar tag
`citation_pdf_url` to every page of a work whose build made a PDF.

## Citation files

`CITATION.cff` and `.zenodo.json` of each reader are written by the reader's build on GitHub Actions
(`oskit.citation`, since 0.17.0) from the built `work.json`, and committed back to the reader's repo when they
changed, as "Citation files (CI) [skip ci]" (only in the reader's own run on `main`). The subject keywords of every
work are in one place, `src/oskit/data/keywords.json` (`works`: slug -> keywords; `generic`). So a change of the
keywords, or of a summary in a reader's sources, needs no loop over the repositories: change the file, release the
kit, and start the builds. The reader's `build.yml` must grant `contents: write` (with `contents: read` the push fails
and the step only warns). The site's `tools/citation_files.py` is a thin wrapper, for a preview on the laptop.

    py -3.13 -I -m oskit.citation <slug> docs/work.json .

## A reader's README

Every reader's README starts the same way, for a visitor who is not a developer (since 15-Dec-2026):

```markdown
# Author, *Title*: Hebrew and English

One or two sentences: what the book is, and why it matters. (The owner writes this paragraph.)

<!-- top block: made by openseforim-kit/scripts/readme_top_block.py; edit work.json, not these lines -->
**[Read it at openseforim.org/<slug>](https://openseforim.org/<slug>/)**

- **Status:** <status_label of work.json>
- **Cite:** <cite of work.json>, <https://openseforim.org/<slug>/>. DOI: [10.5281/zenodo.N](https://doi.org/10.5281/zenodo.N)
- **Found a mistake?** [Open an issue](https://github.com/openseforim/<repo>/issues) on this repository.
<!-- end of top block -->

(the work's own sections: status table, sources, method, licence ...)

## For developers

The pages are built by GitHub Actions on every push and once a day (`.github/workflows/build.yml`, with the shared
build kit [openseforim/kit](https://github.com/openseforim/kit)); `docs/*.html` and `docs/work.json` are not
committed. To preview locally: `py -3.13 scripts/build_site.py` (needs the kit:
`py -3.13 -m pip install -e ../openseforim-kit`).
```

Do not write the block by hand. After a change of `status_label`, `cite` or `doi`, run the site's `build.py` (it
writes `works.json`), then `py -3.13 -I scripts/readme_top_block.py <reader-folder>` from the kit's folder (no
folder: every reader with a `build.yml`), and commit the README. The script writes the block between the two
markers again and changes nothing else; on a README without the block it also moves the build note to
`## For developers`. No DOI yet: the "DOI:" part is left out.

## Sefaria API key

Sefaria gives one API key per project (since 14-Dec-2026), sent in the `x-api-key` header. Today only semantic
search (`POST /api/knn-search`) needs it; Sefaria says all endpoints will later. Make every API call from Python
through `oskit.sefaria` (`get`, `post`, `text`, `knn_search`), so the key is added in one place.

- Local: the key is in `.secrets/sefaria-api-key.txt` of this clone (git-ignored). Never print or commit it.
- CI: the repository secret `SEFARIA_API_KEY` (set by `gh secret set SEFARIA_API_KEY -R openseforim/<repo>`), passed
  as the env var `OSKIT_SEFARIA_KEY`. Check: Actions > sefaria-check > Run workflow, or locally
  `python -m oskit.sefaria check` (where the network allows it).
- Browser code: never this key. The verse popups (`openseforim-site/assets/os-verses.js`) call `/api/v3/texts/`
  from the reader's browser without a key. When Sefaria starts to require keys there, make a second key limited to
  openseforim.org on https://www.sefaria.org/settings/developer for that script.

## Automatic checks

- **Before each deploy** (`build-reader.yml`, step "Check the built pages"; `python -m oskit.check <slug> docs
  [--live]`): titles, JSON-LD, `work.json`, every link and image inside the reader (and its anchors, as warnings),
  the download links; with `--live` (CI), no page of the live sitemap may vanish and no page may fall below 75% of
  the live page's text. An error stops the deploy, and the live site stays as it was. For a change that is meant
  (a page removed, a part cut), start the reader's build by hand (Actions > build > Run workflow) and tick
  "allow-shrink". Locally, run it without `--live` after a build. `--strict notes,scans,ids,raw` makes errors of four kinds of
  warnings (footnote links, missing scan links, double ids, code left in the text); `oskit.publish` uses it.
- **Weekly** (site repo, `.github/workflows/crawl.yml`, Monday 04:41 UTC; `python -m oskit.crawl`): every sitemap
  page and every file those pages link to on openseforim.org. A failed run sends GitHub's notice; the job summary
  lists the faults.

## Rule for a change

The built pages of every reader must stay the same, byte for byte, unless the change is meant. Check:

```
py -3.13 scripts/rebuild_readers.py        # rebuilds every reader on disk, lists the changed pages per reader
py -3.13 -m unittest discover -s tests
```

`rebuild_readers.py` compares the content of the pages on disk before and after each build (the pages are not in
git, so `git status` cannot show a change). So run it once before the change and once after it; with
`--before DIR` it keeps the old pages, to compare a changed page with its old text. About 2 minutes for 24 readers.

A push to `main` also starts the workflow `readers.yml`: it builds **every** reader from GitHub (also the ones
that are not on the disk) with the kit of that commit and runs `oskit.check` on the pages, against the live site
too (no page lost, no text lost). It does not deploy. About 3 minutes for 24 readers.

## A new reader

`py -3.13 -I scripts/new_reader.py spec <slug> [--candidate <file>]`, fill in `new-reader.json`, then `make <slug>`, and `check <slug>` until nothing is
missing. `steps <slug>` prints the commands that publish it. What to think about: `openseforim-site/NEW_READER.md`.

## Release

1. Raise the version in `pyproject.toml` and `src/oskit/__init__.py`, add a section to `CHANGELOG.md`, push `main`.
2. Wait until `test` and `readers` are green for that commit
   (`gh run list -R openseforim/kit -L 4`). When only titles or keywords of single works changed since `v0`, `readers` builds those
   works and three samples; after a change of code it builds every reader (`scripts/pick_readers.py`; the summary of the run says which
   and why; to have them all, start it by hand with `all`). A red reader: fix the kit, not the tag.
3. Tag the commit `vX.Y.Z` and move `v0` to it:
   `git tag vX.Y.Z && git tag -f v0 && git push origin vX.Y.Z && git push -f origin v0`.
4. Optional, to have it live at once: `py -3.13 -I scripts/start_builds.py`.

To go back after a bad release: move `v0` to the last good tag (`git tag -f v0 vX.Y.Z && git push -f origin v0`)
and start the builds. A change that breaks the readers' build scripts on purpose would be `v1`: a new moving tag.

## Licence

MIT (the code). The texts and translations of the readers are CC BY-SA 4.0, in their own repositories.
