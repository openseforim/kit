"""Turn the source citations in the English into Sefaria links (class "ref"). The site's /assets/os-verses.js shows
the text of an a.ref Sefaria link in a popup on click (ctrl/cmd click opens Sefaria), as in the other readers.

Copied from the Weiss reader (weiss-dor-dor/scripts/cite.py, 05-Dec-2026) and extended for Frankel's forms:
  - Frankel cites a Bavli folio mostly without its side ("Kiddushin 66", "Berakhot 47, 54"): such a folio links to
    both sides ("Kiddushin.66a-66b"). After "Yerushalmi" (or with "halakhah N" after it) the bare number is a chapter
    of the Yerushalmi, after "Tosefta" a chapter of the Tosefta. A tractate with no Bavli (Kelim, Ma'asrot) and a
    bare number gets no link.
  - Every link is checked against the Sefaria texts in ../corpora/sefaria (title exists, chapter:mishnah or folio in
    range); a reference that fails the check stays plain text (listed by `py -3.13 -I scripts/cite.py`).

  link(html_text) -> html_text with <a class="ref" href="https://www.sefaria.org/..."> around each citation found
  py -3.13 -I scripts/cite.py      -> counts of citations found in data/en, samples, and references not linked

Forms: Bible "Isaiah 58:13", "1 Samuel 2:3-5"; Bavli "Shabbat 56a", "Ḥagigah (5a, 13a)", "Bavli Shabbat 56a",
"Shabbat 56", "Berakhot 47, 54"; Mishnah "Kelim 17:16", "Mishnah Kelim 17:16"; "Yerushalmi Pe'ah 1:1",
"Yerushalmi Pesachim 7"; "Tosefta Yoma 3" / "Tosefta Yoma 3:2"; Midrash Rabbah on the Torah and the five scrolls,
by the English or the Hebrew name ("Genesis Rabbah 12", "Bereshit Rabbah, ch. 68:4", "Kohelet Rabbah 7:2",
"Lamentations Rabbah 1"); "Sifrei Devarim 48", "Sifre on Numbers § 12"; "Avot de-Rabbi Natan ch. 4". These are
checked too: a chapter that Sefaria's text does not have gets no link.
Not linked (no safe rule yet): Sifra, the Mekhilta and the Tanhuma by parashah name, "Sifrei, Va'ethanan, piska 31"
(needs the parashah -> book table), the Pesikta (Buber's leaves, see corpora/pesikta-buber), the petichta of a
Rabbah, and a title that stands in italics (the number is then outside the <i> tag)."""
import json
import re
import sys
from pathlib import Path

from oskit import mt_refs, paths  # Mishneh Torah citations ("Hilkhot Teshuvah 3:5"), linked before the rest

