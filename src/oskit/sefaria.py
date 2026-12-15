"""Calls to the Sefaria API (https://www.sefaria.org/api/...) with the project's API key.

Since 14-Dec-2026 Sefaria gives one key per project, sent in the `x-api-key` header. Today only semantic search
(POST /api/knn-search) needs it; Sefaria says that later all endpoints will. Send every API call of the kit and the
readers' build scripts through this module, so the key is added in one place.

Where the key comes from, in this order:

1. the environment variable OSKIT_SEFARIA_KEY (in CI: the Actions secret SEFARIA_API_KEY);
2. the file OSKIT_SEFARIA_KEY_FILE, if set;
3. `.secrets/sefaria-api-key.txt` in the kit's own clone (git-ignored), or in a folder `openseforim-kit/.secrets`
   found by a search upward from the current folder.

No key: the call goes without the header (fine for the text endpoints today; knn-search then gives 401).
The key is server-side only: never write it into a page or a page's JavaScript. A key for browser code must be a
second key, limited to openseforim.org on https://www.sefaria.org/settings/developer.

Check the key (prints status codes and counts, never the key):   python -m oskit.sefaria check
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.sefaria.org/api/"
HEADER = "x-api-key"
KEY_NAME = "sefaria-api-key.txt"
USER_AGENT = "oskit (openseforim.org build kit)"


class SefariaError(Exception):
    """An HTTP error of the API. `status` is the code, `body` the answer (Sefaria's error JSON, if any)."""

    def __init__(self, status, body, url):
        self.status, self.body, self.url = status, body, url
        super().__init__(f"Sefaria API {status} for {url}: {body[:300]}")


def _key_files():
    env = os.environ.get("OSKIT_SEFARIA_KEY_FILE")
    if env:
        yield Path(env)
    # the kit's own clone (editable install: src/oskit/sefaria.py -> parents[2] is the clone)
    yield Path(__file__).resolve().parents[2] / ".secrets" / KEY_NAME
    here = Path.cwd().resolve()
    for p in (here, *here.parents):
        yield p / ".secrets" / KEY_NAME
        yield p / "openseforim-kit" / ".secrets" / KEY_NAME


def api_key():
    """The project's key, or None. Never print or log the value."""
    k = os.environ.get("OSKIT_SEFARIA_KEY", "").strip()
    if k:
        return k
    for f in _key_files():
        if f.is_file():
            k = f.read_text(encoding="utf-8").strip()
            if k:
                return k
    return None


def _request(method, path, params=None, body=None, key=None, timeout=60):
    url = path if path.startswith("http") else BASE + path.lstrip("/")
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    key = api_key() if key is None else key
    if key:
        headers[HEADER] = key
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    return urllib.request.Request(url, data=data, headers=headers, method=method), timeout


def _send(req, timeout):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SefariaError(e.code, e.read().decode("utf-8", "replace"), req.full_url) from None


def get(path, params=None, **kw):
    """GET an API path ("v3/texts/Genesis.1.1") and return the JSON. Raises SefariaError on an HTTP error."""
    return _send(*_request("GET", path, params=params, **kw))


def post(path, body, **kw):
    """POST JSON to an API path and return the JSON."""
    return _send(*_request("POST", path, body=body, **kw))


def text(ref, versions=("hebrew", "english"), **kw):
    """The v3 texts endpoint: /api/v3/texts/<ref>?version=...  (versions: "hebrew", "english|<title>", ...)."""
    return get("v3/texts/" + urllib.parse.quote(ref), params=[("version", v) for v in versions], **kw)


def knn_search(query, filters=None, result_limit=10, include_text=True, **kw):
    """Semantic search (POST /api/knn-search; needs the key). Returns the list of results (most similar first):
    dicts with ref, url, index_title, language, version_title, primary_category, all_categories, text."""
    body = {"query": query, "result_limit": result_limit, "include_text": include_text}
    if filters:
        body["filters"] = filters
    return post("knn-search", body, **kw).get("results", [])


def check():
    """One text call and one semantic search call; prints status and counts, never the key. Exit code 0 = both ok."""
    k = api_key()
    print(f"key: {'found, ' + str(len(k)) + ' characters, prefix sfr_ ' + str(k.startswith('sfr_')) if k else 'NOT FOUND'}")
    ok = True
    try:
        j = text("Genesis.1.1")
        langs = sorted({v.get("language") for v in j.get("versions", [])})
        print(f"v3/texts/Genesis.1.1: ok, ref {j.get('ref')!r}, versions {langs}")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"v3/texts/Genesis.1.1: FAILED {getattr(e, 'status', '')} {getattr(e, 'body', e)!s:.200}")
    try:
        res = knn_search("Why do we rest on the seventh day?", filters={"primary_category": "Talmud"},
                         result_limit=3)
        print(f"knn-search: ok, {len(res)} results: {[r.get('ref') for r in res]}")
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"knn-search: FAILED {getattr(e, 'status', '')} {getattr(e, 'body', e)!s:.200}")
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        sys.exit(check())
    print(__doc__)
