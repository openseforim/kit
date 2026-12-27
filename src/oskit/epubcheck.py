"""Check EPUB files with EPUBCheck, the official checker of the W3C (kit 0.22.0).

    python -m oskit.epubcheck <downloads folder or .epub file> [...] [--warn]

It needs Java and the program itself: EPUBCHECK_JAR is the path of epubcheck.jar; without it the pinned release is
downloaded into the temporary folder and compared with its SHA-256 (meant for GitHub Actions, where Java is there).
A folder: its <base>.epub files; the copies under a readable name (with a space) are the same files. An error or a fatal
error gives exit code 1 (with --warn: only a report). Warnings are printed and do not stop a build.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

VERSION = "5.4.0"
URL = f"https://github.com/w3c/epubcheck/releases/download/v{VERSION}/epubcheck-{VERSION}.zip"
SHA256 = "33350c61038e71dfb3d45a76aed04bf5481e6d5500cb780f6e98db8bbd15a28c"


def jar():
    if os.environ.get("EPUBCHECK_JAR"):
        return Path(os.environ["EPUBCHECK_JAR"])
    folder = Path(tempfile.gettempdir()) / f"epubcheck-{VERSION}"
    if not (folder / "epubcheck.jar").exists():
        z = Path(tempfile.gettempdir()) / f"epubcheck-{VERSION}.zip"
        for n in range(3):
            try:
                urllib.request.urlretrieve(URL, z)
                break
            except OSError:
                if n == 2:
                    raise
        if hashlib.sha256(z.read_bytes()).hexdigest() != SHA256:
            raise SystemExit("epubcheck: the download has a wrong SHA-256")
        with zipfile.ZipFile(z) as f:
            f.extractall(folder.parent)
    return folder / "epubcheck.jar"


def files(args):
    out = []
    for a in map(Path, args):
        out += sorted(f for f in a.rglob("*.epub") if " " not in f.name) if a.is_dir() else [a]
    return out


def report(data):
    """(lines, errors, warnings) of EPUBCheck's JSON report: each message once, with its number and first place."""
    lines, count = [], Counter()
    for m in data.get("messages", []):
        n = len(m.get("locations", [])) + (m.get("additionalLocations") or 0) or 1
        count[m["severity"]] += n
        if m["severity"] in ("FATAL", "ERROR", "WARNING"):
            at = (m.get("locations") or [{}])[0]
            lines.append(f"  {m['severity']} {m['ID']} ({n}x) {m['message']}  [{at.get('path', '')}:{at.get('line', '')}]")
    return lines, count["FATAL"] + count["ERROR"], count["WARNING"]


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    warn = "--warn" in argv
    fs = files([a for a in argv if a != "--warn"])
    if not fs:
        print("epubcheck: no EPUB file")
        return 0
    program, bad = jar(), 0
    for f in fs:
        with tempfile.TemporaryDirectory() as t:
            r = Path(t) / "report.json"
            p = subprocess.run(["java", "-jar", str(program), str(f), "--json", str(r)],
                               capture_output=True, text=True, encoding="utf-8")
            if not r.exists():
                raise SystemExit(f"epubcheck gave no report for {f.name}: {p.stderr[-500:]}")
            lines, errors, warnings = report(json.loads(r.read_text(encoding="utf-8")))
        bad += errors
        print(f"epubcheck {VERSION}: {f.name}: {errors} errors, {warnings} warnings", *lines, sep="\n", flush=True)
    return int(bool(bad) and not warn)


if __name__ == "__main__":
    sys.exit(main())