BIBLE = {
    "Genesis": "Genesis", "Exodus": "Exodus", "Leviticus": "Leviticus", "Numbers": "Numbers",
    "Deuteronomy": "Deuteronomy", "Joshua": "Joshua", "Judges": "Judges", "Ruth": "Ruth",
    "1 Samuel": "I Samuel", "I Samuel": "I Samuel", "2 Samuel": "II Samuel", "II Samuel": "II Samuel",
    "1 Kings": "I Kings", "I Kings": "I Kings", "2 Kings": "II Kings", "II Kings": "II Kings",
    "Isaiah": "Isaiah", "Jeremiah": "Jeremiah", "Ezekiel": "Ezekiel", "Hosea": "Hosea", "Joel": "Joel",
    "Amos": "Amos", "Obadiah": "Obadiah", "Jonah": "Jonah", "Micah": "Micah", "Nahum": "Nahum",
    "Habakkuk": "Habakkuk", "Zephaniah": "Zephaniah", "Haggai": "Haggai", "Zechariah": "Zechariah",
    "Malachi": "Malachi", "Psalms": "Psalms", "Psalm": "Psalms", "Proverbs": "Proverbs", "Job": "Job",
    "Song of Songs": "Song of Songs", "Lamentations": "Lamentations", "Ecclesiastes": "Ecclesiastes",
    "Esther": "Esther", "Daniel": "Daniel", "Ezra": "Ezra", "Nehemiah": "Nehemiah",
    "1 Chronicles": "I Chronicles", "I Chronicles": "I Chronicles", "2 Chronicles": "II Chronicles",
    "II Chronicles": "II Chronicles",
    # short forms, as in the translator's [brackets]: also linked where they stand outside a bracket (the notes)
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
    "Josh": "Joshua", "Judg": "Judges", "1 Sam": "I Samuel", "2 Sam": "II Samuel", "1 Kgs": "I Kings",
    "2 Kgs": "II Kings", "Isa": "Isaiah", "Jer": "Jeremiah", "Ezek": "Ezekiel", "Hos": "Hosea", "Obad": "Obadiah",
    "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah",
    "Mal": "Malachi", "Ps": "Psalms", "Prov": "Proverbs", "Song": "Song of Songs", "Lam": "Lamentations",
    "Eccl": "Ecclesiastes", "Esth": "Esther", "Dan": "Daniel", "Neh": "Nehemiah", "1 Chr": "I Chronicles",
    "2 Chr": "II Chronicles",
}
TRACT = {
    "Berakhot": "Berakhot", "Pe'ah": "Peah", "Peah": "Peah", "Demai": "Demai", "Kilayim": "Kilayim",
    "Kil'ayim": "Kilayim",
    "Shevi'it": "Sheviit", "Sheviit": "Sheviit", "Terumot": "Terumot", "Ma'aserot": "Maasrot",
    "Ma'asrot": "Maasrot", "Maasrot": "Maasrot",
    "Ma'aser Sheni": "Maaser Sheni", "Maaser Sheni": "Maaser Sheni", "Maaserot": "Maasrot", "Taanit": "Taanit", "Meilah": "Meilah",
    "Negaim": "Negaim", "Mikvaot": "Mikvaot", "Ḥallah": "Challah", "Hallah": "Challah", "Challah": "Challah", "Orlah": "Orlah",
    "Bikkurim": "Bikkurim", "Shabbat": "Shabbat", "Eruvin": "Eruvin", "Pesaḥim": "Pesachim",
    "Pesahim": "Pesachim", "Pesachim": "Pesachim", "Shekalim": "Shekalim", "Yoma": "Yoma", "Sukkah": "Sukkah",
    "Beitzah": "Beitzah", "Betzah": "Beitzah", "Beiẓah": "Beitzah", "Beẓah": "Beitzah", "Rosh Hashanah": "Rosh Hashanah", "Ta'anit": "Taanit",
    "Megillah": "Megillah", "Mo'ed Katan": "Moed Katan", "Moed Katan": "Moed Katan", "Ḥagigah": "Chagigah",
    "Hagigah": "Chagigah", "Chagigah": "Chagigah", "Yevamot": "Yevamot", "Ketubbot": "Ketubot", "Ketubot": "Ketubot",
    "Nedarim": "Nedarim", "Nazir": "Nazir", "Sotah": "Sotah", "Gittin": "Gittin", "Kiddushin": "Kiddushin",
    "Bava Kamma": "Bava Kamma", "Bava Metzia": "Bava Metzia", "Bava Metzi'a": "Bava Metzia", "Bava Meẓi'a": "Bava Metzia", "Bava Meẓia": "Bava Metzia", "Bava Metsi'a": "Bava Metzia",
    "Bava Batra": "Bava Batra", "Sanhedrin": "Sanhedrin", "Makkot": "Makkot", "Shevu'ot": "Shevuot",
    "Shevuot": "Shevuot", "Eduyot": "Eduyot", "Avodah Zarah": "Avodah Zarah", "Avot": "Pirkei Avot",
    "Horayot": "Horayot", "Zevaḥim": "Zevachim", "Zevahim": "Zevachim", "Zevachim": "Zevachim", "Menaḥot": "Menachot",
    "Menahot": "Menachot", "Menachot": "Menachot", "Ḥullin": "Chullin", "Hullin": "Chullin", "Chullin": "Chullin",
    "Bekhorot": "Bekhorot",
    "Arakhin": "Arakhin", "Temurah": "Temurah", "Keritot": "Keritot", "Me'ilah": "Meilah", "Tamid": "Tamid",
    "Middot": "Middot", "Kinnim": "Kinnim", "Kelim": "Kelim", "Ohalot": "Oholot", "Oholot": "Oholot",
    "Nega'im": "Negaim", "Parah": "Parah", "Tohorot": "Tahorot", "Tahorot": "Tahorot", "Teharot": "Tahorot",
    "Mikva'ot": "Mikvaot", "Niddah": "Niddah",
    "Makhshirin": "Makhshirin", "Zavim": "Zavim", "Tevul Yom": "Tevul Yom", "Yadayim": "Yadayim",
    "Uktzin": "Oktzin", "Oktzin": "Oktzin",
    # the Tosefta divides Kelim in three (Frankel: "Tosefta Kelim Bava Metzia 4")
    "Kelim Bava Kamma": "Kelim Kamma", "Kelim Bava Metzia": "Kelim Metzia", "Kelim Bava Batra": "Kelim Batra",
}
# Midrash Rabbah: the name before "Rabbah", English or Hebrew, -> Sefaria's title (18-Dec-2026: the Hebrew names
# and the five scrolls; before, only "Genesis Rabbah" ... "Deuteronomy Rabbah", and with no check)
RABBAH = {"Genesis": "Bereshit", "Bereshit": "Bereshit", "Bereishit": "Bereshit",
          "Exodus": "Shemot", "Shemot": "Shemot",
          "Leviticus": "Vayikra", "Vayikra": "Vayikra", "Va-Yikra": "Vayikra", "Vayyikra": "Vayikra",
          "Numbers": "Bamidbar", "Bamidbar": "Bamidbar", "Bemidbar": "Bamidbar", "Be-Midbar": "Bamidbar",
          "Deuteronomy": "Devarim", "Devarim": "Devarim",
          "Ecclesiastes": "Kohelet", "Kohelet": "Kohelet", "Qohelet": "Kohelet",
          "Song of Songs": "Shir HaShirim", "Shir ha-Shirim": "Shir HaShirim", "Shir HaShirim": "Shir HaShirim",
          "Canticles": "Shir HaShirim",
          "Lamentations": "Eikhah", "Eikhah": "Eikhah", "Ekhah": "Eikhah", "Eichah": "Eikhah",
          "Ruth": "Ruth", "Esther": "Esther"}
