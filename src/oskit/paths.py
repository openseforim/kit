"""Where the kit finds the things outside a reader's repo: the site clone and the Sefaria corpora.

Before the kit, each module found them by a fixed offset from its own file (tools/ -> parents[1] = the site clone;
scripts/ -> parents[2] / "corpora"). The kit is installed, so its files are no longer beside the clones. Order:

1. an environment variable (OSKIT_SITE_ROOT, OSKIT_CORPORA): for CI, or an unusual layout;
2. a search upward from the given folder, the current folder and the running script, for the site clone
   (a folder `openseforim-site`, or a folder that is the site itself: CNAME + assets/os.css) and for
   `corpora/sefaria`.

The local layout (C:\\...\\judaica\\<reader>, ...\\judaica\\openseforim-site, ...\\judaica\\corpora) is found by step 2.
"""
import os
import sys
from functools import lru_cache
from pathlib import Path


def _starts(start=None):
    out = []
    if start:
        out.append(Path(start).resolve())
    out.append(Path.cwd().resolve())
    if sys.argv and sys.argv[0] and sys.argv[0] not in ("-c", "-m"):
        out.append(Path(sys.argv[0]).resolve().parent)
    return out


def _is_site(p):
    return (p / "CNAME").is_file() and (p / "assets" / "os.css").is_file()


def site_root(start=None):
    """The openseforim-site clone (it has /assets and /downloads), or None if there is none."""
    env = os.environ.get("OSKIT_SITE_ROOT")
    if env:
        return Path(env).resolve()
    for s in _starts(start):
        for p in (s, *s.parents):
            if _is_site(p):
                return p
            c = p / "openseforim-site"
            if c.is_dir() and _is_site(c):
                return c
    return None


@lru_cache(maxsize=None)
def corpora():
    """The folder corpora/sefaria (Sefaria's merged.json files), or None if there is none."""
    env = os.environ.get("OSKIT_CORPORA")
    if env:
        return Path(env).resolve()
    for s in _starts():
        for p in (s, *s.parents):
            c = p / "corpora" / "sefaria"
            if c.is_dir():
                return c
    return None


def corpus(*parts):
    """A folder inside corpora/sefaria; a path that does not exist if there are no corpora (callers check)."""
    c = corpora()
    if c is None:
        print("oskit: corpora/sefaria not found (set OSKIT_CORPORA); citations cannot be checked", file=sys.stderr)
        return Path("/nonexistent-oskit-corpora").joinpath(*parts)
    return c.joinpath(*parts)
