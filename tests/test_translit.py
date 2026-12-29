import unittest

from oskit import translit as t

CASES = {
    # Greek (SBL, general)
    "κόραξ": "korax", "ἄγγελος": "angelos", "ὑδροροσᾶτον": "hydrorosaton", "αἷμα": "haima", "οὗ": "hou", "υἱός": "huios",
    "ῥοῦς Συριακός": "rhous Syriakos", "Πύρρος": "Pyrrhos", "ἄκανθα": "akantha", "συκῆ": "sykē", "λάρυγξ": "larynx",
    "Ἕλλην": "Hellēn", "εὐνοῦχος": "eunouchos", "ἀΐδιος": "aidios", "τῷ φοίνικι": "tō phoiniki", "βδέλλιον": "bdellion",
    # Syriac and Samaritan in Hebrew letters
    "ܕܒܫܐ ܕܥܢ̈ܒܐ": "דבשא דענבא", "ܬܐܢܝܢ": "תאנין", "ࠀࠁࠓࠌ": "אברם",
    # Arabic: letters only, or with the vowels that are written
    "حصرم": "ḥṣrm", "العنب": "al-ʿnb", "حبّ": "ḥbb", "كِتَاب": "kitāb", "مُنِير": "munīr", "التِّين": "al-tīn",
    "وَرْدٌ": "wardun", "شجرة": "shjra", "كچله": "kchlh", "سُورَة": "sūra", "أَسَد": "asad", "ﺷﺠﺮ": "shjr",
    # Ethiopic, Coptic
    "ርግብ፡": "rəgəb", "ወርቅ": "warəq", "ϫⲟⲱⲙⲉ": "čoōme",
    # letters supplied in brackets
    "[ἀ]παί[δευ]τ[ος]": "[a]pai[deu]t[os]", "ἐχῖν[ος]": "echin[os]", "[Ἐ]πιαλής": "[E]pialēs", "τρώξιμα(τά)": "trōxima(ta)",
    "Λε[ον]τιος": "Le[on]tios", "τ[ο]ῦτο": "t[o]uto", "[ει]κών": "[ei]kōn",
    # nothing: Hebrew, Latin, a single letter
    "שלום": "", "rose": "", "α": "", "ܚ̄": "",
}


def test_cases():
    bad = {k: (t.translit(k), v) for k, v in CASES.items() if t.translit(k) != v}
    assert not bad, bad


def test_words_table():
    assert t.translit("حصرم", {"حصرم": "ḥiṣrim"}) == "ḥiṣrim"


def test_mark_html():
    p = '<title>κόραξ</title><p title="κόραξ">a <i>κόραξ</i> b &amp; שלום</p>'
    q = t.mark_html(p)
    assert q == ('<title>κόραξ</title><p title="κόραξ">a <i><span class="nl" data-tr="korax" tabindex="-1">κόραξ</span></i>'
                 " b &amp; שלום</p>")
    assert t.mark_html(q) == q  # a second pass changes nothing


def test_mark_html_brackets():
    assert t.mark_html("so [ἀ]παί[δευ]τ[ος], b") == 'so <span class="nl" data-tr="[a]pai[deu]t[os]" tabindex="-1">[ἀ]παί[δευ]τ[ος]</span>, b'
    assert t.mark_html("a [κόραξ] b") == 'a [<span class="nl" data-tr="korax" tabindex="-1">κόραξ</span>] b'
    assert t.mark_html("a [so ἐχῖν[ος]] b") == 'a [so <span class="nl" data-tr="echin[os]" tabindex="-1">ἐχῖν[ος]</span>] b'
    assert t.mark_html("[α] β") == "[α] β"


def test_span():
    assert t.span("שלום") == "שלום"
    assert 'dir="rtl"' in t.span("ܕܒܫܐ")


def load_tests(loader, tests, pattern):
    """The tests here are plain functions; this makes "python -m unittest discover" (the workflow test.yml) run them too."""
    tests.addTests(unittest.FunctionTestCase(f) for n, f in sorted(globals().items()) if n.startswith("test_"))
    return tests


if __name__ == "__main__":
    unittest.main()
