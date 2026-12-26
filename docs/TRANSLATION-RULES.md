# Rules for the English of every reader

One copy of the owner's rules, for every translation brief: a reader's `BRIEF.md` says "read
`openseforim-kit/docs/TRANSLATION-RULES.md`" and then gives only what is special to that work (its pages, layout, names,
terms). A rule in the reader's own brief wins over this file. Collected 22-Dec-2026 from `judaica/AGENTS.md`, the site's
`NEW_READER.md` and the briefs of Rapoport, the *Arukh*, Zunz, Weiss and Sasportas. New rule: change it here first.

`py -3.13 -I -m oskit.lint <reader> --part N` finds the places marked **[lint]**: read each one, the tool only points.

## Style

- **Close, literal, academic, conservative.** Keep the images of the source, and its order where English allows. No rhyme,
  flourish or recasting; no omission; no explanation inside the sentence. The English must still be clear, correct,
  modern sentences.
- *Exception:* the German works of Zunz have their own approved style (plain modern English, long sentences cut); see the
  brief there.
- **Close is not word for word** (owner, 26-Dec-2026, on Krauss's *Archäologie*: "The prose of the translation seems a bit odd", for "fall under a
  different point of view" and "an ever-proven dwelling place"). An idiom, a compound or a German clause gets its sense in natural English: read each
  sentence alone, without the source, and write it again when an English scholar would not write it so. The content, the certainty and the
  images of the author stay. Modern scholarly prose (German above all) needs this most; examples in `krauss-archaeologie\BRIEF.md`, "Natural English prose".
- One English block for each unit of the source, in the same order.
- One name, one spelling, in the whole work: search the earlier parts before you choose a form.
- Book titles in italics, transliterated (*Sefer ha-Madda*, *Ḥemdat Yamim*); chapter names of the Talmud too (*Ellu Hen
  ha-Lokin*). Tractates and biblical books are not in italics. Tractates have Sefaria's spelling (Bava Metzia, Beitzah).
- "The Torah", not "the Law". Transliterated words in italics.
- A foreign word that stays in the running English gets its translation at least the first time in each chapter, in square
  brackets: *rummān* [pomegranate] (owner, 23-Dec-2026). Not needed when the sentence itself explains it.
- On the page: no "draft", no "not reviewed", little hedging. Real doubts get a `⚠` note.

## Names of peoples, lands and languages **[lint]**

| In a medieval or later writer | English |
|---|---|
| ישמעאלים, בני ישמעאל | "Muslims" (religion, law, rule, a king); "Arabs" (the people, their speech, their sciences) |
| לשון ישמעאל, לשון הגר | "Arabic" |
| ארץ ישמעאל | "the land of the Arabs" or "the Muslim lands" |
| אדום; המשיחיים (Weiss) | "the Christians", "the Christian lands"; never "messianic" |
| לשון הקודש | "Hebrew" |
| מערבי | "Maghrebi" (but בני מערבא in the Talmud = the Land of Israel) |
| כותבי הדורות, סופרי הדורות | "the chronographers"; חוקר הדורות: "the historian" |

Not changed: biblical Ishmael, Edom and Hagar; Edom for Rome in the Talmud; a person named Ishmael; a passage that asks what
the old name means (keep the name there, and gloss it once if it helps).

- **Names out of a German book get English spelling** (owner, 26-Dec-2026, on Krauss's *Archäologie*: "need to anglicize the German transliteration of proper
  nouns"). A German author writes Arabic, Hebrew and other names by German sounds: j = y, dsch or ǧ = j, sch or š = sh, ch or ḫ = kh, tsch = ch, z (for צ) = ts, ḳ = q.
  Ed-Dhaharijeh → Ed-Dhahariyeh; Jabrûd → Yabrûd; Chirbe → Khirbe; Jehuda → Judah; a well-known name in its usual English form. The same for transliterated words in the running text
  (*Mišna* → Mishnah). Not changed: titles of books and articles, names of modern authors, quotations in another language. After a part is finished, search its English for `j`, `sch`, `ḳ`, `š`, `ǧ` in names.

## Dates **[lint]**

Every date in a Jewish era has the common-era year in square brackets, a repeated date too, and also a chronogram.

- Creation era: CE = year − 3761 / − 3760, as a double year: `4866 [1105/6]`. A full date gets its day: compute it, do not guess.
- Seleucid era (מנין שטרות): CE = year − 312 / − 311; call it "the Seleucid era". Before the common era: `[312/311 BCE]`.
- After the Destruction: creation year = year + 3828.
- A century or a millennium too: the sixth millennium begins in 1240 CE.

## Quotations and references

- The end of a quotation (עכ"ל, ע"כ, עד כאן): the quotation marks are enough. "Thus far his words" stands only where there are no
  marks. **[lint]**
- A reference stands in `[gray brackets]` with the full English name: `[Eccl 2:13]`, `[Sanhedrin 97a]`, `[Genesis Rabbah 12:3]`,
  `[Mishnah Shabbat 6:1]`. One work in a bracket, so that each becomes a link. An echo has `cf.`; two common words are not an
  echo.
- **Check every reference in the text on disk** (`judaica/tools/corpus_find.py`, `--batch` for many; `oskit.verses check` for the
  Bible), never from memory. A shared word is not proof: read the passage. A missing text can be fetched
  (`judaica/tools/fetch_sefaria_texts.py`): an agent that needs a work that is not on disk names it under "Works needed on disk"
  in its report and in its last message, with the places that need it, and does not cite it from memory.
- **A strange phrase is first a quotation, then an error.** Search it in the Talmud, Mishnah, Midrash, Targum and prayer book before
  you emend it or mark it as doubtful.
- **A word marked with gershayim may be a pun**, not an abbreviation: a changed letter, a hidden name, a number. Count every number
  that the text claims.
- Read the footnotes of the edition before you write "not identified".

## The Hebrew

- As printed: spelling, abbreviations, punctuation, also a misprint (translate the sense and say so in a note). The image
  decides, never the OCR and never memory.
- Drop running heads and catchwords. **[lint]** for a catchword kept twice.
- Letters that are nearly alike (ס/ם, ת/ח, ב/כ, ד/ר, ג/נ, ה/ח): look at a close crop, and at the sense.

## Notes

- `⚠n` = an uncertain reading or rendering, numbered from 1 in each part, with a note that says what is uncertain and why.
  **[lint]**
- Lettered translator's notes (where the reader has them): one to three sentences, only where the reader needs help. No guess
  about a person, place or date without a source that you opened. The words of `after` stand one time in the row and do not
  run into an italic title.
- When to write a translator's note (owner, 25-Dec-2026, for `loew`; good for every scholarly work): a reference that leads to the
  wrong place; a slip of the print that matters to the reader; signs or numbers that are not clear from the page; a name or thing on
  which the sentence depends; a statement that later work has overtaken, with the source. As a rule not more than one for 400 words.
  A note that only corrects a number is no note: put it in square brackets in the text ("Joshua 19:17 [19:7]").
- A correction that the author himself prints elsewhere (addenda, errata) goes into the English; the source stays as printed.
- Credit is added by the build.

## Foreign words and verse

- A foreign word is in italics and has its sense in square brackets at the first place in the chapter. If the sense is not certain,
  give no gloss and list the word as open.
- Verse that the author gives in the language of the book: a literal translation, line by line. Verse in a third language (Yiddish,
  Latin, old German): the original stays in italics, with a literal English line in brackets.
- A letter that only numbers a variety ("A. rosea b. Sibthorpii", "β. repens", "var. β laxa") becomes "var." in the English: *A. rosea* var. *Sibthorpii*. The source text keeps the letter. Exception: a sentence about how an author writes the name.
- Two authors of a botanical name are joined with "&" in the English, not "et": *Abutilon fruticosum* Guill. & Perr. (the source text
  keeps "et"; so do titles and Latin quotations).
- An abbreviated title or name is written out in the English when it is certain ("Yoreh De'ah 87" for "JD. 87"); otherwise it stays
  as printed.
- *sc.*, *scil.* (scilicet) → "i.e.", and the word that follows is translated: "*singulares* (i.e. *equites* [horsemen])" (owner,
  26-Dec-2026).

## Checks before the reviewer

    py -3.13 -I -m oskit.pagework check <reader> NN     # units and blocks, footnotes, note anchors, and the lint

A second agent that did not make the part reads all of it against the scan and the source. The sentence pairs
(`oskit.seg`) come after the text is final.
