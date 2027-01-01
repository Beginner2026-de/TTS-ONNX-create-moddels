---
name: stimmstudio-gui
description: Die Oberfläche Stimmstudio ändern oder erweitern (PySide6): neue Schritte, Seiten, Knöpfe, Aussehen. Nutzen bei jeder Arbeit unter stimmstudio/gui.
---

# Oberfläche

- Start: `./start.sh`
- `core/` enthält die Logik ohne Qt, `gui/` nur Anzeige. Lange Aufgaben laufen über `Arbeit` (Thread) oder `Befehl` (eigener Prozess mit der CLI).
- Eine Seite erbt von `Seite`: `titel`, `kurz`, `hinweis`, `braucht`, dazu `baue`, `zeige`, `verlasse`, `erledigt`. Eintragen in `gui/seiten/__init__.py`.
- Seiten mit laufender Arbeit bieten `beschaeftigt()` und `brich_ab()`.

## Regeln

- Eine Seite, ein Schritt. Höchstens ein blauer Hauptknopf je Aufgabe.
- Kurze deutsche Texte. Fehler sagen, was zu tun ist.
- Neue Kernfunktion: auch in `core/cli.py` und im passenden Skill ergänzen.
- Symbole liegen in `gui/bilder/` und werden in `stil.qss` als `url(BILDER/name.svg)` genannt.
- Mikrofon und Lautsprecher wählt `ton.GeraeteWahl`, gespeichert in `einstellungen.json`.
- Tests: `.venv/bin/python -m pytest`. Sie laufen ohne Bildschirm und nie im echten Ordner `stimmen/`.
