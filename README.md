# Sylwestrowy pubquiz

Pytania na telewizorze, odpowiedzi z telefonów, punkty liczą się same. Domyślnie każdy gra sam. W poczekalni można przełączyć grę na drużyny.
Do gry potrzebne są laptop podłączony do TV i domowe Wi-Fi. Internet potrzebny jest tylko kategoriom z muzyką. Zdjęcia są zapisane na dysku.

## Na MacBooku

Zrób to dzień wcześniej, bo pierwszy krok potrafi trwać kilkanaście minut.

1. W Terminalu wpisz `xcode-select --install`. To instaluje Gita i Pythona. Zainstaluj też Chrome.
2. Pobierz grę. Repozytorium jest prywatne, więc najprościej przez GitHub Desktop: zaloguj się, wybierz „Clone repository”, a potem „Repository → Open in Terminal”.
3. `./start.sh --sprawdz` sprawdza laptop, pytania i muzykę, nie pokazując treści.
4. Podłącz telewizor i zagraj próbę (niżej).

W dniu gry:

- Podłącz ładowarkę i nie zamykaj klapy. MacBook Air potrzebuje przejściówki z USB-C na HDMI.
- W Ustawieniach systemowych → Dźwięk → Wyjście wybierz telewizor.
- Jeśli macOS zapyta o połączenia przychodzące dla Pythona, wybierz „Zezwól”.
- Jeśli ekran TV nie otworzy się na całym ekranie, naciśnij Ctrl+Cmd+F.

## Przed imprezą: próba bez spoilerów

    ./start.sh --proba

Krótka gra na banalnych pytaniach. Sprawdź:

1. czy telefon otwiera stronę po zeskanowaniu kodu (najlepiej dwa różne telefony),
2. czy w kategorii „Próba: dźwięk” słychać muzykę z telewizora,
3. czy w kategorii „Próba: zdjęcia” widać obrazki na telewizorze i na telefonie.

### Pokaz z botami

    ./start.sh --boty

Siedem botów rozgrywa całą grę, wybierając losowo, a Ty tylko patrzysz na ekran TV. Pytania są próbne, więc nic się nie zdradza, a zapisana gra i pamięć rozegranych pytań zostają nietknięte. Rundy są krótsze niż w prawdziwej grze.

- Strzałka w prawo przeskakuje dalej, spacja to pauza, `Ctrl+C` w terminalu kończy.
- `./start.sh --boty 6` zostawia miejsce dla Ciebie: dołącz telefonem w poczekalni, dostaniesz pilota i wystartujesz grę.

## Pytania od znajomych

1. Wyślij znajomym link do formularza. Każdy wpisuje 3–5 pytań i odsyła Ci kod w wiadomości.
2. Uruchom `./dodaj-pytania.sh`, wklej wiadomość z kodem i na koniec naciśnij Enter. Zobaczysz tylko, od kogo i ile pytań przyszło.
3. Każde 7 pytań daje jedną kategorię „Pytania od Was”, najwyżej 3 kategorie. Autorzy są wymieszani, a ich imię widać przy pytaniu. Autor nie podpowiada swojej drużynie. W grze solo autor zna odpowiedź na własne pytanie, więc lepiej grać wtedy bez tych kategorii.

Kod jest tylko zakodowany, nie zaszyfrowany, więc go nie rozkodowuj. Ten sam formularz działa też w domowym Wi-Fi pod adresem gry z końcówką `/dodaj`. Dodaj pytania przed startem gry: po zmianie zestawu zaczyna się nowa gra. Dodane pytania usuniesz, kasując plik `od-was.dat`.

## W sylwestra

    ./start.sh

