---
name: tts-umgebung
description: PC und .venv für das Piper-Training einrichten, prüfen oder reparieren. Nutzen bei Installation, fehlenden Paketen, CUDA- oder PyTorch-Fehlern und beim Aktualisieren von Piper.
---

# Umgebung

Es gibt eine einzige `.venv` (Python 3.12, uv) für Oberfläche und Training.

- Prüfen: `.venv/bin/python -m stimmstudio.core.cli` `pruefe-pc`
- Trainingspaket installieren: in der Oberfläche unter „Einstellungen“, „Einrichten“ oder `scripts/training_einrichten.sh` (mehrere GB, wiederholbar)

## Regeln

- `uv sync` immer mit `--inexact`. Sonst entfernt uv Piper und PyTorch, denn sie stehen nicht in `pyproject.toml`.
- Pakete, die Oberfläche und Piper teilen, stehen in `constraint-dependencies` (`pyproject.toml`) auf Pipers Stand. Nach jeder Änderung muss `uv sync --inexact --dry-run` nach dem Einrichten „no changes“ melden.
- `sherpa-onnx` bleibt unter Version 2: Ab dort fehlt eSpeak.
- Während der Installation sperrt uv die `.venv`. Andere uv-Befehle warten dann.
- Piper liegt in `tools/piper1-gpl` auf einem festen Versionsstand (`PIPER_VERSION` im Skript). Bei einem Wechsel den Ordner neu klonen und danach einen kurzen Probelauf mit Export machen, denn `piper_start.py` greift auf interne Piper-Funktionen zu.
