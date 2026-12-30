"""Pokaz z botami: pełna gra bez ludzi, bez prawdziwych pytań i bez śladu w pamięci pytań."""
import pathlib
import random
import sys
import tempfile
import types
import unittest

KATALOG = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KATALOG), str(KATALOG / "narzedzia")]
import boty  # noqa: E402
import serwer  # noqa: E402


class TestBotow(unittest.TestCase):
    def setUp(self):
        self.katalog = tempfile.TemporaryDirectory()
        self.gra = serwer.Gra(types.SimpleNamespace(proba=True, boty=7, stan=self.katalog.name, nowa=False, od_nowa=False,
                                                    tempo=1.0, adres="127.0.0.1", port=1))
        self.teraz = 1000.0
        self.silnik = self.gra.silnik
        self.silnik.zegar = lambda: self.teraz
        self.silnik.audio = {n: "http://x" for n in serwer.numery_utworow(self.gra.dane)}

    def tearDown(self):
        self.katalog.cleanup()

    def graj(self, b, sekund, az=None):
        fazy, koniec = [], self.teraz + sekund
        while self.teraz < koniec and self.silnik.s["faza"] != az:
            self.teraz += 0.25
            b.krok()
            self.silnik.tyknij()
            self.silnik.widok_tv()
            if not fazy or fazy[-1] != self.silnik.s["faza"]:
                fazy.append(self.silnik.s["faza"])
        return fazy

    def test_siedem_botow_gra_do_konca(self):
        for ziarno in range(4):
            self.tearDown(), self.setUp()
            fazy = self.graj(boty.Boty(self.silnik, 7, random.Random(ziarno)), 3 * 3600, "koniec")
            s = self.silnik.s
            self.assertEqual(s["faza"], "koniec")
            self.assertTrue(s["solo"])
            self.assertEqual((len(s["druzyny"]), s["runda"], len(s["historia"])), (7, 7, 7))
            self.assertTrue({"instrukcja", "wybor", "kolo", "pytanie", "odliczanie_start", "final_zaklad"} <= set(fazy))
            self.assertGreater(sum(d["punkty"] for d in s["druzyny"].values()), 0)

    def test_tylko_pytania_probne_i_zadnej_pamieci(self):
        self.assertTrue(all(k["id"].startswith("proba-") for k in self.gra.dane["kategorie"]))
        self.assertEqual(len({k["id"] for k in self.gra.dane["kategorie"]}), 20)
        self.assertIsNone(self.gra.plik_rozegranych)

    def test_czlowiek_dostaje_pilota_i_sam_startuje(self):
        b = boty.Boty(self.silnik, 6, random.Random(1))
        self.graj(b, 5)
        token = self.silnik.dolacz("Człowiek")
        self.graj(b, 60)
        self.assertEqual(self.silnik.s["faza"], "poczekalnia")
        self.assertTrue(self.silnik.widok_gracza(token)["ja"]["pilot"])
        self.assertEqual(len(self.silnik.s["druzyny"]), 7)
        self.silnik.akcja(token, {"akcja": "start"})
        self.graj(b, 120, "pytanie")
        self.assertEqual(self.silnik.s["faza"], "pytanie")

    def test_w_pauzie_boty_czekaja(self):
        b = boty.Boty(self.silnik, 7, random.Random(2))
        self.graj(b, 600, "pytanie")
        self.silnik.pauzuj()
        self.graj(b, 300)
        self.assertEqual(self.silnik.s["odpowiedzi"], {})
        self.silnik.wznow()
        self.graj(b, 1)
        self.assertLess(len(self.silnik.s["odpowiedzi"]), 7)


if __name__ == "__main__":
    unittest.main()