1. Wszyscy skanują kod i wpisują imię. Każdy gra na swoim telefonie, najwyżej 8 osób. Warto na ten wieczór wydłużyć w telefonie czas do blokady ekranu.
2. Pierwsza osoba, która dołączy, dostaje **pilota**: ustawia liczbę rund, przełącza grę solo i drużynową, włącza lub wyłącza szybką instrukcję, startuje, pauzuje, przechodzi dalej i unieważnia pytania. Pilota można przekazać.
3. Na laptopie spacja to pauza, a strzałka w prawo to „dalej”. `Ctrl+C` w terminalu kończy grę.

**Szybka instrukcja** to najwyżej cztery plansze z zasadami na telewizorze, zaraz po „Zaczynamy”. Trwa niecałą minutę. Pilot może przejść do następnej planszy albo pominąć całość, a w poczekalni wyłączyć ją zupełnie. Przy „Zagrajmy jeszcze raz” jest od razu wyłączona.

**Gra w drużynach**: pilot wybiera w poczekalni „Drużyny”. Każdy wskazuje wtedy swoją drużynę albo pilot losuje składy. Wystarczy jeden telefon na drużynę.

## Zasady

W grze solo „drużyna” to po prostu jedna osoba.

- Solo gra się 7 rund, w drużynach 6, po 7 pytań każda. To około godziny. Pilot może ustawić 4, 6, 7 lub 8 rund. Przy siedmiu osobach i siedmiu rundach każdy raz wybiera kategorię. Koło, sabotaż i końcówka dokładają kilka minut.
- Na początku każdej gry losuje się od nowa plansza: 20 kategorii z całego zestawu, po równo z każdej grupy. Pytania od znajomych trafiają na nią zawsze.
- Kategorię wybierają po kolei wszystkie drużyny. Pierwsza jest losowana, a z tych, które jeszcze nie wybierały, następna jest zawsze ta z najmniejszą liczbą punktów.
- **Pytania otwarte** pilot może wyłączyć w poczekalni. Wtedy nic nie trzeba wpisywać: każde takie pytanie, także muzyczne, ma cztery odpowiedzi do wyboru. Wyjątkiem jest dogrywka przy remisie, w której podaje się liczbę. Otwarte pytania od znajomych są w tym trybie pomijane.
- **Joker** podwaja punkty za całą rundę. Każda drużyna ma jednego i zgłasza go przed rundą.
- **Odwołanie**: gdy gra odrzuci wpisaną odpowiedź, drużyna może się odwołać, a reszta głosuje. Remis uznaje odpowiedź.
- Wynik drużyny nigdy nie spada poniżej zera.
- **Końcówka** ma dwie części: odliczanie i finał.
- **Finał**: drużyny obstawiają własne punkty, zanim zobaczą pytanie. Przy remisie jest dogrywka na liczbę: wygrywa najbliższa odpowiedź, a z równie bliskich szybsza.
- O 23:55 gra sama zrobi pauzę, ale nie przerwie trwającego pytania.

### Koło fortuny

Co drugą rundę (przed 2., 4., 6. i 8.) kręci ostatnia drużyna, a przy remisie losowa. W sześciu rundach zawsze wypadną jedno utrudnienie, jedno wyzwanie i jedna nagroda.

- **Utrudnienie** działa przez całą rundę: podwójne punkty, punkt za najszybszą dobrą odpowiedź, pół czasu, punkt kary za pudło, podwójne punkty dla ostatnich albo łup (kto sam wygra rundę, zabiera do 3 punktów najmocniejszemu rywalowi).
- **Wyzwanie** dostaje losowa osoba, a reszta ocenia na telefonach. Zaliczone daje drużynie 2 punkty, remis zalicza. Można odpuścić i nic się nie traci. Łyk jest zawsze dobrowolny i czegokolwiek.
- **Nagroda** jest dla tych, którzy kręcą: 3 punkty, kradzież do 3 punktów, nowy joker, dodatkowa karta albo nic.
- Mnożniki się dodają: joker przy podwójnej stawce to ×3.

Wyzwania są w pliku `zadania.json`. Dopisz tam własne: każde w cudzysłowie, po każdym poza ostatnim przecinek. Zmiany działają po ponownym uruchomieniu gry i nie kasują trwającej rozgrywki.

