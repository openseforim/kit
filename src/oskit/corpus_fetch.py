"""Fetch the Sefaria corpora for a CI build (GitHub Actions), from Sefaria's public bucket, by the kit's manifest.

  python -m oskit.corpus_fetch <dest folder>        # e.g. $RUNNER_TEMP/corpora/sefaria; then OSKIT_CORPORA=<dest>

The manifest (oskit/data/sefaria_manifest.json, made by scripts/make_corpus_manifest.py from the local corpora)
lists every file of the local corpora/sefaria with its bucket path. A file that is already in <dest> (from the
Actions cache) is passed over. Anonymous HTTPS to storage.googleapis.com; 8 downloads at a time.

For CI only: on the owner's laptop, Python HTTP is not allowed by policy; there the corpora are on disk already
(tools/fetch_sefaria_texts.py, with gcloud).
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from importlib import resources
from pathlib import Path

URL = "https://storage.googleapis.com/{bucket}/{key}"


def manifest():
    return json.loads(resources.files("oskit").joinpath("data/sefaria_manifest.json").read_text(encoding="utf-8"))


def fetch_one(m, rel, info, dest):
    out = dest / rel
    if out.is_file() and out.stat().st_size > 0:
        return "there"
    key = m["prefix"] + info["path"] + m["suffix"]
    url = URL.format(bucket=m["bucket"], key=urllib.parse.quote(key))
    out.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                data = r.read()
            tmp = out.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(out)
            return "new"
        except Exception as e:  # noqa: BLE001  (network: retry, then report)
            err = e
            time.sleep(2 * (attempt + 1))
    print(f"FAILED {rel}: {err}", flush=True)
    return "failed"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    dest = Path(argv[0]).resolve()
    m = manifest()
    items = list(m["files"].items())
    with ThreadPoolExecutor(8) as ex:
        states = list(ex.map(lambda kv: fetch_one(m, kv[0], kv[1], dest), items))
    n = {s: states.count(s) for s in ("new", "there", "failed")}
    print(f"corpora: {len(items)} files; new {n['new']}, from cache {n['there']}, failed {n['failed']} -> {dest}")
    (dest / "export_date.txt").write_text(m["export_date"] + "\n", encoding="utf-8")
    if n["failed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
