"""Rebuild every reader on disk that has scripts/build_site.py (or build_site.py), and report which built files changed.

  py -3.13 -I scripts/rebuild_readers.py [slug ...]     (from the kit's folder; default: all readers on disk)

Used to check a kit change: with no change meant, every reader must report "no change". One line per reader,
printed as it finishes; a build that fails prints its last error lines. Reads the list of works from
openseforim-site/build.py (WORKS: slug -> (folder, pages folder)).
"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JUDAICA = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(JUDAICA / "openseforim-site"))
import build  # noqa: E402  (openseforim-site/build.py: WORKS)


def changed(repo):
    out = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True,
                         encoding="utf-8").stdout
    return [line[3:] for line in out.splitlines() if line.strip()]


def main():
    want = set(sys.argv[1:])
    rows = []
    for slug, (folder, _sub) in build.WORKS.items():
        repo = JUDAICA / folder
        script = next((s for s in (repo / "scripts" / "build_site.py", repo / "build_site.py") if s.is_file()), None)
        if (want and slug not in want) or script is None:
            continue
        before = set(changed(repo))
        # no -I: some builds import their config from the script's folder (sys.path[0])
        r = subprocess.run([sys.executable, str(script)], cwd=repo, capture_output=True, text=True,
                           encoding="utf-8")
        after = [f for f in changed(repo) if f not in before]
        if r.returncode:
            state = "BUILD FAILED: " + " | ".join(r.stderr.strip().splitlines()[-3:])
        else:
            state = "no change" if not after else f"{len(after)} files changed: {', '.join(after[:6])}"
        print(f"{slug}: {state}", flush=True)
        rows.append((slug, r.returncode, after))
    bad = [s for s, rc, a in rows if rc or a]
    print(f"{len(rows)} readers built; {len(rows) - len(bad)} with no change; changed or failed: {bad}")


if __name__ == "__main__":
    main()
