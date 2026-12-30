"""Boty do obejrzenia gry przed imprezą: ./start.sh --boty. Wybierają losowo i grają tylko na pytaniach próbnych."""
import random
import sys
import time

from silnik import BladGry

IMIONA = ["Ola", "Bartek", "Zuzia", "Kuba", "Magda", "Michał", "Ania", "Tomek"]
KOPIE = 5                # zestaw próbny ma 4 kategorie, a plansza mieści 20
START_PO = 20            # tyle sekund poczekalnia czeka, czy ktoś dołączy telefonem
PUDLA = ["Radom", "Nie mam pojęcia", "Adam Małysz", "Bigos"]
# Po jakiej części czasu danego etapu bot się rusza (od, do).
ZWLOKA = {"wybor": (.07, .15), "kolo": (.2, .35), "zadanie": (.08, .2), "final_zaklad": (.07, .25)}


def powiel_kategorie(dane):
    """Bez tego zabrakłoby kategorii na siedem rund."""
    dane["kategorie"] = [{**k, "id": f"{k['id']}-{n}", "nazwa": k["nazwa"] if n == 1 else f"{k['nazwa']} {n}"}
                         for n in range(1, KOPIE + 1) for k in dane["kategorie"]]


class Boty:
    def __init__(self, silnik, ile, los=None):
        self.silnik, self.los = silnik, los or random.Random()
        self.imiona, self.tokeny, self.plan = IMIONA[:ile], [], {}
        self.czas, self.ostatnio = 0.0, silnik.zegar()      # własny zegar, który stoi w czasie pauzy

    def petla(self, blokada):
        while True:
            time.sleep(0.15)
            try:
                with blokada:
                    self.krok()
            except Exception as blad:
                print("Błąd bota:", type(blad).__name__, blad, file=sys.stderr)
                time.sleep(1)

    def krok(self):
        s, teraz = self.silnik.s, self.silnik.zegar()
        minelo, self.ostatnio = teraz - self.ostatnio, teraz
        if s["pauza"]:
            return
        self.czas += minelo
        ludzie = [gid for gid, g in s["gracze"].items() if g["token"] not in self.tokeny]
        if ludzie and s["pilot"] not in ludzie:
            self.silnik.akcja_pilota({"akcja": "przekaz", "id": ludzie[0]})
        if s["faza"] == "poczekalnia":
            if len(self.tokeny) < len(self.imiona):
                if self.czas >= len(self.tokeny) + 1:       # dołączają po kolei, co sekundę
                    self.tokeny.append(self.silnik.dolacz(self.imiona[len(self.tokeny)]))
            elif not ludzie and self.czas >= START_PO:
                self.silnik.start()
        for token in self.tokeny:
            self.rusz(token)

    def rusz(self, token):
        w = self.silnik.widok_gracza(token)
        if not w["ja"] or not w["ja"]["druzyna"] or w["faza"] in ("poczekalnia", "koniec"):
            return
        klucz, kiedy = self.plan.get(token, (None, None))
        if klucz != w["klucz"]:
            kiedy = self.czas + self.los.uniform(*ZWLOKA.get(w["faza"], (.12, .5))) * (w["dlugosc"] or 0)
            self.plan[token] = w["klucz"], kiedy
        if kiedy is None or self.czas < kiedy or w.get("mroz"):
            return
        self.plan[token] = w["klucz"], None                 # jeden ruch na etap
        ruch = self.ruch(w)
        if ruch:
            try:
                self.silnik.akcja(token, ruch)
            except BladGry:                                 # np. ktoś inny zdążył już zaatakować ten sam cel
                pass

    def ruch(self, w):
        faza, ja, los = w["faza"], w["ja"]["druzyna"], self.los
        if faza == "wybor" and w["wybiera"] == ja:
            return {"akcja": "kategoria", "id": los.choice([k["id"] for k in w["plansza"] if k["stan"] == "wolna"])}
        if faza == "kolo" and w["kreci"] == ja:
            return {"akcja": "krec"}
        if faza == "pytanie" and w["gram"] and not w["moja"]:
            return {"akcja": "odpowiedz", "tresc": self.odpowiedz(self.silnik.pytanie())}
        if faza in ("odwolanie", "zadanie") and w["glosuje"]:
            return {"akcja": "glos", "za": los.random() < .6}
        if faza == "final_zaklad":
            return {"akcja": "zaklad", "ile": los.randint(0, w["maks_zaklad"])}
        if faza == "zapowiedz" and los.random() < .15:
            return {"akcja": "joker"}
        if w.get("moge_sie_odwolac") and los.random() < .15:
            return {"akcja": "odwolaj"}
        sabotaz = w.get("sabotaz")
        if sabotaz and sabotaz["karty"] and sabotaz["cele"] and los.random() < .15:
            return {"akcja": "sabotaz", "karta": los.choice(sabotaz["karty"])["id"], "cel": los.choice(sabotaz["cele"])}
        return None

    def odpowiedz(self, p):
        """Wybór jest losowy. Wpisywane odpowiedzi trafiają mniej więcej co drugi raz, żeby na tablicy coś się działo."""
        los, trafi = self.los, self.los.random() < .5
        if p.get("opcje"):
            return los.randrange(len(p["opcje"]))
        if p["typ"] == "pf":
            return trafi
        if p["typ"] == "kolejnosc":
            return los.sample(range(len(p["elementy"])), len(p["elementy"]))
        if p["typ"] == "liczba":
            return str(round(p["odpowiedz"] * los.uniform(.7, 1.3)))
        if p["typ"] == "audio":
            return {"tytul": p["tytul"] if trafi else los.choice(PUDLA), "wykonawca": p["wykonawca"] if los.random() < .5 else ""}
        return p["odpowiedz"] if trafi else los.choice(PUDLA)
