"""Set the kit version that readers build with on GitHub Actions.

  py -3.13 -I scripts/bump_kit.py v0 [reader-folder ...]         (from the kit's folder; default: every reader on disk)
  py -3.13 -I scripts/bump_kit.py                                (only list the version of each reader)

Since 18-Dec-2026 the readers name the moving tag v0, which each release moves (README, "Release"): this script is
for a reader that still names a fixed version, and to list what each reader names.

A reader's .github/workflows/build.yml names the version twice: `uses: openseforim/kit/...@vX.Y.Z` (the workflow)
and `kit-ref: vX.Y.Z` (the package). This writes both, in each reader whose clone has no other change, and prints
what to commit. It does not commit or push: a push starts the reader's build and deploy.
"""
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
JUDAICA = Path(__file__).resolve().parents[2]
REF = re.compile(r"(build-reader\.yml@|kit-ref:\s*)(v\d+(?:\.\d+\.\d+)?)\b")


def main():
    new = sys.argv[1] if len(sys.argv) > 1 else None
    if new and not re.fullmatch(r"v\d+(?:\.\d+\.\d+)?", new):
        sys.exit("the version must look like v0 (the moving tag) or v0.8.0")
    folders = [JUDAICA / a for a in sys.argv[2:]] or sorted(d for d in JUDAICA.iterdir() if d.is_dir())
    for d in folders:
        yml = d / ".github" / "workflows" / "build.yml"
        if not yml.is_file():
            continue
        t = yml.read_text(encoding="utf-8")
        have = sorted({m.group(2) for m in REF.finditer(t)})
        if not have:
            continue
        if new is None or have == [new]:
            print(f"{d.name}: {', '.join(have)}")
            continue
        dirty = subprocess.run(["git", "-C", str(d), "status", "--porcelain"], capture_output=True, text=True,
                               encoding="utf-8").stdout.strip()
        if dirty:
            print(f"{d.name}: {', '.join(have)}  NOT changed: the clone has files that are not committed")
            continue
        yml.write_text(REF.sub(lambda m: m.group(1) + new, t), encoding="utf-8", newline="\n")
        print(f"{d.name}: {', '.join(have)} -> {new}   (git -C {d.name} add .github/workflows/build.yml)")


if __name__ == "__main__":
    main()
