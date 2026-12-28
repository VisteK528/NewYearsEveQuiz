import json
import pathlib
import random
import sys
import unittest

KATALOG = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KATALOG))
from silnik import BladGry, CZASY, Silnik, ladna_liczba, na_liczbe, pasuje  # noqa: E402

PROBA = json.loads((KATALOG / "proba.json").read_text("utf-8"))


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
        self.assertEqual((len(pierwsza), len(set(zagrane))), (12, 6))
        self.assertEqual([sum(k[0] == x for k in pierwsza) for x in "abcdef"], [2] * 6)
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
            self.assertEqual((len(plansza), len(set(zagrane)), len(final)), (12, 6, 1))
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
        self.assertEqual(set(g.s["pula"]), {f"f{i}" for i in range(6)} | set(stare[:6]))
        self.assertEqual({k["id"] for k in g.widok_tv()["plansza"] if k["byla"]}, set(stare[:6]))

    def test_osiem_rund_i_pytania_od_znajomych(self):
        g = self.duzy_zestaw(od_was=3)
        g.akcja(self.t1, {"akcja": "rundy", "ile": 8})
        plansza, zagrane, _ = self.zagraj(g)
        self.assertEqual((len(plansza), len(set(zagrane))), (16, 8))
        self.assertEqual(sum(k.startswith("od-was") for k in plansza), 3)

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


if __name__ == "__main__":
    unittest.main()
