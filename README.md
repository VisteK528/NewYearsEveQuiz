# Sylwestrowy pubquiz

Pytania na telewizorze, odpowiedzi z telefonów, punkty liczą się same.
Do gry potrzebne są laptop podłączony do TV i domowe Wi-Fi. Internet potrzebny jest tylko kategoriom z muzyką. Zdjęcia są zapisane na dysku.

## Przed imprezą: próba bez spoilerów

    ./start.sh --proba

Krótka gra na banalnych pytaniach. Sprawdź:

1. czy telefon otwiera stronę po zeskanowaniu kodu (najlepiej dwa różne telefony),
2. czy w kategorii „Próba: dźwięk” słychać muzykę z telewizora,
3. czy w kategorii „Próba: zdjęcia” widać obrazki na telewizorze i na telefonie.

## Pytania od znajomych

1. Wyślij znajomym link do formularza. Każdy wpisuje 3–5 pytań i odsyła Ci kod w wiadomości.
2. Uruchom `./dodaj-pytania.sh`, wklej wiadomość z kodem i na koniec naciśnij Enter. Zobaczysz tylko, od kogo i ile pytań przyszło.
3. Każde 7 pytań daje jedną kategorię „Pytania od Was”, najwyżej 3 kategorie. Autorzy są wymieszani, a ich imię widać przy pytaniu. Autor nie podpowiada swojej drużynie.

Kod jest tylko zakodowany, nie zaszyfrowany, więc go nie rozkodowuj. Ten sam formularz działa też w domowym Wi-Fi pod adresem gry z końcówką `/dodaj`. Dodaj pytania przed startem gry: po zmianie zestawu zaczyna się nowa gra. Dodane pytania usuniesz, kasując plik `od-was.dat`.

## W sylwestra

    ./start.sh

1. Wszyscy skanują kod, wpisują imię i wybierają drużynę. Wystarczy jeden telefon na drużynę.
2. Pierwsza osoba, która dołączy, dostaje **pilota**: losuje składy, ustawia liczbę rund, startuje, pauzuje, przechodzi dalej i unieważnia pytania. Pilota można przekazać.
3. Na laptopie spacja to pauza, a strzałka w prawo to „dalej”. `Ctrl+C` w terminalu kończy grę.

## Zasady

- 6 rund po 7 pytań, czyli około godziny. Pilot może ustawić 4 lub 8 rund.
- Na początku każdej gry losuje się od nowa plansza: 12 kategorii z całego zestawu (przy 8 rundach 16), po równo z każdej grupy. Pytania od znajomych trafiają na nią zawsze.
- Kategorię wybierają po kolei wszystkie drużyny. Pierwsza jest losowana, a z tych, które jeszcze nie wybierały, następna jest zawsze ta z najmniejszą liczbą punktów.
- **Pytania otwarte** pilot może wyłączyć w poczekalni. Wtedy nic nie trzeba wpisywać: każde takie pytanie, także muzyczne, ma cztery odpowiedzi do wyboru. Wyjątkiem jest dogrywka przy remisie, w której podaje się liczbę. Otwarte pytania od znajomych są w tym trybie pomijane.
- **Joker** podwaja punkty za całą rundę. Każda drużyna ma jednego i zgłasza go przed rundą.
- **Odwołanie**: gdy gra odrzuci wpisaną odpowiedź, drużyna może się odwołać, a reszta głosuje. Remis uznaje odpowiedź.
- **Finał**: drużyny obstawiają własne punkty, zanim zobaczą pytanie. Przy remisie jest dogrywka.
- O 23:55 gra sama zrobi pauzę, ale nie przerwie trwającego pytania.

## Gdy coś pójdzie nie tak

| Problem | Rozwiązanie |
|---|---|
| Telefon nie otwiera strony | Musi być w tym samym Wi-Fi co laptop, nie w sieci dla gości. Wyłącz w telefonie VPN i dane komórkowe. |
| Pod kodem widać zły adres | `./start.sh --adres 192.168.X.Y` |
| Laptop się zawiesił albo zamknięto terminal | `./start.sh` wznowi grę od tego samego pytania. Telefony połączą się same. |
| Chcesz porzucić przerwaną grę | `./start.sh --nowa` |
| Za mało czasu na odpowiedzi | `./start.sh --tempo 1.3` (30% więcej) |
| Na planszy nie ma kategorii 🎤 🎧 🌍 🧢 | Mogły się nie wylosować albo nie było internetu. Pilot widzi w poczekalni, czy muzyka się wczytała. Gra co 20 sekund próbuje ponownie. |
| Okno TV się zamknęło | Uruchom `./start.sh` w drugim terminalu. Gra działa dalej, otworzy się tylko ekran TV. |
| Otwarte są dwa okna TV | Dźwięk gra tylko w jednym. Drugie pokazuje przycisk, którym można go przenieść. |

Gra pamięta, co już było. Najpierw losuje kategorie nierozegrane, a gdy ich zabraknie, dokłada te rozegrane najdawniej, z dopiskiem „już była”. `./start.sh --od-nowa` czyści tę pamięć.

## Dla ciekawskich

- `pytania.dat` i `od-was.dat` zawierają zakodowane pytania, a `zdjecia.dat` zdjęcia. Nie rozpakowuj, jeśli grasz!
- Zdjęcia pochodzą z Wikimedia Commons. Autor i licencja są podane przy odpowiedzi.
- `python3 narzedzia/pytania.py sprawdz --audio` sprawdza komplet pytań i muzykę, nie pokazując treści.
- `python3 -m unittest discover -s testy` uruchamia testy silnika.
