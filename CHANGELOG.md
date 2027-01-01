# Changelog

## 0.38.4 (01-Jan-2027)

- The new work `tzarfati-yeriah` (*Commentary on the Great Parchment*): its English title, search title and keywords.

## 0.38.3 (31-Dec-2026)

- The new work `bacher-pal-amoraeer` (*The Aggadah of the Amoraim of the Land of Israel*): its English title, search title and keywords.

## 0.38.2 (31-Dec-2026)

- `oskit.german`: a page with no scan at all (a preface) has no line "Scan".
- `oskit.pieces`: a save tries again when Windows holds the file for a moment.

## 0.38.1 (30-Dec-2026)

- The new work `bacher-tannaiten` (*The Aggadah of the Tannaim*): its English title, search title and keywords.
- `docs/TRANSLATION-RULES.md`: the section "Natural prose, exact terms" (the owner on Bacher's chapter on Hillel): cut and turn the sentence, keep the author's terms; a table of examples too
  stiff, too loose and right.

## 0.38.0 (30-Dec-2026)

- `scripts/new_reader.py`: one command for a new reader. `spec`, `make`, `check`, `steps`: it makes the files from `templates/reader/` and the entries in the
  kit, the site, the candidates and the preview list, says what is missing, and stops when a local path or a private address stands in a file that goes public.
- The check before a release is shorter (`scripts/pick_readers.py`, used by `readers.yml`): when only the titles or keywords of single works changed since
  `v0`, it builds the readers of those works and three samples. A change of code still builds every reader, the longest first, 12 at a time.
- `oskit.export --search FILE` writes the search index from the pages that it has read already; the build of a reader reads its pages once, not twice.
- `oskit.play`: the label of the scan stands before the Hebrew line in every play (before, four readers did it by themselves and three did not).
  New setting `CONTINUOUS`: the lines of verse are numbered through the whole play.
- `scripts/list_readers.py` asks GitHub about eight repositories at a time (11 seconds in place of over 100).

## 0.37.3 (30-Dec-2026)

- The new work `yesod-olam` (*The Foundation of the World*): its English title, search title and keywords.

## 0.37.2 (29-Dec-2026)

- The new work `hai-ben-mekitz` (*Living, Son of the Wakeful*): its English title, search title and keywords.

## 0.37.1 (29-Dec-2026)

- The editor's notes on the print (`a.ed`, readers of `oskit.play`) are real notes in the EPUB: a raised mark with its own number (4, B6) that opens the
  note, English and original. Before, the number stood as plain text at the word ("goatB6"), also in the PDF, TXT, TEI and CSV; there it is left out now.

## 0.37.0 (29-Dec-2026)

- The pictures in the text of a page (`<figure class="fig"><img src="figures/x.png" alt="...">`) stand in the EPUB, the PDF and the TEI, at their place.
  A picture is kept with the row above it, or with the row below it when that row is its caption ("Fig. 3. ..."). EPUB: the files that the pages use, in
  `OEBPS/img/`, with their alt text. PDF: at most 75% of the text width and 11 cm high, on one page. TEI: `<figure><graphic url="https://..."/><figDesc>`.
  TXT and CSV do not change. A picture that is not on disk is left out, with a line in the log.
- `oskit.validate`: a picture in an EPUB must be of the type that the manifest says; a TEI figure must have a full address.
- The files of a work without such pictures do not change, but each PDF is printed once more (its hash holds the code of `oskit.pdf`).

## 0.36.1 (29-Dec-2026)

- The new work `meshal-ha-kadmoni` (*The Fable of the Ancient One*): its English title, search title and keywords.

## 0.36.0 (29-Dec-2026)

- New key `text_credit` in `work.json`: `{"label": "Hebrew text: ... Press", "url": "https://..."}`, the credit that the giver of a source text asks for. It
  stands with its address in every download file: TXT, TEI (`sourceDesc`), EPUB (title page and `dc:source`), PDF (title page), and CSV (a last column
  `credit`; empty for the pages in the optional list `not_for`, whose text is our own). First user: `la-yesharim-tehillah`. The files of a work without the key do not change.

## 0.35.1 (28-Dec-2026)

- The new work `golden-age-poems` (*Secular Hebrew Poems of Medieval Spain*): its English title, search title and keywords.

## 0.35.0 (28-Dec-2026)

- Each chapter page, and the contents page of a work, names its Markdown copy for programs and AI agents: `<link rel="alternate" type="text/markdown">`
  (the copies are made each day by the repository `openseforim/data`; site issue 50).
- The 85 rows of notes of Barhebraeus have an ID (`n1`, `n2` on each page).

- New: `oskit.edit`, one command that publishes an edit of a published English (a local tool; no page of a reader changes).
- `oskit.publish`: a reader without `scripts/config.py` got the wrong build command and pages folder from its `build.yml`.

## 0.34.1 (28-Dec-2026)

- `oskit.check --live`: a passage ID of a live page that is gone or stands at another passage stops the deploy.
- The search index, CSV and TEI of Bochart and Barhebraeus have the new IDs too.

## 0.34.0 (28-Dec-2026)

- New: `oskit.ids`, the lasting ID of a passage (site issue 50; owner: "keep and freeze"). `data/ids.json` of a reader keeps the IDs when a paragraph is split or a note is added; `python -m oskit.ids map
  <old page> <new page> [data/ids.json]` writes it.
- `oskit.check --live` reports an ID of a live page that is gone or stands at another passage (from 0.34.1 on it stops the deploy).
- Passages that had no ID get one: the paragraphs of Lewysohn (`s182-1`), the notes of Lewysohn and Bochart (`n2`), the segments of Barhebraeus (`s7`). Emden's pages use the ID of their section in the search and the CSV.
- TEI: `xml:id` is the page and the ID of the passage (`part-18.u5`); it was a running number.

## 0.33.0 (28-Dec-2026)

- The post-build pass gives the source text its true language: Yiddish (`yi`) and the German notes of Glikl, the source cells of Bochart and Lewysohn that had none.
- Each work has its own `404.html`: a wrong address below `/<slug>/` showed GitHub's error page, with no way back.
- The index page of a work has a main landmark (`role="main"`) for screen readers; 29 of 34 had none.

## 0.32.0 (28-Dec-2026)

- `docs/TRANSLATION-RULES.md`: the owner's new rule for the English, "natural and close" (it replaces "close, literal"); English first for a technical term; US spelling; names as in English
  scholarship; a table of source grammar in English words; how to edit an English that is already published.
- `oskit.lint`: two new rules, `calques` and `spelling`. They only point to a place, as the others do.
- `docs/agent-rules/REVIEW.md`: the reviewer reads the English alone once, then looks for losses.

## 0.31.0 (28-Dec-2026)

- `oskit.play`: page starts can stand in the blocks of `data/he_all.json` (`"pages"`); new optional settings `SCAN_TITLE`, `SRC_LINK` (a source that is not
  Project Ben-Yehuda) and `SKIP_EMPTY`. The pages of the two older plays do not change.
- Titles, search title and keywords of a new reader, `la-yesharim-tehillah`.

## 0.30.0 (27-Dec-2026)

- The EPUB and the PDF keep the links that leave the book: Sefaria, the Dicta library, another work of this site (with its full address). They are
  underlined. The TXT, TEI and CSV files do not change.
- New: `oskit.verse_refs`. The short references that the site links only in the browser (`[Gen 24:14]`, `[b. BK 38b]`) become links in these two files. The
  tables are read from the site's `assets/os-verses.js`; `build-reader.yml` checks it out.
- The PDF is saved with object streams (PDF 1.5): a file with thousands of links is smaller than it was without them.

## 0.29.0 (27-Dec-2026)

- The `<title>` of 32 works' home pages says what the book is ("Dor Dor ve-Dorshav: Weiss's History of the Oral Law in English"), and is at most 69
  characters long (it was up to 97). The list is `data/search-titles.json`; a new reader gets a line there, or keeps the made title. Headings, chapter
  pages, downloads and citations do not change.

## 0.28.0 (27-Dec-2026)

- New: `oskit.wikidata`, the Wikidata and Wikipedia pages of 15 works and of their authors (site issue 48). The post-build pass writes them as `sameAs` in
  the `Book` data of a work's home page (the work, the original of a translation, and the author each have their own links).
- The publisher is the same everywhere: Open Seforim, with its logo, founder, GitHub and Wikidata pages.
- *Mishnat Eretz Yisrael*: its three authors are three persons in the data, on the home page and on each chapter page.

## 0.27.0 (27-Dec-2026)

- Data for search engines: a breadcrumb on the home page of each work; a `Chapter` block (part of its `Book`, with author, translator, languages and
  licence) on each page that has download files; the publisher of the site is the organization Open Seforim, as on the works.
- `data/descriptions.json`: a short meta description for a work whose summary is over 160 characters. The summary itself does not change.
- A contents list whose own headings are `h3` gets a hidden `h2` "Contents" before them, when no `h2` comes earlier on the page.

## 0.26.0 (27-Dec-2026)

- New: `oskit.dicta_refs`. References by number to four works that Sefaria does not have (*Teshuvot ha-Geonim*, ed. Lyck; *Sha'arei Teshuvah* of the
  Geonim; *Yad Malakhi*; *Sefer ha-Rokeaḥ*) become links with a popup. The text is from the Dicta library (CC BY-SA 4.0) and is served from
  `openseforim/texts`. The post-build pass makes the links, so no reader needs a change.

## 0.25.1 (27-Dec-2026)

- Cover: the original title in Latin letters (*Ari Nohem*) has its own line in large italics under the English title.
- The title page of every EPUB says how to cite the work, with the DOI as a link. In the English edition the title page and the page about the
  edition are one page.

## 0.25.0 (27-Dec-2026)

- The EPUB keeps italics and bold (titles of books, Latin names, headwords); until now it had plain letters. The TXT, TEI and CSV files do not change.
- New: `oskit.english_edition`, an English-only EPUB of a work as a book for a store: its own title page, a page about the edition, an introduction,
  a glossary, a list of cited works, headings inside a chapter, and sentences that the print cuts in two paragraphs joined again. First use:
  `ari-nohem/edition/`. It is made by hand and is not a download of the site.
- Cover: more space between the English and the Hebrew title.

## 0.24.0 (27-Dec-2026)

- New: `oskit.german`, the builder of a German scholarly work with notes, German beside English (chapters, pages, sentence rows, notes with their
  calls, translator's notes, figures, scan links, the index page, the list of abbreviations). Taken from Krauss's *Archäologie*, whose own script is
  now 150 lines instead of 502; its 84 pages came out byte for byte the same. Meant next for Bacher. A dictionary has a form of its own: the
  *Lehnwörter* uses only `Check`, `on_text` and `FONTS` from it.

## 0.23.0 (27-Dec-2026)

The EPUB of every work:

- **Notes open as popups** (Kindle, Apple Books): each note mark is a link to an `<aside epub:type="footnote">` at the end of its chapter, with a
  link back. The author's notes keep their numbers; the translator's notes, which the EPUB left out until now, get letters. `export.note_of` follows
  the links of the page, so no reader needs a setting. Rows that continue a note (Rapoport) stand inside it.
- One font size and no line height: small notes made Kindle show the text too large (tested on a Kindle).
- The contents are a tree (volume or edition, section, chapter) in `nav.xhtml` and `toc.ncx`; no second number at a title that has its own.
- `lang` is true: Yiddish is `yi`, German glosses in a Hebrew or Yiddish work are `de`; Hebrew words inside a text in another script are marked.
- Metadata: author by surname, the original's language, subjects (`data/keywords.json`), accessibility, the true date of the file (so an EPUB differs
  from one day to the next). No dark text colours, no `page-break-inside`, no "Read this chapter online" at each chapter.
- The cover: the author and the title are larger and bold, sized to their length, so that both can be read on a small picture in a store or a library.
- The short description of the work (`desc` in `data/titles.json`) stands on the cover and on the title page of the EPUB and the PDF.

The TXT, TEI, CSV and PDF files: the "↩" (Krauss) and the word "Sefaria" (*Arukh*), two tools of the page, are out; the space that stood before a removed ⚠ mark is gone (about 5,500 lines in 15 works); no word changed.

The pages:

- The index page of each work has the English title as its heading, with the original and the Hebrew title under it (`postbuild.home_heading`,
  `titles.original`); `<title>` and the citation do not change.
- Four English titles and six descriptions changed (`data/titles.json`).

## 0.22.0 (27-Dec-2026)

- New: `oskit.epubcheck` runs EPUBCheck (the W3C's official EPUB checker, version 5.4.0, pinned by its SHA-256) on the EPUB of the downloads. Every
  reader's build runs it on GitHub; an error stops the deploy, a warning is only printed. It needs Java, which the runner has.
- New workflow `epubcheck.yml` (by hand): a report on the live EPUB of every work, with a counter-test on a broken book. On 27-Dec-2026: 32 works,
  no error, no warning.

## 0.21.0 (27-Dec-2026)

- New: `oskit.titles` and `data/titles.json`, the one list of the works' English titles, each with a few words that say what the book is. A new
  reader gets a line there (or `title_en`, `title_desc` in its `work.json`).
- The downloads carry the English title first: file name `The Roaring Lion (Ari Nohem) - Judah Aryeh (Leone) Modena.epub`, the same title in the
  library of a Kindle, on the cover, on the title page, in the PDF, TXT and TEI files. The hyphenated file names (`<base>.epub`) do not change.

## 0.20.1 (26-Dec-2026)

- `oskit.translit`: a Greek word with letters in brackets, [ἀ]παί[δευ]τ[ος], is one word and gets one transliteration with the same brackets
  ([a]pai[deu]t[os]); before, each part got its own.

## 0.20.0 (26-Dec-2026)

The workflow of a long work by many agents, moved here from the reader of Löw's *Flora* (README, "A long work by many agents").
No reader's build calls the new modules, and the built pages do not change.

- New module `oskit.pieces`: `plan`, `marks`, `split`, `check`, `merge`, `notes`, `status`. The reader gives a function `source(key)`; a work
  without footnotes and a dictionary (paragraphs with an entry `id`) fit too. New against Löw's scripts: `merge` works every section that is
  named (the old script read only the first); the marks are compared with the notes by page and by kind (a star in the text and "2)" at the
  note lost a link); a piece is compared after its fixes; hand edits of a finished entry are not written over without `--replace`; a part of a
  long section is named `KEY@a-b`; repairs before the split stand in `data/setup-fixes.json`.
- New module `oskit.scans`: page scans in grey, without frame, gutter and library banner, straight, cropped, 900 pixels wide; from a folder, a
  zip (archive.org's `_jp2.zip`), a PDF, or the reader's own fetch function; it can be started again. Extra `oskit[scans]`: numpy, scipy.
- New module `oskit.publish`: list, build, check, build again in a clean worktree, commit, push, wait for CI, bring the folder up to date; it stops at
  the first error, and pushes only with `--push`. Settings: `PUBLISH` in the reader's `scripts/config.py`.
- `oskit.check`: four more kinds of warnings: `notes` (a footnote that no mark or that two marks call), `scans` (a printed page with no scan link inside
  the range of a page), `ids` (an id twice, a link inside a link), `raw` (`^{1}`, `{tn:a}` left in the text). `--strict notes,ids` (or `all`) makes
  errors of them, `--allow part-05.html` leaves out a page with a known fault. Without `--strict` no reader gets a new error (25 readers on disk).
- `oskit.pagework view`: a page of a scan or a PDF in four strips, or some lines of it enlarged, so that no agent writes a crop script.
- New folder `docs/agent-rules/`: templates of the rules for translators and reviewers, and of the prompts.

## 0.19.0 (26-Dec-2026)

- New module `oskit.translit`, made from the code of the *Hierozoicon* reader: Greek, Arabic and Persian, Ethiopic and
  Coptic words in Latin letters, Syriac and Samaritan in Hebrew letters. `span` marks one word, `mark_html` a whole page,
  `CSS` is the style (the form shows on pointing or on a tap). Arabic without vowel signs gives its letters only; a
  reader can pass a table of full forms. Used first by Löw's *Flora*; no other build calls it.

## 0.18.0 (22-Dec-2026)

- New module `oskit.pagework`, for a batch of parts made by several agents: `join` (page fragments of parts that share a
  page; it does not overwrite a page file that has other text, unless `--replace`), `check` (source units against
  English blocks, footnotes, the anchors of the lettered notes, then `oskit.lint`), `cut` (a piece of a page image, in
  percent). Not used by any build.
- New file `docs/TRANSLATION-RULES.md`: the owner's rules for the English of every reader in one copy, for the briefs.
- New module `oskit.lint` (openseforim/openseforim.github.io#35): `py -3.13 -m oskit.lint <reader>` prints warnings on
  the reader's sources for the recurring proofreading rules: unmodernized terms in the English, "thus far [his words]"
  after a closing quotation mark, a Jewish year (4xxx, 5xxx) or "the fifth millennium" with no common-era bracket, a
  catchword kept twice across consecutive `data/he` page files, and the ⚠ marks against `part-NN.notes.json` (no note,
  no mark, used twice, a number missing). `--part N`, `--rule R`, `--strict` (exit status 1 on a finding). Not run by
  the reader workflow yet.

## 0.17.2 (19-Dec-2026)

- PDF reuse: `oskit.pdf.input_hash()` hashes the inputs of each PDF file (the printed HTML document with the print
  CSS, the WOFF2 fonts it loads, the code of `oskit.pdf`; not the date on the title page). The hashes go to
  `<base>.pdf-hash.json` in the downloads. On GitHub Actions the export reads the live file and downloads a live PDF
  whose hash is the same (its SHA-256 checked) instead of printing it; any failure means a normal print. One log
  line a file: "reused" or "printed". `OSKIT_PDF_REUSE` names another source (a URL or a local folder), or "0"
  (off); on the laptop no request is made unless it is set. The EPUB is not reused: 1.8 s for Weiss, the largest.
- Cover and `dc:title`: a "*Main title*, subtitle" title is joined with a colon ("Mishnat Eretz Yisrael: The
  Tractate Introductions", "Iggerot Kena'ot: Letters of Zeal"); the EPUB's file name keeps the comma.
- `citation_author`, JSON-LD and TEI author: only the last bracket (the dates) is cut, so "Judah Aryeh (Leone)
  Modena (1571–1648)" gives "Judah Aryeh (Leone) Modena", not "Judah Aryeh" (`postbuild.strip_dates`).
- `citation_pdf_url` on the home page of a work in several PDFs: the first volume's PDF (the tag takes one URL).

## 0.17.1 (19-Dec-2026)

- PDF: a file over 30 MB is printed again as two halves (and so on), instead of no PDF (Bochart's parts 1–87 gave
  35 MB in 0.17.0, so Bochart had no PDF).

## 0.17.0 (19-Dec-2026)

- New download files, made by `oskit.export` with the others: `<base>.pdf` (the whole work; new module `oskit.pdf`,
  printed by headless Chrome, page numbers and bookmarks by PyMuPDF), `<base>-aligned.csv` (one row per paragraph)
  and, for the readers aligned by `oskit.seg`, `<base>-sentences.csv` (one row per sentence pair). See README,
  "Downloads". The TXT, TEI and EPUB files do not change. `export.units()` gives more fields (note, page, inline
  HTML, sentence pairs); the `export` extra needs PyMuPDF.
- `oskit.validate` also checks the PDF and the CSV files.
- EPUB (from the owner's test with Send to Kindle): a copy under a readable name, "<Title> - <Author>.epub" (Send
  to Kindle takes the title from the file name; the footer links it; the hyphenated name stays for old links);
  `book_title()` cuts at the first comma only when the part before it is the author ("Mishnat Eretz Yisrael, The
  Tractate Introductions"); `author_name()` keeps an inner parenthesis ("Judah Aryeh (Leone) Modena"); the cover is
  1600 x 2560 (Kindle's ratio) with the author line wrapped; links on the title page (site, scans, licence, DOI); a
  contents page after the title page, from the reader's contents page (volumes, sections, numbers), each line a
  link, marked as the TOC landmark and in the OPF guide; "Read this chapter online" at the head of each chapter;
  the printed pages as a page list (nav page-list and the NCX pageList; "II 57" where the contents page groups the
  parts by volume), so Kindle can show page numbers; an NCX for older readers.
- A long work gets one PDF per volume (`<base>-vol1.pdf` ...; Weiss whole was 57 MB and 10 minutes in one file).
- `oskit.postbuild`: the footer lists the PDF and the CSV files; the tag `citation_pdf_url` on each page of a work
  whose build made a PDF.
- New module `oskit.citation` (from the site's `tools/citation_files.py`, which is now a wrapper) and
  `data/keywords.json`, the one place for the subject keywords. `build-reader.yml` writes `CITATION.cff` and
  `.zenodo.json` at each build and commits them when they changed ("Citation files (CI) [skip ci]"); the caller's
  `build.yml` must grant `contents: write`. New inputs `pdf` and `citation` (default true). The workflow also checks
  out `assets/fonts/` of the site repo, for the PDF.

## 0.16.1 (19-Dec-2026)

- Google Scholar tags: a second `citation_language` tag (or a third) with the language of the source text, after
  `en`: `postbuild.source_langs(work)` reads work.json `source_lang` as a code or as names ("Hebrew and Aramaic" ->
  `he`, `arc`; "Judeo-Arabic and Aramaic" -> `jrb`, `arc`; `syr` -> `syc`, Classical Syriac; none -> `he`; a
  catalogue has none). `postbuild.ISO3` gives the ISO 639-3 codes, for the site's `tools/citation_files.py`
  (CITATION.cff `languages`, .zenodo.json). No other change of the pages.

## 0.16.0 (18-Dec-2026)

- The reading fonts come from the site itself (`/assets/fonts/` in the site repo, the `@font-face` rules at the top
  of `assets/os.css`): no page asks Google Fonts for Noto Serif, Noto Serif Hebrew, Frank Ruhl Libre or David
  Libre. The page heads in `oslib` have no font links, and the post-build pass takes such links out of pages that
  still have them (`postbuild.own_fonts`). A link that also asks for another family (Syriac and Arabic in Lewysohn
  and Loew) keeps only that family.
- New module `oskit.validate`: checks every EPUB and TEI file of a reader's downloads (structure, well-formed
  pages, links inside the book, ids). The reader workflow runs it after `oskit.export` and stops on an error.
- README: a second diagram, of the parts of the kit that one reader goes through (`docs/reader-pipeline.svg`).

## 0.15.0 (18-Dec-2026)

- `oskit.seg` takes four more readers: the *Arukh*, Tzitzat Novel Tzvi, Zunz's *Vortraege* and Weiss. New settings:
  `SRC = "de"` (a source in Latin letters), `STOPS_SRC` (a colon as a stop), `SRC_TOKENS_AFTER_STOP`, `OPEN` /
  `CLOSE`, `ABBR`, `STARTERS`, `REFJOBS_ALL_ROWS`, and the method `norm` (how a word of the source is compared).
  Each reader gives the same files as its old scripts. One message differs in Tzitzat Novel Tzvi: the count of
  rows in the summary line of `apply`.
- Not moved, on purpose: Ma'agal Tov and Krochmal. Their alignment works in another way (the English is cut and
  the Hebrew follows by its first words), so they keep their own scripts.

## 0.14.0 (18-Dec-2026)

- New module `oskit.seg`: the sentence alignment of a part (the pieces of both sides, the file
  `data/seg/part-NN.align.txt`, the commands `dump`, `check`, `apply`, `refjobs`, `refapply`). It was a pair of
  scripts (`seg_align.py`, `seg_agent.py`, about 430 lines) copied from reader to reader. A reader now has a
  subclass of `seg.Aligner` of a few lines with its own rule (`DASH`, `WORDS`, `rows_of`, `split_row`). Moved:
  Frankel's *Darkhe ha-Mishnah*, Rapoport's *Toladot*, Even Bohan. For each, every command on every part gives the
  same files and the same messages as before (609 results compared).
- New module `oskit.play`: the builder of a play in verse. Ramhal's *Ma'aseh Shimshon* and *Migdal Oz* had two
  copies of one script (267 lines each); each now has settings and a subclass for its labels. The pages are the
  same byte for byte, but for one correction: the tooltip of a note call in *Ma'aseh Shimshon* showed a backslash
  ("the editor\'s note 15").
- The last five readers publish through the kit's workflow (Emden, Hyman, Bochart, Me'or Einayim, Barhebraeus):
  their pages are committed, so their `build.yml` has `build: "true"`. No change of kit code was needed. All 29
  readers now make their own downloads and search index, and `readers.yml` tests a kit change on all of them.

## 0.13.0 (18-Dec-2026)

- `oskit.prose` takes four more readers: Frankel's *Darkhe ha-Mishnah* and *Mevo ha-Yerushalmi*, Even Bohan and
  Glikl (six in all). New settings: `SPLIT_AT` ("heading"), `FN_SEQ = "all"`, `CITE = False`, `OWN_CSS`,
  `FOREIGN_GUARD`; `STEM_RE` now also rules the page specs (`p006b`). A reader with something of its own makes a
  subclass in its `build_site.py` and changes a small method: `toc_html`, `row_class`, `he_sentences`,
  `fmt_he_sentence`, `part_about`, `extra_pages`. Each reader builds the same pages, byte for byte, as before.
- Not moved, on purpose: Kaftor va-Ferah. Its footnotes work in another way (a note on the next page, a repeated
  call, a page mark inside a note); the builder would need a special case for each.

## 0.12.0 (18-Dec-2026)

- `oskit.prose`: the standard builder of a prose reader, taken from the build scripts of Maggid Meisharim and
  Ari Nohem (the same script but for one line). A reader gives its settings in `scripts/config.py` (new key
  `PART_ABOUT`, the paragraph "About this text" of a part page; optional `STEM_RE`, `CALL_RE`, `FN_SEQ`) and its
  `build_site.py` only starts the builder. Both readers build the same pages, byte for byte, as with their own
  scripts. The other readers of this family (Frankel, Even Bohan, Glikl, Tzitzat Novel Tzvi, Kaftor va-Ferah) move
  one at a time; each needs a setting or a hook that the builder does not have yet.

## 0.11.0 (18-Dec-2026)

Removals, no change of the pages.

- `build-reader.yml`: `compare` is off by default (it is only for the move of a reader to CI), so a reader's
  `build.yml` needs no `compare: false` line.
- `build-reader.yml` does not check out `downloads/<slug>` of the site repo: the build makes its own download files.
- `scripts/bump_kit.py` is gone: every reader names the moving tag `v0`.

## 0.10.0 (18-Dec-2026)

**The download files and the search index are made by the reader's own build on GitHub Actions**, not on the
owner's laptop.

- `oskit.export` (moved from the site's `tools/export.py`) and `oskit.search_index` (new module, the same index as
  the site's `tools/search_index.py`). `build-reader.yml` runs them after the build and then runs the post-build
  pass again. The files are published with the reader: `/<slug>/downloads/` and `/<slug>/search.json`. Input
  `export: false` turns the step off. The kit installs with the extra `oskit[export]` there.
- `oskit.postbuild` takes the download files from `<pages>/downloads` when the build made them (links
  `/<slug>/downloads/...`), else from the site repo as before (`/downloads/<slug>/...`): a reader that is not
  built on GitHub Actions is not changed.
- So a new part has its download links, its place in the chapter pager and its search results at once, with no
  local site build. Checked on Krochmal: the files are byte for byte the files that the laptop made, and no page
  changed but for the addresses of the download links.
- The cover of the EPUB uses Noto Serif on GitHub Actions (Georgia and Frank Ruehl on Windows): the cover image
  of a work differs a little from the one made on the laptop.
- No change of the pages of the readers on disk (rebuild of 24 readers).

## 0.9.1 (18-Dec-2026)

No change of the built pages. The way a release reaches the readers changed:

- **The readers follow the moving tag `v0`**, not a fixed version: a release moves the tag, and no reader needs
  a commit (before: 24 commits of `build.yml`, and a clone with another session's files kept its reader on an old
  kit; on 18-Dec-2026 seven readers were on v0.6.0 or v0.7.1 for that reason).
- **`readers.yml`** (new workflow): on a push to `main`, every reader of the organisation is built from GitHub
  with the kit of the commit and checked (`oskit.check --live`), with no deploy. First run: 24 readers, 3 minutes,
  all green. `build-reader.yml` has a new input `repository` for it.
- `scripts/list_readers.py` (the readers, found on GitHub), `scripts/start_builds.py` (starts every reader's
  build). `scripts/bump_kit.py` takes `v0`.
- README: "Release".

## 0.9.0 (18-Dec-2026)

From the SEO check of 18-Dec-2026 (3,472 pages crawled). On the readers on disk: no change of any text.

- **Page titles are unique.** The cut of a long `<title>` gave 15 pages in 5 groups the same title ("Gate 11: The
  inquiry of the…" four times). When the cut gives 2 or more pages of a work the same title, those pages now get
  the cut that keeps a closing number ("Gate 11: The inquiry of the… (2)"), and if that is still not unique, the
  full title (`postbuild.short_title`, `postbuild.unique_titles`). On disk: 15 titles changed (Krochmal 10,
  Kaftor va-Feraḥ 3, Meiri 2).
- **`oskit.lastmod`** (new; CI only, a step of `build-reader.yml` before the upload): writes `lastmod.json`
  beside the built pages, with a hash of each page's text and the day it last changed, compared with the live
  file of the last deploy. The site's daily workflow reads it and writes the sitemap: a new page is in the sitemap
  within a day with no local site build, and `<lastmod>` is the date of the page, not of the whole reader
  (before: 32 of 34 sections had one date for all their pages).
- **`oskit.crawl`**: a new warning for a page that the site links to but the sitemap does not list.
- The "This chapter" download links have `rel="nofollow"` (the chapter files are the page's text again; the
  site's `robots.txt` now closes `/downloads/*/chapters/`).
- JSON-LD of a work's home page: the `Book` name is the title without the author ("Moreh Nevukhei ha-Zeman";
  the author has a field of their own), with `image` and `sameAs` (the repository, the DOI). The site's own
  pages (About, Help, Next, Resources) get a `BreadcrumbList`.
- `og:locale` on every page; `preconnect` to the font hosts on a page where this pass adds the font sheet.
- Not done, with the reason (see the SEO check, findings 4, 5, 9, 10): the font sheet stays render-blocking (to
  load it late would show every page in the fallback face first); the 70-character limit of titles and the
  wording of the home titles are the owner's choice; `width`/`height` of scan images and the short descriptions
  of the Hyman pages are written by those readers' own builders.

- `scripts/bump_kit.py`: lists, or sets, the kit version in the readers' `build.yml` (both places).
- `HYGIENE-2026-12.md`: the code hygiene check of 18-Dec-2026.

## 0.8.0 (18-Dec-2026)

- `oskit.cite` links more midrash citations, each checked against the Sefaria text on disk: Midrash Rabbah by the
  Hebrew name as well as the English one ("Bereshit Rabbah 68", "Vayikra Rabbah 22"), Rabbah on the five scrolls
  (Kohelet / Ecclesiastes, Shir ha-Shirim / Song of Songs, Eikhah / Lamentations, Ruth, Esther), the forms
  "Genesis Rabbah, ch. 12" / "section 12" / "parashah 12", "Sifrei Bamidbar 157" / "Sifre on Deuteronomy § 48",
  and "Avot de-Rabbi Natan ch. 4" (not version B). A Rabbah chapter that Sefaria does not have gets no link (before,
  the five Torah Rabbot were linked with no check). On the built pages of the readers on disk: 571 new links in 12
  readers (Weiss 348, Krochmal 64, Frankel Darkhe 41, Arukh 40, Maggid Meisharim 39), one wrong link removed
  ("Genesis Rabbah 186"), no change of the text. Not linked yet: see the docstring of `cite.py`.
- The CI corpora list (`data/sefaria_manifest.json`) has `Avot DeRabbi Natan` (the cache key changes: the first CI
  build of each reader on this version fetches the corpora again).
- `scripts/rebuild_readers.py` compares the content of the built pages before and after each build (SHA-1), not
  `git status`: the pages of 23 readers are git-ignored since the move to CI, so the old check could not see a
  changed page. It runs the build command of each reader's `build.yml` (Immanuel, Taḥkemoni, Lewysohn, Löw are now
  covered), 4 builds at a time, prints the seconds of each build, and can keep the old pages (`--before DIR`).
  Measured: 22 readers in 295 s before, 24 readers in about 120 s now.
- Removed: the unused name `oslib.TOOLS`.
- `oslib.warn_rows`: `*Title*` in the text of a ⚠ note is shown in italics (it was shown with the asterisks).
- `oskit.check`: a new warning for marks of the source files that a build script left in the text of a page
  (`check.stray_marks`): a row mark at the start of a paragraph (`+ `, `> `, `# `), `**bold**`, `*italics*`, a note
  call `[^3]`, a token `{page:...}` or `⟦4⟧`. Text in `<code>` and `<pre>` is not looked at; a lone `*` or `**` is a
  sign of the print. The post-build pass prints the first eight for a reader, so a local build shows them at once.
  Found on the first run (17-Dec-2026): Krochmal's continuation rows began "+ " (corrected), and marks in seven
  other readers (Hyman 214, Ma'agal Tov 7, Immanuel 3, Ari Nohem 2, Glikl 2, Frankel Darkhe 2, Mishnat Eretz
  Yisrael 1).
- The footer's "Report a mistake" link opens the correction form in a new tab (`target="_blank"`), so the reader
  keeps their place (openseforim/kaftor-va-ferah#1). `os.js` on the site does the same at run time for every
  GitHub new-issue link, so the readers have it before the next kit release.

## 0.7.1 (16-Dec-2026)

- `oskit.talmud_seg`, Yerushalmi links: the Mishnah block of a halakhah (segment 1, "משנה: ...") is used only when
  no Gemara segment matches clearly (Arukh, ורד: "Yerushalmi Shevi'it 7:2" went to 7:2:1, the Mishnah, not to
  7:2:7); a stock phrase is counted over both Talmuds (the Yerushalmi alone is too small a bar). Bavli links do not
  change. On the built pages: Weiss 17 and Frankel Darkhe 1 Yerushalmi links change, the Arukh's row 12 goes to
  7:2:7. New option `python -m oskit.talmud_seg <docs> --again` (measure a rule change on built pages).

## 0.7.0 (15-Dec-2026)

- New module `oskit.talmud_seg`, called by the post-build pass: in every row (`div.row` with `p.en` and `p.he`), a
  single-side Bavli link (`Nedarim.8b`) or a Yerushalmi halakhah link (`Jerusalem_Talmud_Taanit.2.12`) is pointed
  at the Sefaria segment that holds the quotation (`Nedarim.8b.3`, `Moed_Katan.28b.5-6`), where the row's Hebrew
  shares a clear run of words with one segment (>= 3 words, unique, not a stock phrase or a cut name; see the
  module's docstring). The text of the link does not change. Moved here from the Arukh reader
  (`scripts/seg_refs.py`, deleted). Off for a work with `"segment_links": false` in `work.json`, or for a run with
  `OSKIT_SEGMENT_LINKS=0`. Counts with `python -m oskit.talmud_seg <docs> --report`.
- The footer's "Report a mistake" link opens the correction form (`correction.yml` in the org repo
  `openseforim/.github`) with the passage filled in. (`os.js` on the site does the same at run time, so the readers
  have it already.)

## 0.6.0 (15-Dec-2026)

- The workflows use the current major versions of the GitHub actions (Node.js 24): checkout v7, setup-python v7,
  cache v6, upload-artifact v7, upload-pages-artifact v5, deploy-pages v5. From upload-pages-artifact v4, files whose
  names begin with a dot are not published; the readers have none but `.nojekyll`, which a workflow deploy does not
  need.

## 0.5.2 (15-Dec-2026)

- `oskit.postbuild` stops with an error when the pages folder does not exist or has no HTML page (before, a wrong
  path did nothing and the build passed; found by the pre-deploy check on the first CI builds of Lewysohn and Löw).

## 0.5.1 (15-Dec-2026)

- Workflow input `pip`: more packages for a reader's build (Lewysohn and Löw import `requests` through their fetch
  scripts).

## 0.5.0 (15-Dec-2026)

- New module `oskit.crawl`: crawl of the live site (every sitemap page, and every file those pages link to on the
  site). Errors: a page that does not answer 200, a sitemap page that redirects, no title, bad JSON-LD, a broken link
  or image. Warnings: canonical not the page's URL, no description, several h1, thin pages. Run weekly by the site
  repo's workflow `crawl.yml`.

## 0.4.0 (15-Dec-2026)

- New module `oskit.check`: checks of the built pages before a deploy. Errors: a page without a title, JSON-LD
  that does not parse, work.json missing or bad, a link or image inside the reader to a file the build did not make,
  a missing download file; with `--live`, a page of the live sitemap that the build lost, or a page whose text fell
  below 75% of the live page's. Warnings: missing anchors, thin pages, no description or canonical, images without
  alt. All 21 readers on disk pass (2 warnings: Even Boḥan note 322, missing in the print; Lewysohn note mark 70).
- Workflow `build-reader.yml`: step "Check the built pages" (inputs `check`, default true, and `allow-shrink`).

## 0.3.0 (15-Dec-2026)

- New module `oskit.sefaria`: calls to the Sefaria API with the project's key in the `x-api-key` header (key from
  `OSKIT_SEFARIA_KEY`, `OSKIT_SEFARIA_KEY_FILE` or the git-ignored `.secrets/sefaria-api-key.txt`). `get`, `post`,
  `text` (v3 texts), `knn_search` (semantic search, needs the key); `python -m oskit.sefaria check`.
- Workflow `sefaria-check.yml` (run by hand): the same check in CI with the secret `SEFARIA_API_KEY`.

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
