"""Silnik quizu: przebieg gry, punktacja i sprawdzanie odpowiedzi.

Nie dotyka sieci ani plików. Cały stan gry siedzi w słowniku `Silnik.s`, który da się
zapisać jako JSON. Stan zawiera tylko numery pytań, nigdy ich treść.
"""
import random
import re
import secrets
import time
import unicodedata

PYTAN_W_RUNDZIE = 7
PULA = 20                 # tyle kategorii losuje się na planszę każdej gry
NAJMNIEJ_PYTAN = 4        # krótszej rundy nie ma sensu grać (dotyczy pytań od znajomych bez wpisywania)
CZASY = {
    "wybor": 45, "zapowiedz": 14, "odpowiedz": 13, "odwolanie": 25, "po_odwolaniu": 6,
    "wyniki": 15, "final_zaklad": 45,
    "abcd": 25, "pf": 18, "tekst": 35, "liczba": 35, "kolejnosc": 45, "wskazowki": 44, "audio": 36,
    "kolo": 12, "kreci": 5.5, "kolo_wynik": 9, "kolo_przejscie": 5, "zadanie": 75, "po_zadaniu": 6,
    "odliczanie_start": 9, "szybkie": 10, "szybka_odpowiedz": 4, "pojedynek_typy": 20, "pojedynek_start": 8, "pojedynek_wynik": 9,
}
PUNKTY_WSKAZOWEK = [3, 2, 2, 1]
PO_KOMPLECIE = 4          # tyle sekund zostaje, gdy odpowiedzieli już wszyscy
RUNDY, RUNDY_SOLO = 6, 7  # solo o jedną więcej: przy siedmiu osobach każda raz wybiera kategorię
AKTYWNY = 15              # po tylu sekundach ciszy telefon uznajemy za odłączony
PILOT_DO_PRZEJECIA = 45
KOLORY = ["#e4572e", "#2f7fd1", "#f2b705", "#9a5bd6", "#3bb273", "#ea5f9f", "#a0673c", "#35c3c1"]
NAZWY = [
    "Kwiz Pro Quo", "Google w Głowie", "Ctrl+Alt+Elita", "Janusze Intelektu", "Zimne Ognie",
    "Drużyna Pierścienia", "Piccolo dla Dorosłych", "Ostatni Gasi Światło", "Wiedźmini Wiedzy",
    "Bąbelki", "Sałatka Jarzynowa", "Wujek Dobra Rada", "Korkociąg Prawdy", "Prawie Pewni",
]

# Koło fortuny kręci się co drugą rundę. Rodzaj wyniku wychodzi z worka, więc w sześciu rundach jest po jednym z każdego.
KOLO_CO = 2
WOREK = ["utrudnienie", "zadanie", "nagroda"]
UKLAD_KOLA = ["utrudnienie", "zadanie", "utrudnienie", "nagroda"] * 2
ZA_ZADANIE = 2
ILE_NAGRODY = 3           # tyle punktów daje nagroda, kradzież, łup i wygrany pojedynek
# Końcówka: odliczanie, pojedynek liderów i na koniec va banque.
ODLICZANIE, PODWOJNE_OSTATNIE = 10, 3
POJEDYNEK, DOGRYWKA_POJEDYNKU = 3, 2
ZA_TYP = 2
POLA = {                  # ikona, napis na kole, nazwa, opis
    "podwojna": ("✌️", "Podwójnie", "Podwójna stawka", "Wszystkie punkty w tej rundzie liczą się podwójnie."),
    "pierwszy": ("⚡", "Kto pierwszy", "Kto pierwszy", "Najszybsza dobra odpowiedź na każde pytanie daje dodatkowy punkt."),
    "pol_czasu": ("⏱️", "Pół czasu", "Pół czasu", "Na każde pytanie jest o połowę mniej czasu."),
    "pudlo": ("💥", "Pudło −1", "Pudło kosztuje", "Zła odpowiedź zabiera punkt. Brak odpowiedzi nic nie kosztuje."),
    "ostatni": ("🚀", "Ostatni ×2", "Ostatni będą pierwszymi", "W tej rundzie dodatkowo podwójne punkty ma: {d}."),
    "lup": ("🏴‍☠️", "Łup", "Łup", "Kto sam wygra tę rundę, zabierze do 3 punktów najmocniejszemu rywalowi."),
    "punkty": ("🎁", "+3 punkty", "Prezent", "+3 punkty dostaje: {d}."),
    "kradziez": ("🦝", "Kradzież", "Kradzież", "{ile} pkt zabiera: {d}. Traci: {komu}."),
    "joker": ("🃏", "Joker", "Joker wraca", "Drugiego jokera dostaje: {d}."),
    "karta": ("🎴", "Karta", "Karta sabotażu", "Dodatkową kartę dostaje: {d}. Jaką? To widać tylko na telefonie."),
    "pusto": ("🫥", "Pusto", "Pusto", "Nic. Zupełnie nic. Ale jak ładnie się kręciło!"),
    "zadanie": ("🎤", "Wyzwanie", "Wyzwanie", "Do wykonania dla: {imie}."),
}
UTRUDNIENIA = ["podwojna", "pierwszy", "pol_czasu", "pudlo", "ostatni", "lup"]
NAGRODY = ["punkty", "kradziez", "joker", "karta", "pusto"]
KARTY = {
    "mroz": ("❄️", "Mróz", "Rywale nie mogą odpowiadać przez pierwszą połowę czasu."),
    "zamet": ("🌀", "Zamęt", "Rywalom skaczą odpowiedzi, a przy pisaniu nie widzą liter."),
    "kieszonkowiec": ("🧤", "Kieszonkowiec", "Zabiera punkty, które rywal zdobędzie za następne pytanie."),
}


# ---------- porównywanie odpowiedzi ----------

def normalizuj(tekst):
    tekst = str(tekst).lower().replace("ł", "l").replace("&", " i ")
    tekst = unicodedata.normalize("NFKD", tekst)
    tekst = "".join(z for z in tekst if not unicodedata.combining(z))
    tekst = re.sub(r"['’`.]", "", tekst)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", tekst).split())


def odleglosc(a, b):
    """Liczba literówek (wstawienie, usunięcie, zamiana, przestawienie sąsiednich liter)."""
    przed, wiersz = None, list(range(len(b) + 1))
    for i, za in enumerate(a, 1):
        nowy = [i]
        for j, zb in enumerate(b, 1):
            koszt = min(wiersz[j] + 1, nowy[j - 1] + 1, wiersz[j - 1] + (za != zb))
            if i > 1 and j > 1 and za == b[j - 2] and a[i - 2] == zb:
                koszt = min(koszt, przed[j - 2] + 1)
            nowy.append(koszt)
        przed, wiersz = wiersz, nowy
    return wiersz[-1]


def _tolerancja(dlugosc):
    return 0 if dlugosc <= 3 else 1 if dlugosc <= 7 else 2 if dlugosc <= 12 else 3


def _cyfry(tekst):
    return re.findall(r"\d+", tekst)


def _blad(odp, wzor):
    """Odległość odpowiedzi od wzoru albo None, gdy nie pasuje."""
    if not wzor or _cyfry(odp) != _cyfry(wzor):
        return None
    a, b = odp.replace(" ", ""), wzor.replace(" ", "")
    ile = odleglosc(a, b)
    return ile if ile <= _tolerancja(len(b)) else None


def pasuje(odpowiedz, warianty, bledne=()):
    surowa = str(odpowiedz)
    odp = normalizuj(surowa)
    if not odp:
        return False
    # Wymienianie kilku strzałów naraz ("Kraków/Gdańsk") nie przechodzi.
    kilka = bool(re.search(r"[,;/]|\b(lub|albo)\b", surowa.lower()))
    wzory = [normalizuj(w) for w in warianty]
    if odp in wzory:
        return True
    zle = [b for b in (_blad(odp, normalizuj(w)) for w in bledne) if b is not None]
    dobre = [b for b in (_blad(odp, w) for w in wzory) if b is not None]
    if dobre:
        return not zle or min(dobre) < min(zle)
    if zle or kilka:
        return False
    # "to był Adam Małysz" przy wzorze "Małysz": wzór w środku i najwyżej dwa słowa więcej.
    slowa = odp.split()
    for wzor in wzory:
        w = wzor.split()
        if len(wzor) < 4 or not 0 < len(slowa) - len(w) <= 2:
            continue
        for i in range(len(slowa) - len(w) + 1):
            if _blad(" ".join(slowa[i:i + len(w)]), wzor) is not None and _cyfry(odp) == _cyfry(wzor):
                return True
    return False


def na_liczbe(tekst):
    tekst = re.sub(r"[\s\u00a0]", "", str(tekst)).replace(",", ".")
    try:
        wynik = float(tekst)
    except ValueError:
        return None
    return wynik if abs(wynik) < 1e18 else None


def ladna_liczba(x):
    if float(x).is_integer():
        x = int(x)
        return str(x) if abs(x) < 10000 else f"{x:,}".replace(",", "\u00a0")
    return str(x).replace(".", ",")


class BladGry(Exception):
    """Akcja niedozwolona w tej chwili; treść trafia do gracza."""


