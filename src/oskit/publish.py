"""Publish a block of finished chapters with one command: build, check, build again in a clean worktree from the listed files
only, commit, push, clean up. It stops at the first error, and before the push nothing has left the machine.

    py -3.13 -m oskit.publish <reader> "<commit message>" [--entries slug,slug] [--files path ...] [--scans 322-340 ...]
                              [--push] [--list]

Without --push it stops after the commit in the worktree and says what would go out: look at it, then give the same command
with --push. --list only prints the files.

Which files go out:
- every tracked file with changes that `files` of the settings names (patterns; default: data/, docs/, scripts/, README.md);
  other changed files are named and stay;
- for each slug of --entries the new files of `entry` (default data/entries/{slug}/*.json);
- for each page of --scans the new files of `scan` (default docs/scans/p{page:03}.jpg); a volume stands before a colon: III:322-340;
- the files of --files.
A new file that is not listed never goes out; a deleted file is only named: remove it with git yourself. The build in the worktree sees only these files on top of origin/main: a file
that was forgotten breaks the build there, not on the site.

Settings: a dict PUBLISH in the reader's scripts/config.py (or another file: --config). All have a default:
  slug, build, pages   default: the inputs of .github/workflows/build.yml, as CI has them
  files, entry, scan   patterns, see above ({slug}; {page:03} and {vol})
  strict, allow        kinds of oskit.check that stop the publishing (default notes, scans, ids, raw), and the pages with a known
                       fault that may go out: ["part-05.html"]
  before               commands that run first in the reader, for example the script that writes the status and the README
  worktree             the folder of the clean worktree (default: <reader>-publish beside the reader); it is kept, so that the
                       next run is quick. Work in no other way in it.
  repo                 "openseforim/loew" (default: from the address of origin); None: no GitHub steps
  home                 start the run of the site's home page after the build (default True)
  trailer              the last lines of the commit message
After the push: the tracked files and the copies in the reader's folder that are the same as the published ones are brought to
the new commit; a file that differs is left as it is, and named. Then it waits for the build on GitHub (command gh).
"""
import argparse
import importlib.util
import re
import shlex
import shutil
import subprocess
import sys
import time
from fnmatch import fnmatch
from pathlib import Path

from . import check

DEFAULTS = {"slug": None, "build": None, "pages": None, "files": ["data/*", "docs/*", "scripts/*", "README.md"],
            "entry": ["data/entries/{slug}/*.json"], "scan": "docs/scans/p{page:03}.jpg",
            "strict": ["notes", "scans", "ids", "raw"], "allow": [], "before": [], "worktree": None, "repo": "", "home": True,
            "trailer": ""}
HOME = ("next.yml", "openseforim/openseforim.github.io")


class Stop(Exception):
    """The reason why the publishing stops."""


def run(cmd, cwd, ok=False, timeout=900):
    """The output of a command; a command that fails stops the publishing, unless ok is True (then None)."""
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=timeout)
    if r.returncode and not ok:
        raise Stop(f"{' '.join(map(str, cmd))} (status {r.returncode})\n" + "\n".join((r.stdout + r.stderr).splitlines()[-15:]))
    return None if r.returncode else r.stdout


def git(folder, *args, **kw):
    return run(["git", "-c", "core.quotepath=off", *args], folder, **kw)


def settings(reader, config=None):
    """The settings of the reader: the defaults, the inputs of its build.yml, its PUBLISH."""
    reader, s = Path(reader), dict(DEFAULTS)
    yml = reader / ".github/workflows/build.yml"
    text = yml.read_text(encoding="utf-8") if yml.exists() else ""
    if "\n    with:" in text:  # only the inputs of the call: the job is called "build:" too, and "pages: write" is a permission
        text = text.partition("\n    with:")[2].partition("\n    permissions:")[0]
    for k in ("slug", "build", "pages"):
        m = re.search(rf"^[ \t]+{k}:[ \t]*(.+?)[ \t]*$", text, re.M)
        s[k] = m[1].strip("\"'") if m else None
    path = Path(config) if config else reader / "scripts/config.py"
    if path.exists():
        spec = importlib.util.spec_from_file_location("oskit_publish_config", path)
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(path.parent))
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.path.pop(0)
        own = getattr(mod, "PUBLISH", {})
        if set(own) - set(DEFAULTS):
            raise Stop(f"{path}: unknown settings {sorted(set(own) - set(DEFAULTS))}")
        s.update(own)
    elif config:
        raise Stop(f"there is no {path}")
    s["build"] = s["build"] or "python scripts/build_site.py"
    s["pages"] = s["pages"] or "docs"
    if not s["slug"]:
        raise Stop("no slug: give it in PUBLISH, or in .github/workflows/build.yml")
    s["worktree"] = Path(s["worktree"] or reader.resolve().parent / f"{reader.resolve().name}-publish")
    if s["repo"] == "":
        m = re.search(r"github\.com[/:]([^/]+/[^/\s]+?)(?:\.git)?\s*$", git(reader, "remote", "get-url", "origin", ok=True) or "")
        s["repo"] = m[1] if m else None
    return s