# In Sefaria's Eikhah, Esther and Ruth Rabbah the second number counts paragraphs of the chapter; a printed "1:16"
# is mostly chapter and verse. So "Lamentations Rabbah 1:16" links to the chapter only.
RABBAH_CHAPTER_ONLY = {"Eikhah Rabbah", "Esther Rabbah", "Ruth Rabbah"}
SIFREI = {"Numbers": "Sifrei Bamidbar", "Bamidbar": "Sifrei Bamidbar", "Bemidbar": "Sifrei Bamidbar",
          "Deuteronomy": "Sifrei Devarim", "Devarim": "Sifrei Devarim"}
MIDRASH_FOLDER = {"Sifrei Bamidbar": "Midrash Halakhah", "Sifrei Devarim": "Midrash Halakhah",
                  "Avot DeRabbi Natan": "Minor Tractates"}  # every "... Rabbah": Midrash Rabbah
URL = "https://www.sefaria.org/"
CORPUS = paths.corpus()


def alt(keys):
    return "|".join(re.escape(k) for k in sorted(keys, key=len, reverse=True))


T = alt(TRACT)
LOC = r"\d+[ab](?:[–-]\d*[ab])?"
FOL = r"\d+(?:[–-]\d+)?"
# order matters: Rabbah before Bible, prefixed forms before bare tractates, sides and chapter:mishnah before a bare folio
# between a midrash's name and its number: a space, or ", ch. " / " section " / ", § " and the like
SEP = r"(?:,? (?:ch\.|chap\.|chapter|parashah|parasha|section|sec\.|piska|pisqa|§) ?| )"
PAT = re.compile(
    rf"(?P<rab>\b(?:{alt(RABBAH)}) Rabbah){SEP}(?P<rabloc>\d+(?::\d+)?)(?!\w|:\d)"
    rf"|(?P<sif>\bSifr(?:ei|e|é)(?: on| to)? (?P<sifb>{alt(SIFREI)})){SEP}(?P<sifloc>\d+(?::\d+)?)(?!\w|:\d)"
    rf"|(?P<arn>\bAvot (?:de-|de|d'|De)Rabbi Nath?an){SEP}(?P<arnloc>\d+(?::\d+)?)(?!\w|:\d)"
    rf"|(?P<pre>\b(?:Yerushalmi|Jerusalem Talmud|Tosefta|Mishnah|Bavli)) (?P<pt>{T}) (?P<ploc>\d+(?::\d+)?[ab]?)(?!\w|:\d)"
    rf"|(?P<book>\b(?:{alt(BIBLE)})) (?P<bc>\d+):(?P<bv>\d+(?:[–-]\d+)?)(?!\w|:\d)"
    rf"|(?P<tr>\b(?:{T})) (?P<open>\(?)(?P<locs>{LOC}(?:, {LOC})*)(?!\w|:\d)"
    rf"|(?P<mt>\b(?:{T})) (?P<mc>\d+):(?P<mm>\d+)(?!\w|:\d)"
    rf"|(?P<bt>\b(?:{T})) (?P<blocs>{FOL}(?:, {FOL}(?![\w–-]|:\d))*)(?![\w–-]|:\d)"
)


