import base64
import json
import pathlib
import sys
import tempfile
import unittest

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / x) for x in ("", "narzedzia")]
import od_was  # noqa: E402


def kod(autor, pytania):
    b64 = base64.b64encode(json.dumps({"v": 1, "autor": autor, "pytania": pytania}).encode()).decode()
    return f"[PUBQUIZ:{b64}:{od_was.suma(b64)}]"


def pf(nr, autor="x"):
    return {"t": "pf", "q": f"Zdanie {autor} {nr}", "c": "", "ok": nr % 2 == 0}


class OdWas(unittest.TestCase):
    def setUp(self):
        katalog = tempfile.TemporaryDirectory()
        self.addCleanup(katalog.cleanup)
        self.stary, od_was.PLIK = od_was.PLIK, pathlib.Path(katalog.name) / "od-was.dat"
        self.addCleanup(setattr, od_was, "PLIK", self.stary)

    def test_kilka_kodow_w_jednym_tekscie(self):
        tekst = "Ola: hej " + kod("Ola", [pf(1)]) + "\nKuba: " + kod("Kuba", [pf(2), pf(3)]) + " no"
        self.assertEqual([(a, len(p)) for a, p in od_was.odczytaj(tekst)], [("Ola", 1), ("Kuba", 2)])

    def test_uszkodzone_i_zle_kody(self):
        dobry = kod("Ola", [pf(1)])
        dwie_takie_same = {"t": "abcd", "q": "Ile?", "ok": "1", "zle": ["2", "2", "3"]}
        for zly in (dobry.replace("eyJ", "eyK"), kod("Ola", [{"t": "pf"}]), kod("Ola", [dwie_takie_same]),
                    kod("Ola", [{"t": "inny", "q": "a", "ok": "b"}]), kod("Ola", [{"t": "tekst", "q": "a" * 300, "ok": "b"}])):
            with self.assertRaises(ValueError):
                od_was.odczytaj(zly)

    def test_powtorka_zastepuje(self):
        od_was.dodaj(od_was.odczytaj(kod("Ola", [pf(1), pf(2)])))
        poprawione = dict(pf(1), ok=True)
        self.assertEqual(od_was.dodaj(od_was.odczytaj(kod("Ola", [poprawione]))), 2)
        self.assertTrue(od_was.wczytaj()[0]["poprawna"])
        self.assertNotIn(b"Zdanie", od_was.PLIK.read_bytes())

    def test_kategorie_mieszaja_autorow_i_pamietaja_rozegrane(self):
        for autor in ("Ola", "Kuba", "Ewa"):
            od_was.dodaj(od_was.odczytaj(kod(autor, [pf(i, autor) for i in range(5)])))
        k = od_was.kategorie(od_was.wczytaj())
        self.assertEqual([len(x["pytania"]) for x in k], [7, 7])
        self.assertTrue(all(len({p["autor"] for p in x["pytania"]}) == 3 for x in k))
        rozegrana = k[0]["id"]
        od_was.dodaj(od_was.odczytaj(kod("Jan", [pf(i, "Jan") for i in range(6)])))
        nowe = od_was.kategorie(od_was.wczytaj(), ["rap", rozegrana, rozegrana + "#0"])
        self.assertEqual(nowe[0]["id"], rozegrana)
        self.assertFalse({p["tresc"] for p in nowe[1]["pytania"]} & {p["tresc"] for p in nowe[0]["pytania"]})
        self.assertEqual(od_was.kategorie(od_was.wczytaj()[:6]), [])


if __name__ == "__main__":
    unittest.main()
