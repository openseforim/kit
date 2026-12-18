"""Rebuild every reader on disk and report which built files changed.

  py -3.13 -I scripts/rebuild_readers.py [slug ...] [--workers N] [--before DIR]
                                         (from the kit's folder; default: all readers on disk, 4 builds at a time)

Used to check a kit change: with no change meant, every reader must report "no change". One line per reader,
printed as it finishes, with the seconds of its build; a build that fails prints its last error lines.

What is compared: the content (SHA-1) of every text file in the reader's pages folder before and after the build,
and the tracked files that `git status` lists. Since 15-Dec-2026 the built pages of most readers are not in git
(.gitignore), so `git status` alone sees no change of a page (found 18-Dec-2026: the check was blind for 23
readers). "Before" is the pages as the last local build left them: to test a kit change, run this once BEFORE the
change (so the pages on disk are those of the old code) and once after it.

  --before DIR   copy each text file that is about to be compared to DIR/<slug>/... before the build, so that a
                 changed page can be compared with its old text (diff -r, or scripts/diff_kinds.py)
  --workers N    builds at the same time (default 4; 1 = one after the other)

The build command and the pages folder of a reader are the `build:` and `pages:` inputs of its
.github/workflows/build.yml (default: python scripts/build_site.py, docs), so this runs what CI runs. A reader with
no build.yml: scripts/build_site.py or build_site.py. The list of works is WORKS of openseforim-site/build.py.
"""
import hashlib
import re
import shlex
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JUDAICA = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(JUDAICA / "openseforim-site"))
import build  # noqa: E402  (openseforim-site/build.py: WORKS)

TEXT = {".html", ".json", ".js", ".css", ".xml", ".txt", ".svg", ".md"}
SKIP = {"scans", "node_modules", ".git", "pipeline"}


def tracked_changes(repo):
    out = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True,
                         encoding="utf-8").stdout
    return {line[3:] for line in out.splitlines() if line.strip()}


def snapshot(pages):
    """{relative path: SHA-1} of the text files of a pages folder."""
    out = {}
    if not pages.is_dir():
        return out
    for p in pages.rglob("*"):
        if p.suffix in TEXT and p.is_file() and not SKIP & set(p.relative_to(pages).parts[:-1]):
            out[p.relative_to(pages).as_posix()] = hashlib.sha1(p.read_bytes()).hexdigest()
    return out


def plan(slug, folder, src):
    """(repo, command, pages folder) of a reader, or None when it has no build on this disk."""
    repo = JUDAICA / folder
    yml = repo / ".github" / "workflows" / "build.yml"
    cmd, pages = None, src
    if yml.is_file():
        t = yml.read_text(encoding="utf-8")
        # only the inputs of the call ("with:"): "pages: write" of "permissions:" is not the pages folder
        t = t.partition("\n    with:")[2].partition("\n    permissions:")[0]
        m = re.search(r"^\s+build:\s*(python\s.+?)\s*$", t, re.M)
        cmd = shlex.split(m.group(1) if m else "python scripts/build_site.py")
        p = re.search(r"^\s+pages:\s*([\w./-]+)\s*$", t, re.M)
        pages = p.group(1) if p else src
    else:
        script = next((s for s in ("scripts/build_site.py", "build_site.py") if (repo / s).is_file()), None)
        cmd = ["python", script] if script else None
    if not cmd or not (repo / cmd[1]).is_file():
        return None
    # no -I: some builds import their config from the script's folder (sys.path[0])
    return repo, [sys.executable] + cmd[1:], repo / pages


def rebuild(slug, repo, cmd, pages, keep):
    before, tracked = snapshot(pages), tracked_changes(repo)
    if not before:
        print(f"{slug}: WARNING no built pages in {pages} before the build: nothing to compare with", flush=True)
    if keep:
        for rel in before:
            dest = keep / slug / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pages / rel, dest)
    t0 = time.time()
    r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace")
    secs = time.time() - t0
    after = snapshot(pages)
    diff = sorted(f for f in after if before.get(f) != after[f] and f in before)
    new = sorted(f for f in after if f not in before)
    gone = sorted(f for f in before if f not in after)
    git = sorted(tracked_changes(repo) - tracked)
    if r.returncode:
        state = "BUILD FAILED: " + " | ".join(r.stderr.strip().splitlines()[-3:])
    else:
        bits = [f"{len(x)} {word}: {', '.join(x[:6])}{', ...' if len(x) > 6 else ''}"
                for x, word in ((diff, "files changed"), (new, "new files"), (gone, "files gone"),
                                (git, "tracked files changed")) if x]
        state = "; ".join(bits) or "no change"
    print(f"{slug}: {state}  ({secs:.0f} s)", flush=True)
    return slug, r.returncode, bool(diff or new or gone or git), secs


def main():
    args = sys.argv[1:]
    workers, keep = 4, None
    if "--workers" in args:
        i = args.index("--workers")
        workers = int(args[i + 1])
        del args[i:i + 2]
    if "--before" in args:
        i = args.index("--before")
        keep = Path(args[i + 1]).resolve()
        del args[i:i + 2]
    want = set(args)
    jobs = []
    for slug, (folder, src) in build.WORKS.items():
        if want and slug not in want:
            continue
        p = plan(slug, folder, src)
        if p:
            jobs.append((slug, *p, keep))
    t0 = time.time()
    with ThreadPoolExecutor(max(1, workers)) as ex:
        rows = list(ex.map(lambda j: rebuild(*j), jobs))
    bad = [s for s, rc, ch, _ in rows if rc or ch]
    print(f"{len(rows)} readers built in {time.time() - t0:.0f} s ({workers} at a time; the builds alone: "
          f"{sum(r[3] for r in rows):.0f} s); {len(rows) - len(bad)} with no change; changed or failed: {bad}")
    sys.exit(1 if any(rc for _, rc, _, _ in rows) else 0)


if __name__ == "__main__":
    main()
