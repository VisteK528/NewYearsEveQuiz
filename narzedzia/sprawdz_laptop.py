#!/usr/bin/env python3
"""Sprawdza, czy na tym laptopie wszystko zadziała. Uruchamiaj przez ./start.sh --sprawdz. Nie pokazuje pytań."""
import pathlib
import shutil
import subprocess
import sys

KATALOG = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KATALOG), str(KATALOG / "narzedzia")]
MAC = sys.platform == "darwin"
bledy = 0


def wynik(dobrze, co, rada=""):
    global bledy
    bledy += not dobrze
    print(("✓ " if dobrze else "✗ ") + co + ("" if dobrze or not rada else f"\n    {rada}"), flush=True)


def polecenie(*args):
    try:
        w = subprocess.run(args, capture_output=True, text=True, timeout=300, cwd=KATALOG)
        return w.returncode == 0, w.stdout + w.stderr
    except (OSError, subprocess.SubprocessError) as blad:
        return False, str(blad)


def main():
    import serwer
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"Python {sys.version.split()[0]}, {sys.platform}")
    chrome = polecenie("open", "-Ra", "Google Chrome")[0] if MAC else bool(shutil.which("google-chrome"))
    wynik(chrome, "Chrome jest zainstalowany", "Zainstaluj Chrome. Bez niego ekran TV otworzy się w zwykłej przeglądarce i trzeba w nim kliknąć, żeby włączyć dźwięk.")
    wynik(not MAC or bool(shutil.which("caffeinate")), "Laptop nie zaśnie w trakcie gry")
    adres = serwer.adres_w_sieci()
    wynik(not adres.startswith("127."), f"Adres dla telefonów: http://{adres}:{port}/", "Laptop nie jest w żadnej sieci. Włącz Wi-Fi.")
    try:
        serwer.Serwer(("0.0.0.0", port), serwer.Obsluga).server_close()
        wynik(True, f"Port {port} jest wolny")
    except OSError:
        wynik(False, f"Port {port} jest zajęty", "Jeśli gra już działa, to w porządku. Jeśli nie: ./start.sh --port 8090")
    if MAC:
        zapora = polecenie("/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate")[1]
        if "enabled" in zapora.lower():
            print("! Zapora macOS jest włączona. Gdy zapyta o połączenia przychodzące dla Pythona, wybierz „Zezwól”.")
    wynik(bool(serwer.wczytaj_zadania()), "Wyzwania z koła się wczytują")
    zestaw = [sys.executable, "narzedzia/pytania.py", "sprawdz"]
    dobrze, tekst = polecenie(*zestaw)
    wynik(dobrze, "Pytania i zdjęcia są kompletne", tekst.strip())
    dobrze, tekst = polecenie(*zestaw, "--audio")
    wynik(dobrze, "Muzyka się wczytuje", "Potrzebny jest internet. Bez niego gra działa, ale bez kategorii muzycznych.\n    " + (tekst.strip().splitlines() or [""])[-1])
    dobrze, tekst = polecenie(sys.executable, "-m", "unittest", "discover", "-s", "testy")
    wynik(dobrze, "Testy gry przechodzą", tekst.strip())
    print("\nWszystko gotowe. Teraz próba z telewizorem: ./start.sh --proba" if not bledy else f"\nDo poprawienia: {bledy}")
    return bledy


if __name__ == "__main__":
    sys.exit(bool(main()))
