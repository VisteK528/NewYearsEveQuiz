#!/usr/bin/env python3
"""Serwer sylwestrowego pubquizu. Uruchamiaj przez ./start.sh"""
import argparse
import datetime
import fcntl
import http.server
import io
import ipaddress
import json
import os
import pathlib
import re
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse

KATALOG = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(KATALOG / "vendor"), str(KATALOG / "narzedzia")]
import segno  # noqa: E402
import boty  # noqa: E402
import od_was  # noqa: E402
from pytania import linki_audio, numery_utworow, odkoduj, typ_obrazka, wczytaj_zdjecia, wersja  # noqa: E402
from silnik import BladGry, Silnik  # noqa: E402

TYPY = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".woff2": "font/woff2", ".svg": "image/svg+xml"}


def adresy_maca():
    """macOS nie ma polecenia `ip`. en0 to Wi-Fi w MacBooku, dalsze numery to przejściówki z kablem sieciowym."""
    adresy = []
    for nr in range(10):
        try:
            wynik = subprocess.run(["ipconfig", "getifaddr", f"en{nr}"], capture_output=True, text=True, timeout=5)
            adresy.append(str(ipaddress.IPv4Address(wynik.stdout.strip())))
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return adresy


def adres_w_sieci():
    """Adres laptopa w domowym Wi-Fi (z pominięciem Dockera i VPN-ów)."""
    kandydaci = adresy_maca() if sys.platform == "darwin" else []
    try:
        wynik = subprocess.run(["ip", "-brief", "-4", "addr"], capture_output=True, text=True, timeout=5).stdout
        for linia in wynik.splitlines():
            nazwa, stan, *adresy = linia.split()
            if stan == "DOWN" or nazwa.startswith(("lo", "docker", "br-", "veth", "tailscale", "tun", "wg", "virbr")):
                continue
            kandydaci += [a.split("/")[0] for a in adresy if "/" in a]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    prywatne = [a for a in kandydaci if ipaddress.ip_address(a).is_private]
    if prywatne:
        return prywatne[0]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))      # nic nie wysyła, tylko wybiera interfejs
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def zapisz(plik, dane):
    plik.parent.mkdir(exist_ok=True)
    tymczasowy = plik.with_suffix(".tmp")
    tymczasowy.write_text(json.dumps(dane, ensure_ascii=False), "utf-8")
    os.replace(tymczasowy, plik)


def wczytaj(plik, domyslnie=None):
    try:
        return json.loads(plik.read_text("utf-8"))
    except (OSError, ValueError):
        return domyslnie


def wczytaj_zadania(plik=KATALOG / "zadania.json"):
    """Wyzwania z koła fortuny. Zepsuty plik nie może zatrzymać gry: wtedy koło kręci się bez wyzwań."""
    try:
        zadania = json.loads(plik.read_text("utf-8"))
        if not isinstance(zadania, list) or not all(isinstance(z, str) for z in zadania):
            raise ValueError("to ma być lista tekstów w cudzysłowach")
        return list(dict.fromkeys(z.strip() for z in zadania if z.strip()))
    except (OSError, ValueError) as blad:
        print(f"Gram bez wyzwań, bo nie da się wczytać pliku {plik.name}: {blad}", file=sys.stderr)
        return []


EKRAN_ZNIKA = 3           # po tylu sekundach ciszy okno TV uznajemy za zamknięte


