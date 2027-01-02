---
name: stimmstudio-gui
description: Die Oberfläche Stimmstudio ändern oder erweitern (PySide6): neue Schritte, Seiten, Knöpfe, Aussehen. Nutzen bei jeder Arbeit unter stimmstudio/gui.
---

# Oberfläche

- Start: `./start.sh`
- `core/` enthält die Logik ohne Qt, `gui/` nur Anzeige. Lange Aufgaben laufen über `Arbeit` (Thread) oder `Befehl` (eigener Prozess mit der CLI).
- Eine Seite erbt von `Seite`: `titel`, `kurz`, `hinweis`, `braucht`, dazu `baue`, `zeige`, `verlasse`, `erledigt`. Eintragen in `gui/seiten/__init__.py`: Arbeitsschritte in `SCHRITTE` (Leiste links), selten Gebrauchtes in `EINSTELLUNGEN` (Reiter hinter dem Zahnrad).
- Seiten mit laufender Arbeit bieten `beschaeftigt()` und `brich_ab()`.

## Regeln

- Eine Seite, ein Schritt. Höchstens ein blauer Hauptknopf je Aufgabe.
- Kurze Texte. Fehler sagen, was zu tun ist.
- Jeder sichtbare Text steht auf Deutsch im Code und läuft durch `t("… {name}", name=…)` aus `stimmstudio/sprache.py`, nie als f-String. `titel`, `kurz` und `hinweis` bleiben deutsch und werden beim Anzeigen übersetzt.
- Neuer oder geänderter Text: in allen `stimmstudio/sprachen/*.json` ergänzen, dann `.venv/bin/python scripts/uebersetzung_pruefen.py`.
- Neue Seite, neuer Knopf oder neue Einstellung: in `gui/hilfe.py` erklären, ohne Fachwörter. Der Begriff ist genau die Beschriftung auf der Seite.
- Neue Seite auch in den langen Sprachen (Französisch, Spanisch) ansehen.
- Neue Kernfunktion: auch in `core/cli.py` und im passenden Skill ergänzen.
- Symbole liegen in `gui/bilder/` und werden in `stil.qss` als `url(BILDER/name.svg)` genannt.
- Farben stehen doppelt: in `stil.qss` und für Qts eigene Fenster (Ordnerdialog) in `fenster.farben()`. Beides zusammen ändern.
- Mikrofon und Lautsprecher wählt `ton.GeraeteWahl`, gespeichert in `einstellungen.json`.
- Die Taste für Start und Stopp wählt `taste.Aufnahmetaste`. Sie gilt für beide Seiten mit Aufnahme.
- `leiste.Pruefleiste` zeigt je Aufnahme ein farbiges Feld. Farben immer zusammen mit der Legende ändern.
- `rauschen.RauschDialog` misst, vergleicht und filtert. Der Filter läuft immer über `core/rauschen.py`, damit er sich zurücknehmen lässt.
- `verlauf.Verlauf` zeichnet genau eine Linie mit eigener Achse. Zwei Größen sind zwei Schaubilder, nie zwei Achsen in einem.
- `vorschau.VorschauDialog` zeigt neue Sätze vor dem Einfügen. Nie Sätze ohne diese Vorschau hinzufügen.
- Größen mit `bausteine.platz`, Modellnamen mit `modelle.name_des_stands` schreiben.
- Zum Ausprobieren `STIMMSTUDIO_DATEN=<Kopie>` setzen. Dann bleiben auch die echten Einstellungen unberührt.
- `kartenbild.Kartenbild` zeigt OpenStreetMap-Kacheln. Quellenangabe, eigener User-Agent und Zwischenspeicher sind Pflicht, keine Kacheln auf Vorrat laden. In Tests `karte.kachel` ersetzen.
- Tests: `.venv/bin/python -m pytest`. Sie laufen ohne Bildschirm und nie im echten Ordner `stimmen/`.
