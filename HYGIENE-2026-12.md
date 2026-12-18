# Code hygiene check of the Open Seforim codebase, 18-Dec-2026

Scope: the build kit (`openseforim-kit`: `src\oskit`, `scripts`, tests, README), the site repo (`openseforim-site`:
`build.py`, `tools\`, the workflows), the workspace `tools\` folder, and the build scripts of the 24 reader
repositories that are cloned on this disk. No translation text, Hebrew text or data file was changed.

The earlier audits are in the site repo: `HYGIENE-AUDIT-09-Dec-2026.md` (page structure, CSS) and
`HYGIENE-AUDIT-15-Dec-2026.md` (state of the repositories, secrets, the move to the kit and to CI). This one does
not repeat them.

Method: a stdlib lint of every script in scope (`tools\hygiene_check.py`, and a second pass for names that nothing
refers to, unused local names, broad `except`, second imports); a hash comparison of the scripts with one name
across the readers; the step times of CI runs from the GitHub API; local times from log timestamps
(`openseforim-kit\logs\rebuild_*_2026-12-18_*.log`). `ruff` and `pyflakes` are not installed, and the install was
not permitted in this session, so the lint is the stdlib one.

## Summary

| # | Finding | Value | Risk | State |
|---|---|---|---|---|
| 1 | The "no change" check of a kit change (`rebuild_readers.py`) was blind for 23 readers | high | low | **fixed** |
| 2 | The linker did not link the Hebrew names of the Rabbot, the Rabbah of the scrolls, Sifrei, *Avot de-Rabbi Natan*; it linked the Torah Rabbot with no check | high | low | **fixed**, kit v0.8.0 |
| 3 | A reader's new status label reached the home page only after a local site build | high | low | **fixed** (daily on CI) |
| 4 | 12 readers build with kit v0.6.0, 6 with v0.7.1, 6 with v0.8.0 | medium | medium | 6 moved; 18 left for the owner |
| 5 | Unused names and imports in the kit and the site build | low | low | **fixed** |
| 6 | The kit README did not match the code in five places | low | none | **fixed** |
| 7 | Scripts copied between the readers | medium | medium | listed, not moved |
| 8 | CI: no step is slow; pip caching would save about 7 s of a 60 s run | none | – | no change |
| 9 | `corpus_index.py` / `corpus_find.py`: no slow step found | none | – | no change |
| 10 | Dead or one-off scripts | low | needs a delete | listed for the owner |
| 11 | What the linker still does not link | medium | medium | listed with a recommendation |

## What was changed

### 1. The rebuild check now compares the pages themselves

`scripts\rebuild_readers.py` reported "no change" from `git status` of each reader. Since 15-Dec-2026 the built
pages of 23 readers are git-ignored (CI builds them), so `git status` could not show a changed page: every kit
change since then "passed" this check without being checked. (The CI pre-deploy check, `oskit.check`, did still
guard against lost pages and lost text.)

Now the script takes a SHA-1 of every text file of the pages folder before and after the build. Other changes:

- It runs the build command of the reader's own `build.yml` (`build:` and `pages:` inputs), so Immanuel, Taḥkemoni,
  Lewysohn and Löw are covered (they were passed over: no `scripts\build_site.py`).
- 4 builds at a time, the seconds of each build on its line, exit code 1 when a build fails.
- `--before DIR` keeps the old pages, so a changed page can be compared with its old text.
- A fault of my first version, found by its own result (0 changes after a linker change) and corrected in the next
  commit: it read `pages: write` of the `permissions:` block as the pages folder.

Measured (log timestamps): before, 22 readers one after the other, 08:52:50 to 08:57:45 = **295 s**. After, 24
readers, **116 s to 140 s** (four runs); the builds alone add up to about 385 s to 430 s. The slowest builds:
Ma'agal Tov 66–69 s, Weiss 51–63 s, Kaftor va-Feraḥ 32–37 s, Arukh 22–41 s.

Because "before" is the pages on disk, **run it once before a kit change and once after**. The README says so now.

A finding of the corrected check: Immanuel's build rewrites a tracked file (`docs\index.html`, the footer), because
that reader pins kit v0.6.0 on CI and the local kit is newer. It goes away when Immanuel moves to the current kit
(item 4).

### 2. The linker (`oskit.cite`), kit v0.8.0

New, each checked against the Sefaria text on disk (a chapter that is not there gets no link):

- Midrash Rabbah by the Hebrew name: "Bereshit Rabbah 68", "Vayikra Rabbah 22:1", "Bamidbar Rabbah 18".
- Rabbah on the five scrolls, English or Hebrew name: Kohelet / Ecclesiastes, Shir ha-Shirim / Song of Songs,
  Eikhah / Lamentations, Ruth, Esther. For Eikhah, Esther and Ruth a "1:16" links to the chapter only: Sefaria's
  second number counts paragraphs there, the print's mostly counts verses.
- The forms "Genesis Rabbah, ch. 12", "Genesis Rabbah, section 12", "parashah 12", "§ 12" (about 300 places in the
  English files had one of these and no link).
- "Sifrei Bamidbar 157", "Sifrei Devarim 48", "Sifre on Deuteronomy § 48".
- "Avot de-Rabbi Natan ch. 4", "Avot de-Rabbi Natan 37" (not when "version B" stands beside it).
- The five Torah Rabbot were linked with no check. Now they are checked: "Genesis Rabbah 186" (Weiss) lost its
  link, since Sefaria's text has 100 chapters.

Proof on the built pages (old pages kept with `--before`, then compared file by file): **571 new links in 12
readers, 1 link removed, and in no page did the text without tags change.**

| Reader | New links | | Reader | New links |
|---|---|---|---|---|
| Weiss | 348 (1 removed) | | Kaftor va-Feraḥ | 10 |
| Krochmal | 64 | | Zunz, *Vorträge* | 9 |
| Frankel, *Darkhe* | 41 | | Sasportas | 9 |
| Arukh | 40 | | Even Boḥan | 7 |
| Maggid Meisharim | 39 | | Ari Nohem, Rapoport | 2 each |

By work: Bereshit Rabbah 266, Vayikra Rabbah 77, *Avot de-Rabbi Natan* 69, Sifrei Devarim 28, Kohelet Rabbah 25,
Shemot Rabbah 25, Bamidbar Rabbah 24, Eikhah Rabbah 19, Sifrei Bamidbar 13, Shir ha-Shirim Rabbah 12, Ruth Rabbah 5,
Esther Rabbah 5, Devarim Rabbah 3.

Four links read against the Sefaria text (the quotation in the English is at the linked place): Krochmal, "Sifrei
Devarim 32" (the gnat; ואהבת); Frankel, "Avot de-Rabbi Natan 5" (Ẓadok and Boethus); Maggid Meisharim, "Bereshit
Rabbah 10:6" (אין לך כל עשב ועשב); Sasportas, "Ecclesiastes Rabbah 10:16" (the verse אי לך ארץ). The other 567 are
checked only for "the chapter exists", as every link of the linker is.

On the live site, after the deploy of Even Boḥan with v0.8.0: the 11 new links of its six pages are there, the same
as in the local build, and a click on "Avot de-Rabbi Natan, ch. 29" opens the popup with the Hebrew of that chapter.

The CI corpora list (`data\sefaria_manifest.json`) got `Avot DeRabbi Natan` (the Rabbot and Sifrei were in it).
A new test (`tests\test_kit.py`, `test_midrash`); 24 tests pass.

### 3. The home page follows a reader's status label, on CI

Cause of the stale Krochmal label (Gates 1–4 on the home page while the reader said Gates 1–14): the home page and
`works.json` are written only by a local run of `build.py`, which reads the reader clones.

Built: `py -3.13 build.py --home` reads each reader's **live** `work.json` (`openseforim.org/<slug>/work.json`,
published by the reader's own build), replaces the entry of `works.json` when the answer is sound (JSON, the same
slug, a title), and writes `index.html`, `works.json`, the titles in `assets\os.js` and `/next/` again. A reader
that cannot be read keeps its entry. The daily workflow `next.yml` (02:47 UTC, and a manual start) runs it and
commits when something changed. So a new label is on the home page within a day, or at once after
"Actions > next > Run workflow".

Proof: a local test against a folder in the place of the live site (a changed label came through; a broken answer
and a missing reader kept their entries). Then the first run on GitHub: success, one entry changed, the Arukh
("3 of 22 letters (ו–ח)" → "…, part of ד"), which is what the live Arukh reader says; the home page shows it now.

Limits, by design: it makes no downloads, no search index and no new sitemap lines (those are made from the built
pages and still need the local build). It reads the published state of a reader, so a label that a session has
pushed is public on the home page within a day.

### 4. Kit versions of the readers

`scripts\bump_kit.py` (new) lists the version in each reader's `build.yml` and, with a version, writes it into each
reader whose clone is clean. Moved to v0.8.0 and pushed, each with a successful build and deploy: Even Boḥan
(pilot), Ari Nohem, Frankel *Darkhe*, Krochmal, Maggid Meisharim, Rapoport. The first build on the new version
fetched the corpora again (new cache key): 12 s.

### 5 and 6. Lint and documentation

- Removed: `oslib.TOOLS` and the import of `Path` it needed; a second `import subprocess` inside `build.py`;
  `SRC_CLASSES` in `tools\export.py`. The remaining lint lines are intended (`# noqa` re-exports in the old
  `tools\*.py` loaders and in a test).
