---
name: tts-stimme-anlegen
description: Personen und Sprechstile anlegen, den Ordnerbaum unter stimmen/ verstehen oder Vorlesetexte planen. Nutzen bei neuer Person, neuem Stil oder neuen Texten.
---

# Stimme anlegen

```text
stimmen/<person>/person.json
stimmen/<person>/<stil>/stil.json, textplan.txt
stimmen/<person>/<stil>/trainingsdaten/0001/original.wav, audio.wav, text.txt
stimmen/<person>/<stil>/training/   metadata.csv, config.json, cache/, lightning_logs/
stimmen/<person>/<stil>/export/     piper/, android/
```

- `.venv/bin/python -m stimmstudio.core.cli` `neue-person "Anna" --einverstanden`
- `.venv/bin/python -m stimmstudio.core.cli` `neuer-stil anna "Ruhig"`
- `.venv/bin/python -m stimmstudio.core.cli` `plane anna ruhig navigation --anzahl 100` (Themen: navigation, allgemein, dialog, service)

## Regeln

- `--einverstanden` nur setzen, wenn der Nutzer die Zustimmung der Person bestätigt hat.
- `stimmen/` niemals committen. Die Aufnahmen sind persönliche Daten.
- Ein Stil ergibt ein Modell. Stile nicht mischen.
- Zahlen und Abkürzungen in Texten ausschreiben.
- Richtwert für ein Modell: 60 Minuten, davon grob ein Viertel Navigation.
