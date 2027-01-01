---
name: tts-grundmodelle
description: Deutsche Piper-Basis-Checkpoints laden, auswählen oder den Katalog erweitern. Nutzen bei Fragen zu Grundmodellen, Downloads oder Prüfsummen.
---

# Grundmodelle

- Zeigen: `.venv/bin/python -m stimmstudio.core.cli` `grundmodelle`
- Laden: `.venv/bin/python -m stimmstudio.core.cli` `lade de_DE-thorsten-medium` (setzt fort, prüft SHA-256)

Katalog: `grundmodelle/katalog.json`. Die Oberfläche liest ihn beim Start.

## Neues Modell eintragen

1. Nur deutsche `medium`-Checkpoints (`.ckpt`, 22.050 Hz). Andere Stufen brauchen zusätzliche Trainingsoptionen.
2. Größe und SHA-256 (`lfs.oid`) aus der API: `https://huggingface.co/api/datasets/rhasspy/piper-checkpoints/tree/main/de/de_DE?recursive=true`
3. Lizenz in der `MODEL_CARD` prüfen.

Thorsten passt zu tieferen, Kerstin zu höheren Stimmen. Modelle mit mehreren Sprechern sind nur experimentell: Ihre Sprecher-Gewichte werden beim Start verworfen.
