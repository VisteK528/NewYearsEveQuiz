#!/usr/bin/env bash
# Dodaje do gry pytania od znajomych, nie pokazując ich treści.
cd "$(dirname "$0")" || exit 1
exec python3 narzedzia/od_was.py "$@"
