"""Dźwięk ma grać tylko w jednym oknie TV, a gra działać tylko raz."""
import contextlib
import io
import pathlib
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import serwer  # noqa: E402


class TestSerwera(unittest.TestCase):
    def setUp(self):
        self.katalog = tempfile.TemporaryDirectory()
        self.opcje = types.SimpleNamespace(proba=True, boty=0, stan=self.katalog.name, nowa=False, od_nowa=False, tempo=1.0,
                                           adres="127.0.0.1", port=1)
        self.gra = serwer.Gra(self.opcje)

    def tearDown(self):
        self.katalog.cleanup()

    def dzwiek(self, ekran, lokalny=True, ukryty=False):
        return self.gra.widok_tv(ekran, lokalny, ukryty)["dzwiek"]

    def test_tylko_najnowsze_okno(self):
        self.assertTrue(self.dzwiek("100-a"))
        self.assertTrue(self.dzwiek("200-b"))
        self.assertFalse(self.dzwiek("100-a"))
        self.assertEqual(self.gra.otwarte_ekrany(), 2)

    def test_po_zamknieciu_dzwiek_wraca(self):
        self.dzwiek("100-a"), self.dzwiek("200-b")
        self.gra.ekrany["200-b"]["kiedy"] -= serwer.EKRAN_ZNIKA + 1
        self.assertTrue(self.dzwiek("100-a"))
        self.assertEqual(self.gra.otwarte_ekrany(), 1)

    def test_ukryte_i_obce_okno_nie_zabiera_dzwieku(self):
        self.dzwiek("100-a")
        self.assertFalse(self.dzwiek("200-b", ukryty=True))
        self.assertFalse(self.dzwiek("300-c", lokalny=False))
        self.assertTrue(self.dzwiek("100-a"))

    def test_bez_numeru_okna_nie_ma_muzyki(self):
        self.gra.silnik.widok_tv = lambda: {"audio": "http://x"}
        self.assertNotIn("audio", self.gra.widok_tv())
        self.assertNotIn("audio", self.gra.widok_tv("zly numer", True))
        self.assertIn("audio", self.gra.widok_tv("100-a", True))
        self.gra.widok_tv("200-b", True)
        self.assertNotIn("audio", self.gra.widok_tv("100-a", True))

    def test_zadania(self):
        self.assertGreater(len(self.gra.silnik.zadania), 20)
        plik = pathlib.Path(self.katalog.name) / "zadania.json"
        for tresc, wynik in (('["A", " A ", "", "B"]', ["A", "B"]), ('["A",]', []), ('{"a": 1}', []), ("[1]", []), ("[]", [])):
            plik.write_text(tresc, "utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(serwer.wczytaj_zadania(plik), wynik)

    def test_drugi_serwer_nie_rusza(self):
        blokada = serwer.zajmij_stan(self.opcje)
        with self.assertRaises(SystemExit):
            serwer.zajmij_stan(self.opcje)
        blokada.close()
        serwer.zajmij_stan(self.opcje).close()


if __name__ == "__main__":
    unittest.main()
