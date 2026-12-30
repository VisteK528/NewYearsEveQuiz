import json
import pathlib
import random
import sys
import unittest

KATALOG = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KATALOG))
import silnik  # noqa: E402
from silnik import BladGry, CZASY, KARTY, KOLORY, NAGRODY, POLA, UTRUDNIENIA, WOREK, ladna_liczba, na_liczbe, pasuje  # noqa: E402

PROBA = json.loads((KATALOG / "proba.json").read_text("utf-8"))


class Silnik(silnik.Silnik):
    """Bez instrukcji, która ma osobne testy: po starcie od razu jest wybór kategorii."""
    def _nowy_stan(self, rozegrane):
        return {**super()._nowy_stan(rozegrane), "instrukcja": False}


class Zegar:
    t = 1000.0

    def __call__(self):
        return self.t


class Odpowiedzi(unittest.TestCase):
    def tak(self, odp, *wzory, bledne=()):
        self.assertTrue(pasuje(odp, wzory, bledne), odp)

    def nie(self, odp, *wzory, bledne=()):
        self.assertFalse(pasuje(odp, wzory, bledne), odp)

    def test_zapis(self):
        self.tak("lodz", "Łódź")
        self.tak("  ŁÓDŹ!! ", "Łódź")
        self.tak("spiderman", "Spider-Man")
        self.tak("AC DC", "AC/DC")
        self.tak("dont stop", "Don't Stop")

    def test_literowki(self):
        self.tak("Warszwa", "Warszawa")
        self.tak("Podsiadol", "Podsiadło")
        self.tak("Mickeiwicz", "Mickiewicz")
        self.nie("Kraków", "Warszawa")
        self.nie("kod", "Kot")
        self.nie("", "Kot")
        self.nie("!!!", "Kot")

    def test_podobne_ale_inne(self):
        self.nie("Austria", "Australia", bledne=["Austria"])
        self.tak("Australia", "Australia", bledne=["Austria"])
        self.nie("Shrek 3", "Shrek 2")
        self.nie("Shrek", "Shrek 2")

    def test_dodatkowe_slowa(self):
        self.tak("Adam Małysz", "Małysz")
        self.tak("to był Małysz", "Małysz")
        self.nie("Małysz, Stoch", "Małysz")
        self.nie("Małysz albo Stoch", "Małysz")
        self.nie("Kubacki Żyła Stoch Małysz", "Małysz")

    def test_liczby(self):
        self.assertEqual(na_liczbe("1 440"), 1440)
        self.assertEqual(na_liczbe("3,5"), 3.5)
        for zle in ("", "abc", "nan", "inf", None):
            self.assertIsNone(na_liczbe(zle))
        self.assertEqual(ladna_liczba(12500.0), "12\u00a0500")
        self.assertEqual(ladna_liczba(1987), "1987")


