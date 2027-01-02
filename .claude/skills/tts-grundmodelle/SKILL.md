---
name: tts-grundmodelle
description: Piper-Basis-Checkpoints je Sprache laden, auswählen oder den Katalog erweitern. Nutzen bei Fragen zu Grundmodellen, Downloads oder Prüfsummen.
---

# Grundmodelle

- Zeigen: `.venv/bin/python -m stimmstudio.core.cli` `grundmodelle`
- Laden: `.venv/bin/python -m stimmstudio.core.cli` `lade de_DE-thorsten-medium` (setzt fort, prüft SHA-256)

Katalog: `grundmodelle/katalog.json`. Die Oberfläche („Einstellungen“, „Grundmodelle“) liest ihn beim Start und zeigt nur die gewählte Sprache.
`probe` ist die fertige ONNX-Stimme für „Stimme anhören“, geladen nach `grundmodelle/stimmen/`. Sie dient nur zum Anhören und Vergleichen.

## Neues Modell eintragen

1. Nur `medium`-Checkpoints (`.ckpt`, 22.050 Hz). Andere Stufen brauchen zusätzliche Trainingsoptionen.
2. Größe und SHA-256 (`lfs.oid`) aus der API: `https://huggingface.co/api/datasets/rhasspy/piper-checkpoints/tree/main/<sprache>?recursive=true` (zum Beispiel `fr/fr_FR`)
3. Lizenz in der `MODEL_CARD` prüfen und in `lizenz` eintragen. Modelle ohne klare oder mit nicht-kommerzieller Lizenz weglassen.
4. URLs mit fester Revision eintragen, nicht mit `main`.

## Neue gesprochene Sprache

`SPRACHEN` in `core/projekt.py`, `EINHEITEN` in `core/erkennung.py`, `prompts/<sprache>/` (drei Textdateien und `navigation.json`) und mindestens ein Grundmodell.

Deutsch: Thorsten passt zu tieferen, Kerstin zu höheren Stimmen. Modelle mit mehreren Sprechern sind nur experimentell: Ihre Sprecher-Gewichte werden beim Start verworfen.
