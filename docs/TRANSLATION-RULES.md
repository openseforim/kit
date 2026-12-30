# Rules for the English of every reader

One copy of the owner's rules, for every translation brief: a reader's `BRIEF.md` says "read
`openseforim-kit/docs/TRANSLATION-RULES.md`" and then gives only what is special to that work (its pages, layout, names,
terms). A rule in the reader's own brief wins over this file. Collected 22-Dec-2026 from `judaica/AGENTS.md`, the site's
`NEW_READER.md` and the briefs of Rapoport, the *Arukh*, Zunz, Weiss and Sasportas. New rule: change it here first.

`py -3.13 -I -m oskit.lint <reader> --part N` finds the places marked **[lint]**: read each one, the tool only points.

## Style

- **The reader** is an educated person with no Hebrew and no training in rabbinics. The model: a translation that a scholar makes for general readers.
- **Natural and close** (owner, 28-Dec-2026; this replaces "close, literal" of 05-Dec-2026). **Keep everything the author says; do not keep the grammar in which the
  source says it.** Kept: every statement, the degree of certainty, the images, the irony, the echo of a verse, the order of the argument. Not kept: the word order, the
  chains of "and", the idioms and the prepositions of Hebrew or German.
- **Not allowed:** an omission; an added idea or adjective; a stronger or weaker claim; an explanation inside the sentence; added rhyme. The owner's example, an inn that
  overcharged (הרבו אשמה ולקחו הרבה): not "they sinned greatly and took a great deal", not "the innkeepers fleeced us shamelessly", but "At the inn they 'incurred much guilt'
  [cf. 2 Chr 33:23] and charged us a great deal."
- **Two readings.** First read the English alone, without the source, and write again each sentence that an English scholar would not write. Then compare with the source:
  nothing may be lost. How: "Natural prose, exact terms" below; more examples for German: `krauss-archaeologie\BRIEF.md`, "Natural English prose".