class Gra(unittest.TestCase):
    def setUp(self):
        self.zegar = Zegar()
        self.g = Silnik(PROBA, zegar=self.zegar, los=random.Random(1))
        self.g.audio = {"1573309498": "http://x/a.m4a"}
        self.g.s["atrakcje"] = False          # koło i sabotaż mają osobne testy niżej
        self.g.ustaw_solo(False)              # gra solo też
        self.a, self.b, self.c = (self.g.dolacz(i) for i in ("Ala", "Bolek", "Celina"))
        for t in (self.a, self.b, self.c):
            self.g.akcja(t, {"akcja": "druzyna"})

    def did(self, token):
        return self.g.s["gracze"][self.g.gracz(token)]["druzyna"]

    def pkt(self, token):
        return self.g.s["druzyny"][self.did(token)]["punkty"]

    def odp(self, token, tresc, **kw):
        self.g.akcja(token, {"akcja": "odpowiedz", "tresc": tresc, **kw})

    def czekaj(self, sekundy):
        for t in (self.a, self.b, self.c):
            self.g.widac(t)
        self.zegar.t += sekundy
        for t in (self.a, self.b, self.c):
            self.g.widac(t)
        self.g.tyknij()

    def koniec_fazy(self):
        self.czekaj(self.g.zostalo() + 0.01)

    def graj(self, kid, nr=0, jokery=()):
        """Przechodzi do pytania `nr` w kategorii `kid`."""
        if self.g.s["faza"] == "poczekalnia":
            self.g.akcja(self.a, {"akcja": "start"})
        self.g._zapowiedz(kid)
        for t in jokery:
            self.g.akcja(t, {"akcja": "joker"})
        self.g._dalej()
        for _ in range(nr):
            self.g._dalej()
            self.g._dalej()
        self.assertEqual(self.g.s["faza"], "pytanie")

    def test_kategorie_wybieraja_wszyscy_po_kolei(self):
        self.g.akcja(self.a, {"akcja": "start"})
        self.g.s["liczba_rund"] = 8
        wybory = [self.g.s["wybiera"]]
        for _ in range(7):
            for t, p in ((self.a, 1), (self.b, 9), (self.c, 20)):      # stale ten sam ostatni w tabeli
                self.g.s["druzyny"][self.did(t)]["punkty"] = p
            self.g._do_wyboru()
            wybory.append(self.g.s["wybiera"])
        self.assertEqual(len(set(wybory[:3])), 3)
        self.assertEqual(wybory[3:6], wybory[:3])
        self.assertTrue(all(x != y for x, y in zip(wybory, wybory[1:])))

    def test_wybiera_ostatnia_druzyna(self):
        self.g.akcja(self.a, {"akcja": "start"})
        inna = next(t for t in (self.a, self.b, self.c) if self.did(t) != self.g.s["wybiera"])
        with self.assertRaises(BladGry):
            self.g.akcja(inna, {"akcja": "kategoria", "id": "proba-tekst"})
        self.g._zapowiedz("proba-tekst")
        self.g.s["ostatni_wybor"] = {self.did(self.a): 1}
        for t, p in ((self.a, 0), (self.b, 2), (self.c, 7)):
            self.g.s["druzyny"][self.did(t)]["punkty"] = p
        self.g._do_wyboru()
        self.assertEqual(self.g.s["wybiera"], self.did(self.b))

    def test_tekst_i_joker(self):
        self.graj("proba-tekst", jokery=[self.b])
        self.odp(self.a, "warszawa")
        self.odp(self.b, "Warszwa")
        self.odp(self.c, "Radom")
        self.assertLessEqual(self.g.zostalo(), 4)
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [1, 2, 0])
        self.assertFalse(self.g.s["druzyny"][self.did(self.b)]["joker"])

    def test_szkic_liczy_sie_po_czasie(self):
        self.graj("proba-tekst")
        self.odp(self.a, "Warszawa", gotowe=False)
        self.assertGreater(self.g.zostalo(), 30)
        self.koniec_fazy()
        self.assertEqual(self.pkt(self.a), 1)
        with self.assertRaises(BladGry):
            self.odp(self.b, "Warszawa")

    def test_abcd(self):
        self.graj("proba-tekst", 1)
        dobra = self.g.s["permutacja"].index(0)
        self.odp(self.a, (dobra + 1) % 4)
        self.odp(self.a, dobra)
        self.odp(self.b, (dobra + 1) % 4)
        with self.assertRaises(BladGry):
            self.odp(self.c, 7)
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [1, 0, 0])
        self.assertEqual(self.g.widok_tv()["pytanie"]["poprawna"], "31")

    def test_prawda_falsz(self):
        self.graj("proba-tekst", 2)
        self.odp(self.a, True)
        self.odp(self.b, False)
        self.koniec_fazy()
        self.assertEqual([self.pkt(self.a), self.pkt(self.b)], [1, 0])

    def test_liczba_najblizsza_i_remis(self):
        self.graj("proba-typy")
        self.odp(self.a, "1400")
        self.odp(self.b, "1 480")
        self.odp(self.c, "9000")
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [2, 2, 0])

    def test_kolejnosc(self):
        self.graj("proba-typy", 1)
        dobra = [self.g.s["permutacja"].index(i) for i in range(4)]
        self.odp(self.a, dobra)
        self.odp(self.b, [dobra[1], dobra[0], dobra[2], dobra[3]])
        self.odp(self.c, [dobra[1], dobra[2], dobra[3], dobra[0]])
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [2, 1, 0])

    def test_wskazowki(self):
        self.graj("proba-typy", 2)
        self.assertEqual(len(self.g.widok_tv()["pytanie"]["wskazowki"]), 1)
        self.odp(self.a, "Kraków")
        with self.assertRaises(BladGry):
            self.odp(self.a, "Gdańsk")
        self.czekaj(CZASY["wskazowki"] / 4 + 0.1)
        self.assertEqual(len(self.g.widok_tv()["pytanie"]["wskazowki"]), 2)
        self.odp(self.b, "Krakow")
        self.czekaj(CZASY["wskazowki"] / 2)
        self.odp(self.c, "kraków")
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [3, 2, 1])

    def test_audio(self):
        self.graj("proba-audio")
        self.assertIn("audio", self.g.widok_tv())
        self.assertNotIn("audio", self.g.widok_gracza(self.a))
        self.odp(self.a, {"tytul": "dragostea din tei", "wykonawca": "ozone"})
        self.odp(self.b, {"tytul": "numa numa", "wykonawca": ""})
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [2, 1, 0])
        self.assertFalse(self.g.moze_sie_odwolac(self.did(self.b)))

    def test_audio_bez_sieci(self):
        self.g.audio = {}
        self.g.akcja(self.a, {"akcja": "start"})
        self.assertNotIn("proba-audio", self.g.dostepne())
        self.assertNotIn("proba-audio", [k["id"] for k in self.g.widok_tv()["plansza"]])

    def test_odwolanie(self):
        self.graj("proba-tekst", jokery=[self.a])
        self.odp(self.a, "stolica")
        self.odp(self.b, "wawa")
        self.koniec_fazy()
        self.g.akcja(self.a, {"akcja": "odwolaj"})
        with self.assertRaises(BladGry):
            self.g.akcja(self.a, {"akcja": "glos", "za": True})
        self.g.akcja(self.b, {"akcja": "odwolaj"})
        self.g.akcja(self.b, {"akcja": "glos", "za": True})
        self.g.akcja(self.c, {"akcja": "glos", "za": False})
        self.koniec_fazy()                       # remis 1:1 uznaje odpowiedź
        self.assertEqual(self.pkt(self.a), 2)
        self.assertEqual(self.g.s["faza"], "odwolanie")
        self.koniec_fazy()                       # nikt nie zagłosował
        self.assertEqual(self.pkt(self.b), 0)
        self.assertEqual(self.g.s["faza"], "odpowiedz")
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "odwolaj"})

    def do_finalu(self, punkty):
        self.g.akcja(self.a, {"akcja": "start"})
        for t, p in zip((self.a, self.b, self.c), punkty):
            self.g.s["druzyny"][self.did(t)]["punkty"] = p
        self.g._do_finalu()

    def test_final(self):
        self.do_finalu((10, 8, 0))
        for t, ile in ((self.a, 11), (self.c, 4), (self.a, -1), (self.a, True)):
            with self.assertRaises(BladGry):
                self.g.akcja(t, {"akcja": "zaklad", "ile": ile})
        for t, ile in ((self.a, 10), (self.b, 5), (self.c, 3)):
            self.g.akcja(t, {"akcja": "zaklad", "ile": ile})
        self.koniec_fazy()
        self.odp(self.a, "słoń")
        self.odp(self.b, self.g.pytanie()["odpowiedz"])
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [0, 13, 0])
        self.g.akcja(self.a, {"akcja": "odwolaj"})
        self.g.akcja(self.b, {"akcja": "glos", "za": True})
        self.koniec_fazy()
        self.assertEqual(self.pkt(self.a), 20)
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "koniec")
        self.assertEqual(self.g.widok_tv()["zwyciezcy"], [self.did(self.a)])

    def test_dogrywka(self):
        self.do_finalu((6, 6, 1))
        self.koniec_fazy()
        self.koniec_fazy()
        self.koniec_fazy()
        self.assertEqual((self.g.s["tryb"], self.g.s["faza"]), ("dogrywka", "pytanie"))
        with self.assertRaises(BladGry):
            self.odp(self.c, "5")
        dobra = self.g.pytanie()["odpowiedz"]
        self.odp(self.a, str(dobra))
        self.odp(self.b, str(dobra + 1))
        self.koniec_fazy()
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "koniec")
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [7, 6, 1])

    def test_pauza_ukrywa_pytanie_i_zatrzymuje_czas(self):
        self.graj("proba-tekst")
        self.czekaj(5)
        zostalo = self.g.zostalo()
        self.g.akcja(self.a, {"akcja": "pauza"})
        self.czekaj(500)
        self.assertEqual(self.g.s["faza"], "pytanie")
        self.assertNotIn("pytanie", self.g.widok_tv())
        with self.assertRaises(BladGry):
            self.odp(self.b, "Warszawa")
        self.g.akcja(self.a, {"akcja": "pauza"})
        self.assertAlmostEqual(self.g.zostalo(), zostalo)

    def test_polnoc_nie_przerywa_pytania(self):
        self.graj("proba-tekst")
        self.g.polnoc_za_chwile()
        self.assertIsNone(self.g.s["pauza"])
        self.koniec_fazy()
        self.g.polnoc_za_chwile()
        self.assertIn("północ", self.g.widok_tv()["pauza"])
        self.g.akcja(self.a, {"akcja": "pauza"})
        self.g.polnoc_za_chwile()
        self.assertIsNone(self.g.s["pauza"])

    def test_pominiecie(self):
        self.graj("proba-tekst")
        self.odp(self.a, "Warszawa")
        self.g.akcja(self.a, {"akcja": "pomin"})
        self.assertEqual((self.g.s["faza"], self.g.s["nr"], self.pkt(self.a)), ("pytanie", 1, 0))

    def test_uprawnienia_pilota(self):
        for co in ("start", "pauza", "pomin", "losuj", "usun"):
            with self.assertRaises(BladGry):
                self.g.akcja(self.b, {"akcja": co})
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "przejmij"})
        self.zegar.t += 60
        self.g.akcja(self.b, {"akcja": "przejmij"})
        self.assertTrue(self.g.widok_gracza(self.b)["ja"]["pilot"])

    def test_losowanie_skladow(self):
        self.assertFalse(self.g.widok_tv()["solo"])
        for _ in range(4):
            self.g.dolacz("Ala")
        self.g.akcja(self.a, {"akcja": "losuj", "ile": 3})
        self.assertEqual(sorted(len(d["gracze"]) for d in self.g.widok_tv()["druzyny"]), [2, 2, 3])
        self.g.akcja(self.a, {"akcja": "losuj", "ile": 0})
        self.assertEqual(len(self.g.s["druzyny"]), 7)

    def test_odlaczony_telefon_nie_blokuje(self):
        self.graj("proba-tekst")
        self.zegar.t += 16
        self.g.widac(self.a)
        self.odp(self.a, "Warszawa")
        self.assertLessEqual(self.g.zostalo(), 4)

    def bez_wpisywania(self, kid):
        self.g.akcja(self.a, {"akcja": "otwarte", "tak": False})
        self.g.akcja(self.a, {"akcja": "start"})
        self.g._zapowiedz(kid)
        self.koniec_fazy()

    def test_bez_wpisywania_same_wybory(self):
        self.g.audio = {"1573309498": "http://x/a.m4a"}
        self.g.akcja(self.a, {"akcja": "otwarte", "tak": False})
        self.g.akcja(self.a, {"akcja": "start"})
        for kid in self.g.kategorie:
            self.g._zapowiedz(kid)
            self.koniec_fazy()
            while self.g.s["faza"] == "pytanie":
                p, w = self.g.pytanie(), self.g.widok_gracza(self.a)["pytanie"]
                self.assertIn(w["typ"], ("abcd", "pf", "kolejnosc", "wskazowki"))
                if p.get("opcje"):
                    self.assertEqual(len(w["opcje"]), 4)
                    self.assertFalse({"zle", "poprawna", "odpowiedz", "wykonawca"} & set(w))
                    did = self.g.s["gracze"][self.g.gracz(self.a)]["druzyna"]
                    with self.assertRaises(BladGry):
                        self.g.akcja(self.a, {"akcja": "odpowiedz", "tresc": "Kot"})
                    self.g.akcja(self.a, {"akcja": "odpowiedz", "tresc": self.g.s["permutacja"].index(0)})
                    self.g._dalej()
                    self.assertTrue(self.g.s["ocena"][did]["pelna"])
                    self.assertFalse(self.g.moze_sie_odwolac(did))
                    self.assertTrue(self.g.widok_tv()["odpowiedzi"][did]["tekst"])
                else:
                    self.g._dalej()
                self.g._dalej()

    def test_bez_wpisywania_zla_odpowiedz_i_muzyka(self):
        self.g.audio = {"1573309498": "http://x/a.m4a"}
        self.bez_wpisywania("proba-audio")
        did = self.g.s["gracze"][self.g.gracz(self.a)]["druzyna"]
        self.assertEqual(self.g.widok_tv()["audio"], "http://x/a.m4a")
        self.g.akcja(self.a, {"akcja": "odpowiedz", "tresc": self.g.s["permutacja"].index(2)})
        self.g._dalej()
        self.assertEqual(self.g.s["ocena"][did]["pkt"], 0)

    def test_otwarte_tylko_pilot_i_tylko_w_poczekalni(self):
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "otwarte", "tak": False})
        self.g.akcja(self.a, {"akcja": "start"})
        self.g.akcja(self.a, {"akcja": "otwarte", "tak": False})
        self.assertTrue(self.g.s["otwarte"])

    def test_bez_wpisywania_pomija_pytania_bez_wyboru(self):
        otwarte = {"typ": "tekst", "pkt": 2, "tresc": "?", "odpowiedz": "x"}
        pf = {"typ": "pf", "pkt": 2, "tresc": "?", "poprawna": True}
        g = Silnik({"kategorie": [{"id": "duzo", "pytania": [pf] * 4 + [otwarte] * 3},
                                  {"id": "malo", "pytania": [pf] * 3 + [otwarte] * 4}]}, zegar=self.zegar)
        self.assertEqual(g._losuj_pule(9), ["duzo", "malo"])
        g.s["otwarte"] = False
        self.assertEqual((g._losuj_pule(9), g.grywalne("duzo")), (["duzo"], [0, 1, 2, 3]))

    def duzy_zestaw(self, rozegrane=(), od_was=0, ziarno=1):
        pf = {"typ": "pf", "pkt": 2, "tresc": "?", "poprawna": True}
        kat = [{"id": f"{g}{i}", "nazwa": "n", "ikona": "i", "opis": "", "grupa": g, "pytania": [pf] * 7} for g in "abcdef" for i in range(6)]
        kat += [{"id": f"od-was-{i}", "nazwa": "n", "ikona": "i", "opis": "", "grupa": "Od Was", "pytania": [pf] * 7} for i in range(od_was)]
        finaly = [{"typ": "tekst", "tresc": "?", "odpowiedz": "x"}] * 3
        g = Silnik({"kategorie": kat, "final": finaly}, zegar=self.zegar, rozegrane=rozegrane, los=random.Random(ziarno))
        g.ustaw_solo(False)
        g.s["atrakcje"] = False
        self.t1 = g.akcja("", {"akcja": "dolacz", "imie": "A"})["token"]
        g.akcja(self.t1, {"akcja": "druzyna", "nazwa": "A"})
        return g

    def zagraj(self, g):
        """Cała gra na wybór losowy. Zwraca planszę i rozegrane kategorie."""
        g.akcja(self.t1, {"akcja": "start"})
        while g.s["faza"] != "koniec":
            g._dalej()
        return list(g.s["pula"]), [h["kategoria"] for h in g.s["historia"]], [x for x in g.s["zagrane"] if ":" in x]

    def test_plansza_losowana_do_kazdej_gry(self):
        g = self.duzy_zestaw()
        pierwsza, zagrane, _ = self.zagraj(g)
        self.assertEqual((len(pierwsza), len(set(zagrane))), (20, 6))
        self.assertLessEqual({sum(k[0] == x for k in pierwsza) for x in "abcdef"}, {3, 4})      # po równo z grup
        g.akcja(self.t1, {"akcja": "od_nowa"})
        self.assertIsNone(g.s["pula"])
        druga, zagrane2, _ = self.zagraj(g)
        self.assertNotEqual(pierwsza, druga)
        self.assertFalse(set(zagrane) & set(druga))
        self.assertNotEqual(self.zagraj(self.duzy_zestaw(ziarno=2))[0], pierwsza)

    def test_kategorie_nigdy_sie_nie_koncza(self):
        g, wszystkie, finaly = self.duzy_zestaw(), [], []
        for nr in range(9):
            plansza, zagrane, final = self.zagraj(g)
            self.assertEqual((len(plansza), len(set(zagrane)), len(final)), (20, 6, 1))
            wszystkie += zagrane
            finaly += final
            g.akcja(self.t1, {"akcja": "od_nowa"})
        self.assertEqual(len(set(wszystkie[:36])), 36)           # najpierw wszystko, co nowe
        self.assertEqual(len(set(finaly[:3])), 3)
        self.assertEqual(len(g.s["rozegrane"]), len(set(g.s["rozegrane"])))

    def test_powtorki_od_najdawniejszych_i_oznaczone(self):
        stare = [f"{x}{i}" for x in "abcde" for i in range(6)]
        g = self.duzy_zestaw(rozegrane=stare)
        g.akcja(self.t1, {"akcja": "start"})
        self.assertEqual(set(g.s["pula"]), {f"f{i}" for i in range(6)} | set(stare[:14]))
        self.assertEqual({k["id"] for k in g.widok_tv()["plansza"] if k["byla"]}, set(stare[:14]))

    def test_osiem_rund_i_pytania_od_znajomych(self):
        g = self.duzy_zestaw(od_was=3)
        g.akcja(self.t1, {"akcja": "rundy", "ile": 8})
        plansza, zagrane, _ = self.zagraj(g)
        self.assertEqual((len(plansza), len(set(zagrane))), (20, 8))
        self.assertEqual(sum(k.startswith("od-was") for k in plansza), 3)

    def dluga_kategoria(self, ile, rozegrane=()):
        """Jedna kategoria z `ile` pytaniami i druga zwykła."""
        kat = [{"id": k, "nazwa": k, "ikona": "i", "opis": "", "grupa": k, "pytania": [
            {"typ": "pf", "pkt": 1, "tresc": f"{k}{i}", "poprawna": True} for i in range(n)]} for k, n in (("d", ile), ("z", 7))]
        g = Silnik({"kategorie": kat}, zegar=self.zegar, rozegrane=rozegrane, los=random.Random(3))
        g.ustaw_solo(False)
        g.s["atrakcje"] = False
        return g

    def runda(self, g, kid):
        g._zapowiedz(kid)
        numery = list(g.s["pytania"])
        g._dalej()
        while g.s["faza"] != "wyniki":
            g._dalej()
        return numery

    def test_najpierw_nowe_pytania_potem_najdawniejsze(self):
        g = self.dluga_kategoria(16)
        g.dolacz("A"), g.do_druzyny(next(iter(g.s["gracze"])))
        self.assertEqual(self.runda(g, "d"), list(range(7)))
        self.assertTrue(g._swieza("d"))
        self.assertEqual(self.runda(g, "d"), list(range(7, 14)))
        self.assertFalse(g._swieza("d"))                        # zostały dwa nowe, więc runda miałaby powtórki
        self.assertEqual(self.runda(g, "d"), [14, 15, 0, 1, 2, 3, 4])
        self.assertEqual(self.runda(g, "d"), [5, 6, 7, 8, 9, 10, 11])

    def test_przerwana_runda_pamieta_tylko_zadane(self):
        g = self.dluga_kategoria(14)
        g.dolacz("A"), g.do_druzyny(next(iter(g.s["gracze"])))
        g._zapowiedz("d")
        g._dalej(), g._dalej(), g._dalej()                      # drugie pytanie na ekranie
        self.assertEqual(g.grywalne("d"), [2, 3, 4, 5, 6, 7, 8])

    def test_dawna_pamiec_zna_tylko_kategorie(self):
        g = self.dluga_kategoria(7, ["d", "final:1", "usunieta"])
        self.assertFalse(g._swieza("d"))
        self.assertTrue(g._swieza("z"))
        pamiec = g.s["rozegrane"]
        self.assertEqual(pamiec, ["d", *(f"d#{i}" for i in range(7)), "final:1", "usunieta"])
        wieksza = self.dluga_kategoria(14, pamiec)              # po dopisaniu pytań kategoria znowu jest nowa
        self.assertEqual(wieksza.s["rozegrane"], pamiec)
        self.assertEqual((wieksza._swieza("d"), wieksza.grywalne("d")), (True, list(range(7, 14))))
        self.assertFalse(any(k["byla"] for k in self.plansza(wieksza)))
        self.assertEqual([k["byla"] for k in self.plansza(g)], [True, False])

    def plansza(self, g):
        g.dolacz("A"), g.do_druzyny(next(iter(g.s["gracze"]))), g.start()
        return g.widok_tv()["plansza"]

    def test_brak_odpowiedzi_w_widokach_przed_czasem(self):
        for kid in ("proba-tekst", "proba-typy", "proba-audio"):
            for nr in range(len(PROBA["kategorie"][0]["pytania"]) if kid != "proba-audio" else 1):
                self.graj(kid, nr)
                p = self.g.pytanie()
                for w in (self.g.widok_tv(), self.g.widok_gracza(self.a)):
                    tekst = json.dumps(w, ensure_ascii=False)
                    self.assertNotIn(p["ciekawostka"], tekst)
                    self.assertFalse({"poprawna", "poprawna_nr", "rozwiazanie", "tytul"} & set(w["pytanie"]))
                    self.assertNotIn(self.g.s["gracze"][self.g.gracz(self.b)]["token"], tekst)

    def test_cala_gra_i_wznowienie_ze_stanu(self):
        self.g.akcja(self.a, {"akcja": "start"})
        fazy = set()
        for _ in range(200):
            if self.g.s["faza"] == "koniec":
                break
            fazy.add(self.g.s["faza"])
            stan = json.loads(json.dumps(self.g.s))
            self.g = Silnik(PROBA, zegar=self.zegar, stan=stan)
            self.g.audio = {"1573309498": "http://x/a.m4a"}
            self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "koniec")
        self.assertEqual(len(self.g.s["historia"]), len(PROBA["kategorie"]))
        self.assertEqual(fazy, {"wybor", "zapowiedz", "pytanie", "odpowiedz", "wyniki", "final_zaklad"})
        self.g.akcja(self.a, {"akcja": "od_nowa"})
        self.g.akcja(self.a, {"akcja": "start"})          # wszystko już było, więc wracają te same kategorie
        self.assertEqual(self.g.s["faza"], "wybor")
        self.assertTrue(all(k["byla"] for k in self.g.widok_tv()["plansza"]))



