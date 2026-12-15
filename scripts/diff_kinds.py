"""Sort the uncommitted changes of a reader's built pages into kinds: <head> only, footer/pager, body text.

  py -3.13 scripts/diff_kinds.py <reader folder> [pages folder, default docs]

For each changed file: which parts changed. A body change prints its first changed lines (with links stripped,
so a new citation link shows as 'links only'). Used to judge a rebuild before it is committed.
"""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
repo = Path(sys.argv[1]).resolve()
pages = sys.argv[2] if len(sys.argv) > 2 else "docs"


def git(*a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, encoding="utf-8").stdout


def parts(t):
    head, _, body = t.partition("</head>")
    foot = "".join(re.findall(r"(?s)<!--os:foot-->.*?<!--/os:foot-->|<nav class=\"os-pager\".*?</nav>", body))
    body = re.sub(r"(?s)<!--os:foot-->.*?<!--/os:foot-->|<nav class=\"os-pager\".*?</nav>", "", body)
    return head, foot, body


def nolinks(s):
    return re.sub(r'<a class="ref" href="[^"]*">(.*?)</a>', r"\1", s)


kinds, samples = Counter(), []
for f in git("diff", "--name-only", "--", pages).split():
    if not f.endswith(".html"):
        kinds["other file"] += 1
        continue
    old = git("show", f"HEAD:{f}")
    new = (repo / f).read_text(encoding="utf-8")
    (oh, of, ob), (nh, nf, nb) = parts(old), parts(new)
    k = []
    if oh != nh:
        k.append("head")
    if of != nf:
        k.append("footer/pager")
    if ob != nb:
        if nolinks(ob) == nolinks(nb):
            k.append("body: links only")
        else:
            k.append("body: text")
            ol, nl = nolinks(ob).splitlines(), nolinks(nb).splitlines()
            d = [(a, b) for a, b in zip(ol, nl) if a != b][:2]
            samples.append((f, d, len(ol), len(nl)))
    kinds[" + ".join(k) or "same (whitespace)"] += 1
for k, n in kinds.most_common():
    print(f"{n:5}  {k}")
for f, d, a, b in samples[:6]:
    print(f"\n{f} (lines {a} -> {b})")
    for x, y in d:
        print("  -", x[:220])
        print("  +", y[:220])