- **Before you smooth a strange phrase, search it** (`corpus_find.py`). If it echoes a verse or a saying, keep the echo in the English and give the reference.
- A long sentence may become two or three inside the same unit. A good sentence stays as it is.
- Verse and rhymed prose: line for line, in clear modern English, with rhythm where it comes by itself. A pun gets a note.
- A dictionary (*Arukh*, Krauss's *Lehnwörter*) may stay closer to the source, because its subject is the word itself.
- One English block for each unit of the source, in the same order.
- One name, one spelling, in the whole work: search the earlier parts before you choose a form.
- Book titles in italics, transliterated (*Sefer ha-Madda*, *Ḥemdat Yamim*); chapter names of the Talmud too (*Ellu Hen
  ha-Lokin*). Tractates and biblical books are not in italics. Tractates have Sefaria's spelling (Bava Metzia, Beitzah).
- "The Torah", not "the Law". Transliterated words in italics.
- **A technical term: English first, then the term**, at the first place in each chapter: "verbal analogy (*gezerah shavah*)". After that, use one of the two, always the
  same one. A list of terms gets English for every item. No gloss for words that English readers know (Torah, Talmud, Mishnah, midrash, Sabbath, rabbi).
- A foreign word of another language that stays (*sbirri*, *rummān*) has its sense in square brackets at the first place in the chapter: *sbirri* [constables] (owner, 23-Dec-2026). Not needed when the sentence itself explains it.
- Hours, money, measures and offices of the period get a short note where the sentence cannot be understood without it.
- On the page: no "draft", no "not reviewed", little hedging. Real doubts get a `⚠` note.

### Natural prose, exact terms: a scholar who writes for a popular audience of today

The owner on Bacher's chapter on Hillel, 30-Dec-2026. On the first version, complete and correct but made phrase by phrase: "translation by scholar for a popular contemporary audience,
the prose should be natural and not stiff/archaic/germanic". On the second, which was rewritten freely: "a bit *too* loose now", for example "language of Babylonia" for *babylonisches Idiom*, which
is "Babylonian dialect". So: **the sentence is English, the terms and the claims are the author's.** This holds for the running text and the notes of every scholarly work.

**The first means is the order, not the vocabulary** (owner, 30-Dec-2026, when he approved the third version): "better to simply change sentence order and break up long sentences, than to make
significant changes in words". So first cut and turn the sentence, with the author's words; only then change a word that is still stiff.

**Free: the sentence.** Cut a long German period into two or three sentences. Put the person who acts first, and the main point before the concession ("can be considered credible, even though ...").
Make a noun chain into a verb. Leave out old connecting words (the latter, aforementioned, whereby, likewise, in the course of which). No contractions, no slang.

**Not free: the words that carry the meaning.**
1. A term gets its exact English equivalent, not a paraphrase or a simpler word: *Idiom* dialect, *Tautologie* tautology, *epochemachend* epoch-making, *exegetisch* exegetical, *Dekalog* Decalogue,
   *Controverse* (of two sages) dispute, *Norm* norm, *Anekdote* anecdote, *selbständig* independent.
2. An image or a strong word of the author stays: "the stamp of authenticity", "the ripest practical wisdom", "tangible proof".
3. A statement stays a statement: no rhetorical question that he does not ask (and his own question stays a question).
4. The same certainty, and every small word that carries sense: "here too", "probably", "immediately", "himself".

| German | Too stiff | Too loose | Right |
|---|---|---|---|
| daß er sie im babylonischen Idiome gesagt habe | that he spoke them in the Babylonian idiom | that he spoke them in the language of Babylonia | that he spoke them in the Babylonian dialect |
| die scheinbare Tautologie in Maleachi 3, 18 | wants elucidation of the apparent tautology | asks about an apparent redundancy | asks for an explanation of the apparent tautology |
| für die epochemachende Stelle … zeugt zur Genüge die Thatsache, daß … | his epoch-making position is sufficiently attested by the fact that … | one fact is enough to show that he opened a new era | his epoch-making place in this field is shown clearly enough by one fact: he was the first to … |
| war so wenig anerkannt, daß er die Gegner erst dann überzeugt, als er dieselbe … als überkommen hinstellt | was so little recognized that he convinces his opponents only when he presents it as one received from … | carried so little authority that his arguments did not persuade his opponents | was so little accepted that he convinced his opponents only when he added that he had also received this view from … |
| Was der Sinn und Ursprung jener Namen sei, läßt sich vielleicht noch ergründen | As for the meaning and origin of those names, they can perhaps still be discovered | What do these names mean, and where do they come from? | The meaning and origin of these names can perhaps still be discovered |
| wird es zwar nicht ausdrücklich gesagt, aber es ist leicht denkbar | we are not expressly told that it was also based by him on a verse | | We are not told explicitly that he based it, too, on a verse, but it is easy to imagine that he did. |
| kann, wenn auch durch keine Parallelstelle unterstützt, als glaubwürdig betrachtet werden | although it is not supported by any parallel passage, can be regarded as credible | | can be considered credible, even though no parallel passage supports it |

**After a rewriting for style, compare it with the source once more.** In this chapter the free version had lost or shifted something at thirteen places.

The model chapter: `bacher-tannaiten\data\entries\hillel\en.json`.

### Source grammar in English words **[lint]**

| Source | Not | But |
|---|---|---|
| יצא לנו ש | it follows for us that | this shows us that; it follows that |
| לא נחה דעתם | their minds were not at rest | they were not satisfied |
| תחת ידי | under the hands of | through; in the hands of |
| המאורע שאירע ל | the event that befell | what happened to, between |
| השם, a name of God | the Name | God ("the Name" where the Name itself is the subject) |
| מדעי, in a 19th-century writer | scientific | scholarly ("scientific" for the natural sciences) |
| תוצאות חיים | the issues of life | the wellsprings of life |
| steht / שטייט, of a text | it stands in | it is written in |
| עברנו שתי מעברות | crossed two crossings | crossed at two places |

The lint only points to a place; the context decides.

### House style **[lint]**

- **US spelling** in the English, the notes and the site: honor, color, license, center, traveling, plow. Not changed: quotations and titles.
- **A person has the name that English scholarship uses:** Maimonides, Nahmanides, Solomon ibn Adret, Isaac Alfasi, Rashi. "The Rambam" stays only where the author discusses the name.
- The terms of the calendar and the liturgy have their usual modern form, also in the German works: Rosh Ḥodesh, Sukkot, Passover (owner, 14-Dec-2026).
- A pronoun that can mean two persons is replaced by the name.

## Names of peoples, lands and languages **[lint]**

| In a medieval or later writer | English |
|---|---|
| ישמעאלים, בני ישמעאל | "Muslims" (religion, law, rule, a king); "Arabs" (the people, their speech, their sciences) |
| לשון ישמעאל, לשון הגר | "Arabic"; where the author asks what the old name means: "Arabic [lit. the language of Hagar]" |
| ארץ ישמעאל | "the land of the Arabs" or "the Muslim lands" |
| אדום; המשיחיים (Weiss) | "the Christians", "the Christian lands"; never "messianic" |
| לשון הקודש | "Hebrew"; "the holy tongue" only where the argument or an echo needs the holiness |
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
  echo, and neither is a phrase that the author uses all the time as his own.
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
- **When the English of a line changes, read its notes again**: a note that quotes the old words must follow, and the marks keep their order. A new note between two others moves the numbers that the reader sees, but not the IDs: `oskit.ids map`.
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

## A new edit of an English that is already published

Method of the pilot of 28-Dec-2026 (*Taḥkemoni* gate 1, Weiss part 18, *Ma'agal Tov* diary 10; folder `judaica\english-pilot-28-Dec-2026`): a list of changes, not a new translation.

1. An editor writes `changes.json`: unit, exact old words, new words, kind (idiom, term, error, allusion, clarity, spelling), reason. `apply.py` checks it.
2. **A second reader who did not make the changes** judges each "error" from the source before reading the reason, and takes out each change that lost something or gained nothing. Not optional: in
   the pilot one of the editor's errors was no error, and some thirty changes went out or were put right.
3. The main session looks itself at each change of meaning, and at each changed Hebrew letter on the scan. The owner sees the changes before they are published.
4. `py -3.13 -m oskit.edit <reader> <edit folder>` does the rest, as a dry run (since 28-Dec-2026): text, notes, sentence pairs, kept IDs, index check, build, comparison with the old pages. It stops at a note that
   still quotes the old English, a note link that leads to another note, a name that has left an index, a row without its sentence pairs. Read `report.md`. The same command with `--publish "<message>"` publishes.
   Steps, briefs and an example: `judaica\english-edits\README.md`; the form of `edit.json`: the head of `openseforim-kit\src\oskit\edit.py`.

Expect errors of meaning, not only stiff English: gate 1 had 18 in 384 lines.

## Checks before the reviewer

    py -3.13 -I -m oskit.pagework check <reader> NN     # units and blocks, footnotes, note anchors, and the lint

A second agent that did not make the part reads all of it against the scan and the source. The sentence pairs
(`oskit.seg`) come after the text is final.