def command(text):
    """'python scripts/x.py' runs with the Python that runs this module."""
    parts = shlex.split(text) if isinstance(text, str) else list(text)
    return [sys.executable, *parts[1:]] if parts[0] in ("python", "python3") else parts


def lines(text):
    return [x for x in (text or "").splitlines() if x]


def scan_files(pattern, specs):
    out = []
    for spec in specs:
        vol, _, nums = spec.rpartition(":")
        for part in nums.split(","):
            a, _, b = part.partition("-")
            out += [pattern.format(page=n, vol=vol) for n in range(int(a), int(b or a) + 1)]
    return out


def file_list(reader, s, entries=(), files=(), scans=()):
    """(the files that go out, the changed files that stay)"""
    reader = Path(reader)
    tracked = set(lines(git(reader, "ls-files")))
    changed = lines(git(reader, "diff", "--name-only", "HEAD"))
    gone = [f for f in changed if not (reader / f).exists()]
    go = [f for f in changed if f not in gone and any(fnmatch(f, p) for p in s["files"])]
    wanted = [f.replace("\\", "/") for f in files] + scan_files(s["scan"], scans)
    for slug in entries:
        found = sorted(p.relative_to(reader).as_posix() for g in s["entry"] for p in reader.glob(g.format(slug=slug)))
        if not found:
            raise Stop(f"entry {slug}: there is no file {', '.join(s['entry'])}")
        wanted += found
    missing = [f for f in wanted if not (reader / f).is_file()]
    if missing:
        raise Stop(f"{len(missing)} listed files are not there: {', '.join(missing[:8])}")
    ignored = lines(git(reader, "check-ignore", *wanted, ok=True)) if wanted else []
    if ignored:
        raise Stop(f"git ignores these listed files: {', '.join(ignored[:8])}")
    go += [f for f in wanted if f in changed or f not in tracked]
    go = list(dict.fromkeys(go))
    return go, [f for f in changed if f not in go]


def check_built(folder, s, name):
    errors, warnings, facts = check.check_pages(s["slug"], Path(folder) / s["pages"], strict=s["strict"], allow=s["allow"])
    print(f"{name}: {len(facts)} pages, {len(errors)} errors, {len(warnings)} warnings", flush=True)
    if errors:
        raise Stop(f"{name}: the pages have errors\n  " + "\n  ".join(errors[:20]))


def worktree(reader, s):
    """A clean checkout of origin/main in the worktree folder."""
    w = s["worktree"]
    git(reader, "fetch", "-q", "origin")
    if w.exists():
        top = git(w, "rev-parse", "--git-common-dir", ok=True)
        if not top or (w / top.strip()).resolve() != (Path(reader) / git(reader, "rev-parse", "--git-common-dir").strip()).resolve():
            raise Stop(f"{w} is not a worktree of this reader")
        if w.resolve() == Path(reader).resolve():
            raise Stop("the worktree is the reader's own folder")
        dirty = lines(git(w, "status", "--porcelain"))
        if dirty:
            raise Stop(f"{w} is not clean (a run that stopped?). Look at it, then: git -C \"{w}\" reset --hard && "
                       f"git -C \"{w}\" clean -fd\n  " + "\n  ".join(dirty[:8]))
        git(w, "checkout", "-q", "--detach", "origin/main")
    else:
        git(reader, "worktree", "add", "-q", "--detach", str(w), "origin/main")
    git(w, "clean", "-fdXq", "--", s["pages"])  # pages of an earlier build could hide a broken link
    return w


def build(folder, s, name):
    start = time.time()
    out = run(command(s["build"]), folder, timeout=3600)
    print(f"{name}: built in {time.time() - start:.0f} s; {(lines(out) or [''])[-1][:150]}", flush=True)
    check_built(folder, s, name)


