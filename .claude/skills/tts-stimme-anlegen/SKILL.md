---
name: tts-stimme-anlegen
description: Personen und Sprechstile anlegen, den Ordnerbaum unter stimmen/ verstehen oder Vorlesetexte planen. Nutzen bei neuer Person, neuem Stil oder neuen Texten.
---

# Stimme anlegen

```text
stimmen/<person>/person.json
stimmen/<person>/<stil>/stil.json, textplan.txt
stimmen/<person>/<stil>/trainingsdaten/0001/original.wav, audio.wav, text.txt, pruefung.json, verstanden.json
stimmen/<person>/<stil>/training/   metadata.csv, config.json, cache/, lightning_logs/, batchspeicher.json
stimmen/<person>/<stil>/export/     staende/, piper/, android/, handy.json
```

- `.venv/bin/python -m stimmstudio.core.cli` `neue-person "Anna" --einverstanden`
- `.venv/bin/python -m stimmstudio.core.cli` `neuer-stil anna "Ruhig" --sprache de_DE`
- `.venv/bin/python -m stimmstudio.core.cli` `benenne-um anna "Berta" [--stil ruhig]`
- `.venv/bin/python -m stimmstudio.core.cli` `loesche anna [--stil ruhig]` zeigt nur, `--ja` legt in den Papierkorb
- `.venv/bin/python -m stimmstudio.core.cli` `plane anna ruhig navigation --anzahl 100` (Themen: alle, navigation, umgebung, ziele, allgemein, dialog, service, ausdruck; `--laenge kurz|mittel|lang`)
- `.venv/bin/python -m stimmstudio.core.cli` `pruefe-laute anna ruhig` zeigt seltene Laute
- `.venv/bin/python -m stimmstudio.core.cli` `umgebung "<Ort>" --umkreis 25` lädt Straßen und Orte für das Thema `umgebung`

Zu welcher Kategorie ein Satz gehört, steht in `<stil>/kategorien.json`. Der Textplan mischt alle Kategorien gleichmäßig. Immer über `texte.nach_thema` und `texte.speichere` ändern, nie `textplan.txt` allein.

## Regeln

- Umbenennen ändert nur `name` in der JSON-Datei, nie den Ordner: Training und Speicherstände nennen seinen Pfad. Zum Anzeigen immer `.name`, für Pfade `.ordner`, für Handy-Dateien `stil.handyname` nehmen.
- Löschen und Zurückholen nur über `core/verwaltung.py`. Es verweigert sich, solange dort ein Training läuft.
- In der Oberfläche stehen Person und Stil als Baum auf der Seite „Stimme“. Die Auswahl merkt sich `einstellungen.json`.
- Neue Sätze zeigt dort immer erst `gui/vorschau.py`: was da ist, was dazukommt.
- `meine_orte.json` verrät den Wohnort: nie committen, nie ausgeben. Zum Testen eine öffentliche Adresse und einen anderen `pfade.KARTE` nehmen.
- Satzvorlagen für die Umgebung stehen in `core/ortssaetze.py`, für andere Sprachen in `prompts/<sprache>/navigation.json`.
- `--einverstanden` nur setzen, wenn der Nutzer die Zustimmung der Person bestätigt hat.
- Aufräumen nur mit `raeume-auf anna ruhig` (zeigt erst, `--entfernen` löscht). Aufnahmen werden dabei nie gelöscht.
- `stimmen/` niemals committen. Die Aufnahmen sind persönliche Daten.
- Ein Stil ergibt ein Modell in einer Sprache. Stile und Sprachen nicht mischen.
- Der Text muss genau dem Gesprochenen entsprechen, daraus lernt Piper die Laute.
- Zahlen und Abkürzungen in Texten ausschreiben.
- Richtwert für ein Modell: 60 Minuten, davon grob ein Viertel Navigation.
