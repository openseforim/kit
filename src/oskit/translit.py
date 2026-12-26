"""Transliteration of words in other scripts: Greek, Arabic and Persian, Ethiopic and Coptic in Latin letters;
Syriac and Samaritan in Hebrew letters. Made from the code of the *Hierozoicon* reader (openseforim/bochart).

    from oskit import translit
    translit.translit("κόραξ")            -> "korax"
    translit.translit("ܕܒܫܐ")             -> "דבשא"
    translit.translit("ሰብእ")             -> "sabəʾ"
    translit.span("κόραξ")                -> '<span class="nl" data-tr="korax" tabindex="-1"><bdi ...>κόραξ</bdi></span>'
    translit.mark_html(html)              -> each word of these scripts in the text of a page gets such a span
    translit.CSS                          -> the style: the form shows when the reader points at the word or taps it

What it can and cannot do:
- Everything is what is *written*, not a pronunciation. No dictionary is used.
- Greek: the general style of the SBL Handbook (ē, ō, y; h for the rough breathing; ng, nk, nx, nch); accents and the
  iota subscript are not written.
- Arabic and Persian: the letters of the IJMES table. Short vowels only where the text has the vowel signs; a word
  without them gives its consonants and long vowels as they stand ("ḥṣrm" for حصرم). `words` can hold a table
  {arabic word: full form} for a reader that has one; it goes before the rules.
- Hebrew in square script gets nothing, on purpose: the readers of these books read it.
- Letters that an editor supplied in brackets belong to the word: [ἀ]παί[δευ]τ[ος] gives "[a]pai[deu]t[os]".
- A single letter (a label in a list, an abbreviation) gets nothing.
"""

from __future__ import annotations

import html as _html
import re
import unicodedata

SYRIAC = dict(zip("ܐܒܓܕܗܘܙܚܛܝܟܠܡܢܣܥܦܨܩܪܫܬ", "אבגדהוזחטיכלמנסעפצקרשת"))
SYRIAC.update({"ܤ": "ס", "ܧ": "פ", "ܜ": "ט", "ܔ": "ג", "ܖ": "ד"})
SAMARITAN = dict(zip("ࠀࠁࠂࠃࠄࠅࠆࠇࠈࠉࠊࠋࠌࠍࠎࠏࠐࠑࠒࠓࠔࠕ", "אבגדהוזחטיכלמנסעפצקרשת"))
FINALS = dict(zip("כמנפצ", "ךםןףץ"))

GREEK = {"α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "ē", "θ": "th", "ι": "i", "κ": "k", "λ": "l",
         "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "ϲ": "s", "τ": "t", "υ": "y",
         "φ": "ph", "χ": "ch", "ψ": "ps", "ω": "ō", "ϝ": "w", "ϕ": "ph", "ϑ": "th", "ϐ": "b", "ϰ": "k", "ϱ": "r"}
ROUGH, DIAERESIS = "\u0314", "\u0308"

ARABIC = {"ء": "ʾ", "آ": "ʾā", "أ": "ʾ", "ؤ": "ʾ", "إ": "ʾ", "ئ": "ʾ", "ا": "ā", "ٱ": "", "ب": "b", "ة": "a", "ت": "t",
          "ث": "th", "ج": "j", "ح": "ḥ", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
          "ص": "ṣ", "ض": "ḍ", "ط": "ṭ", "ظ": "ẓ", "ع": "ʿ", "غ": "gh", "ف": "f", "ق": "q", "ك": "k", "ل": "l", "م": "m",
          "ن": "n", "ه": "h", "و": "w", "ي": "y", "ى": "y", "پ": "p", "چ": "ch", "ژ": "zh", "گ": "g", "ک": "k", "ی": "y",
          "ڤ": "v", "ٹ": "ṭ", "ڈ": "ḍ", "ڑ": "ṛ", "ہ": "h", "ے": "e", "ھ": "h"}
FATHA, DAMMA, KASRA, SHADDA, SUKUN, DAGGER = "\u064e", "\u064f", "\u0650", "\u0651", "\u0652", "\u0670"
SHORT = {FATHA: "a", DAMMA: "u", KASRA: "i", "\u064b": "an", "\u064c": "un", "\u064d": "in", DAGGER: "ā"}