### Karty sabotażu

Każda drużyna ma po jednej. Gra się je przed rundą albo gdy na ekranie jest odpowiedź, a działają na następne pytanie. Rywale dowiadują się dopiero wtedy.

- ❄️ **Mróz**: rywale nie mogą odpowiadać przez pierwszą połowę czasu.
- 🌀 **Zamęt**: odpowiedzi skaczą po ekranie, a przy pisaniu nie widać liter.
- 🧤 **Kieszonkowiec**: punkty rywali za to pytanie trafiają do Was.

Na jedno pytanie drużyna gra jedną kartę i nikogo nie da się trafić dwa razy z rzędu. W końcówce i dogrywce kart nie ma.

### Odliczanie

Po ostatniej rundzie, przed finałem, jest dziesięć szybkich pytań od 10 do 1, na każde 10 sekund. Dobra odpowiedź daje punkt, a w trzech ostatnich dwa.

Pilot może w poczekalni wyłączyć koło, sabotaż i odliczanie. Wtedy gra się zwykły quiz.

## Gdy coś pójdzie nie tak

| Problem | Rozwiązanie |
|---|---|
| Telefon nie otwiera strony | Musi być w tym samym Wi-Fi co laptop, nie w sieci dla gości. Wyłącz w telefonie VPN i dane komórkowe. W Chrome na iPhonie zezwól na dostęp do sieci lokalnej albo użyj Safari. |
| Telefon się rozładował albo ktoś zmienia telefon | Zeskanuj kod drugim telefonem, wpisz imię i dotknij go na liście. Punkty i karty wrócą. Stary telefon musi być nieaktywny od 15 sekund. |
| W poczekalni ktoś jest dwa razy | Pilot usuwa zbędny wpis na liście graczy. |
| Nie słychać muzyki z telewizora | Ustaw telewizor jako wyjście dźwięku w laptopie. Jeśli na ekranie widać przycisk 🔊, kliknij go. |
| Pod kodem widać zły adres | `./start.sh --adres 192.168.X.Y` |
| Laptop się zawiesił albo zamknięto terminal | `./start.sh` wznowi grę od tego samego pytania. Telefony połączą się same. |
| Chcesz porzucić przerwaną grę | `./start.sh --nowa` |
| Za mało czasu na odpowiedzi | `./start.sh --tempo 1.3` (30% więcej) |
| Na planszy nie ma kategorii 🎤 🎧 🌍 🧢 | Mogły się nie wylosować albo nie było internetu. Pilot widzi w poczekalni, czy muzyka się wczytała. Gra co 20 sekund próbuje ponownie. |
| Okno TV się zamknęło | Uruchom `./start.sh` w drugim terminalu. Gra działa dalej, otworzy się tylko ekran TV. |
| Koło nie losuje wyzwań | W `zadania.json` jest błąd, np. brakuje przecinka. Terminal pokaże, w której linii. |
| Otwarte są dwa okna TV | Dźwięk gra tylko w jednym. Drugie pokazuje przycisk, którym można go przenieść. |

Gra pamięta każde zadane pytanie. Kategoria może mieć więcej niż 7 pytań i wtedy wraca z nowymi. Najpierw losują się kategorie, w których starczy nowych pytań na całą rundę, a gdy ich zabraknie, te rozegrane najdawniej, z dopiskiem „już była”. `./start.sh --od-nowa` czyści tę pamięć.

## Dla ciekawskich

- `pytania.dat` i `od-was.dat` zawierają zakodowane pytania, a `zdjecia.dat` zdjęcia. Nie rozpakowuj, jeśli grasz!
- Zdjęcia pochodzą z Wikimedia Commons. Autor i licencja są podane przy odpowiedzi.
- `python3 narzedzia/pytania.py sprawdz --audio` sprawdza komplet pytań i muzykę, nie pokazując treści.
- `python3 -m unittest discover -s testy` uruchamia testy gry.
