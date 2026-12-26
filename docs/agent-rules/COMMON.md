# Rules for every agent of «work»

Reader: `«D:\...\reader»`. Pieces: `data\pieces\`. Scans: `«data\raw_scans\pNNN.jpg»` («pages on disk; the file name is the printed page»).
Live chapters (the model for style, names and terms): `data\entries\*\en.json`; begin with `«slug of the best chapter»`.
Read also `openseforim-kit\docs\TRANSLATION-RULES.md` (the English) and the files that your prompt names, each to its last line.

## The files

- A piece `<slug>.<k>.json` is a list of rows `{"para": 3, "type": "body", "«de»": "...", "en": ""}`; a footnote has `"note": 3` in place of
  `"para"`. Paragraphs and notes count through the whole chapter.
- **The source text is never changed.** Rows of one paragraph may be joined or cut at another place; joined, the source stays the same. A
  correction goes into the list `<slug>.<k>.doubts.json`:
  `{"page": 97, "para": 5, "reading": "...", "reason": "...", "fix": "old -> new", "fix_en": "old -> new", "seen": "scan"}`.
  - `para` is a number, or `"note 3"`. The left side of a fix stands **exactly one time** in its paragraph, inside one row: take a
    neighbour word with it. `"all": true` = at every place of the paragraph.
  - `fix` changes the source, `fix_en` the English. `seen` is `"scan"` or `"sense"`. Without a fix, the entry is an open place.
  - Words that hold `;` or ` -> ` themselves: write the fix as pairs, `[["old", "new"]]`.
  - A false footnote: `"drop_note": 3`, and a fix that takes its mark out of the text on both sides.
- Translator's notes: `<slug>.<k>.tn.json`, `[{"id": "1a", "text": "..."}]`, with the call `{tn:1a}` in the English. See NOTES.md.
- Both sides of a row have the same page marks `[p. 97]`, footnote marks (`*)`, `^{1})`), `[?]` and drawings (`<img ...>`: copy the row as
  it is), in the same order, and balanced tags.
- A footnote mark is `^{1})`. The form `^{1)}` is a list number and gets no link. Every note has one mark, in the order of the print.
  When you set or move a mark, use a number that does not stand on that page yet: two marks with one number link to the wrong note. The
  mark at the note and the mark in the text are of one kind (a star or a number).

## Work

- Your own files (scripts, lists, cut pictures) go to `data\pieces\w\<piece>\`, never to a shared folder under a plain name. Change no
  file of another piece, and nothing outside `data\pieces`.
- Save to the piece in steps: nothing may be lost if you stop.
- **Terms:** one form for one name or thing. The live chapters decide; then `w\«family»*.terms.md`. Write your own additions to
  `w\<piece>.terms.md` early, and read the terms files of the neighbour pieces at the start and before the end.
- **Python only from a script file**, with a time limit: `timeout 60 py -3.13 -I file.py </dev/null`. Never `py -`, `py -I -`, `py -c` or a
  heredoc into Python: it waits for input for hours. A script that prints begins with `sys.stdout.reconfigure(encoding="utf-8")`.
- No git command that changes anything, no commit, no publishing, no `merge` without `--dry`. No network.
- **A tool call that is denied is left alone.** Do not do the same thing another way; do the rest, and name the step in your report.
- Leave no command running in the background.

## Reading and checking

- **Do not write a crop script.** `py -3.13 -I -m oskit.pagework view data\pieces\w\<piece> <scan>` cuts a page into 4 strips;
  `--y 40-43 --x 20-60 --zoom 5` enlarges a line or a word; a page of a PDF is `book.pdf#113`. Read a strip once and settle all its places.
- **Every `[?]`, and every Syriac, Arabic and Greek word, also one without a mark of doubt, is read again on the enlarged scan**, letter by
  letter: machine-made text has invented words in rare scripts. Then look for it in a dictionary («Payne Smith, Bar Bahlul, Lane, Liddell-Scott:
  files and page offsets»). A reading that no source confirms keeps its `[?]` in both languages.
- Every citation of the Bible, Mishnah, Tosefta, Talmud, Targum, Midrash and codes is checked in the text on disk
  (`tools\corpus_find.py`, `--batch` for many). A match in a machine-read text is only a lead.
- **"The author is wrong" needs the text itself on your screen.** Think first of another edition, another count, another reading.
- **"Not on disk" needs a real search**: `CORPORA-ON-DISK.md`, «the reference folder of this work», and `corpus_find.py --list <name>`. Name in
  the report what you looked for and where. A reference that you looked for and did not find goes into the doubts too.
- A misprint of the book stays in the source ("So in the print", no fix); the English has the right form.

## The end

- `py -3.13 scripts\pieces.py check <slug>.<k>`: 0 errors; read every warning. When all pieces of the chapter are there:
  `py -3.13 scripts\pieces.py merge <slug> --dry`.
- A short report, at most 12 lines: rows done; the result of the check; the number of doubts, fixes and translator's notes; senses that rest on
  general knowledge only; places that are not certain; works needed and not found after a real search; steps left out.

## This work

«citations, abbreviations, addenda and corrections of the author, known faults of the source text, works on disk with page offsets»