COPTIC = dict(zip("ⲁⲃⲅⲇⲉⲍⲏⲑⲓⲕⲗⲙⲛⲝⲟⲡⲣⲥⲧⲩⲫⲭⲯⲱϣϥϧϩϫϭϯ",
                  ["a", "b", "g", "d", "e", "z", "ē", "th", "i", "k", "l", "m", "n", "ks", "o", "p", "r", "s", "t", "u", "ph",
                   "kh", "ps", "ō", "š", "f", "ḫ", "h", "č", "q", "ti"]))

# Ethiopic is a syllabary: Unicode has 8 places for a consonant (a, u, i, ā, ē, ə, o, ʷā). The sixth order is ə inside a
# word and nothing at its end; the script does not say where the ə is silent (ወርቅ gives warəq, read warq).
ETHIOPIC = {0x1200: "h", 0x1208: "l", 0x1210: "ḥ", 0x1218: "m", 0x1220: "ś", 0x1228: "r", 0x1230: "s", 0x1238: "š",
            0x1240: "q", 0x1248: "qʷ", 0x1250: "q̱", 0x1258: "q̱ʷ", 0x1260: "b", 0x1268: "v", 0x1270: "t", 0x1278: "č",
            0x1280: "ḫ", 0x1288: "ḫʷ", 0x1290: "n", 0x1298: "ñ", 0x12A0: "ʾ", 0x12A8: "k", 0x12B0: "kʷ", 0x12B8: "x",
            0x12C0: "xʷ", 0x12C8: "w", 0x12D0: "ʿ", 0x12D8: "z", 0x12E0: "ž", 0x12E8: "y", 0x12F0: "d", 0x12F8: "ḍ",
            0x1300: "ǧ", 0x1308: "g", 0x1310: "gʷ", 0x1318: "ŋ", 0x1320: "ṭ", 0x1328: "č̣", 0x1330: "p̣", 0x1338: "ṣ",
            0x1340: "ṣ́", 0x1348: "f", 0x1350: "p"}
ETHIOPIC_VOWELS = ["a", "u", "i", "ā", "ē", "ə", "o", "ʷā"]


def _final(h: str) -> str:
    return h[:-1] + FINALS[h[-1]] if len(h) > 1 and h[-1] in FINALS else h


def syriac(word: str) -> str:
    return _final("".join(SYRIAC.get(c, "") for c in word))


def samaritan(word: str) -> str:
    return _final("".join(SAMARITAN.get(c, "") for c in word))


def ethiopic(word: str) -> str:
    t = "".join(ETHIOPIC[ord(c) & ~7] + ETHIOPIC_VOWELS[ord(c) & 7] for c in word if ord(c) & ~7 in ETHIOPIC)
    return t[:-1] if t.endswith("ə") else t


def coptic(word: str) -> str:
    return "".join(COPTIC.get(c, "") for c in word.lower())


def greek(word: str) -> str:
    # letters with their signs: [(letter, signs)]
    letters: list[tuple[str, str]] = []
    marks: dict[int, str] = {}  # the brackets that stand before the letter with this number
    for c in unicodedata.normalize("NFD", word):
        if c in "[]()":
            marks[len(letters)] = marks.get(len(letters), "") + c
            continue
        if unicodedata.combining(c):
            if letters:
                letters[-1] = (letters[-1][0], letters[-1][1] + c)
        else:
            letters.append((c, ""))
    out, i = [], 0
    while i < len(letters):
        out.append(marks.get(i, ""))
        c, signs = letters[i]
        low = c.lower()
        if low not in GREEK:
            if c in "’'ʼ᾽":
                out.append("’")
            i += 1
            continue
        t, rough = GREEK[low], ROUGH in signs
        nxt, nsigns = (letters[i + 1][0].lower(), letters[i + 1][1]) if i + 1 < len(letters) else ("", "")
        step = 1
        if low in "αεηου" and nxt in ("ι", "υ") and DIAERESIS not in nsigns and not (low == "υ" and nxt == "υ") \
                and (nxt == "ι" and low in "αεου" or nxt == "υ" and low in "αεηο"):
            t = ("u" if low == "υ" else t) + ("i" if nxt == "ι" else "u")  # a diphthong: ai ei oi ui au eu ēu ou
            rough = rough or ROUGH in nsigns
            step = 2
        elif low == "γ" and nxt in ("γ", "κ", "ξ", "χ"):
            t = "n"
        elif low == "ρ":
            t = "rh" if rough or (i and letters[i - 1][0].lower() == "ρ") else "r"
            rough = False
        if rough:
            t = "h" + t
        if c != low:
            t = t[0].upper() + t[1:]
        if step == 2:
            t = t[:-1] + marks.get(i + 1, "") + t[-1]  # a bracket between the two letters of a diphthong
        out.append(t)
        i += step
    return "".join(out) + marks.get(len(letters), "")