class Silnik:
    def __init__(self, dane, zegar=time.time, tempo=1.0, stan=None, rozegrane=(), los=None):
        self.kategorie = {k["id"]: k for k in dane["kategorie"]}
        self.finaly = dane.get("final", [])
        self.dogrywki = dane.get("dogrywka", [])
        self.zadania = dane.get("zadania", [])
        self.szybkie = dane.get("szybkie", [])
        self.zegar, self.tempo = zegar, tempo
        self.los = los or random.Random()
        self.audio = {}
        self.brudny = True
        if stan:
            # Zapis sprzed koła, sabotażu i gry solo gra dalej po staremu.
            self.s = {**self._nowy_stan([]), "atrakcje": False, "solo": False, **stan}
            self.s["rozegrane"] = self._z_numerami(self.s["rozegrane"])
            for d in self.s["druzyny"].values():
                d.setdefault("karty", list(KARTY))
            for g in self.s["gracze"].values():
                g["widziany"] = self.zegar()
        else:
            self.s = self._nowy_stan(self._z_numerami(rozegrane))

    def _z_numerami(self, rozegrane):
        """Dawna pamięć zna tylko całe kategorie. Ich obecne pytania uznajemy wtedy za znane."""
        maja, wynik = {x.split("#")[0] for x in rozegrane if "#" in x}, []
        for x in rozegrane:
            wynik.append(x)
            if x in self.kategorie and x not in maja:
                wynik += [f"{x}#{i}" for i in range(len(self.kategorie[x]["pytania"]))]
        return wynik

    def _nowy_stan(self, rozegrane):
        return {
            "faza": "poczekalnia", "koniec": None, "dlugosc": None, "pauza": None,
            "gracze": {}, "druzyny": {}, "pilot": None, "liczba_rund": RUNDY_SOLO, "runda": 0,
            "wybiera": None, "ostatni_wybor": {}, "kategoria": None, "pytania": [], "nr": 0,
            "tryb": "runda", "jokery": [], "odpowiedzi": {}, "ocena": {}, "permutacja": [],
            "odwolania": {}, "kolejka_odwolan": [], "glosy": {}, "zaklady": {},
            "rozegrane": rozegrane, "historia": [], "w_rundzie": {}, "przed_polnoca": False,
            "licznik": 0, "otwarte": True,
            "solo": True,                     # każdy gra sam: jednoosobowe drużyny nazwane imionami
            "pula": None, "zagrane": [],      # kategorie na planszy tej gry i to, co już w niej było
            "atrakcje": True,                 # koło fortuny i karty sabotażu
            "worek": [], "kolo": None, "kreci": None, "byly_na_kole": [], "utrudnienie": None, "lup": None,
            "zadanie": None, "wykonali": [], "byly_zadania": [],
            "plany": {}, "ataki": {},         # cel -> kto i czym: na następne i na obecne pytanie
            "pojedynek": None,
        }

    # ---------- czas ----------

    def _faza(self, nazwa, sekundy=None):
        self.s["faza"] = nazwa
        self.s["licznik"] += 1
        self.s["dlugosc"] = sekundy * self.tempo if sekundy else None
        self.s["koniec"] = self.zegar() + self.s["dlugosc"] if sekundy else None
        self.brudny = True

    def _skroc(self, sekundy):
        if self.s["koniec"] is not None and not self.s["pauza"]:
            self.s["koniec"] = min(self.s["koniec"], self.zegar() + sekundy * self.tempo)

    def zostalo(self):
        if self.s["pauza"]:
            return self.s["pauza"]["zostalo"]
        if self.s["koniec"] is None:
            return None
        return max(0.0, self.s["koniec"] - self.zegar())

    def tyknij(self):
        if self.s["pauza"] or self.s["koniec"] is None:
            return
        if self.zegar() >= self.s["koniec"]:
            self._dalej()

    def pauzuj(self, powod="Pauza"):
        if self.s["pauza"] or self.s["faza"] in ("poczekalnia", "koniec"):
            return
        self.s["pauza"] = {"zostalo": self.zostalo(), "powod": powod}
        self.brudny = True

    def wznow(self):
        if not self.s["pauza"]:
            return
        zostalo = self.s["pauza"]["zostalo"]
        self.s["pauza"] = None
        if zostalo is not None:
            self.s["koniec"] = self.zegar() + zostalo
        self.brudny = True

    def polnoc_za_chwile(self):
        """Wołane przez serwer od 23:55. Czeka na koniec pytania, żeby go nie przerywać."""
        if self.s["przed_polnoca"] or self.s["faza"] in ("poczekalnia", "koniec", "pytanie"):
            return
        self.s["przed_polnoca"] = True
        self.pauzuj("Zaraz północ! Szampan w dłoń")

    # ---------- gracze i drużyny ----------

    def gracz(self, token):
        for gid, g in self.s["gracze"].items():
            if token and secrets.compare_digest(g["token"], str(token)):
                return gid
        return None

    def widac(self, token):
        gid = self.gracz(token)
        if gid:
            self.s["gracze"][gid]["widziany"] = self.zegar()
        return gid

    def _aktywny(self, gid):
        return self.zegar() - self.s["gracze"][gid]["widziany"] < AKTYWNY

    def _sklad(self, did):
        return [g for g, x in self.s["gracze"].items() if x["druzyna"] == did]

    def _aktywne_druzyny(self):
        return [d for d in self._grajace() if any(self._aktywny(g) for g in self._sklad(d))]

    def _grajace(self):
        if self.s["tryb"] == "dogrywka":
            return [d for d in self._liderzy() if d in self.s["druzyny"]]
        if self.s["tryb"] == "pojedynek":
            return list(self.s["pojedynek"]["druzyny"])
        return list(self.s["druzyny"])

    def _liderzy(self):
        dr = self.s["druzyny"]
        if not dr:
            return []
        top = max(d["punkty"] for d in dr.values())
        return [k for k, d in dr.items() if d["punkty"] == top]

    def dolacz(self, imie):
        imie = " ".join(str(imie).split())[:18]
        if not imie:
            raise BladGry("Wpisz imię")
        solo = self.s["solo"] and self.s["faza"] == "poczekalnia"
        if len(self.s["gracze"]) >= 30 or solo and len(self.s["druzyny"]) >= len(KOLORY):
            raise BladGry(f"Komplet: solo gra najwyżej {len(KOLORY)} osób" if solo else "Komplet graczy")
        zajete = {g["imie"].lower() for g in self.s["gracze"].values()}
        baza, n = imie, 2
        while imie.lower() in zajete:
            imie, n = f"{baza} {n}", n + 1
        gid, token = "g" + secrets.token_hex(4), secrets.token_urlsafe(16)
        self.s["gracze"][gid] = {"token": token, "imie": imie, "druzyna": None, "widziany": self.zegar()}
        if solo:
            self.s["gracze"][gid]["druzyna"] = self._nowa_druzyna(imie)
        if not self.s["pilot"]:
            self.s["pilot"] = gid
        self.brudny = True
        return token

    def _nowa_druzyna(self, nazwa=None):
        dr = self.s["druzyny"]
        if len(dr) >= len(KOLORY):
            raise BladGry("Więcej drużyn się nie zmieści")
        nazwa = " ".join(str(nazwa or "").split())[:24]
        zajete = {d["nazwa"].lower() for d in dr.values()}
        if not nazwa:
            wolne = [n for n in NAZWY if n.lower() not in zajete]
            nazwa = self.los.choice(wolne or ["Drużyna"])
        if nazwa.lower() in zajete:
            raise BladGry("Taka drużyna już jest")
        kolory = [k for k in KOLORY if k not in {d["kolor"] for d in dr.values()}]
        did = "d" + secrets.token_hex(3)
        dr[did] = {"nazwa": nazwa, "kolor": kolory[0], "punkty": 0, "joker": True, "trafione": 0,
                   "karty": list(KARTY)}
        return did

    def _posprzataj_druzyny(self):
        if self.s["faza"] == "poczekalnia":
            for did in [d for d in self.s["druzyny"] if not self._sklad(d)]:
                del self.s["druzyny"][did]

    def do_druzyny(self, gid, did=None, nazwa=None):
        g = self.s["gracze"][gid]
        if self.s["faza"] != "poczekalnia" and g["druzyna"]:
            raise BladGry("W trakcie gry nie zmieniamy barw")
        if self.s["solo"]:
            if g["druzyna"]:
                raise BladGry("Gramy solo, każdy na siebie")
            if did in self.s["druzyny"]:
                return self._wroc(gid, did)
            nazwa = g["imie"]
        if did is None:
            did = self._nowa_druzyna(nazwa)
        elif did not in self.s["druzyny"]:
            raise BladGry("Tej drużyny już nie ma")
        g["druzyna"] = did
        self._posprzataj_druzyny()
        self.brudny = True

    def _wroc(self, gid, did):
        """Gra solo na nowym telefonie: przejmuje dawnego gracza razem z punktami, kartami i pilotem."""
        gracze, sklad = self.s["gracze"], self._sklad(did)
        if any(self._aktywny(x) for x in sklad):
            raise BladGry("Ta osoba gra teraz na innym telefonie. Jeśli to Ty, zamknij tam grę i odczekaj 15 sekund")
        if sklad:
            stary = gracze[sklad[0]]
            stary["token"], stary["widziany"] = gracze.pop(gid)["token"], self.zegar()
            self.s["glosy"].pop(gid, None)
            if self.s["pilot"] == gid:
                self.s["pilot"] = sklad[0]
        else:
            gracze[gid]["druzyna"] = did
        self.brudny = True

    def ustaw_solo(self, tak):
        """Przełącza grę solo i drużynową. Składy zaczynają się wtedy od nowa."""
        if self.s["faza"] != "poczekalnia" or tak == self.s["solo"]:
            return
        if tak:
            self.losuj_sklady(0)
        else:
            self.s["druzyny"], self.s["solo"] = {}, False
            for g in self.s["gracze"].values():
                g["druzyna"] = None
        self.s["liczba_rund"], self.brudny = RUNDY_SOLO if tak else RUNDY, True

    def losuj_sklady(self, ile):
        """ile = liczba drużyn, 0 = każdy na siebie."""
        if self.s["faza"] != "poczekalnia":
            raise BladGry("Składy losujemy tylko przed grą")
        gracze, na_siebie = list(self.s["gracze"]), not ile
        ile = len(gracze) if na_siebie else min(int(ile), len(gracze))
        if ile > len(KOLORY):
            raise BladGry(f"Solo gra najwyżej {len(KOLORY)} osób" if na_siebie else f"Najwyżej {len(KOLORY)} drużyn")
        self.los.shuffle(gracze)
        self.s["druzyny"], self.s["solo"] = {}, na_siebie
        solo = ile == len(gracze)
        druzyny = [self._nowa_druzyna(self.s["gracze"][g]["imie"] if solo else None) for g in gracze[:ile]]
        for i, g in enumerate(gracze):
            self.s["gracze"][g]["druzyna"] = druzyny[i % ile]
        self.brudny = True

    def usun_gracza(self, gid):
        if gid not in self.s["gracze"]:
            return
        del self.s["gracze"][gid]
        self.s["glosy"].pop(gid, None)
        z = self.s["zadanie"]
        if z and z["gracz"] == gid and not z["wynik"]:
            z["wynik"] = "odpuszczone"
            if self.s["faza"] == "zadanie":
                self._skroc(0)
        if self.s["pilot"] == gid:
            self.s["pilot"] = next(iter(self.s["gracze"]), None)
        self._posprzataj_druzyny()
        self.brudny = True

    # ---------- przebieg gry ----------

    def start(self):
        if self.s["faza"] != "poczekalnia":
            return
        if not self.s["druzyny"]:
            raise BladGry("Najpierw utwórzcie drużyny")
        if any(g["druzyna"] is None for g in self.s["gracze"].values()):
            raise BladGry("Ktoś jeszcze nie ma drużyny")
        if not any(self._pelna(k) for k in self.kategorie):
            raise BladGry("Żadnej kategorii nie da się teraz zagrać")
        self._do_wyboru()

    def _bez_wpisywania(self, p):
        """Pytanie otwarte zamienione na cztery odpowiedzi. None, gdy nie ma błędnych do wyboru."""
        typ = p["typ"]
        if self.s.get("otwarte", True) or typ not in ("tekst", "audio", "wskazowki", "liczba"):
            return p
        if not p.get("zle"):
            return None
        if typ == "audio":
            dobra, pkt = f"{p['wykonawca']}, „{p['tytul']}”", 2
        else:
            dobra, pkt = p["odpowiedz"], p.get("pkt", 1)
        opcje = [dobra, *p["zle"]]
        if typ == "liczba":
            opcje = [f"{ladna_liczba(x)} {p.get('jednostka', '')}".strip() for x in opcje]
        return {**p, "typ": "wskazowki" if typ == "wskazowki" else "abcd", "opcje": opcje, "pkt": pkt,
                "czas": p.get("czas") or CZASY[typ]}

    def _mozliwe(self, kid):
        return [i for i, p in enumerate(self.kategorie[kid]["pytania"]) if self._bez_wpisywania(p)]

    def grywalne(self, kid):
        """Numery pytań na rundę: najpierw nowe, potem te zadane najdawniej. Utwór bez linku odpada."""
        pytania = self.kategorie[kid]["pytania"]
        dobre = [i for i in self._mozliwe(kid)
                 if pytania[i]["typ"] != "audio" or str(pytania[i]["utwor"]) in self.audio]
        kiedy = {x: i for i, x in enumerate(self.s["rozegrane"])}
        return sorted(dobre, key=lambda i: kiedy.get(f"{kid}#{i}", -1))[:PYTAN_W_RUNDZIE]

    def _swieza(self, kid):
        """Czy całą rundę w tej kategorii da się zagrać bez powtórek."""
        znane = set(self.s["rozegrane"])
        return not any(f"{kid}#{i}" in znane for i in self.grywalne(kid))

    def _pelna(self, kid):
        mozliwe = len(self._mozliwe(kid))
        if mozliwe < min(NAJMNIEJ_PYTAN, len(self.kategorie[kid]["pytania"])):
            return False
        return len(self.grywalne(kid)) >= min(PYTAN_W_RUNDZIE, mozliwe)

    def dostepne(self):
        return [k for k in self.s.get("pula") or () if k not in self.s["zagrane"] and self._pelna(k)]

    def _losuj_pule(self, ile, bez=()):
        """Losuje kategorie na planszę, po równo z każdej grupy. Najpierw takie, w których starczy nowych
        pytań na całą rundę, a gdy ich zabraknie, te rozegrane najdawniej. Pytania od znajomych wchodzą zawsze."""
        rozegrane = self.s["rozegrane"]
        mozliwe = [k for k in self.kategorie if k not in bez and self._pelna(k)]
        swieze = [k for k in mozliwe if self._swieza(k)]
        powtorki = sorted((k for k in mozliwe if k not in swieze), key=lambda k: rozegrane.index(k) if k in rozegrane else -1)
        self.los.shuffle(swieze)
        z_grupy, kolej = {}, {}
        for k in swieze:
            grupa = self.kategorie[k].get("grupa")
            z_grupy[grupa] = z_grupy.get(grupa, 0) + 1
            kolej[k] = 0 if grupa == "Od Was" else z_grupy[grupa]
        swieze.sort(key=kolej.get)
        wybrane = (swieze + powtorki)[:ile]
        return [k for k in self.kategorie if k in wybrane]

    def _zagrane(self, co):
        """Zapamiętuje, co już było. Powtórka przechodzi na koniec listy, więc nieprędko wróci."""
        self._zapamietaj(co)
        self.s["zagrane"].append(co)

    def _zapamietaj(self, co):
        if co in self.s["rozegrane"]:
            self.s["rozegrane"].remove(co)
        self.s["rozegrane"].append(co)

    def _wolne(self, rodzaj, ile, trzeba=1):
        """Numery pytań spoza kategorii: nowe, a gdy jest ich mniej niż trzeba, także najdawniej użyte."""
        numery = {f"{rodzaj}:{i}": i for i in range(ile)}
        nowe = [i for k, i in numery.items() if k not in self.s["rozegrane"]]
        stare = [numery[k] for k in self.s["rozegrane"] if k in numery and k not in self.s["zagrane"]]
        return nowe + stare[:max(0, trzeba - len(nowe))]

    def _szybkie_pytania(self, ile):
        """Losowe szybkie pytania albo pusta lista, gdy końcówka jest wyłączona lub nie ma z czego jej złożyć."""
        wolne = self._wolne("szybkie", len(self.szybkie), ile) if self.s["atrakcje"] else []
        return self.los.sample(wolne, ile) if len(wolne) >= ile else []

    def _do_wyboru(self):
        zostalo = self.s["liczba_rund"] - self.s["runda"]
        if zostalo > 0 and not self.dostepne():
            pula = self.s.get("pula") or []
            self.s.setdefault("zagrane", [])
            self.s["pula"] = pula + self._losuj_pule(2 * zostalo if pula else max(PULA, 2 * zostalo), bez=pula)
        if self.s["runda"] >= self.s["liczba_rund"] or not self.dostepne():
            return self._do_koncowki()
        self.s["runda"] += 1
        self.s["tryb"] = "runda"
        self.s["jokery"], self.s["w_rundzie"] = [], {}
        self.s["kategoria"] = self.s["utrudnienie"] = self.s["lup"] = self.s["zadanie"] = self.s["kolo"] = None
        if self.s["atrakcje"] and self.s["runda"] % KOLO_CO == 0:
            return self._do_kola()
        self._wybor()

    def _wybor(self):
        dr = self.s["druzyny"]
        kandydaci = self._aktywne_druzyny() or list(dr)
        # Po kolei: ten, kto najdłużej nie wybierał, a wśród jeszcze niewybierających najsłabszy.
        self.los.shuffle(kandydaci)
        wybiera = min(kandydaci, key=lambda d: (self.s["ostatni_wybor"].get(d, 0), dr[d]["punkty"]))
        self.s["wybiera"] = wybiera
        self.s["ostatni_wybor"][wybiera] = self.s["runda"]
        self._faza("wybor", CZASY["wybor"])

    def wybierz_kategorie(self, did, kid):
        if self.s["faza"] != "wybor" or self.s["pauza"]:
            raise BladGry("Teraz nie wybieramy kategorii")
        if did != self.s["wybiera"]:
            raise BladGry("Teraz wybiera ktoś inny")
        if kid not in self.dostepne():
            raise BladGry("Ta kategoria jest niedostępna")
        self._zapowiedz(kid)

    def _losowa_kategoria(self):
        wolne = self.dostepne()
        return self.los.choice([k for k in wolne if self._swieza(k)] or wolne)

    def _zapowiedz(self, kid):
        self.s["kategoria"] = kid
        self.s["pytania"] = self.grywalne(kid)
        self.s["nr"] = 0
        self._faza("zapowiedz", CZASY["zapowiedz"])

    def joker(self, did):
        if self.s["faza"] != "zapowiedz" or self.s["pauza"]:
            raise BladGry("Jokera zgłasza się przed rundą")
        if did in self.s["jokery"]:
            self.s["jokery"].remove(did)
            self.s["druzyny"][did]["joker"] = True
        elif self.s["druzyny"][did]["joker"]:
            self.s["jokery"].append(did)
            self.s["druzyny"][did]["joker"] = False
        else:
            raise BladGry("Joker już zużyty")
        self.brudny = True

    def pytanie(self):
        if not self.s["pytania"]:
            return None
        nr = self.s["pytania"][self.s["nr"]]
        zrodlo = {"final": self.finaly, "dogrywka": self.dogrywki, "odliczanie": self.szybkie,
                  "pojedynek": self.szybkie}.get(self.s["tryb"])
        if zrodlo is None:
            zrodlo = self.kategorie[self.s["kategoria"]]["pytania"]
        return self._bez_wpisywania(zrodlo[nr]) or zrodlo[nr]      # dogrywka zawsze jest na liczbę

    def _zadaj(self):
        p = self.pytanie()
        nr = self.s["pytania"][self.s["nr"]]
        if self.s["tryb"] == "runda":
            if self.s["nr"] == 0:
                self._zagrane(self.s["kategoria"])
            self._zapamietaj(f"{self.s['kategoria']}#{nr}")
        elif self._szybko():
            self._zagrane(f"szybkie:{nr}")
        self.s["odpowiedzi"], self.s["ocena"] = {}, {}
        self.s["odwolania"], self.s["kolejka_odwolan"], self.s["glosy"] = {}, [], {}
        self.s["ataki"], self.s["plany"] = self.s["plany"], {}
        ile = len(p.get("opcje") or p.get("elementy") or [])
        perm = list(range(ile))
        self.los.shuffle(perm)
        if p["typ"] == "kolejnosc" and perm == sorted(perm):
            perm.reverse()
        self.s["permutacja"] = perm
        czas = CZASY["szybkie"] if self._szybko() else p.get("czas") or CZASY[p["typ"]]
        self._faza("pytanie", czas / (2 if self._utrudnienie("pol_czasu") else 1))

    def ile_wskazowek(self):
        p = self.pytanie()
        ile = len(p["wskazowki"])
        zostalo = self.zostalo()
        if self.s["faza"] != "pytanie" or zostalo is None:
            return ile
        minelo = self.s["dlugosc"] - zostalo
        return min(ile, int(minelo / (self.s["dlugosc"] / ile)) + 1)

    def odpowiedz(self, gid, tresc, gotowe=True):
        if self.s["faza"] != "pytanie" or self.s["pauza"]:
            raise BladGry("Czas minął")
        did = self.s["gracze"][gid]["druzyna"]
        if did not in self._grajace():
            raise BladGry("To pytanie jest dla kogoś innego")
        if self.mroz(did):
            raise BladGry("Mróz trzyma! Odpowiedź dopiero za chwilę")
        p, stara = self.pytanie(), self.s["odpowiedzi"].get(did)
        if stara and stara["gotowe"] and (p["typ"] == "wskazowki" or not gotowe):
            if p["typ"] == "wskazowki" and gotowe:
                raise BladGry("Odpowiedź już zatwierdzona")
            return
        tresc = self._oczysc(p, tresc)
        if tresc is None:
            if gotowe:
                raise BladGry("Najpierw trzeba wpisać odpowiedź")
            self.s["odpowiedzi"].pop(did, None)
            return
        nowa = {"tresc": tresc, "gotowe": bool(gotowe), "kto": self.s["gracze"][gid]["imie"],
                "kiedy": stara["kiedy"] if stara and stara["tresc"] == tresc and "kiedy" in stara else self.zegar()}
        if p["typ"] == "wskazowki" and gotowe:
            nowa["wskazowka"] = self.ile_wskazowek()
        self.s["odpowiedzi"][did] = nowa
        self.brudny = True
        aktywne = self._aktywne_druzyny()
        if aktywne and all(self.s["odpowiedzi"].get(d, {}).get("gotowe") for d in aktywne):
            self._skroc(1 if self._szybko() else PO_KOMPLECIE)

    def _oczysc(self, p, tresc):
        typ = p["typ"]
        if p.get("opcje"):
            return tresc if type(tresc) is int and 0 <= tresc < len(p["opcje"]) else None
        if typ == "pf":
            return tresc if type(tresc) is bool else None
        if typ == "liczba":
            return na_liczbe(tresc)
        if typ == "kolejnosc":
            dobre = isinstance(tresc, list) and sorted(map(str, tresc)) == sorted(map(str, range(len(p["elementy"]))))
            return [int(x) for x in tresc] if dobre else None
        if typ == "audio":
            if not isinstance(tresc, dict):
                return None
            czesci = {k: str(tresc.get(k) or "").strip()[:80] for k in ("tytul", "wykonawca")}
            return czesci if any(czesci.values()) else None
        return str(tresc or "").strip()[:80] or None

    # ---------- ocenianie ----------

    def _baza(self, p, odp, uznane=False):
        """(punkty bez mnożników, szczegóły)"""
        typ, tresc, pkt = p["typ"], odp["tresc"], p.get("pkt", 1)
        if typ == "wskazowki":
            pkt = PUNKTY_WSKAZOWEK[odp.get("wskazowka", len(p["wskazowki"])) - 1]
        if p.get("opcje"):
            ok = self.s["permutacja"][tresc] == 0
        elif typ == "pf":
            ok = tresc == p["poprawna"]
        elif typ == "kolejnosc":
            trafione = sum(self.s["permutacja"][x] == i for i, x in enumerate(tresc))
            return (pkt if trafione == len(tresc) else pkt // 2 if trafione * 2 >= len(tresc) else 0), {"trafione": trafione}
        elif typ == "audio":
            wynik = {}
            for co in ("tytul", "wykonawca"):
                warianty = [p[co]] + p.get("warianty_" + co, [])
                wynik[co] = bool(tresc[co]) and (uznane or pasuje(tresc[co], warianty, p.get("bledne", ())))
            return sum(wynik.values()), wynik
        else:
            ok = uznane or pasuje(tresc, [p["odpowiedz"]] + p.get("warianty", []), p.get("bledne", ()))
        return (pkt if ok else 0), {}

    def _maks(self, p, odp):
        if p["typ"] == "audio":
            return 2
        if p["typ"] == "wskazowki":
            return PUNKTY_WSKAZOWEK[odp.get("wskazowka", len(p["wskazowki"])) - 1]
        return p.get("pkt", 1)

    def _utrudnienie(self, co):
        return bool(self.s["utrudnienie"]) and self.s["utrudnienie"]["id"] == co

    def _mnoznik(self, did):
        """Mnożniki się dodają: joker przy podwójnej stawce to ×3, a nie ×4."""
        return (1 + (did in self.s["jokery"]) + self._utrudnienie("podwojna")
                + (self._utrudnienie("ostatni") and self.s["utrudnienie"]["druzyna"] == did))

    def _zmiana(self, did, baza, pierwsza=False):
        """Zamienia punkty bazowe na zmianę wyniku drużyny."""
        if self.s["tryb"] == "final":
            zaklad = self.s["zaklady"].get(did, 0)
            return zaklad if baza else -min(zaklad, self.s["druzyny"][did]["punkty"])
        if self.s["tryb"] == "odliczanie":
            return self._za_odliczanie() if baza else 0
        if self.s["tryb"] == "pojedynek":            # tu punkty zmienia dopiero wynik całego pojedynku
            return 0
        if not baza and self._utrudnienie("pudlo") and did in self.s["odpowiedzi"]:
            return -1
        return baza * self._mnoznik(did) + pierwsza

    def _dopisz(self, did, ile):
        """Zmienia wynik drużyny, ale nigdy poniżej zera. Zwraca prawdziwą zmianę."""
        d = self.s["druzyny"][did]
        ile = max(ile, -d["punkty"])
        d["punkty"] += ile
        self.s["w_rundzie"][did] = self.s["w_rundzie"].get(did, 0) + ile
        return ile

    def _rozlicz(self, did, ile):
        """Ustawia wynik drużyny za pytanie na `ile`, cofając to, co dopisano wcześniej (odwołania)."""
        o, atak = self.s["ocena"][did], self.s["ataki"].get(did)
        zlodziej = atak["kto"] if ile > 0 and atak and atak["karta"] == "kieszonkowiec" else None
        o["pkt"] += self._dopisz(did, (0 if zlodziej else ile) - o["pkt"])
        if zlodziej:
            self._dopisz(zlodziej, ile - o.get("skradzione", 0))
            o["skradzione"], o["zlodziej"] = ile, zlodziej
            self.s["ocena"][zlodziej]["z_kieszeni"] = ile

    def _ocen(self):
        p, odpowiedzi = self.pytanie(), self.s["odpowiedzi"]
        roznice, bazy = {}, {}
        if p["typ"] == "liczba":
            # Zwycięzca ma być jeden, więc w dogrywce przy równej różnicy wygrywa szybsza odpowiedź.
            szybsza = self.s["tryb"] == "dogrywka"
            roznice = {d: (abs(o["tresc"] - p["odpowiedz"]), o["kiedy"] if szybsza else 0) for d, o in odpowiedzi.items()}
        for did in self._grajace():
            odp = odpowiedzi.get(did)
            if odp is None:
                baza, maks, szczegoly = 0, 1, {}
            elif p["typ"] == "liczba":
                maks = p.get("pkt", 1)
                baza = maks if roznice[did] == min(roznice.values()) else 0
                szczegoly = {"roznica": ladna_liczba(round(roznice[did][0], 4))}
            else:
                (baza, szczegoly), maks = self._baza(p, odp), self._maks(p, odp)
            bazy[did] = baza
            self.s["ocena"][did] = {"pkt": 0, "pelna": bool(odp) and baza >= maks, "czesc": 0 < baza < maks, **szczegoly}
        ocena = self.s["ocena"]
        trafili = [d for d, o in ocena.items() if o["pelna"]]
        if trafili and self._utrudnienie("pierwszy"):
            ocena[min(trafili, key=lambda d: odpowiedzi[d]["kiedy"])]["pierwsza"] = True
        zmiany = {d: self._zmiana(d, bazy[d], ocena[d].get("pierwsza", False)) for d in ocena}
        for did in sorted(zmiany, key=zmiany.get):      # najpierw straty, potem zyski
            self._rozlicz(did, zmiany[did])
            self.s["druzyny"][did]["trafione"] += ocena[did]["pelna"]
            if self.s["tryb"] == "pojedynek":
                self.s["pojedynek"]["wynik"][did] += ocena[did]["pelna"]
        self._faza("odpowiedz", CZASY["szybka_odpowiedz" if self._szybko() else "odpowiedz"])

    def moze_sie_odwolac(self, did):
        if self.s["faza"] not in ("odpowiedz", "odwolanie") or did in self.s["odwolania"]:
            return False
        p, odp = self.pytanie(), self.s["odpowiedzi"].get(did)
        if p["typ"] not in ("tekst", "wskazowki", "audio") or p.get("opcje") or not odp or self.s["ocena"].get(did, {}).get("pelna"):
            return False
        if p["typ"] == "audio":
            o = self.s["ocena"][did]
            return any(odp["tresc"][c] and not o[c] for c in ("tytul", "wykonawca"))
        return True

    def odwolaj(self, did):
        if self.s["pauza"] or not self.moze_sie_odwolac(did):
            raise BladGry("Tu nie ma się od czego odwołać")
        self.s["odwolania"][did] = "czeka"
        self.s["kolejka_odwolan"].append(did)
        self.brudny = True
        if self.s["faza"] == "odpowiedz":
            self._nastepne_odwolanie()

    def _glosujacy(self):
        gracze = {g: x["druzyna"] for g, x in self.s["gracze"].items() if x["druzyna"] and self._aktywny(g)}
        if self.s["faza"] == "zadanie":          # przy wyzwaniu ocenia każdy poza wykonawcą
            return [g for g in gracze if g != self.s["zadanie"]["gracz"]]
        return [g for g, did in gracze.items() if did != self.s["kolejka_odwolan"][0]]

    def _nastepne_odwolanie(self):
        self.s["glosy"] = {}
        self._faza("odwolanie", CZASY["odwolanie"])
        if not self._glosujacy():      # nikt inny nie gra, więc nie ma kto protestować
            self._rozstrzygnij(True)

    def glosuj(self, gid, za):
        if self.s["faza"] not in ("odwolanie", "zadanie") or self.s["pauza"] or gid not in self._glosujacy():
            raise BladGry("Teraz nie głosujesz")
        self.s["glosy"][gid] = bool(za)
        self.brudny = True
        if all(g in self.s["glosy"] for g in self._glosujacy()):
            self._skroc(1)

    def _rozstrzygnij(self, za=None):
        did = self.s["kolejka_odwolan"].pop(0)
        glosy = list(self.s["glosy"].values())
        if za is None:                 # remis na korzyść odwołującej się drużyny
            za = bool(glosy) and sum(glosy) * 2 >= len(glosy)
        self.s["odwolania"][did] = "uznane" if za else "odrzucone"
        if za:
            p, odp = self.pytanie(), self.s["odpowiedzi"][did]
            baza, szczegoly = self._baza(p, odp, uznane=True)
            maks = self._maks(p, odp)
            if self.s["tryb"] == "final":
                nowa = self.s["zaklady"].get(did, 0)
            else:
                nowa = self._zmiana(did, baza)
            self.s["ocena"][did].update(pelna=baza >= maks, czesc=0 < baza < maks, **szczegoly)
            self._rozlicz(did, nowa)
            self.s["druzyny"][did]["trafione"] += baza >= maks
        if self.s["kolejka_odwolan"]:
            self._nastepne_odwolanie()
        else:
            self._faza("odpowiedz", CZASY["po_odwolaniu"])

    # ---------- koło fortuny ----------

    def _najlepszy_rywal(self, did):
        """Drużyna z największą liczbą punktów poza `did`; None, gdy nikt inny nic nie ma."""
        inne = [d for d, x in self.s["druzyny"].items() if d != did and x["punkty"] > 0]
        self.los.shuffle(inne)
        return max(inne, key=lambda d: self.s["druzyny"][d]["punkty"], default=None)

    def _mozliwe_pola(self, did):
        """Co może wypaść, gdy kręci `did`. Najpierw to, czego jeszcze w tej grze nie było."""
        dr = self.s["druzyny"]
        wynik = {"utrudnienie": set(UTRUDNIENIA), "nagroda": set(NAGRODY)}
        if len(dr) < 2:
            wynik["utrudnienie"] -= {"pierwszy", "lup"}
        if dr[did]["punkty"] == max(d["punkty"] for d in dr.values()):      # remis, więc nikt nie jest ostatni
            wynik["utrudnienie"] -= {"ostatni"}
        if dr[did]["joker"]:
            wynik["nagroda"] -= {"joker"}
        if not self._najlepszy_rywal(did):
            wynik["nagroda"] -= {"kradziez"}
        if self.zadania and any(g["druzyna"] for g in self.s["gracze"].values()):
            wynik["zadanie"] = {"zadanie"}
        for rodzaj, pola in wynik.items():
            pola = sorted(pola)
            self.los.shuffle(pola)
            wynik[rodzaj] = sorted(pola, key=lambda x: x in self.s["byly_na_kole"])
        return wynik

    def _do_kola(self):
        dr = self.s["druzyny"]
        kandydaci = self._aktywne_druzyny() or list(dr)
        self.los.shuffle(kandydaci)
        self.s["kreci"] = min(kandydaci, key=lambda d: dr[d]["punkty"])
        mozliwe = self._mozliwe_pola(self.s["kreci"])
        if not any(r in mozliwe for r in self.s["worek"]):
            self.s["worek"] = self.los.sample(WOREK, len(WOREK))
        rodzaj = next(r for r in self.s["worek"] if r in mozliwe)
        self.s["worek"].remove(rodzaj)
        uklad = [r if r in mozliwe else "utrudnienie" for r in UKLAD_KOLA]
        pola = [mozliwe[r][uklad[:i].count(r) % len(mozliwe[r])] for i, r in enumerate(uklad)]
        self.s["kolo"] = {"pola": pola, "wynik": self.los.choice([i for i, r in enumerate(uklad) if r == rodzaj])}
        self._faza("kolo", CZASY["kolo"])

    def zakrec(self, did):
        if self.s["faza"] != "kolo" or self.s["pauza"]:
            raise BladGry("Teraz nie kręcimy")
        if did != self.s["kreci"]:
            raise BladGry("Teraz kręci ktoś inny")
        self._faza("kreci", CZASY["kreci"])

    def _wynik_kola(self):
        s, did = self.s, self.s["kreci"]
        kolo, d = s["kolo"], s["druzyny"][did]
        co = kolo["pola"][kolo["wynik"]]
        s["byly_na_kole"].append(co)
        if co in UTRUDNIENIA:
            s["utrudnienie"] = {"id": co, "druzyna": did}
        elif co == "punkty":
            self._dopisz(did, ILE_NAGRODY)
        elif co == "kradziez":
            kolo["komu"] = self._najlepszy_rywal(did)
            kolo["ile"] = self._zabierz(did, kolo["komu"])
        elif co == "joker":
            d["joker"] = True
        elif co == "karta":
            kolo["karta"] = self.los.choice(list(KARTY))
            d["karty"].append(kolo["karta"])
        elif co == "zadanie":
            self._wylosuj_zadanie()
        self._faza("kolo_wynik", CZASY["kolo_przejscie" if co == "zadanie" else "kolo_wynik"])

    def _zabierz(self, komu, od_kogo):
        ile = -self._dopisz(od_kogo, -ILE_NAGRODY)
        return self._dopisz(komu, ile)

    def _po_kole(self):
        co = self.s["kolo"]["pola"][self.s["kolo"]["wynik"]]
        if co == "zadanie" and self.s["zadanie"] and not self.s["zadanie"]["wynik"]:
            self.s["glosy"] = {}
            return self._faza("zadanie", CZASY["zadanie"])
        self._wybor()

    def _wylosuj_zadanie(self):
        s = self.s
        gracze = [g for g, x in s["gracze"].items() if x["druzyna"]]
        gracze = [g for g in gracze if self._aktywny(g)] or gracze
        gracze = [g for g in gracze if g not in s["wykonali"]] or gracze
        if not gracze:
            return
        gid = self.los.choice(gracze)
        tekst = self.los.choice([z for z in self.zadania if z not in s["byly_zadania"]] or self.zadania)
        s["wykonali"].append(gid)
        s["byly_zadania"].append(tekst)
        g = s["gracze"][gid]
        s["zadanie"] = {"tekst": tekst, "gracz": gid, "imie": g["imie"], "druzyna": g["druzyna"], "wynik": None}

    def odpusc(self, gid):
        if self.s["faza"] != "zadanie" or self.s["pauza"] or gid != self.s["zadanie"]["gracz"]:
            raise BladGry("Nie masz teraz wyzwania")
        self.s["zadanie"]["wynik"] = "odpuszczone"
        self._ocen_zadanie()

    def _ocen_zadanie(self):
        z, glosy = self.s["zadanie"], list(self.s["glosy"].values())
        if not z["wynik"]:                       # remis na korzyść wykonawcy, jak przy odwołaniach
            z["wynik"] = "zaliczone" if sum(glosy) * 2 >= len(glosy) else "niezaliczone"
            if z["wynik"] == "zaliczone":
                self._dopisz(z["druzyna"], ZA_ZADANIE)
        self._faza("po_zadaniu", CZASY["po_zadaniu"])

    def _rozdaj_lup(self):
        """Utrudnienie „Łup”: samodzielny zwycięzca rundy okrada najmocniejszego rywala."""
        w = self.s["w_rundzie"]
        najlepsi = [d for d, ile in w.items() if ile > 0 and ile == max(w.values())]
        ofiara = self._najlepszy_rywal(najlepsi[0]) if len(najlepsi) == 1 else None
        if ofiara:
            self.s["lup"] = {"kto": najlepsi[0], "komu": ofiara, "ile": self._zabierz(najlepsi[0], ofiara)}

    # ---------- sabotaż ----------

    def _czas_na_sabotaz(self):
        s = self.s
        return s["atrakcje"] and s["tryb"] == "runda" and (
            s["faza"] == "zapowiedz" or s["faza"] == "odpowiedz" and s["nr"] + 1 < len(s["pytania"]))

    def _moj_atak(self, did):
        return next((cel for cel, a in self.s["plany"].items() if a["kto"] == did), None)

    def _cele(self, did):
        """Nie da się trafić tej samej drużyny dwa razy z rzędu ani we dwóch naraz."""
        return [d for d in self.s["druzyny"] if d != did and d not in self.s["ataki"]
                and self.s["plany"].get(d, {}).get("kto", did) == did]

    def sabotaz(self, did, karta, cel):
        """Karta działa na następne pytanie. karta=None cofa zagraną."""
        if not self._czas_na_sabotaz() or self.s["pauza"]:
            raise BladGry("Teraz nie da się zagrać karty")
        plany, karty, stary = self.s["plany"], self.s["druzyny"][did]["karty"], self._moj_atak(did)
        if karta is not None:
            if stary:
                raise BladGry("Na jedno pytanie można zagrać jedną kartę")
            if karta not in karty:
                raise BladGry("Ta karta jest już zużyta")
            if cel not in self._cele(did):
                raise BladGry("Tego rywala nie da się teraz zaatakować")
            karty.remove(karta)
            plany[cel] = {"kto": did, "karta": karta}
        elif stary:
            karty.append(plany.pop(stary)["karta"])
        self.brudny = True

    def mroz(self, did):
        """Ile sekund drużyna jest jeszcze zamrożona."""
        if self.s["faza"] != "pytanie" or self.s["ataki"].get(did, {}).get("karta") != "mroz":
            return 0
        return max(0, self.zostalo() - self.s["dlugosc"] / 2)

    # ---------- końcówka: odliczanie i pojedynek ----------

    def _szybko(self):
        return self.s["tryb"] in ("odliczanie", "pojedynek")

    def _za_odliczanie(self):
        return 2 if self.s["nr"] >= ODLICZANIE - PODWOJNE_OSTATNIE else 1

    def _do_koncowki(self):
        self.s["utrudnienie"], self.s["plany"], self.s["jokery"] = None, {}, []
        pytania = self._szybkie_pytania(ODLICZANIE)
        if not pytania:
            return self._do_pojedynku()
        self.s["tryb"], self.s["pytania"], self.s["nr"], self.s["w_rundzie"] = "odliczanie", pytania, 0, {}
        self._faza("odliczanie_start", CZASY["odliczanie_start"])

    def _do_pojedynku(self):
        dr = self.s["druzyny"]
        chetne = [d for d in dr if any(self._aktywny(g) for g in self._sklad(d))]
        chetne = chetne if len(chetne) > 1 else list(dr)
        pytania = self._szybkie_pytania(POJEDYNEK + DOGRYWKA_POJEDYNKU) if len(chetne) > 1 else []
        if not pytania:
            return self._do_finalu()
        self.los.shuffle(chetne)
        para = sorted(chetne, key=lambda d: (-dr[d]["punkty"], -dr[d]["trafione"]))[:2]
        self.s["tryb"], self.s["pytania"], self.s["nr"], self.s["w_rundzie"] = "pojedynek", pytania, 0, {}
        self.s["pojedynek"] = {"druzyny": para, "wynik": dict.fromkeys(para, 0), "typy": {}, "zwyciezca": None}
        self._faza("pojedynek_typy", CZASY["pojedynek_typy" if len(dr) > 2 else "pojedynek_start"])

    def _typujacy(self):
        return [d for d in self.s["druzyny"] if d not in self.s["pojedynek"]["druzyny"]
                and any(self._aktywny(g) for g in self._sklad(d))]

    def typuj(self, did, kogo):
        p = self.s["pojedynek"]
        if self.s["faza"] != "pojedynek_typy" or self.s["pauza"]:
            raise BladGry("Teraz nie typujemy")
        if did in p["druzyny"]:
            raise BladGry("Uczestnicy pojedynku nie typują")
        if kogo not in p["druzyny"]:
            raise BladGry("Typować można tylko kogoś z pary")
        p["typy"][did] = kogo
        self.brudny = True
        if all(d in p["typy"] for d in self._typujacy()):
            self._skroc(3)

    def _po_pytaniu_pojedynku(self):
        """Do trzech pytań albo do rozstrzygnięcia, a przy remisie jeszcze najwyżej dwa."""
        a, b = self.s["pojedynek"]["wynik"].values()
        roznica, zadane = abs(a - b), self.s["nr"] + 1
        if roznica <= POJEDYNEK - zadane or not roznica and zadane < len(self.s["pytania"]):
            self.s["nr"] = zadane
            return self._zadaj()
        p = self.s["pojedynek"]
        if roznica:
            przegrany, p["zwyciezca"] = sorted(p["druzyny"], key=p["wynik"].get)
            p["ile"] = self._zabierz(p["zwyciezca"], przegrany)
            for did, kogo in p["typy"].items():
                if kogo == p["zwyciezca"]:
                    self._dopisz(did, ZA_TYP)
        self._faza("pojedynek_wynik", CZASY["pojedynek_wynik"])

    # ---------- finał ----------

    def _do_finalu(self):
        self.s["utrudnienie"], self.s["plany"] = None, {}
        wolne = self._wolne("final", len(self.finaly))
        if not wolne:
            return self._po_finale()
        self.s["tryb"], self.s["zaklady"], self.s["jokery"] = "final", {}, []
        self.s["pytania"], self.s["nr"], self.s["w_rundzie"] = [self.los.choice(wolne)], 0, {}
        self._faza("final_zaklad", CZASY["final_zaklad"])

    def maks_zaklad(self, did):
        return max(3, self.s["druzyny"][did]["punkty"])

    def postaw(self, did, ile):
        if self.s["faza"] != "final_zaklad" or self.s["pauza"]:
            raise BladGry("Zakłady zamknięte")
        if type(ile) is not int or not 0 <= ile <= self.maks_zaklad(did):
            raise BladGry("Tyle nie da się postawić")
        self.s["zaklady"][did] = ile
        self.brudny = True
        if all(d in self.s["zaklady"] for d in self._aktywne_druzyny()):
            self._skroc(3)

    def _po_finale(self):
        wolne = self._wolne("dogrywka", len(self.dogrywki))
        if len(self._liderzy()) > 1 and wolne:
            nr = self.los.choice(wolne)
            self._zagrane(f"dogrywka:{nr}")
            self.s["tryb"], self.s["pytania"], self.s["nr"] = "dogrywka", [nr], 0
            self.s["w_rundzie"], self.s["jokery"] = {}, []
            return self._zadaj()
        self._faza("koniec")

    # ---------- przejścia między fazami ----------

    def _dalej(self):
        faza = self.s["faza"]
        if faza == "wybor":
            self._zapowiedz(self._losowa_kategoria())
        elif faza == "kolo":
            self._faza("kreci", CZASY["kreci"])
        elif faza == "kreci":
            self._wynik_kola()
        elif faza == "kolo_wynik":
            self._po_kole()
        elif faza == "zadanie":
            self._ocen_zadanie()
        elif faza == "po_zadaniu":
            self._wybor()
        elif faza == "zapowiedz":
            self._zadaj()
        elif faza == "pytanie":
            self._ocen()
        elif faza == "odwolanie":
            self._rozstrzygnij()
        elif faza == "odpowiedz":
            self._po_pytaniu()
        elif faza == "wyniki":
            self._do_pojedynku() if self.s["tryb"] == "odliczanie" else self._do_wyboru()
        elif faza in ("odliczanie_start", "pojedynek_typy"):
            self._zadaj()
        elif faza == "pojedynek_wynik":
            self._do_finalu()
        elif faza == "final_zaklad":
            self._zagrane(f"final:{self.s['pytania'][0]}")
            self._zadaj()

    def _po_pytaniu(self):
        if self.s["tryb"] == "pojedynek":
            return self._po_pytaniu_pojedynku()
        if self.s["tryb"] in ("final", "dogrywka"):
            return self._po_finale()
        self.s["nr"] += 1
        if self.s["nr"] < len(self.s["pytania"]):
            return self._zadaj()
        self.s["nr"] -= 1
        if self._utrudnienie("lup"):
            self._rozdaj_lup()
        if self.s["tryb"] == "runda":
            self.s["historia"].append({"runda": self.s["runda"], "kategoria": self.s["kategoria"],
                                       "punkty": dict(self.s["w_rundzie"]), "jokery": list(self.s["jokery"])})
        self._faza("wyniki", CZASY["wyniki"])

    def dalej(self):
        """Przycisk pilota: kończy bieżący etap od razu."""
        if self.s["pauza"]:
            self.wznow()
        elif self.s["faza"] not in ("poczekalnia", "koniec"):
            self._dalej()

    def pomin(self):
        """Pilot unieważnia pytanie: nikt nie dostaje ani nie traci punktów."""
        if self.s["faza"] != "pytanie":
            raise BladGry("Pominąć można tylko trwające pytanie")
        self.wznow()
        if self.s["tryb"] == "final":
            return self._do_finalu()
        for atak in self.s["ataki"].values():      # karty z unieważnionego pytania wracają
            self.s["druzyny"][atak["kto"]]["karty"].append(atak["karta"])
        self.s["ataki"] = {}
        self._po_pytaniu()

    def od_nowa(self):
        if self.s["faza"] != "koniec":
            raise BladGry("Gra jeszcze trwa")
        stary = self.s
        self.s = self._nowy_stan(stary["rozegrane"])
        for k in ("gracze", "druzyny", "pilot", "liczba_rund", "przed_polnoca", "licznik", "otwarte", "atrakcje", "solo"):
            self.s[k] = stary.get(k, self.s[k])
        for d in self.s["druzyny"].values():
            d.update(punkty=0, joker=True, trafione=0, karty=list(KARTY))
        self._faza("poczekalnia")

    # ---------- akcje z telefonów ----------

    def akcja(self, token, dane):
        co = dane.get("akcja")
        if co == "dolacz":
            return {"token": self.dolacz(dane.get("imie", ""))}
        gid = self.widac(token)
        if not gid:
            raise BladGry("Nie znam tego telefonu, dołącz jeszcze raz")
        if co == "druzyna":
            self.do_druzyny(gid, dane.get("id"), dane.get("nazwa"))
        elif co == "przejmij":
            pilot = self.s["pilot"]
            if pilot in self.s["gracze"] and self.zegar() - self.s["gracze"][pilot]["widziany"] < PILOT_DO_PRZEJECIA:
                raise BladGry("Pilot jest w użyciu")
            self.s["pilot"], self.brudny = gid, True
        elif co in ("odpowiedz", "kategoria", "joker", "zaklad", "odwolaj", "glos", "krec", "sabotaz", "odpusc", "typuj"):
            did = self.s["gracze"][gid]["druzyna"]
            if not did:
                raise BladGry("Najpierw wybierz, kim grasz" if self.s["solo"] else "Najpierw wybierz drużynę")
            if co == "odpowiedz":
                self.odpowiedz(gid, dane.get("tresc"), dane.get("gotowe", True))
            elif co == "kategoria":
                self.wybierz_kategorie(did, dane.get("id"))
            elif co == "joker":
                self.joker(did)
            elif co == "zaklad":
                self.postaw(did, dane.get("ile"))
            elif co == "odwolaj":
                self.odwolaj(did)
            elif co == "krec":
                self.zakrec(did)
            elif co == "sabotaz":
                self.sabotaz(did, dane.get("karta"), dane.get("cel"))
            elif co == "odpusc":
                self.odpusc(gid)
            elif co == "typuj":
                self.typuj(did, dane.get("id"))
            else:
                self.glosuj(gid, dane.get("za"))
        else:
            if gid != self.s["pilot"]:
                raise BladGry("To może zrobić tylko osoba z pilotem")
            self.akcja_pilota(dane)
        return {}

    def akcja_pilota(self, dane):
        co = dane.get("akcja")
        if co == "start":
            self.start()
        elif co == "losuj":
            self.losuj_sklady(int(dane.get("ile") or 0))
        elif co == "rundy":
            if self.s["faza"] == "poczekalnia" and dane.get("ile") in (1, 4, 6, 7, 8):
                self.s["liczba_rund"], self.brudny = dane["ile"], True
        elif co == "otwarte":
            if self.s["faza"] == "poczekalnia" and type(dane.get("tak")) is bool:
                self.s["otwarte"], self.brudny = dane["tak"], True
        elif co == "solo":
            if type(dane.get("tak")) is bool:
                self.ustaw_solo(dane["tak"])
        elif co == "atrakcje":
            if self.s["faza"] == "poczekalnia" and type(dane.get("tak")) is bool:
                self.s["atrakcje"], self.brudny = dane["tak"], True
        elif co == "pauza":
            self.wznow() if self.s["pauza"] else self.pauzuj()
        elif co == "dalej":
            self.dalej()
        elif co == "pomin":
            self.pomin()
        elif co == "przekaz":
            if dane.get("id") in self.s["gracze"]:
                self.s["pilot"], self.brudny = dane["id"], True
        elif co == "usun":
            self.usun_gracza(dane.get("id"))
        elif co == "od_nowa":
            self.od_nowa()
        else:
            raise BladGry("Nieznana akcja")

    # ---------- widoki (tylko to, co wolno zobaczyć) ----------

    def _widok_pytania(self):
        s, p = self.s, self.pytanie()
        po = s["faza"] in ("odpowiedz", "odwolanie")
        w = {"typ": p["typ"], "tresc": p.get("tresc", ""), "emoji": p.get("emoji"), "nr": s["nr"] + 1,
             "ile": len(s["pytania"]), "pkt": 2 if p["typ"] == "audio" else p.get("pkt", 1), "tryb": s["tryb"],
             "zdjecie": p.get("zdjecie"), "efekt": p.get("efekt"), "autor": p.get("autor"), "muzyka": bool(p.get("utwor"))}
        if p.get("opcje"):
            w["opcje"] = [p["opcje"][i] for i in s["permutacja"]]
        elif p["typ"] == "kolejnosc":
            w["elementy"] = [p["elementy"][i] for i in s["permutacja"]]
            w["od"], w["do"] = p.get("od", "od pierwszego"), p.get("do", "do ostatniego")
        elif p["typ"] == "liczba":
            w["jednostka"] = p.get("jednostka", "")
        if s["tryb"] == "odliczanie":
            w["pkt"], w["odliczanie"] = self._za_odliczanie(), len(s["pytania"]) - s["nr"]
        if p["typ"] == "wskazowki":
            ile = self.ile_wskazowek()
            w["wskazowki"], w["z"] = p["wskazowki"][:ile], len(p["wskazowki"])
            w["pkt"] = PUNKTY_WSKAZOWEK[ile - 1] if not po else max(PUNKTY_WSKAZOWEK)
        if po:
            w["ciekawostka"] = p.get("ciekawostka", "")
            w["zdjecie"], w["efekt"] = p.get("zdjecie_po") or p.get("zdjecie"), None
            w["fot"] = p.get("fot_po") if p.get("zdjecie_po") else p.get("fot")
            if p["typ"] == "abcd":
                w["poprawna"], w["poprawna_nr"] = p["opcje"][0], s["permutacja"].index(0)
                w["wybory"] = {d: o["tresc"] for d, o in s["odpowiedzi"].items()}
            elif p["typ"] == "pf":
                w["poprawna"], w["poprawna_nr"] = ("Prawda" if p["poprawna"] else "Fałsz"), p["poprawna"]
            elif p["typ"] == "liczba":
                w["poprawna"] = f"{ladna_liczba(p['odpowiedz'])} {p.get('jednostka', '')}".strip()
            elif p["typ"] == "kolejnosc":
                wartosci = p.get("wartosci") or [""] * len(p["elementy"])
                w["rozwiazanie"] = [{"co": e, "ile": x} for e, x in zip(p["elementy"], wartosci)]
                w["poprawna"] = " → ".join(p["elementy"])
            elif p["typ"] == "audio":
                w["poprawna"], w["tytul"], w["wykonawca"] = f"{p['wykonawca']} – {p['tytul']}", p["tytul"], p["wykonawca"]
            else:
                w["poprawna"] = p["odpowiedz"]
        return w

    def widoczne_zdjecie(self, nr):
        """Czy to zdjęcie wolno teraz pokazać (żeby nikt nie podejrzał następnych)."""
        if self.s["faza"] not in ("pytanie", "odpowiedz", "odwolanie"):
            return False
        p = self.pytanie()
        return nr == p.get("zdjecie") or self.s["faza"] != "pytanie" and nr == p.get("zdjecie_po")

    def _opis_odpowiedzi(self, did):
        p, odp = self.pytanie(), self.s["odpowiedzi"].get(did)
        if not odp:
            return None
        t = odp["tresc"]
        if p.get("opcje"):
            return p["opcje"][self.s["permutacja"][t]]
        if p["typ"] == "pf":
            return "Prawda" if t else "Fałsz"
        if p["typ"] == "liczba":
            return ladna_liczba(t)
        if p["typ"] == "kolejnosc":
            return " → ".join(p["elementy"][self.s["permutacja"][x]] for x in t)
        if p["typ"] == "audio":
            return f"{t['wykonawca'] or '?'} – {t['tytul'] or '?'}"
        return t

    def _pole(self, co):
        ikona, napis, nazwa, _ = POLA[co]
        rodzaj = "utrudnienie" if co in UTRUDNIENIA else "nagroda" if co in NAGRODY else co
        return {"id": co, "rodzaj": rodzaj, "ikona": ikona, "napis": napis, "nazwa": nazwa}

    def _widok_atrakcji(self):
        """Koło, wyzwanie i ataki. Wynik koła i zaplanowane ataki wychodzą na jaw dopiero we właściwej chwili."""
        s, w = self.s, {"atrakcje": self.s["atrakcje"]}
        nazwa = lambda did: s["druzyny"][did]["nazwa"]  # noqa: E731
        if s["utrudnienie"]:
            u = s["utrudnienie"]
            w["utrudnienie"] = {**self._pole(u["id"]), "opis": POLA[u["id"]][3].format(d=nazwa(u["druzyna"]))}
        if s["faza"] in ("kolo", "kreci", "kolo_wynik"):
            w["kreci"], w["kolo"] = s["kreci"], {"pola": [self._pole(x) for x in s["kolo"]["pola"]]}
        if s["faza"] == "kolo_wynik":
            kolo, z = s["kolo"], s["zadanie"]
            co = kolo["pola"][kolo["wynik"]]
            w["kolo"]["wynik"] = kolo["wynik"]
            w["wypadlo"] = {**self._pole(co), "opis": POLA[co][3].format(
                d=nazwa(z["druzyna"] if z else s["kreci"]), imie="?" if not z else z["imie"] if s["solo"] else f"{z['imie']} ({nazwa(z['druzyna'])})",
                ile=kolo.get("ile"), komu=nazwa(kolo["komu"]) if kolo.get("komu") else "")}
        if s["faza"] in ("zadanie", "po_zadaniu"):
            w["zadanie"] = {**{k: x for k, x in s["zadanie"].items() if k != "gracz"}, "pkt": ZA_ZADANIE}
        if s["faza"] == "zadanie":
            w["zadanie"].update(glosow=len(s["glosy"]), z=len(self._glosujacy()))
        if s["faza"] in ("pytanie", "odpowiedz", "odwolanie") and s["ataki"]:
            w["ataki"] = [{"kto": a["kto"], "cel": cel, "ikona": KARTY[a["karta"]][0], "nazwa": KARTY[a["karta"]][1]}
                          for cel, a in s["ataki"].items()]
        if s["faza"] == "wyniki" and s["lup"]:
            w["lup"] = s["lup"]
        if s["faza"] == "odliczanie_start":
            w["ile_pytan"], w["podwojne"] = len(s["pytania"]), PODWOJNE_OSTATNIE
        if s["tryb"] == "pojedynek":
            p = s["pojedynek"]
            w["pojedynek"] = {k: x for k, x in p.items() if k != "typy"}
            w["pojedynek"].update(za_typ=ZA_TYP, stawka=ILE_NAGRODY, typow=len(p["typy"]), z=len(self._typujacy()))
            if s["faza"] != "pojedynek_typy":        # w trakcie typowania nie widać, na kogo stawiają inni
                w["pojedynek"]["typy"] = p["typy"]
        return w

    def _wspolne(self):
        s, zostalo = self.s, self.zostalo()
        w = {"faza": s["faza"], "klucz": s["licznik"], "zostalo": zostalo, "dlugosc": s["dlugosc"],
             "pauza": s["pauza"]["powod"] if s["pauza"] else None, "runda": s["runda"],
             "liczba_rund": s["liczba_rund"], "otwarte": s.get("otwarte", True), "solo": s["solo"], "wybiera": s["wybiera"], "tryb": s["tryb"],
             "pilot": s["gracze"].get(s["pilot"], {}).get("imie")}
        w["druzyny"] = [{
            "id": k, "nazwa": d["nazwa"], "kolor": d["kolor"], "punkty": d["punkty"], "joker": d["joker"],
            "gra_jokera": k in s["jokery"], "mnoznik": self._mnoznik(k), "trafione": d["trafione"], "w_rundzie": s["w_rundzie"].get(k, 0),
            "gracze": [s["gracze"][g]["imie"] for g in self._sklad(k)],
            "gotowa": bool(s["odpowiedzi"].get(k, {}).get("gotowe")) if s["faza"] == "pytanie" else
            k in (s["pojedynek"]["typy"] if s["faza"] == "pojedynek_typy" else s["zaklady"]),
        } for k, d in s["druzyny"].items()]
        w.update(self._widok_atrakcji())
        w["bez_druzyny"] = [g["imie"] for g in s["gracze"].values() if not g["druzyna"]]
        if s["kategoria"] and s["tryb"] == "runda":
            k = self.kategorie[s["kategoria"]]
            w["kategoria"] = {x: k.get(x) for x in ("nazwa", "ikona", "opis", "grupa")}
            if not w["otwarte"] and k.get("opis_abcd"):
                w["kategoria"]["opis"] = k["opis_abcd"]
        if s["faza"] == "poczekalnia":
            w["czeka_muzyka"] = any(p["typ"] == "audio" and str(p["utwor"]) not in self.audio
                                    for k in self.kategorie if not self._pelna(k) for p in self.kategorie[k]["pytania"])
        if s["faza"] == "wybor":
            wolne = set(self.dostepne())
            w["plansza"] = [{"id": k["id"], "nazwa": k["nazwa"], "ikona": k["ikona"], "grupa": k["grupa"],
                             "byla": k["id"] not in s["zagrane"] and not self._swieza(k["id"]),
                             "stan": "wolna" if k["id"] in wolne else
                             "rozegrana" if k["id"] in s["zagrane"] else "bez_sieci"}
                            for k in map(self.kategorie.get, s["pula"])]
        # W czasie pauzy pytanie znika, żeby przerwa nie dawała dodatkowego czasu do namysłu.
        if s["faza"] in ("pytanie", "odpowiedz", "odwolanie") and not (s["pauza"] and s["faza"] == "pytanie"):
            w["pytanie"] = self._widok_pytania()
        if s["faza"] == "final_zaklad":
            w["temat"] = self.pytanie().get("temat", "Wiedza ogólna")
        if s["faza"] in ("odpowiedz", "odwolanie"):
            w["odpowiedzi"] = {d: {"tekst": self._opis_odpowiedzi(d), "odwolanie": s["odwolania"].get(d), **o,
                                   "zaklad": s["zaklady"].get(d) if s["tryb"] == "final" else None}
                               for d, o in s["ocena"].items()}
        if s["faza"] == "odwolanie":
            did = s["kolejka_odwolan"][0]
            w["odwolanie"] = {"druzyna": did, "tekst": self._opis_odpowiedzi(did),
                              "glosow": len(s["glosy"]), "z": len(self._glosujacy())}
        if s["faza"] == "koniec":
            w["zwyciezcy"] = self._liderzy()
            w["historia"] = [{**h, "kategoria": self.kategorie[h["kategoria"]]["nazwa"]} for h in s["historia"]
                             if h["kategoria"] in self.kategorie]
        return w

    def widok_tv(self):
        w = self._wspolne()
        p = self.pytanie() if self.s["faza"] in ("pytanie", "odpowiedz", "odwolanie") else None
        if p and p.get("utwor"):
            w["audio"] = self.audio.get(str(p["utwor"]))
        if self.s["faza"] == "kreci":              # tylko telewizor musi wiedzieć, gdzie zatrzymać koło
            w["kolo"]["wynik"] = self.s["kolo"]["wynik"]
        return w

    @staticmethod
    def _karta(k):
        return dict(zip(("id", "ikona", "nazwa", "opis"), (k, *KARTY[k])))

    def widok_gracza(self, token):
        gid = self.widac(token)
        w, s = self._wspolne(), self.s
        if not gid:
            return {**w, "ja": None}
        g = s["gracze"][gid]
        did = g["druzyna"]
        pilot = s["gracze"].get(s["pilot"])
        w["ja"] = {"id": gid, "imie": g["imie"], "druzyna": did, "pilot": gid == s["pilot"],
                   "moge_przejac": not pilot or self.zegar() - pilot["widziany"] >= PILOT_DO_PRZEJECIA}
        if w["ja"]["pilot"]:
            w["gracze"] = [{"id": k, "imie": x["imie"], "aktywny": self._aktywny(k)} for k, x in s["gracze"].items()]
        if not did:
            return w
        if s["faza"] == "pytanie" and not s["pauza"]:
            odp = s["odpowiedzi"].get(did)
            w["moja"] = {**odp, "opis": self._opis_odpowiedzi(did)} if odp else None
            w["gram"] = did in self._grajace()
            w["mroz"], w["zamet"] = self.mroz(did), s["ataki"].get(did, {}).get("karta") == "zamet"
        if s["faza"] in ("odpowiedz", "odwolanie"):
            w["moge_sie_odwolac"] = self.moze_sie_odwolac(did)
        if s["faza"] == "kolo_wynik" and did == s["kreci"] and s["kolo"].get("karta"):
            w["nowa_karta"] = self._karta(s["kolo"]["karta"])
        if self._czas_na_sabotaz():
            cel = self._moj_atak(did)
            w["sabotaz"] = {"karty": [self._karta(k) for k in KARTY for _ in range(s["druzyny"][did]["karty"].count(k))],
                            "cele": self._cele(did),
                            "zagrany": {"cel": cel, **self._karta(s["plany"][cel]["karta"])} if cel else None}
        if s["tryb"] == "pojedynek":
            w["moj_typ"] = s["pojedynek"]["typy"].get(did)
        if s["faza"] == "zadanie":
            w["wykonuje"] = gid == s["zadanie"]["gracz"]
        if s["faza"] in ("odwolanie", "zadanie"):
            w["glosuje"], w["moj_glos"] = gid in self._glosujacy(), s["glosy"].get(gid)
        if s["faza"] == "final_zaklad":
            w["maks_zaklad"], w["zaklad"] = self.maks_zaklad(did), s["zaklady"].get(did)
        return w