class Atrakcje(Gra):
    """Koło fortuny i karty sabotażu. Dziedziczy tylko narzędzia, testy klasy Gra są wyłączone niżej."""

    def setUp(self):
        super().setUp()
        self.g.s["atrakcje"] = True
        self.g.zadania = ["Zadanie A", "Zadanie B", "Zadanie C"]

    def dr(self, token):
        return self.g.s["druzyny"][self.did(token)]

    def token(self, did):
        return next(t for t in (self.a, self.b, self.c) if self.did(t) == did)

    def do_kola(self):
        self.g.akcja(self.a, {"akcja": "start"})
        self.assertEqual((self.g.s["runda"], self.g.s["faza"]), (1, "wybor"))
        self.g._do_wyboru()

    def zakrec(self, pole, kreci=None, runda=2):
        """Doprowadza do wyniku koła, na którym wypada `pole`."""
        self.do_kola()
        s = self.g.s
        self.assertEqual(s["faza"], "kolo")
        s["runda"], s["kreci"] = runda, self.did(kreci or self.a)
        s["kolo"] = {"pola": [pole] * 8, "wynik": 0}
        self.g.akcja(kreci or self.a, {"akcja": "krec"})
        self.assertEqual(s["faza"], "kreci")
        self.koniec_fazy()
        self.assertEqual(s["faza"], "kolo_wynik")

    def pytanie(self, pole, kid="proba-tekst", jokery=(), kreci=None):
        """Runda z danym utrudnieniem, zatrzymana na pierwszym pytaniu."""
        self.zakrec(pole, kreci)
        self.g._zapowiedz(kid)
        for t in jokery:
            self.g.akcja(t, {"akcja": "joker"})
        self.g._dalej()

    def atak(self, kto, karta, cel):
        self.g.akcja(kto, {"akcja": "sabotaz", "karta": karta, "cel": self.did(cel)})

    def dobra(self):
        return self.g.s["permutacja"].index(0)

    # ----- koło

    def test_kolo_co_druga_runde_i_kazdy_rodzaj_raz(self):
        for ziarno in range(60):
            g = Silnik(PROBA, zegar=self.zegar, los=random.Random(ziarno))
            g.ustaw_solo(False)
            g.zadania = ["Zadanie"]
            for i in ("Ala", "Bolek"):
                g.akcja(g.dolacz(i), {"akcja": "druzyna"})
            rodzaje = []
            for g.s["runda"] in (2, 4, 6):
                g._do_kola()
                self.assertEqual(len(g.s["kolo"]["pola"]), 8)
                rodzaje.append(g._pole(g.s["kolo"]["pola"][g.s["kolo"]["wynik"]])["rodzaj"])
                g._wynik_kola()
            self.assertEqual(sorted(rodzaje), sorted(WOREK))
        g = Atrakcje.duzy_zestaw(self)
        g.s["atrakcje"], g.s["liczba_rund"], z_kolem = True, 8, []
        g.akcja(self.t1, {"akcja": "start"})
        while g.s["faza"] != "koniec":
            if g.s["faza"] == "kolo":
                z_kolem.append(g.s["runda"])
            g._dalej()
        self.assertEqual(z_kolem, [2, 4, 6, 8])

    def test_kreci_ostatnia_druzyna_albo_samo(self):
        for t, ile in ((self.a, 5), (self.b, 1), (self.c, 3)):
            self.dr(t)["punkty"] = ile
        self.do_kola()
        self.assertEqual(self.g.s["kreci"], self.did(self.b))
        with self.assertRaises(BladGry):
            self.g.akcja(self.a, {"akcja": "krec"})
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "kreci")
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "krec"})

    def test_wynik_kola_zna_przed_czasem_tylko_telewizor(self):
        self.do_kola()
        self.assertNotIn("wynik", self.g.widok_tv()["kolo"])
        self.g.akcja(self.token(self.g.s["kreci"]), {"akcja": "krec"})
        self.assertIn("wynik", self.g.widok_tv()["kolo"])
        self.assertNotIn("wynik", self.g.widok_gracza(self.a)["kolo"])
        self.assertNotIn("wypadlo", self.g.widok_tv())
        self.koniec_fazy()
        self.assertIn("wypadlo", self.g.widok_gracza(self.a))

    def test_kazde_pole_ma_poprawny_opis(self):
        for pole in POLA:
            with self.subTest(pole):
                self.setUp()
                self.dr(self.b)["punkty"] = 2
                self.zakrec(pole)
                for w in (self.g.widok_tv(), self.g.widok_gracza(self.a), self.g.widok_gracza(self.b)):
                    self.assertNotRegex(w["wypadlo"]["opis"], r"[{}]|None|: \?")
                    json.dumps(w)

    def test_bez_zadan_nie_ma_wyzwan(self):
        self.g.zadania = []
        self.g.akcja(self.a, {"akcja": "start"})
        for self.g.s["runda"] in (2, 4, 6, 8):
            self.g._do_kola()
            self.assertNotIn("zadanie", self.g.s["kolo"]["pola"])

    # ----- nagrody

    def test_nagrody(self):
        self.zakrec("punkty")
        self.assertEqual(self.pkt(self.a), 3)
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "wybor")

    def test_kradziez_bierze_od_najlepszego_i_nie_schodzi_ponizej_zera(self):
        self.dr(self.b)["punkty"], self.dr(self.c)["punkty"] = 2, 1
        self.zakrec("kradziez")
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [2, 0, 1])

    def test_joker_i_karta(self):
        self.dr(self.a)["joker"] = False
        self.zakrec("joker")
        self.assertTrue(self.dr(self.a)["joker"])
        self.setUp()
        self.zakrec("karta")
        self.assertEqual(len(self.dr(self.a)["karty"]), len(KARTY) + 1)
        self.assertIn("nowa_karta", self.g.widok_gracza(self.a))
        self.assertNotIn("nowa_karta", self.g.widok_gracza(self.b))
        self.assertNotIn("karta", self.g.widok_tv()["kolo"])

    def test_joker_wypada_tylko_gdy_zuzyty(self):
        self.g.s["runda"] = 3
        self.assertNotIn("joker", self.g._mozliwe_pola(self.did(self.a))["nagroda"])
        self.dr(self.a)["joker"] = False
        self.assertIn("joker", self.g._mozliwe_pola(self.did(self.a))["nagroda"])

    # ----- utrudnienia

    def test_podwojna_stawka_i_joker_to_razy_trzy(self):
        self.pytanie("podwojna", jokery=[self.b])
        self.odp(self.a, "Warszawa"), self.odp(self.b, "Warszawa"), self.odp(self.c, "Radom")
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [2, 3, 0])

    def test_kto_pierwszy(self):
        self.pytanie("pierwszy")
        self.odp(self.c, "Radom")
        self.czekaj(1), self.odp(self.b, "Warszawa", gotowe=False)
        self.czekaj(1), self.odp(self.a, "Warszawa")
        self.czekaj(1), self.odp(self.b, "Warszawa")      # zatwierdzenie szkicu nie psuje czasu
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [1, 2, 0])

    def test_pol_czasu(self):
        self.pytanie("pol_czasu")
        self.assertEqual(self.g.s["dlugosc"], CZASY["tekst"] / 2)

    def test_pudlo_kosztuje(self):
        self.dr(self.a)["punkty"] = self.dr(self.c)["punkty"] = 4
        self.pytanie("pudlo")
        self.odp(self.a, "Radom"), self.odp(self.b, "Radom")
        self.koniec_fazy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [3, 0, 4])
        # Uznane odwołanie oddaje też karę.
        self.g.akcja(self.a, {"akcja": "odwolaj"})
        self.g.akcja(self.b, {"akcja": "glos", "za": True}), self.g.akcja(self.c, {"akcja": "glos", "za": True})
        self.koniec_fazy()
        self.assertEqual(self.pkt(self.a), 5)
        self.g.akcja(self.b, {"akcja": "odwolaj"})        # kary nie było z czego zabrać
        self.g.akcja(self.a, {"akcja": "glos", "za": True}), self.g.akcja(self.c, {"akcja": "glos", "za": True})
        self.koniec_fazy()
        self.assertEqual(self.pkt(self.b), 1)

    def test_ostatni_razy_dwa(self):
        self.pytanie("ostatni", kreci=self.b)
        self.odp(self.a, "Warszawa"), self.odp(self.b, "Warszawa")
        self.koniec_fazy()
        self.assertEqual([self.pkt(self.a), self.pkt(self.b)], [1, 2])

    def koniec_rundy(self):
        while self.g.s["faza"] != "wyniki":
            self.koniec_fazy()

    def test_lup(self):
        self.dr(self.b)["punkty"], self.dr(self.c)["punkty"] = 9, 5
        self.pytanie("lup")
        self.odp(self.a, "Warszawa")
        self.koniec_rundy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [4, 6, 5])
        self.assertEqual(self.g.widok_tv()["lup"]["ile"], 3)

    def test_lup_przy_remisie_przepada(self):
        self.dr(self.c)["punkty"] = 5
        self.pytanie("lup")
        self.odp(self.a, "Warszawa"), self.odp(self.b, "Warszawa")
        self.koniec_rundy()
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [1, 1, 5])

    def test_utrudnienie_nie_dziala_w_finale(self):
        self.pytanie("podwojna")
        self.g._do_finalu()
        self.assertNotIn("utrudnienie", self.g.widok_tv())
        self.assertEqual(self.g._mnoznik(self.did(self.a)), 1)

    # ----- wyzwania

    def wyzwanie(self):
        self.zakrec("zadanie")
        self.assertNotIn("zadanie", self.g.widok_tv())
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "zadanie")
        gid = self.g.s["zadanie"]["gracz"]
        kto = next(t for t in (self.a, self.b, self.c) if self.g.gracz(t) == gid)
        return kto, [t for t in (self.a, self.b, self.c) if t != kto]

    def test_wyzwanie_zaliczone_przy_remisie(self):
        kto, inni = self.wyzwanie()
        self.assertTrue(self.g.widok_gracza(kto)["wykonuje"])
        with self.assertRaises(BladGry):
            self.g.akcja(kto, {"akcja": "glos", "za": True})
        with self.assertRaises(BladGry):
            self.g.akcja(inni[0], {"akcja": "odpusc"})
        self.g.akcja(inni[0], {"akcja": "glos", "za": True}), self.g.akcja(inni[1], {"akcja": "glos", "za": False})
        self.assertLessEqual(self.g.zostalo(), 1)
        self.koniec_fazy()
        self.assertEqual((self.g.s["faza"], self.pkt(kto)), ("po_zadaniu", 2))
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "wybor")

    def test_wyzwanie_odrzucone_i_odpuszczone(self):
        kto, inni = self.wyzwanie()
        for t in inni:
            self.g.akcja(t, {"akcja": "glos", "za": False})
        self.koniec_fazy()
        self.assertEqual((self.g.s["zadanie"]["wynik"], self.pkt(kto)), ("niezaliczone", 0))
        self.setUp()
        kto, _ = self.wyzwanie()
        self.g.akcja(kto, {"akcja": "odpusc"})
        self.assertEqual((self.g.s["faza"], self.g.s["zadanie"]["wynik"], self.pkt(kto)), ("po_zadaniu", "odpuszczone", 0))

    def test_wykonawca_znika(self):
        kto, _ = self.wyzwanie()
        self.g.usun_gracza(self.g.gracz(kto))
        self.g.widok_tv()
        self.g.tyknij()
        self.assertEqual((self.g.s["faza"], self.g.s["zadanie"]["wynik"]), ("po_zadaniu", "odpuszczone"))

    def test_kazdy_dostaje_wyzwanie_raz(self):
        self.g.akcja(self.a, {"akcja": "start"})
        for _ in range(3):
            self.g._wylosuj_zadanie()
        self.assertEqual(len(set(self.g.s["wykonali"])), 3)
        self.assertEqual(len(set(self.g.s["byly_zadania"])), 3)

    # ----- sabotaż

    def do_zapowiedzi(self, kid="proba-tekst"):
        self.zakrec("pusto")
        self.g._zapowiedz(kid)

    def test_mroz_trzyma_przez_pol_czasu_takze_z_pauza(self):
        self.do_zapowiedzi()
        self.atak(self.a, "mroz", self.b)
        self.koniec_fazy()
        self.assertAlmostEqual(self.g.widok_gracza(self.b)["mroz"], CZASY["tekst"] / 2)
        with self.assertRaises(BladGry):
            self.odp(self.b, "Warszawa")
        self.odp(self.c, "Warszawa")
        self.czekaj(10)
        self.g.pauzuj(), self.czekaj(100), self.g.wznow()
        with self.assertRaises(BladGry):
            self.odp(self.b, "Warszawa")
        self.czekaj(CZASY["tekst"] / 2 - 9)
        self.odp(self.b, "Warszawa")
        self.assertEqual(self.g.widok_gracza(self.b)["mroz"], 0)

    def test_kieszonkowiec_z_jokerem_i_odwolaniem(self):
        self.do_zapowiedzi()
        self.g.akcja(self.b, {"akcja": "joker"})
        self.atak(self.a, "kieszonkowiec", self.b)
        self.koniec_fazy()
        self.odp(self.a, "Warszawa"), self.odp(self.b, "Stolica")
        self.koniec_fazy()
        self.assertEqual([self.pkt(self.a), self.pkt(self.b)], [1, 0])
        self.g.akcja(self.b, {"akcja": "odwolaj"})
        self.g.akcja(self.a, {"akcja": "glos", "za": True}), self.g.akcja(self.c, {"akcja": "glos", "za": True})
        self.koniec_fazy()
        self.assertEqual([self.pkt(self.a), self.pkt(self.b)], [3, 0])
        o = self.g.widok_tv()["odpowiedzi"]
        self.assertEqual((o[self.did(self.b)]["skradzione"], o[self.did(self.a)]["z_kieszeni"]), (2, 2))

    def test_kieszonkowcy_nawzajem(self):
        self.do_zapowiedzi()
        self.g.akcja(self.b, {"akcja": "joker"})
        self.atak(self.a, "kieszonkowiec", self.b), self.atak(self.b, "kieszonkowiec", self.a)
        self.koniec_fazy()
        self.odp(self.a, "Warszawa"), self.odp(self.b, "Warszawa")
        self.koniec_fazy()
        self.assertEqual([self.pkt(self.a), self.pkt(self.b)], [2, 1])

    def test_plan_ataku_widzi_tylko_atakujacy(self):
        self.do_zapowiedzi()
        przed = self.g.widok_tv(), self.g.widok_gracza(self.b)
        self.atak(self.a, "zamet", self.b)
        self.assertEqual(self.g.widok_gracza(self.a)["sabotaz"]["zagrany"]["cel"], self.did(self.b))
        self.assertEqual((self.g.widok_tv(), self.g.widok_gracza(self.b)), przed)
        self.assertIsNone(self.g.widok_gracza(self.b)["sabotaz"]["zagrany"])
        self.assertEqual(len(self.g.widok_gracza(self.b)["sabotaz"]["cele"]), 2)
        self.koniec_fazy()
        self.assertEqual(self.g.widok_tv()["ataki"][0]["cel"], self.did(self.b))
        self.assertTrue(self.g.widok_gracza(self.b)["zamet"])
        self.assertFalse(self.g.widok_gracza(self.a)["zamet"])

    def test_ograniczenia_kart(self):
        self.do_zapowiedzi()
        self.atak(self.a, "zamet", self.b)
        for kto, karta, cel in ((self.a, "mroz", self.c), (self.c, "mroz", self.b), (self.c, "mroz", self.c), (self.c, "bzdura", self.a)):
            with self.assertRaises(BladGry):
                self.atak(kto, karta, cel)
        self.g.akcja(self.a, {"akcja": "sabotaz"})               # cofnięcie oddaje kartę
        self.assertEqual(sorted(self.dr(self.a)["karty"]), sorted(KARTY))
        self.atak(self.a, "zamet", self.b)
        self.koniec_fazy()
        with self.assertRaises(BladGry):
            self.atak(self.c, "mroz", self.a)                     # w trakcie pytania za późno
        self.koniec_fazy()
        with self.assertRaises(BladGry):
            self.atak(self.c, "mroz", self.b)                     # nie dwa razy z rzędu
        with self.assertRaises(BladGry):
            self.atak(self.a, "zamet", self.c)                    # karta już zużyta
        self.atak(self.c, "mroz", self.a)
        self.koniec_fazy(), self.koniec_fazy()
        self.atak(self.c, "zamet", self.b)

    def test_po_ostatnim_pytaniu_rundy_nie_ma_sabotazu(self):
        self.do_zapowiedzi("proba-audio")
        self.koniec_fazy(), self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "odpowiedz")
        self.assertNotIn("sabotaz", self.g.widok_gracza(self.a))

    def test_uniewaznione_pytanie_oddaje_karty(self):
        self.do_zapowiedzi()
        self.atak(self.a, "mroz", self.b)
        self.koniec_fazy()
        self.g.akcja(self.a, {"akcja": "pomin"})
        self.assertIn("mroz", self.dr(self.a)["karty"])
        self.assertEqual(self.g.mroz(self.did(self.b)), 0)

    # ----- końcówka

    def koncowka(self, *punkty):
        self.g.akcja(self.a, {"akcja": "start"})
        for t, ile in zip((self.a, self.b, self.c), punkty):
            self.dr(t)["punkty"] = ile
        self.g._do_koncowki()

    def szybka(self, *trafia):
        """Odpowiedzi na szybkie pytanie: podane telefony trafiają, reszta grających pudłuje."""
        self.assertEqual(self.g.s["faza"], "pytanie")
        for t in (self.a, self.b, self.c):
            if self.did(t) in self.g._grajace():
                self.odp(t, self.dobra() if t in trafia else (self.dobra() + 1) % 4)
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "odpowiedz")
        self.koniec_fazy()

    def test_odliczanie(self):
        self.koncowka(0, 0, 0)
        self.assertEqual(self.g.s["faza"], "odliczanie_start")
        self.koniec_fazy()
        self.assertEqual(self.g.zostalo(), CZASY["szybkie"])
        numery = []
        for _ in range(10):
            p = self.g.widok_tv()["pytanie"]
            numery.append((p["odliczanie"], p["pkt"]))
            self.assertNotIn("sabotaz", self.g.widok_gracza(self.a))
            self.szybka(self.a, *([self.b] if len(numery) > 7 else []))
        self.assertEqual(numery, [(10, 1), (9, 1), (8, 1), (7, 1), (6, 1), (5, 1), (4, 1), (3, 2), (2, 2), (1, 2)])
        self.assertEqual([self.pkt(t) for t in (self.a, self.b, self.c)], [13, 6, 0])
        self.assertEqual((self.g.s["faza"], self.g.s["historia"]), ("wyniki", []))
        self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "final_zaklad")
        self.assertEqual(len({x for x in self.g.s["rozegrane"] if x.startswith("szybkie:")}), 10)

    def test_koncowka_w_roznych_skladach_i_bez_pytan(self):
        for ile in (1, 2, 3, 7):
            g = Silnik(PROBA, zegar=self.zegar, los=random.Random(ile))
            g.ustaw_solo(False)
            for i in range(ile):
                g.akcja(g.dolacz(f"G{i}"), {"akcja": "druzyna"})
            g.start(), g._do_koncowki()
            self.assertEqual(g.s["faza"], "odliczanie_start")
            while g.s["tryb"] == "odliczanie":
                g._dalej()
            self.assertEqual(g.s["faza"], "final_zaklad")
        self.g.szybkie = self.g.szybkie[:9]                      # za mało na odliczanie
        self.koncowka(3, 2, 1)
        self.assertEqual(self.g.s["faza"], "final_zaklad")
        self.setUp()
        self.g.szybkie = []
        self.koncowka(3, 2, 1)
        self.assertEqual(self.g.s["faza"], "final_zaklad")
        self.setUp()
        self.g.s["atrakcje"] = False
        self.koncowka(3, 2, 1)
        self.assertEqual(self.g.s["faza"], "final_zaklad")

    def test_pauza_i_wznowienie_w_kazdej_nowej_fazie(self):
        widziane = set()
        self.koncowka(5, 3, 1)
        while self.g.s["tryb"] != "final":
            widziane.add((self.g.s["tryb"], self.g.s["faza"]))
            zostalo = self.g.zostalo()
            self.g.pauzuj(), self.czekaj(500)
            self.g = Silnik(PROBA, zegar=self.zegar, los=random.Random(5), stan=json.loads(json.dumps(self.g.s)))
            for w in (self.g.widok_tv(), *map(self.g.widok_gracza, (self.a, self.b, self.c))):
                json.dumps(w)
            self.g.wznow()
            self.assertAlmostEqual(self.g.zostalo(), zostalo)
            self.g._dalej()
        self.assertEqual(widziane, {("odliczanie", f) for f in ("odliczanie_start", "pytanie", "odpowiedz", "wyniki")})

    # ----- całość

    def test_wylacznik(self):
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "atrakcje", "tak": False})
        self.g.akcja(self.a, {"akcja": "atrakcje", "tak": False})
        self.g.akcja(self.a, {"akcja": "start"})
        self.assertEqual(self.g.s["faza"], "wybor")
        self.g._zapowiedz("proba-tekst")
        self.assertNotIn("sabotaz", self.g.widok_gracza(self.a))

    def test_stary_zapis_gra_po_staremu(self):
        self.g.akcja(self.a, {"akcja": "start"})
        nowe = ("atrakcje", "worek", "kolo", "kreci", "byly_na_kole", "utrudnienie", "lup", "zadanie", "wykonali",
                "byly_zadania", "plany", "ataki")
        self.g.s["atrakcje"] = False
        self.g._wybor()
        stan = json.loads(json.dumps({k: x for k, x in self.g.s.items() if k not in nowe}))
        for d in stan["druzyny"].values():
            del d["karty"]
        self.g = Silnik(PROBA, zegar=self.zegar, los=random.Random(2), stan=stan)
        for _ in range(200):
            if self.g.s["faza"] == "koniec":
                break
            self.g.widok_tv(), self.g.widok_gracza(self.a)
            self.koniec_fazy()
        self.assertEqual(self.g.s["faza"], "koniec")

    def test_cale_gry_na_oslep(self):
        """Losowe klikanie w różnych składach: nic się nie wywraca, a wynik nigdy nie spada poniżej zera."""
        fazy, pola = set(), set()
        for ziarno in range(45):
            los = random.Random(ziarno)
            g = Silnik(PROBA, zegar=self.zegar, los=random.Random(ziarno), tempo=1)
            g.audio, g.zadania = {"1573309498": "http://x/a.m4a"}, ["A", "B", "C"]
            tokeny = [g.dolacz(f"G{i}") for i in range(7)]
            g.akcja(tokeny[0], {"akcja": "losuj", "ile": (2, 3, 0)[ziarno % 3]})
            g.akcja(tokeny[0], {"akcja": "start"})
            for _ in range(4000):
                if g.s["faza"] == "koniec":
                    break
                fazy.add(g.s["faza"])
                for t in tokeny:
                    w = json.loads(json.dumps(g.widok_gracza(t)))
                    pola.add(w.get("wypadlo", {}).get("id"))
                    proby = [{"akcja": "krec"}, {"akcja": "glos", "za": los.random() < .6}, {"akcja": "joker"}, {"akcja": "odwolaj"},
                             {"akcja": "odpusc"} if los.random() < .1 else {"akcja": "krec"},
                             {"akcja": "sabotaz", "karta": los.choice(list(KARTY)), "cel": los.choice(list(g.s["druzyny"]))},
                             {"akcja": "zaklad", "ile": los.randint(0, 9)}]
                    if g.s["faza"] == "pytanie" and not g.s["pauza"]:
                        p = g.pytanie()
                        ile = len(p.get("opcje") or p.get("elementy") or [])
                        proby = [{"akcja": "odpowiedz", "gotowe": los.random() < .8, "tresc":
                                  los.randrange(ile) if p.get("opcje") else los.random() < .5 if p["typ"] == "pf" else
                                  los.sample(range(ile), ile) if ile else los.randint(1, 5000) if p["typ"] == "liczba" else
                                  {"tytul": "Numa numa", "wykonawca": los.choice(["", "Ozone", "Abba"])} if p["typ"] == "audio" else
                                  los.choice([p["odpowiedz"], "Radom"])}]
                    for d in proby:
                        try:
                            g.akcja(t, d)
                        except BladGry:
                            pass
                json.dumps(g.widok_tv())
                self.assertGreaterEqual(min(d["punkty"] for d in g.s["druzyny"].values()), 0)
                if los.random() < .05:       # awaria laptopa: gra wraca z zapisu
                    g = Silnik(PROBA, zegar=self.zegar, los=random.Random(ziarno + 1000), stan=json.loads(json.dumps(g.s)))
                    g.audio, g.zadania = {"1573309498": "http://x/a.m4a"}, ["A", "B", "C"]
                self.zegar.t += los.uniform(.5, 12)
                g.tyknij()
            self.assertEqual(g.s["faza"], "koniec", ziarno)
        self.assertLessEqual({"kolo", "kreci", "kolo_wynik", "zadanie", "po_zadaniu", "odwolanie",
                              "odliczanie_start", "final_zaklad"}, fazy)
        self.assertLessEqual({*UTRUDNIENIA, *NAGRODY, "zadanie"} - {"joker"}, pola)      # joker wypada rzadko, ma własne testy


