"""Pytania od znajomych: przyjmuje kody z formularza i układa z nich kategorie. Nigdy nie wypisuje treści pytań."""
import base64
import hashlib
import json
import pathlib
import re
import select
import sys

from pytania import KATALOG, odkoduj, zakoduj

PLIK = KATALOG / "od-was.dat"
PRZEDROSTEK = "od-was-"
W_RUNDZIE, NAJWIECEJ = 7, 3           # tyle pytań w kategorii i tyle kategorii naraz na planszy
KOD = re.compile(r"\[PUBQUIZ:([A-Za-z0-9+/=\s]+):\s*(\d+)\s*\]")


def suma(tekst):
    x = 7
    for znak in tekst:
        x = (x * 31 + ord(znak)) % 1000003
    return x


def _tekst(x, ile):
    x = " ".join(str(x or "").split())
    if len(x) > ile:
        raise ValueError("za długi tekst")
    return x


def _pytanie(x, autor):
    tresc, typ = _tekst(x["q"], 200), x["t"]
    p = {"typ": typ, "pkt": 2, "tresc": tresc, "ciekawostka": _tekst(x.get("c"), 200), "autor": autor}
    if typ == "pf":
        p["poprawna"] = x["ok"] is True
    elif typ == "abcd":
        p["opcje"] = [_tekst(o, 70) for o in [x["ok"], *x["zle"]]]
        if len({o.lower() for o in p["opcje"]}) != 4 or not all(p["opcje"]):
            raise ValueError("odpowiedzi muszą być cztery różne")
    elif typ == "tekst":
        p["odpowiedz"], p["warianty"] = _tekst(x["ok"], 70), [_tekst(o, 70) for o in x.get("inne", [])][:12]
        if not p["odpowiedz"]:
            raise ValueError("brak odpowiedzi")
    else:
        raise ValueError("nieznany rodzaj pytania")
    if not tresc:
        raise ValueError("brak treści")
    return p


def odczytaj(tekst):
    """Lista (autor, pytania) ze wszystkich kodów w tekście. ValueError, gdy kod jest uszkodzony."""
    paczki = []
    for b64, kontrola in KOD.findall(tekst):
        b64 = "".join(b64.split())
        if suma(b64) != int(kontrola):
            raise ValueError("kod jest uszkodzony")
        try:
            d = json.loads(base64.b64decode(b64, validate=True))
            autor = _tekst(d["autor"], 24) or "ktoś z Was"
            paczki.append((autor, [_pytanie(x, autor) for x in d["pytania"][:10]]))
        except (KeyError, TypeError, AttributeError) as blad:
            raise ValueError("kod jest uszkodzony") from blad
    return paczki


def skrot(p):
    return hashlib.sha256(" ".join(p["tresc"].lower().split()).encode()).hexdigest()[:6]


def wczytaj():
    return odkoduj(PLIK)["pytania"] if PLIK.exists() else []


def dodaj(paczki):
    """Dopisuje pytania. To samo pytanie wysłane drugi raz zastępuje poprzednie."""
    wszystkie = {skrot(p): p for p in wczytaj()}
    for _, pytania in paczki:
        wszystkie.update({skrot(p): p for p in pytania})
    PLIK.write_bytes(zakoduj({"pytania": list(wszystkie.values())}))
    return len(wszystkie)


