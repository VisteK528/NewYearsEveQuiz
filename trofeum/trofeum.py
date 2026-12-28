# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=2,<3", "manifold3d==4.0.0", "scikit-image>=0.24,<1", "fonttools>=4.50,<5", "brotli>=1.1,<2"]
# ///
"""Puchar dla zwycięzców pubquizu: kufel, którego uchem jest znak zapytania.

    uv run trofeum/trofeum.py                 zapisuje trofeum/trofeum.stl
    uv run trofeum/trofeum.py --czesci KATALOG  dodatkowo każdy kolor w osobnym pliku

trofeum_P2S.3mf to gotowy projekt Bambu Studio (P2S + AMS). Powstał z tych samych części,
ale skrypt go nie odświeża: po zmianie napisu trzeba go złożyć od nowa z plików z --czesci.

Wymiary w milimetrach. Ucho wychodzi w stronę +x, przód patrzy w stronę -y.

Druk: bez podpór, warstwa 0,2 mm, 3 obrysy, 10% wypełnienia. Napis i cyfrę zmienia się
w stałych NAPIS i CYFRA poniżej.
"""
import argparse
import math
import struct
from pathlib import Path

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from manifold3d import CrossSection, Manifold, Mesh, OpType
from skimage.measure import marching_cubes

TU = Path(__file__).resolve().parent
FONT = TU.parent / "static" / "fonty" / "alfa.woff2"

NAPIS = ["SYLWESTROWY", "PUBQUIZ 2026"]
CYFRA = "1"

COKOL_Z = 36.0          # wysokość cokołu
COKOL_X = 13.0          # przesunięcie cokołu, żeby kufel z uchem stał pośrodku
R = 34.0                # promień kufla
KUFEL_H = 86.0          # wysokość kufla bez piany
RANT_Z = COKOL_Z + KUFEL_H
WGLEBIENIE = 1.8        # głębokość paneli w ściance
SEG = 256


# ---------- litery ----------
class Obrys(BasePen):
    def __init__(self, glify):
        super().__init__(glify)
        self.kontury = []

    def _moveTo(self, p): self.kontury.append([p])
    def _lineTo(self, p): self.kontury[-1].append(p)

    def _curveToOne(self, a, b, c):
        p = self._getCurrentPoint()
        for t in np.linspace(0, 1, 13)[1:]:
            u = 1 - t
            self.kontury[-1].append(tuple(
                u**3 * p[i] + 3 * u*u*t * a[i] + 3 * u*t*t * b[i] + t**3 * c[i] for i in (0, 1)))


def tekst(napis, wysokosc=None, szerokosc=None, odstep=0.03):
    """Napis wyśrodkowany w (0, 0), dopasowany do wysokości albo szerokości."""
    font = TTFont(FONT)
    glify, mapa, em = font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm
    kontury, x = [], 0.0
    for znak in napis:
        g = glify[mapa[ord(znak)]]
        pen = Obrys(glify)
        g.draw(pen)
        kontury += [[(px + x, py) for px, py in k] for k in pen.kontury]
        x += g.width + odstep * em
    cs = CrossSection.non_zero(kontury)
    x0, y0, x1, y1 = cs.bounds()
    s = wysokosc / (y1 - y0) if wysokosc else szerokosc / (x1 - x0)
    return cs.translate((-(x0 + x1) / 2, -(y0 + y1) / 2)).scale((s, s))


def na_przod(cs, glebokosc):
    """Płaski kształt (x, y) stawia pionowo: x zostaje, y idzie w górę, grubość w stronę -y."""
    return Manifold.extrude(cs, glebokosc).rotate((90, 0, 0))


def relief(cs, wys, skos=1.0, baza=0.5):
    """Wypukły kształt na płaszczyźnie z=0. Spód każdej kreski schodzi skosem do tła,
    żeby na stojącym wydruku nie było poziomych półek."""
    prosty = Manifold.extrude(cs, wys + baza).translate((0, 0, -baza))
    # y' = y - skos * (wys - z)
    pochyly = prosty.transform(np.array([[1, 0, 0, 0], [0, 1, skos, -skos * wys], [0, 0, 1, 0]], float))
    return prosty + pochyly


