#!/usr/bin/env python3
"""Kodowanie i sprawdzanie pytań.

  pytania.py pakuj KATALOG   zbiera pliki *.json z katalogu do pytania.dat
  pytania.py rozpakuj PLIK   zapisuje czytelny JSON (uwaga: spoilery!)
  pytania.py sprawdz         kontrola kompletności, bez pokazywania treści
  pytania.py sprawdz --audio dodatkowo sprawdza, czy każdy utwór ma działający fragment
"""
import base64
import hashlib
import json
import pathlib
import ssl
import sys
import urllib.request
import zipfile
import zlib

KATALOG = pathlib.Path(__file__).resolve().parent.parent
PLIK = KATALOG / "pytania.dat"
ZDJECIA = KATALOG / "zdjecia.dat"      # zip z obrazkami pod nic niemówiącymi nazwami
sys.path.insert(0, str(KATALOG))
POLA = {
    "abcd": ["tresc", "opcje", "pkt"], "pf": ["tresc", "poprawna", "pkt"], "tekst": ["tresc", "odpowiedz", "pkt"],
    "liczba": ["tresc", "odpowiedz", "pkt"], "kolejnosc": ["tresc", "elementy", "pkt", "od", "do"],
    "wskazowki": ["tresc", "wskazowki", "odpowiedz"], "audio": ["utwor", "tytul", "wykonawca"],
}