def same(a, b):
    return a.is_file() and b.is_file() and a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def sync(reader, w, go):
    """Bring the reader's folder to the published commit; a file with other content is left as it is. Returns those files."""
    reader = Path(reader)
    tracked = set(lines(git(reader, "ls-files")))
    differ = [f for f in go if not same(reader / f, w / f)]
    for f in go:
        if f in differ:
            continue
        if f in tracked:
            git(reader, "checkout", "-q", "HEAD", "--", f)
        else:
            (reader / f).unlink()  # the same file comes back with the merge
    if git(reader, "merge", "-q", "--ff-only", "origin/main", ok=True) is None:
        for f in go:  # nothing may be missing afterwards
            if f not in differ:
                (reader / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(w / f, reader / f)
        print("the reader's folder could not follow origin/main (git merge --ff-only): its files are as before")
    return differ


def push(reader, w, s, tries=3):
    base = git(w, "rev-parse", "HEAD~1").strip()
    git(w, "fetch", "-q", "origin")
    if git(w, "rev-parse", "origin/main").strip() != base:
        print("origin/main has moved: rebase, build and check again", flush=True)
        git(w, "rebase", "-q", "origin/main")
        build(w, s, "after the rebase")
    for i in range(tries):
        if git(w, "push", "-q", "origin", "HEAD:main", ok=True) is not None:
            break
        time.sleep(5 * (i < tries - 1))
    git(w, "fetch", "-q", "origin")
    head = git(w, "rev-parse", "HEAD").strip()
    if git(w, "rev-parse", "origin/main").strip() != head:
        raise Stop(f"NOT PUSHED. The commit is in {w}")
    print(f"pushed {head[:9]}", flush=True)
    return head


def follow(reader, head, s):
    """Wait for the build on GitHub, then start the run of the home page."""
    rid = ""
    for _ in range(8):
        rid = (run(["gh", "run", "list", "-R", s["repo"], "-c", head, "-L", "1", "--json", "databaseId", "-q", ".[0].databaseId"],
                   reader, ok=True) or "").strip()
        if rid:
            break
        time.sleep(5)
    if not rid:
        raise Stop("pushed, but no run was found on GitHub: look at the Actions page")
    if run(["gh", "run", "watch", rid, "-R", s["repo"], "--exit-status", "--interval", "15"], reader, ok=True, timeout=3600) is None:
        raise Stop(f"pushed, but the build {rid} failed: gh run view {rid} -R {s['repo']} --log-failed")
    print(f"the build {rid} is green", flush=True)
    if s["home"]:
        started = run(["gh", "workflow", "run", HOME[0], "-R", HOME[1]], reader, ok=True) is not None
        print("the run of the home page has started" if started else "the run of the home page did NOT start: start it by hand")


def publish(reader, message, entries=(), files=(), scans=(), go_out=False, only_list=False, config=None):
    reader = Path(reader).resolve()
    s = settings(reader, config)
    for c in [] if only_list else s["before"]:
        print("before: " + (lines(run(command(c), reader)) or [""])[-1][:200], flush=True)
    go, stay = file_list(reader, s, entries, files, scans)
    print(f"{len(go)} files: " + " ".join(f for f in go if not f.endswith((".jpg", ".png")))
          + f" (and {sum(f.endswith(('.jpg', '.png')) for f in go)} pictures)")
    if stay:
        print(f"changed, but NOT in the list: {' '.join(stay)}")
    if only_list:
        return 0
    if not go:
        raise Stop("nothing to publish")
    if not message.strip():
        raise Stop("the commit message is empty")
    build(reader, s, "reader")
    w = worktree(reader, s)
    newer = sorted(set(lines(git(reader, "diff", "--name-only", "HEAD", "origin/main"))) & set(go))
    if newer:  # a copy of the whole file would take back what the other commit changed
        raise Stop("these files are different in this folder's last commit and on origin/main; bring the two together first "
                   "(git pull --rebase --autostash):\n  " + "\n  ".join(newer[:8]))
    try:
        for f in go:
            (w / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(reader / f, w / f)
        build(w, s, "worktree")
        git(w, "add", "--", *go)
        rest = [x for x in lines(git(w, "status", "--porcelain")) if x[1] != " "]
        if rest:
            print("the build changed files that are not in the list; they are left out: " + " ".join(x[3:] for x in rest[:8]))
        if not lines(git(w, "diff", "--cached", "--name-only")):
            raise Stop("the listed files are the same as on origin/main")
        git(w, "commit", "-q", "-m", message.strip() + (f"\n\n{s['trailer'].strip()}" if s["trailer"] else ""))
    except Exception:
        git(w, "reset", "-q", "--hard", "origin/main", ok=True)  # this folder holds only copies
        git(w, "clean", "-fdq", ok=True)
        raise
    git(w, "reset", "-q", "--hard")
    git(w, "clean", "-fdq")
    print(git(w, "show", "--stat=100", "--format=%h %s", "HEAD").strip()[-1500:])
    if not go_out:
        print(f"READY, not pushed. The commit is in {w}; the same command with --push publishes it.")
        return 0
    head = push(reader, w, s)
    differ = sync(reader, w, go)
    if differ:
        print("changed since the start, left as they are: " + " ".join(differ))
    if s["repo"]:
        follow(reader, head, s)
    print("done")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m oskit.publish", description=__doc__.split("\n\n")[0])
    ap.add_argument("reader")
    ap.add_argument("message", nargs="?", default="")
    ap.add_argument("--entries", default="", help="slugs of the finished chapters, with commas")
    ap.add_argument("--files", nargs="*", default=[], help="more files, from the root of the reader")
    ap.add_argument("--scans", nargs="*", default=[], metavar="[VOL:]A-B")
    ap.add_argument("--config", help="the file with PUBLISH (default: scripts/config.py of the reader)")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--list", action="store_true", help="only print the files")
    a = ap.parse_args(argv)
    try:
        return publish(a.reader, a.message, [x for x in a.entries.split(",") if x], a.files, a.scans, a.push, a.list, a.config)
    except (Stop, subprocess.TimeoutExpired) as ex:
        print(f"STOP: {ex}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
