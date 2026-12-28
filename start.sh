#!/usr/bin/env bash
# Uruchamia pubquiz i otwiera ekran TV. Opcje: ./start.sh --help
cd "$(dirname "$0")" || exit 1
port=8080
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[i]}" in
    --port) port="${args[i+1]}" ;;
    --port=*) port="${args[i]#--port=}" ;;
    -h|--help) exec python3 serwer.py --help ;;
  esac
done
otworz_tv() {
  for i in $(seq 51); do
    curl -s "http://localhost:$port/tv" | grep -q "Sylwestrowy pubquiz" && break
    [ "$i" = 51 ] && return
    sleep 0.1
  done
  # Osobny profil: gra dostaje własne okno na pełnym ekranie z włączonym dźwiękiem.
  if command -v google-chrome >/dev/null; then
    google-chrome --user-data-dir="${XDG_CACHE_HOME:-$HOME/.cache}/pubquiz-chrome" --no-first-run \
      --no-default-browser-check --autoplay-policy=no-user-gesture-required --start-fullscreen \
      --app="http://localhost:$port/tv" >/dev/null 2>&1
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
exec python3 -u serwer.py "$@"
