"""Mishneh Torah citations -> Sefaria links, checked against the texts in ../corpora/sefaria/Mishneh Torah.

  link(html_text)   "Hilkhot Teshuvah 3:5", "Mishneh Torah, Hilkhot De'ot 6:1", "Laws of Repentance 5:2",
                    "Mishneh Torah, Repentance 5:2"  ->  <a class="ref" href=".../Mishneh_Torah,_Repentance.5.2">
  resolve(name)     transliterated or English name of a treatise -> Sefaria's title without "Mishneh Torah, ", or None
  py -3.13 -I scripts/mt_refs.py     self-test: every title of the table has a file; citations in data/en; not linked

cite.link() calls link() first, so that "Hilkhot Nedarim 3:5" does not go to the Mishnah. A citation is linked only
when the treatise is known and chapter:halakhah is in range in the corpus; the others stay plain text (SKIPPED).
No link after "Tur", "Shulḥan Arukh", "Rif", "Rosh" (their "Hilkhot" are other works).
Written 11-Dec-2026. The same file is in each reader that has cite.py; change all copies together.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

from oskit import paths

CORPUS = paths.corpus("Mishneh Torah")
URL = "https://www.sefaria.org/"
# Sefaria title (after "Mishneh Torah, ") : names in transliteration. The first word alone is added where it is clear.
TABLE = {
    # Madda
    "Foundations of the Torah": ["Yesodei ha-Torah", "Yesode ha-Torah"],
    "Human Dispositions": ["De'ot", "Deot"],
    "Torah Study": ["Talmud Torah"],
    "Foreign Worship and Customs of the Nations": ["Avodah Zarah", "Avodat Kokhavim", "Avodat Kokhavim u-Mazzalot",
                                                   "Akum", "Avodah Zarah ve-Ḥukkot ha-Goyim", "Idolatry"],
    "Repentance": ["Teshuvah"],
    # Ahavah
    "Reading the Shema": ["Keri'at Shema", "Kriat Shema"],
    "Prayer and the Priestly Blessing": ["Tefillah", "Tefillah u-Nesi'at Kappayim", "Nesi'at Kappayim", "Prayer"],
    "Tefillin, Mezuzah and the Torah Scroll": ["Tefillin", "Tefillin u-Mezuzah ve-Sefer Torah", "Mezuzah", "Sefer Torah"],
    "Fringes": ["Tzitzit"],
    "Blessings": ["Berakhot"],
    "Circumcision": ["Milah"],
    # Zemanim
    "Sabbath": ["Shabbat"],
    "Eruvin": ["Eruvin"],
    "Rest on the Tenth of Tishrei": ["Shevitat Asor"],
    "Rest on a Holiday": ["Yom Tov", "Shevitat Yom Tov"],
    "Leavened and Unleavened Bread": ["Ḥametz u-Matzah", "Ḥametz"],
    "Shofar, Sukkah and Lulav": ["Shofar", "Sukkah", "Lulav", "Shofar ve-Sukkah ve-Lulav"],
    "Sheqel Dues": ["Shekalim"],
    "Sanctification of the New Month": ["Kiddush ha-Ḥodesh", "Sanctification of the New Moon"],
    "Fasts": ["Ta'aniyot", "Ta'anit"],
    "Scroll of Esther and Hanukkah": ["Megillah", "Megillah va-Ḥanukkah", "Ḥanukkah"],
    # Nashim
    "Marriage": ["Ishut"],
    "Divorce": ["Gerushin"],
    "Levirate Marriage and Release": ["Yibbum", "Yibbum va-Ḥalitzah"],
    "Virgin Maiden": ["Na'arah Betulah", "Na'arah"],
    "Woman Suspected of Infidelity": ["Sotah"],
    # Kedushah
    "Forbidden Intercourse": ["Issurei Bi'ah", "Issure Bi'ah"],
    "Forbidden Foods": ["Ma'akhalot Asurot"],
    "Ritual Slaughter": ["Sheḥitah"],
    # Haflaah
    "Oaths": ["Shevuot"],
    "Vows": ["Nedarim"],
    "Nazariteship": ["Nezirut"],
    "Appraisals and Devoted Property": ["Arakhin", "Arakhin va-Ḥaramin"],
    # Zeraim
    "Diverse Species": ["Kilayim"],
    "Gifts to the Poor": ["Mattenot Aniyyim", "Matnot Aniyim"],
    "Heave Offerings": ["Terumot", "Terumah"],
    "Tithes": ["Ma'aser", "Ma'aserot"],
    "Second Tithes and Fourth Year's Fruit": ["Ma'aser Sheni", "Ma'aser Sheni ve-Neta Reva'i", "Neta Reva'i"],
    "First Fruits and other Gifts to Priests Outside the Sanctuary": ["Bikkurim"],
    "Sabbatical Year and the Jubilee": ["Shemittah", "Shemittah ve-Yovel", "Shemittah ve-Yovelot"],
    # Avodah
    "The Chosen Temple": ["Beit ha-Beḥirah", "Bet ha-Beḥirah"],
    "Vessels of the Sanctuary and Those Who Serve Therein": ["Kelei ha-Mikdash", "Kele ha-Mikdash"],
    "Admission into the Sanctuary": ["Bi'at ha-Mikdash", "Bi'at Mikdash"],
    "Things Forbidden on the Altar": ["Issurei Mizbe'aḥ", "Issurei ha-Mizbe'aḥ", "Issurei Mizbeaḥ"],
    "Sacrificial Procedure": ["Ma'aseh ha-Korbanot"],
    "Daily Offerings and Additional Offerings": ["Temidin u-Musafin", "Temidin"],
    "Sacrifices Rendered Unfit": ["Pesulei ha-Mukdashin", "Pesule ha-Mukdashin"],
    "Service on the Day of Atonement": ["Avodat Yom ha-Kippurim"],
    "Trespass": ["Me'ilah"],
    # Korbanot
    "Paschal Offering": ["Korban Pesaḥ"],
    "Festival Offering": ["Ḥagigah"],
    "Firstlings": ["Bekhorot"],
    "Offerings for Unintentional Transgressions": ["Shegagot"],
    "Offerings for Those with Incomplete Atonement": ["Meḥusrei Kapparah", "Meḥusre Kapparah"],
    "Substitution": ["Temurah"],
    # Taharah
    "Defilement by a Corpse": ["Tum'at Met"],
    "Red Heifer": ["Parah Adumah", "Parah"],
    "Defilement by Leprosy": ["Tum'at Tzara'at"],
    "Those Who Defile Bed or Seat": ["Metamme'ei Mishkav u-Moshav", "Metamei Mishkav u-Moshav"],
    "Other Sources of Defilement": ["She'ar Avot ha-Tum'ot", "She'ar Avot ha-Tum'ah", "Avot ha-Tum'ot", "Avot ha-Tum'ah"],
    "Defilement of Foods": ["Tum'at Okhalin"],
    "Vessels": ["Kelim"],
    "Immersion Pools": ["Mikva'ot"],
    # Nezikim
    "Damages to Property": ["Nizkei Mamon", "Nizke Mamon"],
    "Theft": ["Genevah"],
    "Robbery and Lost Property": ["Gezelah va-Avedah", "Gezelah", "Avedah"],
    "One Who Injures a Person or Property": ["Ḥovel u-Mazzik", "Ḥovel"],
    "Murderer and the Preservation of Life": ["Rotze'aḥ", "Rotze'aḥ u-Shemirat Nefesh", "Rotzeaḥ u-Shemirat ha-Nefesh"],
    # Kinyan
    "Sales": ["Mekhirah"],
    "Ownerless Property and Gifts": ["Zekhiyyah u-Mattanah", "Zekhiyyah"],
    "Neighbors": ["Shekhenim"],
    "Agents and Partners": ["Sheluḥin ve-Shutafin", "Sheluḥin"],
    "Slaves": ["Avadim"],
    # Mishpatim
    "Hiring": ["Sekhirut"],
    "Borrowing and Deposit": ["She'elah u-Fikkadon", "She'elah"],
    "Creditor and Debtor": ["Malveh ve-Loveh", "Malveh"],
    "Plaintiff and Defendant": ["To'en ve-Nit'an", "To'en"],
    "Inheritances": ["Naḥalot"],
    # Shoftim
    "The Sanhedrin and the Penalties within Their Jurisdiction": ["Sanhedrin"],
    "Testimony": ["Edut"],
    "Rebels": ["Mamrim"],
    "Mourning": ["Evel", "Avel"],
    "Kings and Wars": ["Melakhim", "Melakhim u-Milḥamot", "Melakhim u-Milḥamoteihem", "Kings"],
}


def norm(name):
    """Loose key of a treatise name: no marks, no apostrophes, kh/ch -> h, tz/ts -> z, no double letters,
    no final h, no article or conjunction words."""
    s = unicodedata.normalize("NFD", name.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"['’‘ʿʾ`]", "", s).replace("-", " ")
    s = s.replace("tz", "z").replace("ts", "z").replace("kh", "h").replace("ch", "h").replace("q", "k")
    s = re.sub(r"(.)\1", r"\1", s)
    ws = [re.sub(r"(?<=[aeiou])h$", "", w) for w in s.split() if w not in ("ha", "he", "the", "of", "and")]
    return " ".join(re.sub(r"ei\b|ei(?= )", "e", w) for w in ws)


KEY = {}
for _title, _names in TABLE.items():
    for _n in [_title] + _names:
        KEY.setdefault(norm(_n), _title)


def resolve(name):
    return KEY.get(norm(name))


_TEXT = {}
SKIPPED = []   # (citation, reason)


def chapters(title):
    if title not in _TEXT:
        f = CORPUS / f"Mishneh Torah, {title}.json"
        _TEXT[title] = json.loads(f.read_text(encoding="utf-8"))["text"] if f.exists() else None
    return _TEXT[title]


def in_range(title, c, h):
    if not CORPUS.exists():
        return True
    tx = chapters(title)
    return tx is not None and 1 <= c <= len(tx) and 1 <= h <= len(tx[c - 1])


WORD = r"[A-ZḤẒṢṬa-zḥẓṣṭ][\w'’]*(?:-[\w'’]+)*"
PAT = re.compile(
    rf"(?P<lead>\b(?:Mishneh Torah, )?(?:Hilkhot|Hilchot|Laws of(?: the)?) |\bMishneh Torah, )"
    rf"(?P<name>{WORD}(?: {WORD}){{0,6}}?) (?P<c>\d+):(?P<h>\d+)(?:[–-](?P<h2>\d+))?(?!\w|:\d)")
OTHER_WORK = re.compile(r"\b(?:Tur|Shulḥan Arukh|Shulchan Arukh|Rif|Rosh|Alfasi|Semag|Mordekhai)\b[^.;()]{0,30}$")


def _sub(m):
    whole = m.group(0)
    if OTHER_WORK.search(m.string[:m.start()]):
        return whole
    title = resolve(m.group("name"))
    if title is None:
        SKIPPED.append((whole, "treatise not known"))
        return whole
    c, h = int(m.group("c")), int(m.group("h"))
    h2 = int(m.group("h2")) if m.group("h2") else None
    if not in_range(title, c, h) or (h2 is not None and (h2 <= h or not in_range(title, c, h2))):
        SKIPPED.append((whole, f"not in range: Mishneh Torah, {title} {c}:{h}"))
        return whole
    ref = f"Mishneh Torah, {title}.{c}.{h}" + (f"-{h2}" if h2 else "")
    return f'<a class="ref" href="{URL}{ref.replace(" ", "_")}">{whole}</a>'


def link(text):
    """Link Mishneh Torah citations in an HTML string, but not inside tags or existing links."""
    parts = re.split(r"(<a\b.*?</a>|<[^>]+>)", text)
    return "".join(p if p.startswith("<") else PAT.sub(_sub, p) for p in parts)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    missing = [t for t in TABLE if chapters(t) is None]
    on_disk = sorted(f.stem[len("Mishneh Torah, "):] for f in CORPUS.glob("Mishneh Torah, *.json"))
    print(f"table: {len(TABLE)} treatises, {len(KEY)} names; no file for {len(missing)}: {missing}")
    print("files not in the table:", [t for t in on_disk if t not in TABLE])
    n = 0
    for p in sorted((Path.cwd() / "data").rglob("*.txt")) + \
            sorted((Path.cwd() / "data").rglob("*.json")):
        for m in PAT.finditer(p.read_text(encoding="utf-8", errors="replace")):
            n += 1
            out = _sub(m)
            if n <= 8:
                print("  ", m.group(0), "->", re.findall(r'href="[^"]+"', out))
    print(f"citations found in data: {n}; not linked: {len(SKIPPED)}")
    for x in sorted(set(SKIPPED)):
        print("  ", x)
