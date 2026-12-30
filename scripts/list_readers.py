"""List the readers of the openseforim organisation that build with the kit, as a GitHub Actions matrix (JSON).

    python scripts/list_readers.py            (needs the gh CLI with a token: GH_TOKEN in a workflow)

A reader is a public repository whose .github/workflows/build.yml calls the kit's build-reader.yml. Its slug, build
command, pages folder and extra packages are read from the `with:` block of that file. Used by the kit's workflow
readers.yml (every reader built with the kit of the commit, before a release) and by scripts/start_builds.py.
"""
import base64
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ORG = "openseforim"


def gh(*args):
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def readers():
    names = (gh(f"orgs/{ORG}/repos", "--paginate", "-q", ".[] | select(.private or .archived | not) | .name") or "").split()
    out, names = [], sorted(names)
    with ThreadPoolExecutor(8) as pool:       # one call for each repository: eight at a time (one after the other took over 100 seconds)
        raws = list(pool.map(lambda n: gh(f"repos/{ORG}/{n}/contents/.github/workflows/build.yml", "-q", ".content"), names))
    for name, raw in zip(names, raws):
        if not raw:
            continue
        yml = base64.b64decode(raw).decode("utf-8")
        if "build-reader.yml@" not in yml:
            continue
        block = yml.partition("\n    with:")[2].partition("\n    permissions:")[0]

        def value(key, default):
            m = re.search(rf"^\s*{key}:\s*(.+?)\s*$", block, re.M)
            return m.group(1).strip("\"'") if m else default
        ref = re.search(r"build-reader\.yml@(\S+)", yml).group(1)
        out.append({"repo": name, "slug": value("slug", name), "build": value("build", "python scripts/build_site.py"),
                    "pages": value("pages", "docs"), "pip": value("pip", ""), "kit": ref})
    return out


if __name__ == "__main__":
    rs = readers()
    if not rs:
        sys.exit("no reader found (is gh signed in?)")
    print(json.dumps(rs, ensure_ascii=False))
