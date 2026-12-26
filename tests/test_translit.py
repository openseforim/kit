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


def test_span():
    assert t.span("שלום") == "שלום"
    assert 'dir="rtl"' in t.span("ܕܒܫܐ")
