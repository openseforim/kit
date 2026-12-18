"""Start the build of every reader on GitHub Actions now (each reader also builds by itself once a day).

    py -3.13 -I scripts/start_builds.py [repo ...]      (needs the gh CLI, signed in; no clone of a reader)

For the day of a kit release: the readers follow the kit's moving tag v0, so a build picks up the new kit.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # py -I leaves the script's folder out of the path
from list_readers import ORG, readers  # noqa: E402

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    only = set(sys.argv[1:])
    for r in readers():
        if only and r["repo"] not in only:
            continue
        p = subprocess.run(["gh", "workflow", "run", "build.yml", "-R", f"{ORG}/{r['repo']}"],
                           capture_output=True, text=True, encoding="utf-8")
        print(f"{r['repo']} (kit {r['kit']}): " + ("started" if p.returncode == 0 else "NOT started: " + p.stderr.strip()),
              flush=True)