def arabic(word: str, words: dict[str, str] | None = None) -> str:
    word = unicodedata.normalize("NFKC", word)  # printed forms (FBxx, FExx) to the plain letters
    word = word.replace("\u0640", "").replace("\u200c", "").replace("\u200d", "")
    if words and word in words:
        return words[word]
    units: list[tuple[str, str]] = []
    for c in word:
        if c in SHORT or c in (SHADDA, SUKUN) or unicodedata.combining(c):
            if units:
                units[-1] = (units[-1][0], units[-1][1] + c)
        elif c in ARABIC:
            units.append((c, ""))
    if not units:
        return ""
    article = ""
    if len(units) > 3 and units[0][0] in "اٱ" and units[1][0] == "ل" and not units[1][1].replace(SUKUN, ""):
        article, units = "al-", units[2:]
    out: list[str] = []
    for i, (c, signs) in enumerate(units):
        prev = units[i - 1][1] if i else ""
        vowel = next((SHORT[s] for s in signs if s in SHORT), "")
        t = ARABIC[c]
        if c == "ا":
            if i == 0:
                t = "" if vowel else "a"  # the bearer of the first vowel, which the word does not write
            elif "\u064b" in prev:
                t = ""  # -an is written on the letter before the alif
            elif FATHA in prev and out:
                out[-1] = out[-1][:-1]
        elif c == "ى" and FATHA in prev and out:
            out[-1], t = out[-1][:-1], "ā"
        elif c in "يی" and KASRA in prev and not vowel and SHADDA not in signs:
            out[-1], t = out[-1][:-1], "ī"
        elif c == "و" and DAMMA in prev and not vowel and SHADDA not in signs:
            out[-1], t = out[-1][:-1], "ū"
        elif c in "أإ" and i == 0:
            t = vowel or ("a" if c == "أ" else "i")
            vowel = ""
        elif c == "آ" and i == 0:
            t = "ā"
        elif c == "ة":
            t = "" if vowel and FATHA in prev else "a"
            if vowel:  # an ending: -atu, -atun
                t = ("" if FATHA in prev else "a") + "t"
            elif FATHA in prev:
                t = ""
        if SHADDA in signs and not (i == 0 and article):
            t += t
        out.append(t + vowel)
    return article + "".join(out)


# A Greek word can have letters in brackets that an editor supplied: [ἀ]παί[δευ]τ[ος]. It is one word, and its transliteration has
# the same brackets: [a]pai[deu]t[os]. A word that stands in brackets as a whole does not take them in.
_L, _C = r"[\u0386-\u03e1\u03f0-\u03f5\u1f00-\u1ffc]", r"[\u0300-\u036f\u0386-\u03e1\u03f0-\u03f5\u1f00-\u1ffc’᾽ʼ]"
_GREEK_WORD = rf"(?:{_L}|[\[(]{_L}{_C}*[\])](?={_L}))(?:{_C}|[\[(]{_L}{_C}*[\])])*"