def wneka(cs, gleb, skos=1.0, zapas=4.0):
    """Narzędzie do wycięcia wgłębienia; góra wnęki jest skośna z tego samego powodu."""
    prosty = Manifold.extrude(cs, gleb + zapas).translate((0, 0, -gleb))
    # im głębiej, tym niżej: y' = y + skos * z, a nad powierzchnią bez zmian
    pochyly = prosty.transform(np.array([[1, 0, 0, 0], [0, 1, skos, 0], [0, 0, 1, 0]], float))
    return prosty ^ pochyly


def nawin(m, promien, kat, z):
    """Nawija płaski relief (x wzdłuż obwodu, y w górę, z na zewnątrz) na walec."""
    def f(v):
        a = math.radians(kat) + v[:, 0] / promien
        q = promien + v[:, 2]
        return np.column_stack([q * np.cos(a), q * np.sin(a), v[:, 1] + z])
    return m.refine_to_length(1.2).warp_batch(f)


# ---------- cokół ----------
def plyta(w, d, r, z0, z1, faza_dol=0.0, faza_gora=0.0):
    """Prostopadłościan z zaokrąglonymi narożami i fazami 45 stopni."""
    pts = []
    for z, f in ((z0, faza_dol), (z0 + faza_dol, 0), (z1 - faza_gora, 0), (z1, faza_gora)):
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for a in np.radians(np.linspace(a0, a0 + 90, 17)):
                pts.append((sx * (w / 2 - r) + (r - f) * math.cos(a),
                            sy * (d / 2 - r) + (r - f) * math.sin(a), z))
    return Manifold.hull_points(np.array(pts))


def cokol():
    w, d = 112.0, 72.0
    m = (plyta(w + 8, d + 8, 7, 0, 7.5, 0.6, 1.5)
         + plyta(w, d, 5, 7, 32)
         + plyta(w + 4, d + 4, 7, 29.5, COKOL_Z, 2.0, 1.5))
    gora = tekst(NAPIS[0], szerokosc=98)
    dol = tekst(NAPIS[1], szerokosc=98)
    hg, hd = (c.bounds()[3] - c.bounds()[1] for c in (gora, dol))
    napis = Manifold()
    pole0, pole1 = 7.5, 29.5
    luz = (pole1 - pole0 - hg - hd) / 3
    assert luz > 1, f"napis za wysoki, luz {luz:.1f}"
    for cs, z in ((dol, pole0 + luz + hd / 2), (gora, pole1 - luz - hg / 2)):
        napis += relief(cs, 1.3, skos=0.85, baza=0.8).rotate((90, 0, 0)).translate((0, -d / 2, z))
    # z tyłu gładkie pole na imiona zwycięzców (marker albo naklejka)
    m -= plyta(92, 2.0, 0.4, 11, 26).translate((0, d / 2 + 0.4, 0))
    return m.translate((COKOL_X, 0, 0)), napis.translate((COKOL_X, 0, 0))


# ---------- kufel ----------
def luk(w, h):
    """Panel z półkolistą górą, dół w y=0."""
    a = np.radians(np.linspace(0, 180, 49))
    r = w / 2
    f = 2.0
    pts = [(-r + f, 0), (r - f, 0), (r, f)] + [(r * math.cos(t), h - r + r * math.sin(t)) for t in a] + [(-r, f)]
    return CrossSection.non_zero([pts])


def korpus():
    z = COKOL_Z
    profil = [(0, z - 1), (R + 2, z - 1), (R + 2, z + 4), (R, z + 6.5), (R, RANT_Z - 7),
              (R + 1.5, RANT_Z - 5.5), (R + 1.5, RANT_Z), (0, RANT_Z)]
    m = Manifold.revolve(CrossSection.non_zero([profil]), SEG)
    dno, wys = z + 11, 62.0
    for k in range(12):
        kat = 15 + 30 * k
        if kat not in (255, 285):               # dwa przednie zastępuje szeroki panel z cyfrą
            m -= nawin(wneka(luk(12.6, wys), WGLEBIENIE), R, kat, dno)
    m -= nawin(wneka(luk(31.5, wys), WGLEBIENIE), R, 270, dno)
    cyfra = tekst(CYFRA, wysokosc=36)
    return m, nawin(relief(cyfra, WGLEBIENIE + 0.6, baza=0.8), R - WGLEBIENIE, 270, dno + 27)


