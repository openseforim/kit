"""Write the standard top block into the readers' README.md files, and move the build note to "## For developers".

  py -3.13 -I scripts/readme_top_block.py [--dry-run] [reader-folder ...]     (from the kit's folder)

With no folder names: every reader clone beside the kit that has a .github/workflows/build.yml. The block is made
from the site's works.json (openseforim-site/works.json: run the site's build.py first, so the status is current):

  <!-- top block: made by openseforim-kit/scripts/readme_top_block.py; edit work.json, not these lines -->
  **[Read it at openseforim.org/<slug>](https://openseforim.org/<slug>/)**

  - **Status:** <status_label>
  - **Cite:** <cite>, <url>. DOI: [10.5281/zenodo.N](https://doi.org/10.5281/zenodo.N)
  - **Found a mistake?** [Open an issue](<repo>/issues) on this repository.
  <!-- end of top block -->

What it changes, and nothing else (the description of the work and the notes stay as they are):
- a block between the two markers is written again (so the script can run again after a status change);
- the first time: the paragraph "The pages are built by GitHub Actions ..." goes to a last section
  "## For developers"; a paragraph before the first "## " that is only a link line ("Site: <url>",
  "Reader: <url>", "**Read it online: <url>**", "Cite as: [DOI badge]") is removed (the block has these);
  the block goes after the first paragraph under the title (the sentence on what the book is).
Prints a short diff summary for each README.
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JUDAICA = Path(__file__).resolve().parents[2]
SITE = JUDAICA / "openseforim-site"
DRY = "--dry-run" in sys.argv
START = "<!-- top block: made by openseforim-kit/scripts/readme_top_block.py; edit work.json, not these lines -->"
END = "<!-- end of top block -->"
CI = re.compile(r"^The pages are built by GitHub Actions")
LINK_ONLY = re.compile(r"^(Site|Reader): <https?://[^>\s]+>\.?$|^\*\*Read it online: <https?://[^>\s]+>\*\*$"
                       r"|^Cite as: \[!\[DOI\]\([^)]*\)\]\([^)]*\)[^\n]*$")


def works_by_folder():
    sys.path.insert(0, str(SITE))
    import build  # the site's build.py: WORKS maps slug -> (folder, Pages source)
    folder = {slug: f for slug, (f, _) in build.WORKS.items()}
    ws = json.loads((SITE / "works.json").read_text(encoding="utf-8"))
    return {folder[w["slug"]]: w for w in ws if w["slug"] in folder}


def block(w):
    url = w.get("url") or f"https://openseforim.org/{w['slug']}/"
    repo = (w.get("repo") or f"https://github.com/openseforim/{w['slug']}").rstrip("/")
    cite = (w.get("cite") or w["title"]).rstrip(".")
    doi = f" DOI: [{w['doi']}](https://doi.org/{w['doi']})" if w.get("doi") else ""
    lines = [START,
             f"**[Read it at {url.split('://', 1)[1].rstrip('/')}]({url})**",
             "",
             f"- **Status:** {w.get('status_label', '')}",
             f"- **Cite:** {cite}, <{url}>.{doi}",
             f"- **Found a mistake?** [Open an issue]({repo}/issues) on this repository.",
             END]
    return "\n".join(lines)


def fix(text, w):
    nl = "\r\n" if "\r\n" in text else "\n"
    t = text.replace("\r\n", "\n")
    if START in t:  # again: write the block anew, change nothing else
        new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: block(w), t, flags=re.S)
        return new.replace("\n", nl), []
    title, _, rest = t.partition("\n")
    cut = re.search(r"(?m)^## ", rest)
    intro, body = (rest[:cut.start()], rest[cut.start():]) if cut else (rest, "")
    paras = [p for p in re.split(r"\n\s*\n", intro) if p.strip()]
    notes, ci, kept = [], None, []
    for p in paras:
        if CI.match(p.strip()):
            ci = p.strip()
            notes.append("build note moved to ## For developers")
        elif LINK_ONLY.match(p.strip()):
            notes.append(f"link line removed: {p.strip()[:60]}")
        else:
            kept.append(p.strip())
    if ci is None:  # the note can stand lower down
        m = re.search(r"(?ms)^The pages are built by GitHub Actions.*?(?=\n\s*\n|\Z)", body)
        if m:
            ci = m.group(0).strip()
            body = (body[:m.start()] + body[m.end():]).replace("\n\n\n\n", "\n\n")
            notes.append("build note moved to ## For developers")
    out = [title, ""]
    if kept:
        out += [kept[0], ""]
    out += [block(w), ""]
    for p in kept[1:]:
        out += [p, ""]
    new = "\n".join(out) + "\n" + body.lstrip("\n")
    new = new.rstrip("\n") + "\n"
    if ci and "\n## For developers" not in new:
        new += f"\n## For developers\n\n{ci}\n"
    return new.replace("\n", nl), notes


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    works = works_by_folder()
    if not names:
        names = sorted(f for f in works if (JUDAICA / f / ".github" / "workflows" / "build.yml").exists())
    for name in names:
        readme = JUDAICA / name / "README.md"
        if name not in works or not readme.exists():
            print(f"{name}: no entry in works.json or no README.md; skipped")
            continue
        old = readme.read_bytes().decode("utf-8")
        new, notes = fix(old, works[name])
        if new == old:
            print(f"{name}: no change")
            continue
        print(f"{name}: " + ("; ".join(notes) or "top block written again"))
        if not DRY:
            readme.write_bytes(new.encode("utf-8"))


if __name__ == "__main__":
    main()
