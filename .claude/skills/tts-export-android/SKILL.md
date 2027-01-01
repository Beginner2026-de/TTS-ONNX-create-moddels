---
name: tts-export-android
description: Checkpoint nach ONNX exportieren, für Sherpa auf Android umwandeln, Hörproben erzeugen und das Modell in HERE WeGo nutzen. Modelle und Zwischenstände vergleichen. Nutzen bei Export, Vergleich, tokens.txt, VoxSherpa, SherpaTTS oder falscher Aussprache am Handy.
---

# Export und Android

- Exportieren: `.venv/bin/python -m stimmstudio.core.cli` `exportiere <person> <stil>` (Standard: letzter Stand, sonst `--checkpoint`)
- Hörprobe mit Piper: `.venv/bin/python -m stimmstudio.core.cli` `sprich <person> <stil> "Text"`
- Hörprobe wie am Handy: dasselbe mit `--android`
- Alle Modelle und Zwischenstände: `.venv/bin/python -m stimmstudio.core.cli` `modelle`
- Vergleichen: `.venv/bin/python -m stimmstudio.core.cli` `vergleiche "Text" <zielordner> <a.onnx> <b.onnx>`
- Zwischenstand fürs Handy nehmen: `.venv/bin/python -m stimmstudio.core.cli` `uebernimm <stand.onnx>`

Ergebnis: `export/piper/*.onnx` mit `.onnx.json` und `export/android/model.onnx` mit `tokens.txt`.

## Aufs Handy

1. VoxSherpa TTS (nutzt der Anwender): siehe README, Abschnitt „Modell in VoxSherpa TTS laden“.
   Alternative SherpaTTS: Manage Languages → Install from SD Card, Sprachcode `deu`, beide Dateien wählen.
2. Die App in den Android-Einstellungen als bevorzugte Sprachausgabe setzen.
3. HERE WeGo nutzt diese Systemstimme. Die App lädt selbst kein ONNX.

## Regeln

- `tokens.txt` enthält nur Einzelzeichen. Modelle mit `vowel_clusters` lehnt der Export ab.
- Klingt Piper richtig und Android falsch, liegt es an der Umwandlung, nicht am Training.