# ---------- ucho: znak zapytania ----------
UCHO_W, UCHO_T = 9.0, 12.0      # szerokość kreski i grubość
UCHO_C = (R + 12.0, COKOL_Z + 65.0)
UCHO_R = 14.5
NOZKA_Z = COKOL_Z + 18.0        # dolny koniec nóżki przy ściance


def ucho():
    cx, cz = UCHO_C
    # haczyk wychodzi ze ścianki pod kątem 50 stopni, a potem łuk idzie górą na zewnątrz
    a0 = math.radians(140)
    start = (cx + UCHO_R * math.cos(a0), cz + UCHO_R * math.sin(a0))
    wejscie = (start[0] - 14 * math.sin(a0), start[1] + 14 * math.cos(a0))
    luk_ = [(cx + UCHO_R * math.cos(a), cz + UCHO_R * math.sin(a))
            for a in np.radians(np.linspace(140, -45, 56))]
    # ukośnie z powrotem do ścianki (45 stopni, więc bez podpór), potem łagodnie w pionową nóżkę
    xs = R + 3.4
    px, pz = luk_[-1]
    zakret = 7.0
    t = zakret * math.tan(math.radians(22.5))
    ox, oz = xs + zakret, pz - (px - xs) - t
    skret = [(ox + zakret * math.cos(a), oz + zakret * math.sin(a))
             for a in np.radians(np.linspace(135, 180, 16))]
    sciezka = np.array([wejscie] + luk_ + skret + [(xs, NOZKA_Z - 1)])

    # przekrój: prostokąt o mocno zaokrąglonych rogach
    f = 2.6
    przekroj = np.array([(sx * (UCHO_W / 2 - f) + f * math.cos(a), sy * (UCHO_T / 2 - f) + f * math.sin(a))
                         for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270))
                         for a in np.radians(np.linspace(a0, a0 + 90, 7))])
    stacje = []
    for i, (x, z) in enumerate(sciezka):
        d = sciezka[min(i + 1, len(sciezka) - 1)] - sciezka[max(i - 1, 0)]
        d /= np.hypot(*d)
        stacje.append(np.array([(x + u * -d[1], v, z + u * d[0]) for u, v in przekroj]))
    m = Manifold()
    for a, b in zip(stacje, stacje[1:]):
        m += Manifold.hull_points(np.vstack([a, b]))

    # koniec nóżki ścięty pod 45 stopni
    b = 9.0
    klin = CrossSection.non_zero([[(R - 2, NOZKA_Z - 2), (R + b, NOZKA_Z + b), (R + b, NOZKA_Z - 6), (R - 2, NOZKA_Z - 6)]])
    m -= na_przod(klin, 40).translate((0, 20, 0))

    # cienki "daszek" pod szczytem łuku skraca odcinek drukowany w powietrzu do kilku milimetrów
    ri = UCHO_R - UCHO_W / 2
    szczyt, spad = cz + 1.2 * ri, math.tan(math.radians(42))
    dach = CrossSection.non_zero([[(cx - 20, szczyt - 20 * spad), (cx, szczyt), (cx + 20, szczyt - 20 * spad),
                                   (cx + 20, cz + 40), (cx - 20, cz + 40)]])
    petla = CrossSection.non_zero([[wejscie] + luk_])
    g = UCHO_T - 2.6
    m += na_przod(dach ^ petla, g).translate((0, g / 2, 0))

    kropka_r = 7.0
    kropka = Manifold.sphere(kropka_r, 128).translate((R + 5.8, 0, COKOL_Z + kropka_r * 0.72))
    return m, kropka.trim_by_plane((0, 0, 1), COKOL_Z - 0.5)


