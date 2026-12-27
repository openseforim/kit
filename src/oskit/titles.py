"""The English title of each work, and a few words that say what the book is (kit 0.21.0).

The one place for them is data/titles.json of the kit: slug -> {"en": title, "desc": description}. A work.json with
"title_en" or "title_desc" wins. The home page of the site (build.py) shows them, and the download files carry them
(oskit.export). A new reader: add its line there.
"""
import json
import re
import unicodedata
from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=None)
def _titles():
    return json.loads(resources.files("oskit").joinpath("data/titles.json").read_text(encoding="utf-8"))


def english(w):
    """(English title, description) of a work.json; ("", "") when it has none."""
    t = _titles().get(w.get("slug"), {})
    return w.get("title_en") or t.get("en", ""), w.get("title_desc") or t.get("desc", "")


def key(s):
    """A title without marks, signs and case, for a comparison: "Taḥkemoni" and "Tahkemoni" are the same."""
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w ]+", "", s.lower()).split())


def says_same(en, orig):
    """True when the English title holds the original title already: "The Book of Taḥkemoni", "Hierozoicon: ..."."""
    return f" {key(orig)} " in f" {key(en)} "
