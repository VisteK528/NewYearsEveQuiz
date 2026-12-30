#!/usr/bin/env bash
# Uruchamia pubquiz i otwiera ekran TV (Linux i macOS). Opcje: ./start.sh --help
cd "$(dirname "$0")" || exit 1
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo "Potrzebny jest Python 3.9 albo nowszy. Na Macu wpisz: xcode-select --install" >&2
  exit 1
fi
port=8080
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[i]}" in
    --port) port="${args[i+1]}" ;;
    --port=*) port="${args[i]#--port=}" ;;
    -h|--help) exec python3 serwer.py --help ;;
    --sprawdz) exec python3 narzedzia/sprawdz_laptop.py "$port" ;;
  esac
done
otworz_tv() {
  for i in $(seq 201); do
    curl -s "http://localhost:$port/tv" | grep -q "Sylwestrowy pubquiz" && break
    [ "$i" = 201 ] && return
    sleep 0.1
  done
  # Osobny profil: gra dostaje własne okno na pełnym ekranie z włączonym dźwiękiem.
  opcje=(--no-first-run --no-default-browser-check --autoplay-policy=no-user-gesture-required --start-fullscreen
    --app="http://localhost:$port/tv")
  if [ "$(uname)" = Darwin ]; then
    open -na "Google Chrome" --args --user-data-dir="$HOME/Library/Caches/pubquiz-chrome" "${opcje[@]}" 2>/dev/null ||
      open "http://localhost:$port/tv"
  elif command -v google-chrome >/dev/null; then
    google-chrome --user-data-dir="${XDG_CACHE_HOME:-$HOME/.cache}/pubquiz-chrome" "${opcje[@]}" >/dev/null 2>&1
  else
    xdg-open "http://localhost:$port/tv" >/dev/null 2>&1
  fi
}
# Drugie uruchomienie nie może otworzyć drugiego okna TV (grałyby dwie muzyki naraz).
dziala=$(curl -s -m 2 "http://localhost:$port/api/ekrany")
if [[ "$dziala" == *'"pubquiz"'* ]]; then
  echo "Gra już działa w innym oknie terminala, więc nie uruchamiam drugiej."
  if [[ "$dziala" == *'"ekrany": 0'* ]]; then
    echo "Ekran TV był zamknięty, otwieram go ponownie."
    otworz_tv & disown
  else
    echo "Ekran TV też jest już otwarty."
  fi
  echo "Żeby zacząć od nowa, najpierw zatrzymaj ją tam przez Ctrl+C."
  exit 0
fi
otworz_tv &
# Laptop nie zaśnie w trakcie gry.
if command -v systemd-inhibit >/dev/null; then
  exec systemd-inhibit --what=idle:sleep --who=Pubquiz --why="Trwa quiz" python3 -u serwer.py "$@"
fi
if command -v caffeinate >/dev/null; then
  caffeinate -dis -w $$ &      # czuwa, dopóki żyje ten proces, czyli serwer uruchomiony niżej przez exec
fi
exec python3 -u serwer.py "$@"
