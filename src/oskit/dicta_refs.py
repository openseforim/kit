"""Reference links to works that Sefaria does not have, with the text from the Dicta library (https://library.dicta.org.il, CC BY-SA 4.0).

    "Teshuvot ha-Geonim, ed. Lyck, no. 38"  ->  ... ed. Lyck, <a class="ref" href="https://library.dicta.org.il/book/..." data-ref="... 38">no. 38</a>

The post-build pass (oskit.postbuild) runs link() over every page. assets/os-verses.js shows the section in the same popup as a passage from Sefaria;
its text is in the repository openseforim/texts (sources/dicta, made by scripts/dicta_sections.py there). A number becomes a link only when the
section is in that repository: data/dicta_sections.json is the list, written by the same script.

py -3.13 -m oskit.dicta_refs <docs folder> [...]     what is linked in the built pages, one line for each number, and the numbers that are not there
"""
import html as html_
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).with_name("data") / "dicta_sections.json"
AP = r"(?:['’ʿ]|&#x27;|&#39;|&#8217;|&rsquo;)?"
W = r"[\0\s,.;:)\]”\"']"                                               # a tag (masked) or a mark between the name and the number
LABEL = r"(?:§§? ?|[Nn]os?\. ?|[Nn]r?s?\. ?|sections? |secs?\. ?|rules? |responsa |responsum )"
NAMES = {                                                             # the name, and whether a number may follow with no "no." or "§" before it
    "Teshuvot ha-Geonim, ed. Lyck": (r"\bLyck\b(?: ed(?:ition|\.)?)?", False),
    "Teshuvot ha-Geonim, Sha'arei Teshuvah": (rf"\bSha{AP}arei Teshuvah\b|\bSchaare Teschuba\b|Šaare tešuba", True),
    "Yad Malakhi": (rf"\bYad Mal{AP}akhi\b(?:, Kelalei ha-Alef)?", False),
    "Sefer ha-Rokeaḥ": (r"\bR[oō][kqḳ]ea(?:ḥ|ch)\b|\bRōḳēaḥ|\bRōkēaḥ)(?:, Hilkhot [A-Z]\w+|, H\. \w+)?(?:", True),
}
AFTER = r"(?![\d₀-₉⁰-⁹]|[a-dᵃᵇᶜᵈ]\b|[ᵃᵇᶜᵈ]|\0*[a-d]\b|[:.]\d)"           # 39b, 50ᶜ: a leaf of another print, no section
MORE = re.compile(rf"(\0*(?:, ?| ?[–-] ?| and | und |\. (?=\d+\.? ))\0*)(\d{{1,3}}){AFTER}")
TAG = re.compile(r"<(?:script|style|a|title|nav|button)\b.*?</(?:script|style|a|title|nav|button)>|<!--.*?-->", re.S | re.I)


def _sections() -> dict:
    return json.loads(DATA.read_text("utf-8")) if DATA.exists() else {}


SECTIONS = _sections()
FIND = {t: re.compile(rf"(?:{n}){W}{{0,24}}?(?:from )?(?P<lab>{LABEL}){'?' if bare else ''}(?P<no>\d{{1,3}}){AFTER}") for t, (n, bare) in NAMES.items()}


def _mask(s: str) -> str:
    """The page with its tags, and all that is already a link, as signs of the same length: a match has the same place in both."""
    s = TAG.sub(lambda m: "\1" * len(m[0]), s)
    return re.sub(r"<[^>]*>", lambda m: "\0" * len(m[0]), s)


def link(page: str, report: list | None = None) -> str:
    at = page.find("<body")
    if not SECTIONS or not any(x in page for x in ("Lyck", "Teshuvah", "Teschuba", "akhi", "each", "eaḥ", "ēaḥ")):
        return page
    m_, cuts = _mask(page), []
    for title, rx in FIND.items():
        there = SECTIONS.get(title, {})
        have = {str(n) for n in there.get("numbers", [])}
        for m in rx.finditer(m_, max(at, 0)):
            spots = [(m.start("lab") if m["lab"] else m.start("no"), m.end("no"), m["no"])]
            e, last = m.end("no"), int(m["no"])
            while (x := MORE.match(m_, e)) and int(x[2]) > last:      # "nos. 95, 96", "§§ 70–73"
                spots.append((x.start(2), x.end(2), x[2]))
                e, last = x.end(2), int(x[2])
            for a, b, n in spots:
                ok = n in have
                if report is not None:
                    report.append((title, n, ok, html_.unescape(re.sub(r"[\0\1]+", "", m_[max(0, a - 60):b + 25])).replace("\n", " ")))
                if ok:
                    cuts.append((a, b, title, n, there["url"]))
    out, pos = [], 0
    for a, b, title, n, url in sorted(set(cuts)):
        if a < pos:
            continue
        out += [page[pos:a], f'<a class="ref" href="{url}" data-ref="{html_.escape(title)} {n}">', page[a:b], "</a>"]
        pos = b
    return "".join(out) + page[pos:]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    for d in sys.argv[1:]:
        for f in sorted(Path(d).glob("*.html")):
            rep = []
            link(re.sub(r'<a class="ref" href="https://library\.dicta[^>]*>(.*?)</a>', r"\1", f.read_text("utf-8")), rep)
            for t, n, ok, w in rep:
                print("" if ok else "NOT THERE", t, n, "|", Path(d).parent.name, f.name, "|", w)


if __name__ == "__main__":
    main()