def zakoduj(dane):
    surowe = json.dumps(dane, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.b64encode(zlib.compress(surowe, 9)) + b"\n"


def odkoduj(plik):
    plik = pathlib.Path(plik)
    if plik.suffix == ".json":
        return json.loads(plik.read_text("utf-8"))
    return json.loads(zlib.decompress(base64.b64decode(plik.read_bytes())))


def wczytaj_katalog(katalog):
    dane = {"kategorie": [], "final": [], "dogrywka": [], "szybkie": []}
    for plik in sorted(pathlib.Path(katalog).glob("*.json")):
        for klucz, lista in json.loads(plik.read_text("utf-8")).items():
            dane[klucz].extend(lista)
    dane["kategorie"].sort(key=lambda k: k.get("lp", 99))
    return dane


def wersja(plik):
    return hashlib.sha256(pathlib.Path(plik).read_bytes()).hexdigest()[:16]


def wczytaj_zdjecia():
    if not ZDJECIA.exists():
        return {}
    with zipfile.ZipFile(ZDJECIA) as z:
        return {n: z.read(n) for n in z.namelist()}


def typ_obrazka(b):
    return "image/png" if b[:4] == b"\x89PNG" else "image/webp" if b[8:12] == b"WEBP" else "image/jpeg"


def certyfikaty():
    """Python z python.org na Macu nie ma własnych certyfikatów i bez tego nie połączy się z iTunes."""
    kontekst, systemowe = ssl.create_default_context(), pathlib.Path("/etc/ssl/cert.pem")
    if not kontekst.cert_store_stats()["x509_ca"] and systemowe.exists():
        kontekst.load_verify_locations(systemowe)
    return kontekst


def linki_audio(numery, kraj="PL"):
    """{numer utworu: (link do fragmentu, wykonawca, tytuł)} z publicznego katalogu iTunes."""
    wynik, numery = {}, [str(n) for n in numery]
    for i in range(0, len(numery), 50):
        adres = f"https://itunes.apple.com/lookup?country={kraj}&entity=song&id={','.join(numery[i:i + 50])}"
        with urllib.request.urlopen(adres, timeout=15, context=certyfikaty()) as odp:
            for r in json.load(odp)["results"]:
                if r.get("previewUrl", "").startswith("https://"):
                    wynik[str(r["trackId"])] = (r["previewUrl"], r["artistName"], r["trackName"])
    return wynik


def numery_utworow(dane):
    return list(dict.fromkeys(str(p["utwor"]) for k in dane["kategorie"] for p in k["pytania"] if p["typ"] == "audio"))


def problemy(dane):
    from silnik import PYTAN_W_RUNDZIE, na_liczbe, normalizuj, pasuje
    zle, tresci, numery = [], {}, {}
    zdjecia = wczytaj_zdjecia()
    idy = [k["id"] for k in dane["kategorie"]]
    if len(idy) != len(set(idy)):
        zle.append("powtórzone id kategorii")
    grupy = [(k["id"], k["pytania"]) for k in dane["kategorie"]]
    for kid, pytania in grupy:
        if len(pytania) < PYTAN_W_RUNDZIE:
            zle.append(f"{kid}: tylko {len(pytania)} pytań")
    for i, p in enumerate(dane.get("szybkie", []), 1):      # dziesięć sekund to mało, więc musi być krótko
        if p.get("typ") != "abcd" or len(p.get("tresc", "")) > 80 or max(map(len, p.get("opcje") or [""])) > 26:
            zle.append(f"szybkie nr {i}: za długie albo nie ABCD")
    for kid, pytania in grupy + [("final", dane["final"]), ("dogrywka", dane["dogrywka"]), ("szybkie", dane.get("szybkie", []))]:
        for i, p in enumerate(pytania, 1):
            gdzie, typ = f"{kid} nr {i}", p.get("typ")
            brak = [x for x in POLA.get(typ, ["typ"]) if p.get(x) in (None, "", [])]
            if brak or typ not in POLA:
                zle.append(f"{gdzie}: brakuje {brak or 'poprawnego typu'}")
                continue
            if not p.get("ciekawostka") and kid != "szybkie":
                zle.append(f"{gdzie}: brak ciekawostki")
            if p.get("pkt", 1) not in (1, 2, 3):
                zle.append(f"{gdzie}: dziwna liczba punktów")
            if len(p.get("tresc", "")) > 230 or len(p.get("ciekawostka", "")) > 230:
                zle.append(f"{gdzie}: tekst nie zmieści się na ekranie")
            for pole, fot in (("zdjecie", "fot"), ("zdjecie_po", "fot_po")):
                if p.get(pole) and (p[pole] not in zdjecia or not p.get(fot)):
                    zle.append(f"{gdzie}: brak pliku albo autora zdjęcia")
            if typ in ("tekst", "audio", "wskazowki", "liczba") and kid != "dogrywka":
                bledne = p.get("zle", [])
                if len({str(x).lower() for x in bledne}) != 3 or max(len(str(x)) for x in bledne) > 60:
                    zle.append(f"{gdzie}: brak trzech błędnych odpowiedzi do wersji bez wpisywania")
                elif typ == "liczba" and p["odpowiedz"] in bledne or typ == "audio" and any(
                        normalizuj(p["tytul"]) in normalizuj(x) for x in bledne) or typ in ("tekst", "wskazowki") and any(
                        pasuje(x, [p["odpowiedz"]] + p.get("warianty", []), p.get("bledne", ())) for x in bledne):
                    zle.append(f"{gdzie}: błędna odpowiedź do wyboru też pasuje")
            for pole in ("opcje", "elementy", "wskazowki"):
                if pole in p and (len(p[pole]) != 4 or len(set(p[pole])) != 4):
                    zle.append(f"{gdzie}: {pole} powinny być 4 różne")
            if typ == "liczba" and na_liczbe(p["odpowiedz"]) is None:
                zle.append(f"{gdzie}: odpowiedź nie jest liczbą")
            if typ in ("tekst", "wskazowki"):
                if p.get("bledne") and any(pasuje(b, [p["odpowiedz"]] + p.get("warianty", []), p["bledne"])
                                           for b in p["bledne"]):
                    zle.append(f"{gdzie}: błędna odpowiedź przechodzi")
                if not pasuje(p["odpowiedz"], [p["odpowiedz"]], p.get("bledne", ())):
                    zle.append(f"{gdzie}: poprawna odpowiedź nie przechodzi")
                calosc = normalizuj(p["tresc"] + " " + " ".join(p.get("wskazowki", [])))
                if f" {normalizuj(p['odpowiedz'])} " in f" {calosc} ":
                    zle.append(f"{gdzie}: odpowiedź jest w treści pytania")
            klucz = normalizuj(p.get("tresc", "") + str(p.get("emoji") or "") + str(p.get("utwor", "")) + " ".join(p.get("wskazowki", [])) + str(p.get("zdjecie", "")))
            if p.get("emoji"):
                klucz += p["emoji"]
            if klucz in tresci:
                zle.append(f"{gdzie}: powtórka z {tresci[klucz]}")
            tresci[klucz] = gdzie
            if typ == "audio":
                para = normalizuj(p["tytul"]) + "|" + normalizuj(p["wykonawca"])
                if para in numery:
                    zle.append(f"{gdzie}: ten sam utwór co {numery[para]}")
                numery[para] = gdzie
    return zle


def sprawdz(z_audio):
    dane = odkoduj(PLIK)
    zle = problemy(dane)
    if z_audio:
        numery, kontekst = numery_utworow(dane), certyfikaty()
        linki = linki_audio(numery)
        for kid, nr, p in ((k["id"], i, p) for k in dane["kategorie"] for i, p in enumerate(k["pytania"], 1)):
            if p["typ"] != "audio":
                continue
            if str(p["utwor"]) not in linki:
                zle.append(f"{kid} nr {nr}: brak fragmentu")
                continue
            zadanie = urllib.request.Request(linki[str(p["utwor"])][0], headers={"Range": "bytes=0-2047"})
            try:
                with urllib.request.urlopen(zadanie, timeout=15, context=kontekst) as odp:
                    if odp.status not in (200, 206) or b"ftyp" not in odp.read(2048)[:64]:
                        zle.append(f"{kid} nr {nr}: fragment się nie odtworzy")
            except OSError as blad:
                zle.append(f"{kid} nr {nr}: {blad}")
        print(f"Utwory: {len(numery)}, z fragmentem: {len(linki)}")
    from collections import Counter
    wszystkie = [p for k in dane["kategorie"] for p in k["pytania"]]
    print("Typy:", dict(Counter(p["typ"] for p in wszystkie)), "| ze zdjęciem w pytaniu:",
          sum(bool(p.get("zdjecie")) for p in wszystkie), "| przy odpowiedzi:", sum(bool(p.get("zdjecie_po")) for p in wszystkie))
    print(f"Kategorie: {len(dane['kategorie'])}, pytania: {sum(len(k['pytania']) for k in dane['kategorie'])}, "
          f"finały: {len(dane['final'])}, dogrywki: {len(dane['dogrywka'])}, szybkie: {len(dane.get('szybkie', []))}")
    print("\n".join(zle) or "Wszystko w porządku")
    return not zle


if __name__ == "__main__":
    polecenie = sys.argv[1:]
    if len(polecenie) == 2 and polecenie[0] == "pakuj":
        PLIK.write_bytes(zakoduj(wczytaj_katalog(polecenie[1])))
        sys.exit(not sprawdz(False))
    elif len(polecenie) == 2 and polecenie[0] == "rozpakuj":
        pathlib.Path(polecenie[1]).write_text(json.dumps(odkoduj(PLIK), ensure_ascii=False, indent=1), "utf-8")
    elif polecenie and polecenie[0] == "sprawdz":
        sys.exit(not sprawdz("--audio" in polecenie))
    else:
        sys.exit(__doc__)