# A bare "Tractate 3:4" takes its work from the nearest work name before it in the same parenthesis or sentence
# ("the Yerushalmi in Sanhedrin 11:10", "Yerushalmi Berakhot 2:4; Ta'anit 2:2"); with none, it is the Mishnah.
WORK_BEFORE = re.compile(r"\b(Yerushalmi|Jerusalem Talmud|Tosefta|Mishnah|Bavli|Gemara)\b")
SENT_END = re.compile(r"(?<!\bch)(?<!\bp)(?<!\bpp)(?<!\bvol)(?<!\bhal)(?<!\bibid)(?<!\bcf)(?<!\bR)(?<!\bb)[.!?]\s+(?=[A-Z\"“])")
WORK_PREFIX = {"Yerushalmi": "Jerusalem Talmud ", "Jerusalem Talmud": "Jerusalem Talmud "}  # not the Tosefta: the N:N after it are Mishnah
_TEXT = {}
SKIPPED = []  # (citation, Sefaria ref) that failed the check against the corpus


def corpus_text(work, t):
    """Sefaria's text array of a work ('' Bavli, 'Mishnah ', 'Tosefta ', 'Jerusalem Talmud ') or None."""
    key = (work, t)
    if key not in _TEXT:
        folder = {"": "Bavli", "Mishnah ": "Mishnah", "Tosefta ": "Tosefta", "Jerusalem Talmud ": "Yerushalmi"}[work]
        names = [t, t.replace("Taanit", "Ta'anit"), t.replace("Oktzin", "Oktsin")]
        pre = "" if t == "Pirkei Avot" else work
        _TEXT[key] = None
        for n in names:
            f = CORPUS / folder / f"{pre}{n}.json"
            if f.exists():
                _TEXT[key] = json.loads(f.read_text(encoding="utf-8"))["text"]
                break
    return _TEXT[key]


def have_corpus():
    return CORPUS.exists()


def midrash_ref(title, loc, chapter_only=False):
    """Sefaria reference of '12' or '12:5' in a midrash ('Bereshit Rabbah', 'Sifrei Devarim', 'Avot DeRabbi Natan'),
    checked against the corpus; None when the chapter is not there. A second number that the chapter does not
    have (another division of the print) gives the chapter."""
    c, _, p = loc.partition(":")
    if not have_corpus():
        return f"{title}.{c}" + (f".{p}" if p and not chapter_only else "")
    key = ("midrash", title)
    if key not in _TEXT:
        f = CORPUS / MIDRASH_FOLDER.get(title, "Midrash Rabbah") / f"{title}.json"
        tx = json.loads(f.read_text(encoding="utf-8"))["text"] if f.exists() else None
        _TEXT[key] = tx.get("") if isinstance(tx, dict) else tx  # Eikhah, Esther, Ruth: the chapters, not the petichta
    tx = _TEXT[key]
    if not tx or not 1 <= int(c) <= len(tx) or not tx[int(c) - 1]:
        return None
    if p and not chapter_only and 1 <= int(p) <= len(tx[int(c) - 1]) and tx[int(c) - 1][int(p) - 1]:
        return f"{title}.{c}.{p}"
    return f"{title}.{c}"