- No bare `except`. Three broad `except Exception`, each with a stated reason (network retry in `corpus_fetch`, the
  index fallback in `corpus_find`, the new `--home`).
- Kit README: the module table (cite's coverage; `check`, `crawl`, `sefaria`, `corpus_fetch` were missing), the
  pinned install line (it said "planned" and v0.1.0), the count of readers on CI, the rebuild check, `bump_kit.py`.
- Site workflows: `crawl.yml` installed kit v0.5.0 (now v0.8.0; `crawl.py` has not changed since), `indexnow.yml`
  ran Python 3.12 (now 3.13, as the others).
- `AGENTS.md` (workspace): the lines about the kit say how the rebuild check works now, and name `bump_kit.py` and
  `build.py --home`.

## Measured and left as it is

**CI (item 8).** A reader build on GitHub: 57 s to 88 s from start to deployed (Krochmal 57 s, Even Boḥan 68 s,
Maggid Meisharim 88 s). Steps of the Krochmal run of 18-Dec-2026 06:37 UTC: check-outs 7 s, install of the kit
7 s, corpora from the cache 2 s, build 8 s, check 1 s, upload 3 s, deploy job 6 s, about 11 s between the two jobs.
`pip` caching would save part of the 7 s and needs a requirements file that the kit does not have: not worth it.
All actions are on current major versions (`checkout@v7`, `setup-python@v7`, `cache@v6`,
`upload-pages-artifact@v5`, `deploy-pages@v5`). The 24 `build.yml` files are already thin (29 to 32 lines; all the
steps are in the kit's reusable workflow); they differ only in slug, `build:`, `pip:` and the version.

**Reference search (item 9).** `corpus_find_test.py`: 76.8 s for 240 questions = 320 ms each (fuzzy group
59/60 found, real set 21/21). One exact search from the command line: 0.63 s. `corpus_index.py build` with nothing new:
1.4 s (1,222 files, 770,015 segments, 905 MB). The matcher was tuned on 17-Dec-2026 (its comments record what was
tried). Nothing to gain without a new design.

**The old loaders in `openseforim-site\tools\`** (`oslib.py`, `postbuild.py`, `toc.py`, `verses.py`): still in
use, so they stay. `build.py` calls `tools\postbuild.py` (4 places), `hyman-toldot\pipeline\build_site.py` imports
them, and so do the readers that are not on this disk (Emden, Me'or Einayim, Bochart, Barhebraeus).

## For the owner to decide

1. **Move the other 18 readers to kit v0.8.0** (recommended: yes, soon). 12 are on v0.6.0 (Frankel *Mevo*, Glikl,
   Iggerot Kena'ot, Immanuel, Lewysohn, Löw, Ma'agal Tov, Ma'aseh Shimshon, Migdal Oz, Mishnat Eretz Yisrael,
   Taḥkemoni, Zunz *Namen*): they have not had the segment links to the Talmud (0.7.0), the new-tab "Report a
   mistake" link, or this linker. 6 are on v0.7.1 and were not touched because their clone has another session's
   files or is behind GitHub (Arukh, Sasportas, Weiss, Zunz *Vorträge*, Meiri, Kaftor va-Feraḥ): Weiss alone gains
   348 links. Command: `py -3.13 -I scripts\bump_kit.py v0.8.0`, then commit and push each reader. I did not do the
   v0.6.0 group because two kit versions of page changes go live at once there; the pre-deploy check guards against
   lost pages and text, not against a changed link.
2. **Scripts copied between the readers** (candidates for the kit; none was moved, because no two groups are
   plainly the same):
   - `make_scans.py`: 14 copies, 9 versions. 5 are byte-equal (Ari Nohem, Frankel *Darkhe*, Maggid Meisharim,
     Rapoport, Zunz *Namen*) and 2 more equal each other; the rest differ only in where the page image comes from.
     Recommended: `oskit.scans.make(stems, source=...)`, with the source rule in each reader's `config.py`.
   - `seg_align.py`: 9 copies, 9 versions (194 to 420 lines); `seg_agent.py`: 6 copies, 5 versions. The largest
     duplicate. They are work tools (not run by the build), so a move changes no page; it needs a careful read of
     the 9 versions. Recommended as its own task.
   - `verses.py`: 3 byte-equal old copies (Ari Nohem, Even Boḥan, Maggid Meisharim; they still build the corpora
     path by hand) and a fourth version in Even Boḥan; Ma'aseh Shimshon and Migdal Oz already have the 6-line
     loader of `oskit.verses`. Recommended: replace the old copies with the loader (a deletion of code, so not
     done here).
   - `serve_preview.py` (8 copies, 7 versions; the site has `tools\serve_reader.py`), `crops.py` / `crop.py` /
     `zoom.py` (4 + 4 + 3 copies): small viewers; low value.
   - `italics()` is defined in most `build_site.py` files and also in `oslib` (Arukh and Krochmal already call
     `oslib.italics`).
   - Unused imports in reader scripts: `C` in `seg_align.py` of Arukh, Rapoport, Zunz *Vorträge*; `hashlib` in
     Weiss's `build_site.py`. Those clones are in work or the fault is cosmetic: left.
3. **Scripts that nothing refers to** (a delete needs the owner's word):
   - kit: `scripts\migrate_readers.py` (the one-time move of 15-Dec-2026), `scripts\diff_kinds.py`;
   - site: `tools\restamp.py`, `tools\make_images.py`, `tools\tanakh_assets.py` (may be hand tools: check before a delete);
   - workspace `tools\`: the nine one-off scripts of the 29-Nov-2026 move (`split_*.py`, `move_*.py`,
     `cleanup_29-Nov-2026.py`, `fix_*.py`), as the 15-Dec-2026 audit already said: move them to `tools\archive\`.
4. **What the linker still does not link** (in the docstring of `cite.py`), with a recommendation for each:
   - "Sifrei, Va'etḥanan, piska 31" (about 25 places): needs a table of the parashot of Numbers and Deuteronomy
     with their spellings; then the same check. Small; recommended next.
   - Sifra by parashah ("Sifra, Kedoshim 7", 46 places): Sefaria divides each parashah into "Chapter n" and
     "Section n", and the print's number can be either. Needs a phrase check of each (`corpus_find`), not a rule.
   - Mekhilta (30) and Tanḥuma (41) by parashah: Sefaria's Mekhilta is by tractate; the Tanḥuma by parashah and
     section is possible with a spelling table.
   - Pesikta de-Rav Kahana (75): the readers cite Buber's leaves; the map is in `corpora\pesikta-buber\`. A link
     by that map would be to "this leaf or up to two later": recommended only with a phrase check.
   - Pirkei de-Rabbi Eliezer by chapter (17): simple, the text is on disk; recommended.
   - A petiḥta of a Rabbah (7), and a title that stands in italics before its number (about 15): small.
5. **The home refresh publishes what is live.** If a label must stay back until a letter or gate is complete, hold
   the reader's push, not the site build. (Before, `build.py` kept an unclean clone's entry back; that rule is
   unchanged for the local build.)
6. **Sitemap lines and downloads of a new part still need the local site build.** A way to move this to CI: the
   reader's build publishes a list of its pages (`pages.json`), and the site workflow writes the sitemap lines from
   it; the downloads would need the reader's pages checked out in the site workflow (or made in the reader's own
   build and published with it). This is a larger change of where the downloads live; see also "Site repo growth"
   in the 15-Dec-2026 audit.
7. **The local site clone** (`judaica\openseforim-site`) was 3 commits behind GitHub and holds other sessions'
   uncommitted download files, so the site changes were made in a separate worktree at the GitHub state and pushed
   from there. The clone still has my first lint commit as a local commit (the same change is on GitHub under
   another id); the next `git pull` there merges it with no conflict.

## Could not be verified

- The linker's new links are checked for "the chapter exists in Sefaria's text", and four were read against the
  text. The other 567 were not read one by one.
- `ruff` / `pyflakes` did not run (not installed; the install was not permitted). The stdlib lint finds unused
  imports and names, second imports and broad excepts, but not every fault class of a full linter.
- `build.py --home` was not run on the laptop against the real site (Python HTTP is not allowed there); it was
  tested locally with a folder and then on GitHub Actions.
- The six readers that were not moved to v0.8.0 because of other sessions' files, and the 12 on v0.6.0, were built
  locally with the new kit (no failure), but not on CI with it.
- The readers that are not on this disk (Emden, Hyman's reader, Me'or Einayim, Bochart, Barhebraeus) were not
  built or linted.
