---
name: tts-aufnahme
description: Aufnahmen bewerten, bearbeiten und den Datensatz vor dem Training prüfen. Nutzen bei Rauschen, Übersteuern, zu leisen Clips, Zuschnitt oder Fragen zur Tonqualität.
---

# Aufnahmen

- Prüfen: `.venv/bin/python -m stimmstudio.core.cli` `pruefe-daten <person> <stil>`
- Vorlesefehler suchen (Whisper, lokal): `.venv/bin/python -m stimmstudio.core.cli` `pruefe-texte <person> <stil>`
- Ergebnisse liegen in jedem Aufnahmeordner: `pruefung.json` (Ton) und `verstanden.json` (Spracherkennung). Sie gelten, solange der Ton gleich bleibt. Ändert sich die Bewertung in `audio.py` oder `markierung.py`, `PRUEFREGELN` in `training.py` erhöhen.
- Rauschen messen und senken: `.venv/bin/python -m stimmstudio.core.cli` `rauschen <person> <stil> [--senken]`, Grenzen in `stimmstudio/core/rauschen.py`. Die Fassung davor liegt als `ohne_filter.wav` daneben. Wer `audio.wav` neu erzeugt, muss sie löschen.
- Nach einem Modellwechsel werden nur auffällige Aufnahmen neu abgehört.
- Erkennungsmodelle zeigen, laden und wählen: `.venv/bin/python -m stimmstudio.core.cli` `erkennungsmodelle` und `erkennung <id>`, Katalog in `grundmodelle/erkennung.json`
- Stellen und Wörter für die Markierung: `stimmstudio/core/markierung.py`
- Sichern: `.venv/bin/python -m stimmstudio.core.cli` `sichere <ordner>`
- Funktionen: `stimmstudio/core/audio.py`

| Prüfung | Grenze |
|---|---|
| Dauer | 1 bis 15 Sekunden |
| Sprache | lauter als -36 dB |
| Abstand zum Hintergrund | mindestens 25 dB |
| Übersteuern | weniger als 3 Samples ab 0,99 |

Warnung ohne Sperre: Ton springt aus digitaler Stille in 30 ms auf Sprechlautstärke. Dann hat das Headset vermutlich zu spät geöffnet.

## Regeln

- Eine einzelne Aufnahme nur über `core/papierkorb.py` löschen, nie mit `rmtree`.
- `original.wav` nie verändern. Bearbeitet wird nur `audio.wav`.
- Besser neu aufnehmen als stark entrauschen: Das Modell lernt Filterartefakte mit.
- `text.txt` muss Wort für Wort zur Aufnahme passen.
