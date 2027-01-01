#!/usr/bin/env bash
# Startet Stimmstudio. Beim ersten Start wird die .venv angelegt.
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v uv >/dev/null; then
    echo "Es fehlt das Programm uv. Installieren mit: sudo pacman -S uv" >&2
    echo "Andere Systeme: https://docs.astral.sh/uv/getting-started/installation/" >&2
    exit 1
fi
leise=--quiet
if [ ! -x .venv/bin/python ]; then
    echo "Erster Start: Die .venv wird angelegt und die Oberfläche geladen …"
    leise=
fi
# --inexact: nachinstallierte Trainingspakete bleiben erhalten.
uv sync --inexact $leise
exec .venv/bin/python -m stimmstudio "$@"