class Solo(unittest.TestCase):
    """Każdy gra sam: jednoosobowe drużyny nazwane imionami."""

    def setUp(self):
        self.zegar = Zegar()
        self.g = Silnik(PROBA, zegar=self.zegar, los=random.Random(3))
        self.g.audio = {"1573309498": "http://x/a.m4a"}
        self.g.zadania = ["A", "B", "C"]
        self.imiona = ["Ala", "Bolek", "Celina", "Darek", "Ewa", "Filip", "Gosia"]
        self.t = [self.g.dolacz(i) for i in self.imiona]

    def ja(self, token):
        return self.g.widok_gracza(token)["ja"]

    def czekaj(self, sekundy, bez=()):
        self.zegar.t += sekundy
        for t in self.t:
            if t not in bez:
                self.g.widac(t)
        self.g.tyknij()

    def do_konca_fazy(self, bez=()):
        self.czekaj(self.g.zostalo() + .01, bez)

    def test_dolaczenie_od_razu_daje_wlasna_druzyne(self):
        w = self.g.widok_tv()
        self.assertTrue(w["solo"])
        self.assertEqual([d["nazwa"] for d in w["druzyny"]], self.imiona)
        self.assertEqual(len({d["kolor"] for d in w["druzyny"]}), 7)
        self.assertEqual((w["liczba_rund"], w["bez_druzyny"]), (7, []))
        for zle in ({"akcja": "druzyna"}, {"akcja": "druzyna", "id": w["druzyny"][1]["id"]}):
            with self.assertRaises(BladGry):
                self.g.akcja(self.t[0], zle)
        self.g.akcja(self.t[0], {"akcja": "start"})
        self.assertEqual(self.g.s["faza"], "wybor")

    def test_za_duzo_osob_i_usuniecie(self):
        self.g.dolacz("Ala")
        self.assertEqual(len(self.g.s["druzyny"]), len(KOLORY))
        with self.assertRaises(BladGry):
            self.g.dolacz("Dziewiąta")
        self.assertEqual(len(self.g.s["gracze"]), len(KOLORY))
        self.g.akcja(self.t[0], {"akcja": "usun", "id": self.ja(self.t[1])["id"]})
        self.g.dolacz("Dziewiąta")
        self.assertNotIn("Bolek", [d["nazwa"] for d in self.g.s["druzyny"].values()])

    def test_przelaczanie_solo_i_druzyn(self):
        with self.assertRaises(BladGry):
            self.g.akcja(self.t[1], {"akcja": "solo", "tak": False})
        self.g.akcja(self.t[0], {"akcja": "solo", "tak": False})
        w = self.g.widok_tv()
        self.assertEqual((w["solo"], w["druzyny"], len(w["bez_druzyny"]), w["liczba_rund"]), (False, [], 7, 6))
        self.assertIsNone(self.ja(self.g.dolacz("Hela"))["druzyna"])
        self.g.akcja(self.t[0], {"akcja": "losuj", "ile": 3})
        self.assertEqual((len(self.g.s["druzyny"]), self.g.s["solo"]), (3, False))
        self.g.akcja(self.t[0], {"akcja": "solo", "tak": True})
        w = self.g.widok_tv()
        self.assertEqual((w["solo"], w["liczba_rund"]), (True, 7))
        self.assertEqual({d["nazwa"] for d in w["druzyny"]}, {*self.imiona, "Hela"})
        self.g.akcja(self.t[0], {"akcja": "start"})
        self.g.akcja(self.t[0], {"akcja": "solo", "tak": False})      # w trakcie gry nic nie zmienia
        self.assertTrue(self.g.s["solo"])

    def test_w_siedmiu_rundach_kazdy_wybiera_raz(self):
        dane = {**PROBA, "kategorie": [{**k, "id": f"{k['id']}-{i}"} for i in range(5) for k in PROBA["kategorie"]]}
        for ziarno in range(5):
            self.g = Silnik(dane, zegar=self.zegar, los=random.Random(ziarno))
            self.g.audio, self.g.zadania = {"1573309498": "http://x/a.m4a"}, ["A"]
            self.t = [self.g.dolacz(i) for i in self.imiona]
            self.g.akcja(self.t[0], {"akcja": "start"})
            wybierali, los = [], random.Random(ziarno)
            while self.g.s["tryb"] == "runda":
                if self.g.s["faza"] == "wybor":
                    wybierali.append(self.g.s["wybiera"])
                elif self.g.s["faza"] == "wyniki":
                    for d in self.g.s["druzyny"].values():
                        d["punkty"] = los.randint(0, 30)
                self.do_konca_fazy()
            self.assertEqual(sorted(wybierali), sorted(self.g.s["druzyny"]))

    def test_nowy_telefon_przejmuje_gracza(self):
        self.g.akcja(self.t[0], {"akcja": "start"})
        stary, did = self.ja(self.t[0])["id"], self.ja(self.t[0])["druzyna"]
        self.g.s["druzyny"][did]["punkty"] = 9
        nowy = self.g.dolacz("Ala")
        self.assertIsNone(self.ja(nowy)["druzyna"])
        with self.assertRaises(BladGry):                 # dawny telefon jeszcze działa
            self.g.akcja(nowy, {"akcja": "druzyna", "id": did})
        self.czekaj(20, bez=[self.t[0]])
        self.g.akcja(nowy, {"akcja": "druzyna", "id": did})
        ja = self.ja(nowy)
        self.assertEqual((ja["id"], ja["imie"], ja["druzyna"], ja["pilot"]), (stary, "Ala", did, True))
        self.assertEqual((len(self.g.s["gracze"]), len(self.g.s["druzyny"])), (7, 7))
        self.assertIsNone(self.ja(self.t[0]))
        spozniony = self.g.dolacz("Hela")
        self.g.akcja(spozniony, {"akcja": "druzyna", "nazwa": "cokolwiek"})
        self.assertEqual(self.g.s["druzyny"][self.ja(spozniony)["druzyna"]]["nazwa"], "Hela")

    def test_w_dogrywce_z_rownych_wygrywa_szybszy(self):
        self.g.akcja(self.t[0], {"akcja": "start"})
        para = [self.ja(t)["druzyna"] for t in self.t[:2]]
        for did in para:
            self.g.s["druzyny"][did]["punkty"] = 5
        self.g._po_finale()
        self.assertEqual((self.g.s["tryb"], self.g.s["faza"]), ("dogrywka", "pytanie"))
        dobra = self.g.pytanie()["odpowiedz"]
        self.g.akcja(self.t[1], {"akcja": "odpowiedz", "tresc": str(dobra + 2)})
        self.czekaj(1)
        self.g.akcja(self.t[0], {"akcja": "odpowiedz", "tresc": str(dobra - 2)})
        self.do_konca_fazy()
        self.do_konca_fazy()
        self.assertEqual((self.g.s["faza"], self.g.widok_tv()["zwyciezcy"]), ("koniec", [para[1]]))
        self.g.akcja(self.t[0], {"akcja": "od_nowa"})
        self.assertTrue(self.g.s["solo"])

    def test_zapis_sprzed_gry_solo(self):
        self.g.akcja(self.t[0], {"akcja": "start"})
        stan = json.loads(json.dumps({k: x for k, x in self.g.s.items() if k != "solo"}))
        self.assertFalse(Silnik(PROBA, zegar=self.zegar, stan=stan).widok_tv()["solo"])
        self.assertTrue(Silnik(PROBA, zegar=self.zegar, stan=json.loads(json.dumps(self.g.s))).widok_tv()["solo"])


