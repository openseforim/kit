"""Which readers the check before a release must build (workflow readers.yml), the longest builds first.

    python scripts/list_readers.py > readers.json
    python scripts/pick_readers.py readers.json [--since v0] [--all]      -> the matrix (JSON); the reason on stderr

A change of code: every reader. A change since the last release (the tag v0) only of the entries of single works in
titles.json, search-titles.json, keywords.json and descriptions.json, with the version, the change log and other files that no build
reads: the readers of those works, and SAMPLE, one small reader for each main builder. Any doubt means every reader.
"""
import json
import re
import subprocess
import sys

DATA = {f"src/oskit/data/{n}.json" for n in ("titles", "search-titles", "keywords", "descriptions")}
VERSION = {"pyproject.toml": r"version = ", "src/oskit/__init__.py": r"__version__ = "}
UNREAD = re.compile(r"(CHANGELOG|README|HYGIENE[\w-]*)\.md$|docs/|tests/|scripts/")   # no reader's build reads these
SAMPLE = ["maaseh-shimshon", "frankel-mevo", "maggid-meisharim"]
# minutes of the longest builds (30-Dec-2026): they start first, so that none of them runs alone at the end
SLOW = {"loew": 10, "krauss-archaeologie": 7, "arukh": 7, "krauss-lehnwoerter": 5, "hyman": 3, "bochart": 3, "barhebraeus": 3, "weiss": 3,
        "immanuel": 3, "maagal-tov": 2, "tahkemoni": 2, "krochmal-moreh": 2, "meor-einayim": 2, "frankel-darkhe": 2}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def changed_works(since, git=git):
    """The slugs whose data entries changed since the tag, or None when anything else changed that a build reads."""
    slugs = set()
    for f in git("diff", "--name-only", since, "HEAD").split():
        if f in DATA:
            try:
                a, b = (json.loads(git("show", f"{ref}:{f}")) for ref in (since, "HEAD"))
            except (subprocess.CalledProcessError, ValueError):
                return None
            if not (isinstance(a, dict) and isinstance(b, dict)):
                return None
            if f.endswith("keywords.json"):      # {"generic": the keywords of every work, "works": {slug: keywords}}
                if {k: v for k, v in a.items() if k != "works"} != {k: v for k, v in b.items() if k != "works"}:
                    return None
                a, b = a["works"], b["works"]
            slugs |= {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
        elif f in VERSION:
            lines = [x[1:] for x in git("diff", "-U0", since, "HEAD", "--", f).splitlines()
                     if re.match(r"[+-](?![+-]{2} )", x)]
            if not all(x.startswith(VERSION[f]) for x in lines):
                return None
        elif not UNREAD.match(f):
            return None
    return slugs


def pick(readers, slugs):
    rs = sorted(readers, key=lambda r: -SLOW.get(r["slug"], 0))
    if slugs is None:
        return rs
    # a changed entry that belongs to no reader is a new work, whose repository comes after the release
    return [r for r in rs if r["slug"] in slugs | set(SAMPLE)]


def main(argv):
    readers = json.load(open(argv[0], encoding="utf-8"))
    since = argv[argv.index("--since") + 1] if "--since" in argv else "v0"
    slugs = None
    if "--all" not in argv:
        try:
            slugs = changed_works(since)
        except subprocess.CalledProcessError as e:
            print(f"git: {e.stderr}", file=sys.stderr)
    out = pick(readers, slugs)
    why = "every reader" if slugs is None else f"only data of single works changed since {since} ({', '.join(sorted(slugs)) or 'none'})"
    print(f"{len(out)} of {len(readers)} readers: {why}", file=sys.stderr)
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
