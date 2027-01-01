#!/usr/bin/env bash
# Installiert Piper samt Trainingspaketen (PyTorch, mehrere GB) in die .venv des Projekts.
# Kann gefahrlos erneut ausgeführt werden.
set -euo pipefail

PIPER_VERSION="v1.9.3"
TORCH_VERSION="2.16.0"
wurzel="$(cd "$(dirname "$0")/.." && pwd)"
piper="$wurzel/tools/piper1-gpl"
python="$wurzel/.venv/bin/python"
export PATH="$wurzel/.venv/bin:$PATH"

echo "[1/4] Grundpakete"
cd "$wurzel"
uv sync --inexact

echo "[2/4] Piper-Quellcode $PIPER_VERSION"
if [ ! -d "$piper/.git" ]; then
    git clone --depth 1 --branch "$PIPER_VERSION" https://github.com/OHF-Voice/piper1-gpl.git "$piper"
fi

echo "[3/4] Piper und PyTorch installieren (dauert einige Minuten)"
# Von Piper geprüfte Versionen. Ungebremst käme z. B. jsonargparse 5, damit startet das Training nicht.
stand="$piper/.versionen.txt"
grep -v '^torch==' "$piper/.github/constraints.txt" > "$stand"
echo "torch==$TORCH_VERSION" >> "$stand"
uv pip install --python "$python" --constraint "$stand" cmake ninja setuptools wheel
uv pip install --python "$python" --constraint "$stand" -e "$piper[train]"

echo "[4/4] Erweiterungen bauen"
# build_monotonic_align.sh verlangt cythonize aus der aktiven Umgebung.
bash "$piper/build_monotonic_align.sh"
cd "$piper"
"$python" setup.py build_ext --inplace

cd "$wurzel"
"$python" - <<'PY'
import torch
import piper_tts.espeakbridge  # noqa: F401
import piper_tts.train.vits.lightning  # noqa: F401
print("PyTorch", torch.__version__, "| Grafikkarte nutzbar:", torch.cuda.is_available())
PY
echo "FERTIG"