# one run = words of one script, with the spaces between them
_WORD = {
    "syc": r"[\u0710-\u072f\u074d-\u074f][\u070f-\u074f\u0300-\u036f]*",
    "sam": r"[\u0800-\u0815][\u0800-\u082d]*",
    "ara": r"[\u0620-\u064a\u0671-\u06d3\u06fa-\u06ff\ufb50-\ufdff\ufe70-\ufefc]"
           r"[\u0620-\u0652\u0670-\u06d3\u06fa-\u06ff\u0640\u200c\u200d\ufb50-\ufdff\ufe70-\ufefc]*",
    "ell": _GREEK_WORD,
    "cop": r"[\u2c80-\u2cb1\u03e2-\u03ef][\u2c80-\u2cb1\u03e2-\u03ef\u0300-\u036f]*",
    "gez": r"[\u1200-\u135a][\u1200-\u137c]*",
}
RUNS = {k: re.compile(rf"{w}(?:[ \u00a0]+{w})*") for k, w in _WORD.items()}
ANY = re.compile("|".join(f"(?P<{k}>{r.pattern})" for k, r in RUNS.items()))
_FUNC = {"syc": syriac, "sam": samaritan, "ell": greek, "cop": coptic, "gez": ethiopic}
RTL = {"syc", "sam", "ara"}


def script(run: str) -> str:
    """The code of the script of a run ('' for a script that gets no transliteration)."""
    m = ANY.match(run.strip())
    return m.lastgroup if m else ""


def _letters(run: str) -> int:
    return sum(1 for c in run if unicodedata.category(c).startswith("L"))


def translit(run: str, words: dict[str, str] | None = None) -> str:
    """The transliteration of a run of words of one script; '' for a single letter or another script."""
    s = script(run)
    if not s or _letters(run) < 2 and s != "gez":
        return ""
    f = (lambda w: arabic(w, words)) if s == "ara" else _FUNC[s]
    return " ".join(t for t in (f(w) for w in run.split()) if t)


def span(run: str, inner: str | None = None, words: dict[str, str] | None = None) -> str:
    """The run as HTML with its transliteration; `inner` is the HTML of the run when the reader has its own."""
    s, t = script(run), translit(run, words)
    if inner is None:
        inner = f'<bdi lang="{s}" dir="{"rtl" if s in RTL else "ltr"}">{_html.escape(run)}</bdi>' if s else _html.escape(run)
    return f'<span class="nl" data-tr="{_html.escape(t, quote=True)}" tabindex="-1">{inner}</span>' if t else inner


_TAG = re.compile(r"(<(?:script|style|title|head)\b.*?</(?:script|style|title|head)>|<!--.*?-->|<[^>]+>)", re.S | re.I)


def mark_html(page: str, words: dict[str, str] | None = None) -> str:
    """Give every run in the text of a page its span. Text that stands in a span.nl already is left alone."""
    out, depth = [], 0  # depth: open <span>s inside a span.nl
    for part in _TAG.split(page):
        if part.startswith("<"):
            if depth:
                depth += part.lower().startswith("<span") - part.lower().startswith("</span")
            elif re.match(r'<span\b[^>]*class="[^"]*\bnl\b', part):
                depth = 1
            out.append(part)
        elif depth:
            out.append(part)
        else:
            out.append(ANY.sub(lambda m: span(m.group(0), m.group(0), words), part))
    return "".join(out)


# The form shows when the reader points at the word or taps it (tabindex -1: a tap gives the focus, and the Tab key does
# not stop at every word). On a phone it stands at the foot of the screen, where it cannot run over the edge.
CSS = """\
.nl{border-bottom:1px dotted var(--muted,#888);cursor:help;position:relative}
.nl:focus{outline:none}
.nl:hover::after,.nl:focus::after{content:attr(data-tr);position:absolute;left:0;top:1.7em;background:var(--fg,#222);\
color:var(--bg,#fff);font:14px/1.35 "Noto Serif","Noto Serif Hebrew",serif;padding:.2rem .5rem;border-radius:4px;\
width:max-content;max-width:24rem;z-index:5;unicode-bidi:plaintext}
@media(max-width:760px){.nl:hover::after{content:none}.nl:focus::after{content:attr(data-tr);position:fixed;left:1rem;\
right:1rem;top:auto;bottom:4.5rem;width:auto;max-width:none;font-size:17px;padding:.6rem .8rem;text-align:center;z-index:50}}
@media print{.nl{border:0}}
"""