# ---------- piana ----------
def piana(krok=0.45):
    los = np.random.default_rng(2026)
    kule = []
    for i in range(13):                         # wieniec przelewający się przez rant
        a = 2 * math.pi * (i + los.uniform(-.18, .18)) / 13
        r = los.uniform(7.5, 10.0)
        kule.append((29.5 * math.cos(a), 29.5 * math.sin(a), RANT_Z + 0.62 * r, r))
    for i in range(8):
        a = 2 * math.pi * (i + .5 + los.uniform(-.2, .2)) / 8
        r = los.uniform(8.5, 11.5)
        kule.append((17 * math.cos(a), 17 * math.sin(a), RANT_Z + los.uniform(9.5, 12.5), r))
    kule += [(-3, 2, RANT_Z + 14, 12.0), (7, -5, RANT_Z + 14.5, 9.0)]

    osx = np.arange(-46, 46 + krok, krok)
    osz = np.arange(RANT_Z - 2, RANT_Z + 32, krok)
    X, Y, Z = np.meshgrid(osx, osx, osz, indexing="ij")
    promien = np.hypot(X, Y)
    k = 1.1                                     # miękkość połączeń bąbli
    suma = np.exp(-np.maximum(promien - 28, np.maximum(Z - RANT_Z - 12, RANT_Z - 5 - Z)) / k)
    for x, y, z, r in kule:
        suma += np.exp(-np.clip(np.sqrt((X - x)**2 + (Y - y)**2 + (Z - z)**2) - r, -40, 60) / k)
    pole = -k * np.log(suma)
    # od rantu piana rozchodzi się najwyżej pod kątem 45 stopni: drukuje się bez podpór
    pole = np.maximum(pole, (promien - (R + 1.2) - (Z - RANT_Z)) / math.sqrt(2))
    pole = np.maximum(pole, RANT_Z - 0.6 - Z)
    w, t, _, _ = marching_cubes(pole, 0.0, spacing=(krok,) * 3)
    w += (osx[0], osx[0], osz[0])
    m = Manifold(Mesh(w.astype(np.float32), t[:, ::-1].astype(np.uint32)))
    if m.volume() < 0 or m.is_empty():
        m = Manifold(Mesh(w.astype(np.float32), t.astype(np.uint32)))
    return m.simplify(0.02)


# ---------- zapis ----------
def zapisz_stl(m, sciezka):
    s = m.to_mesh()
    v = np.asarray(s.vert_properties)[:, :3].astype("<f4")
    tr = v[np.asarray(s.tri_verts)]
    n = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rek = np.zeros(len(tr), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rek["n"], rek["v"] = n, tr
    Path(sciezka).write_bytes(b"trofeum".ljust(80) + struct.pack("<I", len(tr)) + rek.tobytes())


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--czesci", type=Path, help="katalog na osobne pliki dla każdego koloru")
    a = p.parse_args()

    znak, kropka = ucho()
    c, napis = cokol()
    k, cyfra = korpus()
    # części stykają się, ale nie nachodzą na siebie, więc każda może mieć swój kolor
    c -= napis
    k = k + znak + kropka - c - cyfra
    f = piana() - k - cyfra
    czesci = {"cokol": c, "napis": napis, "kufel": k, "cyfra": cyfra, "piana": f}
    calosc = Manifold.batch_boolean(list(czesci.values()), OpType.Add).simplify(0.005)
    kawalki = calosc.decompose()
    x0, y0, z0, x1, y1, z1 = calosc.bounding_box()
    assert len(kawalki) == 1, f"model rozpada się na {len(kawalki)} części"
    assert abs(z0) < 1e-6
    srodek = (-(x0 + x1) / 2, -(y0 + y1) / 2, 0)
    calosc = calosc.translate(srodek)
    zapisz_stl(calosc, TU / "trofeum.stl")
    print(f"trofeum.stl: {x1 - x0:.1f} x {y1 - y0:.1f} x {z1:.1f} mm, "
          f"{calosc.volume() / 1000:.0f} cm3, {calosc.num_tri()} trójkątów")
    print(f"zmiana koloru: kufel od z = {COKOL_Z:g} mm, piana od z = {RANT_Z:g} mm")
    if a.czesci:
        a.czesci.mkdir(parents=True, exist_ok=True)
        for nazwa, m in czesci.items():
            zapisz_stl(m.translate(srodek).simplify(0.005), a.czesci / f"{nazwa}.stl")


if __name__ == "__main__":
    main()