def ok_chapter(work, t, c, m=None):
    """Chapter c (and paragraph m) exists in the corpus text of the work."""
    if not have_corpus():
        return True
    tx = corpus_text(work, t)
    if tx is None or not 1 <= c <= len(tx) or not tx[c - 1]:
        return False
    return m is None or 1 <= m <= len(tx[c - 1])


def ok_side(t, daf, side):
    if not have_corpus():
        return True
    tx = corpus_text("", t)
    if tx is None or daf < 2:
        return False
    i = 2 * daf - 2 + (side == "b")
    return i < len(tx) and bool(tx[i])


def bavli_ref(t, loc):
    """'56a', '56a-57b', '56' (both sides), '30-31' -> Sefaria location, or None if not in the Bavli."""
    loc = loc.replace("–", "-")
    m = re.fullmatch(r"(\d+)([ab]?)(?:-(\d*)([ab]?))?", loc)
    if not m:
        return None
    d1, s1, d2, s2 = int(m.group(1)), m.group(2), m.group(3), m.group(4)
    if m.group(3) is None and not s2:  # one folio
        if s1:
            return f"{d1}{s1}" if ok_side(t, d1, s1) else None
        if not ok_side(t, d1, "a"):
            return None
        return f"{d1}a-{d1}b" if ok_side(t, d1, "b") else f"{d1}a"
    d2 = int(d2) if d2 else d1
    s1, s2 = s1 or "a", s2 or "b"
    if d2 < d1 or not ok_side(t, d1, s1) or not ok_side(t, d2, s2):
        return None
    return f"{d1}{s1}-{d2}{s2}"


def jt_halakhot(t):
    tx = corpus_text("Jerusalem Talmud ", t)
    return [len(c) for c in tx] if tx is not None else None


def work_before(s, start):
    """The work name that governs a bare reference at s[start:]."""
    before = s[max(0, start - 160):start]
    ends = [m.end() for m in SENT_END.finditer(s[max(0, start - 160):start + 1])]
    cut = max(before.rfind("("), before.rfind(")"), ends[-1] - 1 if ends else -1)
    ms = list(WORK_BEFORE.finditer(before[cut + 1:]))
    if not ms:
        return None
    after = before[cut + 1:][ms[-1].end():]
    if re.match(r"\s*(?:there|ibid|,|\))", after):  # "and the Yerushalmi there": it goes back to the Mishnah
        return None
    if re.search(r"Tosafot Yom Tov|Bertinoro|Samson of Sens|Maimonides", after):  # a commentary on the Mishnah
        return None                                                                # named after the work name
    return ms[-1].group(1)


def a(ref, text):
    return f'<a class="ref" href="{URL}{ref.replace(" ", "_")}">{text}</a>'


def skip(text, ref):
    SKIPPED.append((text, ref))
    return text


_CTX = [""]  # the text before the string that link() is working on (earlier sentences of the same paragraph)
ADJ = re.compile(r"\b(Tosefta|Yerushalmi|Jerusalem Talmud)(?: there)?,?\s*\(?\s*$")


def ctx_work(m):
    """work_before() over the paragraph so far, not only the current sentence."""
    s = _CTX[0] + m.string[:m.start()]
    return work_before(s, len(s))


