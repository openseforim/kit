"""Links to works from the Dicta library (oskit.dicta_refs)."""
import re
import unittest

from oskit.dicta_refs import SECTIONS, link


def refs(s):
    return re.findall(r'data-ref="([^"]+)">(.*?)</a>', link("<body><p>" + s + "</p></body>"))


LYCK = "Teshuvot ha-Geonim, ed. Lyck "


class DictaRefs(unittest.TestCase):
    def test_forms(self):
        for s, want in [
            ("(<i>Teshuvot ha-Geonim</i>, ed. Lyck, no. 38)", [(LYCK + "38", "no. 38")]),
            ("Teshuvot ha-Ge'onim, Lyck ed., §99", [(LYCK + "99", "§99")]),
            ("ed. Lyck, nos. 95, 96. Next", [(LYCK + "95", "nos. 95"), (LYCK + "96", "96")]),
            ("Lyck Nr. 45 p. 18ᵃ", [(LYCK + "45", "Nr. 45")]),
            ("Sha&#x27;arei Teshuvah 239; Kohut", [("Teshuvot ha-Geonim, Sha&#x27;arei Teshuvah 239", "239")]),
            ("Yad Mal'akhi, section 661.", [("Yad Malakhi 661", "section 661")]),
            ("Rokeaḥ, Hilkhot Lulav, no. 220, fol. 39d", [("Sefer ha-Rokeaḥ 220", "no. 220")]),
        ]:
            self.assertEqual(refs(s), want, s)

    def test_not_these(self):
        for s in ("Pesikta, ed. Buber, Lyck 1868", "Rokeaḥ 39b Zolkiew", "Rokeach 79ᵇ", "Yad Malakhi, part 2, rule 11", "Yad Malakhi f. 174",
                  "Sha'arei Teshuvah, p. 14b", "Lyck, no. 999", '<abbr title="Lyck no. 38">x</abbr>', '<a href="#">Lyck, no. 38</a>'):
            self.assertEqual(refs(s), [], s)

    def test_again(self):
        once = link("<body><p>ed. Lyck, nos. 95, 96</p></body>")
        self.assertEqual(link(once), once)

    def test_list(self):
        self.assertEqual(len(SECTIONS), 4)


if __name__ == "__main__":
    unittest.main()
