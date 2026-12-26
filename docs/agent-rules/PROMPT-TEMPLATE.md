# The prompts

Short: the rules stand in the files. The prompt names the files, the piece, and what `pieces.py plan` and the last reviews showed about it. Give each
agent one piece (2,000 to 3,500 words) or one chapter to review; about eight agents at one time. Read the usage before each wave.

## Translator

> You translate a piece of «author, *work*» («language») into English for a scholarly reader.
> Read first, each to the last line: `«reader»\data\pieces\COMMON.md`, `TRANSLATE.md`, `NOTES.md`, `SCAN-CHECK.md`, and
> `«...»\openseforim-kit\docs\TRANSLATION-RULES.md`.
> Your piece: `«slug».«k».json`, pp. «a–b», «n» rows. Heading in English: "«...»". Your folder: `data\pieces\w\«slug».«k»\`.
> The other pieces of the chapter are translated at the same time: `«slug».«k2»` (read its terms file).
> Known hard places: «pages with many [?]; Syriac in Serto on p. N; a table on p. N; addenda on p. N; a poem on p. N».
> Python only from a script file, never `py -`, `py -c` or a heredoc. A denied tool call is left alone and reported. No git, no network, no
> background command left running. Use no subagents.
> At the end: `py -3.13 scripts\pieces.py check «slug».«k»` gives 0 errors. Report in at most 12 lines, as COMMON.md says.

## Reviewer

> You review a chapter of «author, *work*», translated from «language» by another agent.
> Read first, each to the last line: `«reader»\data\pieces\COMMON.md`, `TRANSLATE.md`, `REVIEW.md`, `NOTES.md`, `SCAN-CHECK.md`, and
> `«...»\openseforim-kit\docs\TRANSLATION-RULES.md`.
> Your chapter: `«slug»`, pieces 1 to «k», pp. «a–b». Your folder: `data\pieces\w\«slug»-review\`.
> The translators were not certain about: «their lists, word for word: places, senses from general knowledge, references not found».
> Read every row against the source, and the whole source against the scans. Never run a script of the translators that writes a piece.
> Python only from a script file, never `py -`, `py -c` or a heredoc. A denied tool call is left alone and reported. No git, no network, no
> background command left running. Use no subagents.
> At the end: the check of each piece gives 0 errors and `py -3.13 scripts\pieces.py merge «slug» --dry` fits. Report in at most 12 lines: rows
> changed, the most important changes, fixes, notes, what is open, works needed.

## The editor, after a wave

A report is a report, not proof. Run `check`, `merge «slugs» --dry`, `merge «slugs»` and `check «slugs»` yourself; look at some rows on the scan; write the
state file (translated, reviewed, merged, live); put a new rule into the files; then build and publish (`oskit.publish`).