def _bare(m):
    """'Kiddushin 66', 'Berakhot 47, 54': Bavli folios, or chapters after 'Yerushalmi' / 'Tosefta'."""
    g = m.group
    t = TRACT[g("bt")]
    before = _CTX[0] + m.string[:m.start()]
    adj = ADJ.search(before[-40:])  # "the Tosefta, Nazir 4", "the Tosefta there, Gittin 7", "the Tosefta (Terumot 5)"
    w = adj.group(1) if adj else ctx_work(m)
    if w in ("Yerushalmi", "Jerusalem Talmud") or re.match(r",? (?:end of )?halakhah\b", m.string[m.end():]):
        work = "Jerusalem Talmud "
    elif w == "Tosefta":
        work = "Tosefta "
    else:
        work = ""
    # "Tosefta Kelim Bava Kamma 2 ... There, Bava Batra 7": the three parts of the Tosefta on Kelim
    if t.startswith("Bava ") and ("Tosefta Kelim" in before[-300:] or (work == "Tosefta " and "Kelim" in before[-300:])):
        work, t = "Tosefta ", "Kelim " + t.split()[1]
    if t.startswith("Kelim "):  # "Kelim Bava Batra 2": only the Tosefta has it
        work = "Tosefta "
    locs = g("blocs").split(", ")
    out = []
    for i, x in enumerate(locs):
        if work:
            c = int(re.match(r"\d+", x).group())
            ref = f"{work}{t}.{c}" if ok_chapter(work, t, c) and "-" not in x and "–" not in x else None
            if ref is None and not t.startswith("Kelim "):  # more than the chapters of that work: a Bavli folio
                loc = bavli_ref(t, x)
                ref = f"{t}.{loc}" if loc else None
        else:
            loc = bavli_ref(t, x)
            ref = f"{t}.{loc}" if loc else None
        shown = f"{g('bt')} {x}" if i == 0 else x
        out.append(a(ref, shown) if ref else skip(shown, f"{work}{t} {x}"))
    return ", ".join(out)


def _sub(m):
    g = m.group
    # "Hilkhot Nedarim 3:5" is the Mishneh Torah, not the Mishnah (2-Dec-2026: 11 such links went to the Mishnah)
    if re.search(r"Hilkhot\s+$", m.string[:m.start()]):
        return m.group(0)
    if g("rab") or g("sif") or g("arn"):
        if g("rab"):
            title, loc = RABBAH[g("rab")[:-len(" Rabbah")]] + " Rabbah", g("rabloc")
        elif g("sif"):
            title, loc = SIFREI[g("sifb")], g("sifloc")
        else:
            title, loc = "Avot DeRabbi Natan", g("arnloc")
            # the other recension (Schechter's version B) has its own chapters
            if re.match(r"\W{0,3}(?:version|recension|nusa[ḥh]) B\b", m.string[m.end():], re.I) \
                    or re.search(r"(?:version|recension|nusa[ḥh]) B (?:of )?(?:the )?$", m.string[:m.start()], re.I):
                return m.group(0)
        ref = midrash_ref(title, loc, title in RABBAH_CHAPTER_ONLY)
        return a(ref, m.group(0)) if ref else skip(m.group(0), f"{title} {loc}")
    if g("pre"):
        t, loc = TRACT[g("pt")], g("ploc")
        pre = {"Yerushalmi": "Jerusalem Talmud ", "Jerusalem Talmud": "Jerusalem Talmud ", "Tosefta": "Tosefta ",
               "Mishnah": "Mishnah ", "Bavli": ""}[g("pre")]
        if pre == "Mishnah " and t == "Pirkei Avot":
            pre = ""
        if pre == "" and g("pre") == "Bavli":
            b = bavli_ref(t, loc)
            return a(f"{t}.{b}", m.group(0)) if b else skip(m.group(0), f"{t} {loc}")
        if re.search(r"[ab]$", loc):
            return skip(m.group(0), f"{pre}{t} {loc}")
        work = "Mishnah " if pre == "" else pre  # Pirkei Avot is in the Mishnah folder
        c, _, h = loc.partition(":")
        if pre == "Jerusalem Talmud " and h:
            hal = jt_halakhot(t)
            if hal is not None and ok_chapter(work, t, int(c)) and not int(h) <= hal[int(c) - 1]:
                return a(f"{pre}{t}.{c}", m.group(0))  # no such halakhah in Sefaria: the chapter
        if not ok_chapter(work, t, int(c), int(h) if h else None):
            b = bavli_ref(t, loc) if pre == "Mishnah " and not h else None  # "the Mishnah Avodah Zarah 35": its folio
            return a(f"{t}.{b}", m.group(0)) if b else skip(m.group(0), f"{pre}{t} {loc}")
        return a(f"{pre}{t}.{loc.replace(':', '.')}", m.group(0))
    if g("book"):
        return a(f"{BIBLE[g('book')]}.{g('bc')}.{g('bv').replace('–', '-')}", m.group(0))
    if g("tr"):
        t = TRACT[g("tr")]
        locs = g("locs").split(", ")
        refs = [bavli_ref(t, x) for x in locs]
        if not g("open") and len(locs) == 1:  # "Berakhot 31b": the whole citation is the link
            return a(f"{t}.{refs[0]}", m.group(0)) if refs[0] else skip(m.group(0), f"{t} {locs[0]}")
        head = f"{g('tr')} {g('open')}"
        out = [a(f"{t}.{r}", x) if r else skip(x, f"{t} {x}") for x, r in zip(locs, refs)]
        return head + ", ".join(out)
    if g("bt"):
        return _bare(m)
    t = TRACT[g("mt")]
    c, h = int(g("mc")), int(g("mm"))
    pre = None if t == "Pirkei Avot" else WORK_PREFIX.get(ctx_work(m))
    if pre == "Jerusalem Talmud " and jt_halakhot(t) is None:  # no Yerushalmi on this tractate (Eduyot, Kelim)
        pre = None
    if pre == "Jerusalem Talmud ":
        hal = jt_halakhot(t)
        if not c <= len(hal):
            return skip(m.group(0), f"{pre}{t} {c}:{h}")
        if not h <= hal[c - 1]:  # no such halakhah in Sefaria: the chapter
            return a(f"{pre}{t}.{c}", m.group(0))
        return a(f"{pre}{t}.{c}.{h}", m.group(0))
    if not ok_chapter("Mishnah ", t, c, h):
        return skip(m.group(0), f"Mishnah {t} {c}:{h}")
    return a(f"{'' if t == 'Pirkei Avot' else 'Mishnah '}{t}.{c}.{h}", m.group(0))