def kategorie(pytania, rozegrane=()):
    """Kategorie po 7 pytań, z autorami na przemian. Skróty pytań są w id, więc rozegrane nie wracają."""
    po_skrocie = {skrot(p): p for p in pytania}
    grupy = []
    for kid in rozegrane:
        if kid.startswith(PRZEDROSTEK) and "#" not in kid:      # „#” to pojedyncze pytania, tu liczą się całe kategorie
            skroty = kid[len(PRZEDROSTEK):].split("-")
            if all(x in po_skrocie for x in skroty):
                grupy.append(skroty)
    zuzyte = {x for g in grupy for x in g}
    autorzy = {}
    for x, p in po_skrocie.items():
        if x not in zuzyte:
            autorzy.setdefault(p["autor"].lower(), []).append(x)
    kolejka = []
    while any(autorzy.values()):
        kolejka += [lista.pop(0) for lista in autorzy.values() if lista]
    ile = min(max(0, NAJWIECEJ - len(grupy)), len(kolejka) // W_RUNDZIE)
    grupy += [kolejka[i::ile][:W_RUNDZIE] for i in range(ile)]
    return [{"id": PRZEDROSTEK + "-".join(g), "nazwa": "Pytania od Was" + (f" {nr}" if len(grupy) > 1 else ""), "ikona": "💌",
             "grupa": "Od Was", "opis": "Autor pytania siedzi cicho i nie podpowiada",
             "pytania": [po_skrocie[x] for x in g]} for nr, g in enumerate(grupy, 1)]


def ile_pytan(n):
    return f"{n} " + ("pytanie" if n == 1 else "pytania" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "pytań")


def stan():
    pytania = wczytaj()
    n, autorzy = len(pytania), {}
    for p in pytania:
        autorzy[p["autor"]] = autorzy.get(p["autor"], 0) + 1
    if autorzy:
        print("Od kogo:", ", ".join(f"{a} ({i})" for a, i in autorzy.items()))
    pelne = min(NAJWIECEJ, n // W_RUNDZIE)
    print(f"Razem: {ile_pytan(n)}. Kategorii „Pytania od Was” w grze: {pelne}.", end=" ")
    print("Więcej się nie zmieści." if pelne == NAJWIECEJ else f"Do następnej brakuje: {W_RUNDZIE - n % W_RUNDZIE}.")


def przyjmij(tekst):
    try:
        paczki = odczytaj(tekst)
    except ValueError as blad:
        print(f"✗ Nie dodano: {blad}. Poproś o wysłanie kodu jeszcze raz.")
        return False
    if paczki:
        dodaj(paczki)
    for autor, pytania in paczki:
        print(f"✓ {autor}: {ile_pytan(len(pytania))}")
    return bool(paczki)


def z_terminala():
    """Czyta wklejony tekst bez wyświetlania. Zwykły tryb terminala ucina linie po 4096 znakach, a kody bywają dłuższe."""
    import os
    import termios
    print("Wklej wiadomość z kodem (nic się nie wyświetli). Możesz wklejać kolejne.\nGdy skończysz, naciśnij Enter.")
    fd = sys.stdin.fileno()
    przedtem = termios.tcgetattr(fd)
    tryb = termios.tcgetattr(fd)
    tryb[3] &= ~(termios.ICANON | termios.ECHO)
    termios.tcsetattr(fd, termios.TCSADRAIN, tryb)
    bufor = b""
    try:
        while True:
            if not select.select([fd], [], [], 0.6 if bufor else None)[0]:       # cisza: wklejanie skończone
                tekst, bufor = bufor.decode("utf-8", "replace"), b""
                if not tekst.strip():
                    return
                if not KOD.search(tekst):
                    print("✗ Kod jest ucięty. Skopiuj całą wiadomość." if "[PUBQUIZ" in tekst else "✗ Nie widzę tu kodu.")
                else:
                    przyjmij(tekst)
                continue
            porcja = os.read(fd, 65536)
            if not porcja or porcja == b"\x04":
                return
            bufor += porcja
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, przedtem)


if __name__ == "__main__":
    try:
        if sys.argv[1:]:
            for plik in sys.argv[1:]:
                if not przyjmij(pathlib.Path(plik).read_text("utf-8")):
                    print(f"  (plik {plik})")
        elif sys.stdin.isatty():
            z_terminala()
        elif not przyjmij(sys.stdin.read()):
            print("Nie widzę tu żadnego kodu.")
    except KeyboardInterrupt:
        print()
    stan()