for _nazwa in [n for n in vars(Gra) if n.startswith("test_")]:
    setattr(Atrakcje, _nazwa, None)


class Instrukcja(unittest.TestCase):
    def setUp(self):
        self.zegar = Zegar()
        self.g = silnik.Silnik(PROBA, zegar=self.zegar, los=random.Random(4))
        self.a, self.b = self.g.dolacz("Ala"), self.g.dolacz("Bolek")

    def pilot(self, co, **reszta):
        self.g.akcja(self.a, {"akcja": co, **reszta})

    def plansze(self):
        """Startuje i zbiera plansze, czekając, aż każda sama się skończy."""
        self.pilot("start")
        co = []
        while self.g.s["faza"] == "instrukcja":
            w = json.loads(json.dumps(self.g.widok_tv()))
            self.assertEqual(w["zasady"]["nr"], len(co) + 1)
            self.assertEqual(self.g.widok_gracza(self.b)["faza"], "instrukcja")
            co.append(w["zasady"]["co"])
            self.assertLess(len(co), 9)
            self.zegar.t += CZASY["instrukcja"] + 0.1
            self.g.tyknij()
        self.assertEqual(w["zasady"]["ile"], len(co))
        self.assertEqual((self.g.s["faza"], self.g.s["runda"]), ("wybor", 1))
        self.assertNotIn("zasady", self.g.widok_tv())
        return co

    def test_wszystkie_plansze_a_potem_pierwsza_runda(self):
        self.assertTrue(self.g.widok_gracza(self.a)["instrukcja"])
        self.assertEqual(self.plansze(), ["gra", "joker", "kolo", "koncowka"])

    def test_bez_atrakcji_nie_ma_kola(self):
        self.pilot("atrakcje", tak=False)
        self.assertEqual(self.plansze(), ["gra", "joker", "koncowka"])

    def test_wylaczona_i_tylko_przez_pilota(self):
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "instrukcja", "tak": False})
        self.pilot("instrukcja", tak="nie")
        self.assertTrue(self.g.s["instrukcja"])
        self.pilot("instrukcja", tak=False)
        self.pilot("start")
        self.assertEqual(self.g.s["faza"], "wybor")
        self.pilot("instrukcja", tak=True)              # w trakcie gry przełącznik nic nie robi
        self.assertFalse(self.g.s["instrukcja"])

    def test_dalej_i_pomin(self):
        self.pilot("start"), self.pilot("dalej")
        self.assertEqual(self.g.widok_tv()["zasady"]["co"], "joker")
        with self.assertRaises(BladGry):
            self.g.akcja(self.b, {"akcja": "pomin"})
        self.pilot("pauza"), self.pilot("pomin")
        self.assertEqual((self.g.s["faza"], self.g.s["runda"], self.g.s["pauza"]), ("wybor", 1, None))

    def test_wznowienie_w_trakcie(self):
        self.pilot("start"), self.pilot("dalej"), self.pilot("pauza")
        self.g = silnik.Silnik(PROBA, zegar=self.zegar, stan=json.loads(json.dumps(self.g.s)))
        self.pilot("pauza")
        self.assertEqual(self.g.widok_tv()["zasady"]["co"], "joker")
        self.pilot("dalej"), self.pilot("dalej"), self.pilot("dalej")
        self.assertEqual((self.g.s["faza"], self.g.s["runda"]), ("wybor", 1))

    def test_w_rewanzu_wylaczona_ale_mozna_wlaczyc(self):
        self.g._faza("koniec")
        self.pilot("od_nowa")
        self.assertFalse(self.g.widok_gracza(self.a)["instrukcja"])
        self.pilot("instrukcja", tak=True)
        self.assertEqual(len(self.plansze()), 4)


if __name__ == "__main__":
    unittest.main()