def link(text, before=""):
    """Link citations in an HTML string, but not inside tags or existing links. `before`: the plain text that comes
    before it in the same paragraph (a sentence of an aligned row), so that a work name there still counts."""
    text = mt_refs.link(text)
    parts = re.split(r"(<a\b.*?</a>|<[^>]+>)", text)
    out, seen = [], before
    for p in parts:
        if p.startswith("<"):
            out.append(p)
            seen += re.sub(r"<[^>]+>", "", p)
        else:
            _CTX[0] = seen
            out.append(PAT.sub(_sub, p))
            seen += p
    _CTX[0] = ""
    return "".join(out)


# What os-verses.js already makes into buttons inside [brackets]: Bible abbreviations ("Deut 6:5", "1 Sam 2:3"),
# full Bible names, and m./b./y./t. tractate references. A bracket with one of these is left to it.
_OSV_BOOKS = ("Gen Exod Lev Num Deut Josh Judg Ruth Isa Jer Ezek Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag "
              "Zech Mal Ps Prov Job Song Lam Eccl Esth Dan Ezra Neh").split() + \
             ["1 Sam", "2 Sam", "1 Kgs", "2 Kgs", "1 Chr", "2 Chr"] + list(BIBLE)
OSV = re.compile(rf"\b(?:{alt(_OSV_BOOKS)}) \d|\b[bmyt]\. [A-ZḤ]")


def link_outside_osv(text, before=""):
    """link(), but a [bracket] that os-verses.js already handles is left as it is (it skips a bracket that has a
    link inside, so a link there would take away its buttons)."""
    out, seen = [], before
    for p in re.split(r"(\[[^\]]+\])", text):
        out.append(p if p.startswith("[") and OSV.search(p) else link(p, seen))
        seen += re.sub(r"<[^>]+>", "", p)
    return "".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from collections import Counter
    root = Path.cwd() / "data" / "en"  # run from the reader's folder
    c, n = Counter(), 0
    for p in sorted(root.glob("part-*.txt")):
        for m in PAT.finditer(p.read_text(encoding="utf-8")):
            kind = next(k for k in ("rab", "sif", "arn", "pre", "book", "tr", "mt", "bt") if m.group(k))
            c[kind] += 1
            n += 1
            out = _sub(m)
            if n % 150 == 0:
                print(kind, "|", m.group(0), "->", re.findall(r'href="[^"]+"', out))
    print(dict(c), n)
    print(f"not linked (failed the corpus check): {len(SKIPPED)}")
    print(f"Mishneh Torah citations not linked: {len(mt_refs.SKIPPED)}", sorted(set(mt_refs.SKIPPED)))
    for x in SKIPPED:
        print("  ", x)