def zajmij_stan(opcje):
    """Pilnuje, żeby dwa serwery nie zapisywały tej samej gry. Zwraca otwarty plik blokady."""
    stan = pathlib.Path(opcje.stan)
    stan.mkdir(exist_ok=True)
    plik = open(stan / ("proba.blokada" if opcje.proba else "gra.blokada"), "w")
    try:
        fcntl.flock(plik, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        plik.close()
        sys.exit("Gra już działa w innym oknie terminala. Najpierw zatrzymaj ją tam przez Ctrl+C.")
    return plik


class Gra:
    def __init__(self, opcje):
        self.blokada = threading.RLock()
        self.ekrany = {}
        plik_pytan = KATALOG / "proba.json" if opcje.proba else opcje.pytania
        self.dane, self.wersja, self.zdjecia = odkoduj(plik_pytan), wersja(plik_pytan), wczytaj_zdjecia()
        if opcje.boty:
            boty.powiel_kategorie(self.dane)
        self.dane["zadania"] = wczytaj_zadania()      # osobno od pytań: zmiana wyzwań nie kasuje trwającej gry
        stan = pathlib.Path(opcje.stan)
        self.plik_gry = stan / ("proba.json" if opcje.proba else "gra.json")
        self.plik_rozegranych = None if opcje.proba else stan / "rozegrane.json"
        if opcje.od_nowa and self.plik_rozegranych:
            self.plik_rozegranych.unlink(missing_ok=True)
        rozegrane = wczytaj(self.plik_rozegranych, []) if self.plik_rozegranych else []
        if not opcje.proba and od_was.PLIK.exists():
            self.dane["kategorie"] += od_was.kategorie(od_was.wczytaj(), rozegrane)
            self.wersja += wersja(od_was.PLIK)
        zapis = None if opcje.nowa or opcje.od_nowa or opcje.proba else wczytaj(self.plik_gry)
        self.zapisane_rozegrane = list(rozegrane)
        if zapis and zapis.get("wersja") != self.wersja:
            print("Zestaw pytań się zmienił, więc zaczynam nową grę")
            zapis = None
        if zapis and zapis["stan"]["faza"] not in ("poczekalnia", "koniec"):
            s = zapis["stan"]
            if not s["pauza"]:
                zostalo = None if s["koniec"] is None else max(3.0, s["koniec"] - zapis["kiedy"])
                s["pauza"] = {"zostalo": zostalo, "powod": "Gra wznowiona"}
            self.silnik = Silnik(self.dane, tempo=opcje.tempo, stan=s)
            print("Wznawiam przerwaną grę (nową zaczniesz przez ./start.sh --nowa)")
        else:
            self.silnik = Silnik(self.dane, tempo=opcje.tempo, rozegrane=rozegrane)
        self.adres = f"{opcje.adres or adres_w_sieci()}:{opcje.port}"
        self.polnoc = not opcje.proba
        bufor = io.BytesIO()
        segno.make(f"http://{self.adres}/", error="m", micro=False).save(
            bufor, kind="svg", border=2, dark="#1b211d", light=None, xmldecl=False, svgclass=None, omitsize=True)
        self.qr = bufor.getvalue()

    def zapisz_gre(self):
        zapisz(self.plik_gry, {"kiedy": time.time(), "wersja": self.wersja, "stan": self.silnik.s})

    def zegar(self):
        ostatni_zapis = 0
        while True:
            time.sleep(0.1)
            try:
                with self.blokada:
                    teraz = datetime.datetime.now()
                    if self.polnoc and (teraz.month, teraz.day, teraz.hour) == (12, 31, 23) and teraz.minute >= 55:
                        self.silnik.polnoc_za_chwile()
                    self.silnik.tyknij()
                    if self.silnik.brudny and time.time() - ostatni_zapis > 0.5:
                        self.silnik.brudny, ostatni_zapis = False, time.time()
                        self.zapisz_gre()
                        rozegrane = self.silnik.s["rozegrane"]
                        if self.plik_rozegranych and rozegrane != self.zapisane_rozegrane:
                            zapisz(self.plik_rozegranych, rozegrane)
                            self.zapisane_rozegrane = list(rozegrane)
            except Exception as blad:            # zegar nie może umrzeć w środku imprezy
                print("Błąd zegara:", type(blad).__name__, blad, file=sys.stderr)
                time.sleep(1)

    def szukaj_audio(self):
        numery = numery_utworow(self.dane)
        if not numery:
            return
        while True:
            try:
                linki = {n: x[0] for n, x in linki_audio(numery).items()}
                if linki:
                    with self.blokada:
                        self.silnik.audio.update(linki)
                    print(f"Muzyka: gotowe {len(linki)} z {len(numery)} utworów")
                    return
            except (OSError, ValueError, KeyError) as blad:
                print("Muzyka: brak połączenia, spróbuję ponownie.", type(blad).__name__)
            time.sleep(20)

    def otwarte_ekrany(self):
        teraz = time.monotonic()
        with self.blokada:
            self.ekrany = {e: x for e, x in self.ekrany.items() if teraz - x["kiedy"] < EKRAN_ZNIKA}
            return len(self.ekrany)

    def ma_dzwiek(self, ekran, lokalny, ukryty):
        """Dźwięk gra tylko w jednym oknie: widocznym, na laptopie, otwartym najpóźniej."""
        if not re.fullmatch(r"\d{1,16}-\w{1,16}", ekran):
            return False
        self.ekrany[ekran] = {"kiedy": time.monotonic(), "waga": (not ukryty, lokalny, int(ekran.split("-")[0]), ekran)}
        self.otwarte_ekrany()
        return max(self.ekrany, key=lambda e: self.ekrany[e]["waga"]) == ekran

    def widok_tv(self, ekran="", lokalny=False, ukryty=False):
        with self.blokada:
            w = self.silnik.widok_tv()
            w["dzwiek"] = self.ma_dzwiek(ekran, lokalny, ukryty)
        if not w["dzwiek"]:
            w.pop("audio", None)
        teraz = datetime.datetime.now()
        if (teraz.month, teraz.day) == (12, 31):
            nowy_rok = datetime.datetime(teraz.year + 1, 1, 1)
            w["do_polnocy"] = (nowy_rok - teraz).total_seconds()
        w["adres"] = self.adres
        return w


class Obsluga(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60
    gra = None

    def log_message(self, *_):
        pass

    def wyslij(self, tresc, typ="application/json; charset=utf-8", kod=200, cache="no-store"):
        if not isinstance(tresc, bytes):
            tresc = json.dumps(tresc, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(tresc)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(tresc)

    def do_GET(self):
        sciezka = self.path.split("?")[0]
        if sciezka == "/api/tv":
            q = urllib.parse.parse_qs(self.path.partition("?")[2])
            return self.wyslij(self.gra.widok_tv(q.get("ekran", [""])[0], self.client_address[0] == "127.0.0.1", "ukryty" in q))
        if sciezka == "/api/ekrany":
            return self.wyslij({"gra": "pubquiz", "ekrany": self.gra.otwarte_ekrany()})
        if sciezka == "/api/gracz":
            with self.gra.blokada:
                widok = self.gra.silnik.widok_gracza(self.headers.get("X-Token", ""))
            return self.wyslij(widok)
        if sciezka == "/qr.svg":
            return self.wyslij(self.gra.qr, TYPY[".svg"])
        if sciezka.startswith("/zdjecie/"):
            nr = sciezka[len("/zdjecie/"):]
            with self.gra.blokada:
                wolno = self.gra.silnik.widoczne_zdjecie(nr)
            if not wolno or nr not in self.gra.zdjecia:
                return self.wyslij({"blad": "Nie ma takiego zdjęcia"}, kod=404)
            return self.wyslij(self.gra.zdjecia[nr], typ_obrazka(self.gra.zdjecia[nr]))
        strony = {"/": "telefon.html", "/tv": "tv.html", "/dodaj": "dodaj.html"}
        nazwa = strony.get(sciezka) or (sciezka[len("/static/"):] if sciezka.startswith("/static/") else None)
        baza = KATALOG / "static"
        plik = (baza / nazwa).resolve() if nazwa else None
        if not plik or not plik.is_relative_to(baza) or not plik.is_file() or plik.suffix not in TYPY:
            return self.wyslij({"blad": "Nie ma takiej strony"}, kod=404)
        cache = "max-age=86400" if plik.suffix == ".woff2" else "no-cache"
        self.wyslij(plik.read_bytes(), TYPY[plik.suffix], cache=cache)

    def do_POST(self):
        ile = int(self.headers.get("Content-Length") or 0)
        if ile > 8192 or "application/json" not in self.headers.get("Content-Type", ""):
            self.close_connection = True
            return self.wyslij({"blad": "Złe zapytanie"}, kod=400)
        try:
            dane = json.loads(self.rfile.read(ile))
            if not isinstance(dane, dict):
                raise ValueError
            with self.gra.blokada:
                if self.path == "/api/akcja":
                    wynik = self.gra.silnik.akcja(self.headers.get("X-Token", ""), dane)
                elif self.path == "/api/tv" and self.client_address[0] == "127.0.0.1":
                    if dane.get("akcja") not in ("pauza", "dalej"):
                        raise BladGry("Tego nie zrobisz z telewizora")
                    self.gra.silnik.akcja_pilota(dane)
                    wynik = {}
                else:
                    return self.wyslij({"blad": "Nie ma takiej akcji"}, kod=404)
            self.wyslij(wynik)
        except BladGry as blad:
            self.wyslij({"blad": str(blad)}, kod=409)
        except (ValueError, TypeError, KeyError):
            self.wyslij({"blad": "Złe zapytanie"}, kod=400)


class Serwer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def server_bind(self):
        # Zwykły HTTPServer pyta tu o nazwę komputera, na co macOS potrafi czekać nawet pół minuty.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "pubquiz", self.server_address[1]

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(request, client_address)


def main():
    ap = argparse.ArgumentParser(description="Sylwestrowy pubquiz", epilog="./start.sh --sprawdz sprawdza, czy na tym laptopie wszystko zadziała.")
    ap.add_argument("--proba", action="store_true", help="krótki zestaw próbny, bez spoilerów")
    ap.add_argument("--boty", type=int, nargs="?", const=7, default=0, choices=range(1, 9), metavar="ILE",
                    help="pokaz: boty (domyślnie 7) grają losowo na pytaniach próbnych")
    ap.add_argument("--nowa", action="store_true", help="porzuć przerwaną grę i zacznij nową")
    ap.add_argument("--od-nowa", action="store_true", help="nowa gra i odblokowanie rozegranych kategorii")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--adres", help="adres IP dla telefonów, gdy wykryty jest zły")
    ap.add_argument("--tempo", type=float, default=1.0, help="mnożnik czasu, np. 1.3 = więcej czasu na wszystko")
    ap.add_argument("--stan", default=KATALOG / "stan", help=argparse.SUPPRESS)
    ap.add_argument("--pytania", default=KATALOG / "pytania.dat", help=argparse.SUPPRESS)
    opcje = ap.parse_args()
    opcje.proba = opcje.proba or bool(opcje.boty)      # boty nigdy nie pokazują prawdziwych pytań
    try:
        serwer = Serwer(("0.0.0.0", opcje.port), Obsluga)
    except OSError:
        sys.exit(f"Port {opcje.port} jest zajęty przez grę albo inny program. Inny port: ./start.sh --port 8090")
    blokada = zajmij_stan(opcje)      # noqa: F841 (plik musi zostać otwarty do końca gry)
    Obsluga.gra = gra = Gra(opcje)
    if gra.adres.startswith("127."):
        print("UWAGA: laptop nie jest w żadnej sieci, więc telefony się nie połączą. Włącz Wi-Fi i uruchom grę ponownie.")
    threading.Thread(target=gra.zegar, daemon=True).start()
    threading.Thread(target=gra.szukaj_audio, daemon=True).start()
    if opcje.boty:
        threading.Thread(target=boty.Boty(gra.silnik, opcje.boty).petla, args=(gra.blokada,), daemon=True).start()
        print(f"Boty:       same zaczną po {boty.START_PO} s. Jeśli dołączysz telefonem, dostaniesz pilota i start należy do Ciebie.")
    print(f"Telefony:   http://{gra.adres}/\nTelewizor:  http://localhost:{opcje.port}/tv\nKoniec:     Ctrl+C", flush=True)
    try:
        serwer.serve_forever()
    except KeyboardInterrupt:
        with gra.blokada:
            gra.zapisz_gre()
        print("\nDo zobaczenia!")


if __name__ == "__main__":
    main()
