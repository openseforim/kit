# Rules for the agents of a long work: templates

A long work goes through many agents: one translates a piece, a second one reviews the whole chapter. Their rules stand in files, and
the prompt is short. These files are the general part, collected from Löw's *Flora der Juden* (December 2026, some 250 pieces).

| File | For whom |
|---|---|
| [COMMON.md](COMMON.md) | every agent |
| [TRANSLATE.md](TRANSLATE.md) | the translator of a piece |
| [REVIEW.md](REVIEW.md) | the reviewer of a chapter |
| [NOTES.md](NOTES.md) | both: when to write a translator's note |
| [SCAN-CHECK.md](SCAN-CHECK.md) | both: how a doubt is settled on the scan |
| [PROMPT-TEMPLATE.md](PROMPT-TEMPLATE.md) | the editor: the prompts |
| [../TRANSLATION-RULES.md](../TRANSLATION-RULES.md) | both: the rules for the English (the only copy) |

## How to use them for a new work

1. Copy the first five files to `data/pieces/` of the reader (they are working files; do not commit them).
2. Fill every place marked `«...»`, and take out the lines that do not apply (a work without footnotes, without scans, without Syriac).
   Search for `«` at the end: none may be left.
3. Add what only this work has, at the end of each file under "This work": the forms of its citations, the abbreviations, the terms, the
   addenda and corrections of the author, the known faults of the source text, the works on disk with their page offsets.
4. A new rule goes into the file on the day it is found, not only into a prompt. A rule that holds for every work goes into the
   template here; a rule for the English goes into `TRANSLATION-RULES.md`.

The commands in the files are those of `oskit.pieces` (see the head of `src/oskit/pieces.py`).
