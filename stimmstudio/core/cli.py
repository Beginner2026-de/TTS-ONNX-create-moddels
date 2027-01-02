"""Alle Schritte ohne Oberfläche: python -m stimmstudio.core.cli --help"""

import argparse
import sys
from pathlib import Path

from . import (
    erkennung, export, grafik, grundmodelle, karte, laute, modelle, projekt, rauschen, sicherung, speicher, texte, training, umgebung, verwaltung,
)


def main(argumente: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="stimmstudio", description=__doc__)
    sub = p.add_subparsers(dest="befehl", required=True)
    sub.add_parser("pruefe-pc", help="Grafikkarte, Speicher und Programme prüfen")
    sub.add_parser("grundmodelle", help="verfügbare Grundmodelle zeigen")
    b = sub.add_parser("lade", help="Grundmodell laden")
    b.add_argument("modell")
    sub.add_parser("erkennungsmodelle", help="Modelle zur Spracherkennung zeigen")
    b = sub.add_parser("erkennung", help="Modell zur Spracherkennung laden und auswählen")
    b.add_argument("modell")
    b = sub.add_parser("umgebung", help="Straßen und Orte rund um eine Adresse laden")
    b.add_argument("adresse")
    b.add_argument("--umkreis", type=int, default=25, help="Kilometer")
    sub.add_parser("liste", help="Personen und Sprechstile zeigen")
    b = sub.add_parser("neue-person")
    b.add_argument("name")
    b.add_argument("--einverstanden", action="store_true", help="Person hat zugestimmt")
    b = sub.add_parser("neuer-stil")
    b.add_argument("person")
    b.add_argument("name")
    b.add_argument("--sprache", default="de_DE", choices=projekt.SPRACHEN)

    b = sub.add_parser("benenne-um", help="Person oder mit --stil einen Sprechstil umbenennen")
    b.add_argument("person")
    b.add_argument("name", help="neuer Name")
    b.add_argument("--stil")
    b = sub.add_parser("loesche", help="Person oder mit --stil einen Sprechstil in den Papierkorb legen")
    b.add_argument("person")
    b.add_argument("--stil")
    b.add_argument("--ja", action="store_true", help="ohne diese Angabe wird nur gezeigt, was weg käme")

    b = sub.add_parser("hoere-zu", help="intern: liest Aufnahmeordner von der Eingabe und hört sie ab")
    b.add_argument("--sprache", default="de_DE")
    b = sub.add_parser("sichere", help="Aufnahmen als ZIP sichern")
    b.add_argument("ordner", type=Path)
    sub.add_parser("speicher", help="zeigen, was wie viel Platz belegt")
    sub.add_parser("modelle", help="alle ONNX-Modelle und Zwischenstände zeigen")
    b = sub.add_parser("vergleiche", help="denselben Text mit mehreren ONNX-Modellen sprechen")
    b.add_argument("text")
    b.add_argument("ordner", type=Path, help="Zielordner für die WAV-Dateien")
    b.add_argument("modelle", type=Path, nargs="+")
    b = sub.add_parser("uebernimm", help="Zwischenstand zum fertigen Modell machen")
    b.add_argument("modell", type=Path)
    b = sub.add_parser("wandle-stand", help="intern: Checkpoint aus dem Training umwandeln")
    for name in ("checkpoint", "ziel", "config"):
        b.add_argument(name, type=Path)

    def stilbefehl(name: str, hilfe: str) -> argparse.ArgumentParser:
        neu = sub.add_parser(name, help=hilfe)
        neu.add_argument("person")
        neu.add_argument("stil")
        return neu

    b = stilbefehl("plane", "Vorlesetexte in den Textplan übernehmen")
    b.add_argument("thema", choices=["alle", *texte.THEMEN])
    b.add_argument("--anzahl", type=int, default=50)
    b.add_argument("--laenge", default="", choices=texte.LAENGEN)
    b = stilbefehl("raeume-auf", "Doppelte Sätze und leere Ordner zeigen, Aufnahmen bleiben")
    b.add_argument("--entfernen", action="store_true")
    stilbefehl("pruefe-laute", "Zeigen, welche Laute in Plan und Aufnahmen selten sind")
    stilbefehl("pruefe-daten", "Aufnahmen und Texte prüfen")
    b = stilbefehl("rauschen", "Rauschen je Aufnahme zeigen, das lauteste zuerst")
    b.add_argument("--senken", action="store_true", help="dort filtern, wo es hilft")
    stilbefehl("pruefe-texte", "Vorlesefehler mit Spracherkennung suchen")
    b = stilbefehl("trainiere", "Training im Hintergrund starten")
    b.add_argument("--grundmodell", help="Standard: erstes Modell in der Sprache des Stils; eigenes: das eigene Modell weiter trainieren")
    b.add_argument("--epochen", type=int, default=2000)
    b.add_argument("--batch", type=int, default=16)
    b.add_argument("--fortsetzen", action="store_true")
    stilbefehl("status", "Stand des Trainings")
    stilbefehl("stoppe", "Training anhalten")
    b = stilbefehl("hole-stand", "Speicherstand aus dem Training als ONNX anhörbar machen")
    b.add_argument("--checkpoint", type=Path, help="Standard: letzter Stand")
    b = stilbefehl("exportiere", "dasselbe und gleich fürs Handy nehmen")
    b.add_argument("--checkpoint", type=Path, help="Standard: letzter Stand")
    b = stilbefehl("sprich", "Hörprobe erzeugen")
    b.add_argument("text", nargs="?")
    b.add_argument("--android", action="store_true")
    a = p.parse_args(argumente)
    try:
        return _fuehre_aus(a)
    except (ValueError, RuntimeError, OSError) as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1


def _fuehre_aus(a: argparse.Namespace) -> int:
    if a.befehl == "pruefe-pc":
        ergebnis = umgebung.pruefe()
        for e in ergebnis:
            print(f"{'OK    ' if e.ok else 'FEHLT '} {e.name}: {e.detail}")
        return 0 if all(e.ok for e in ergebnis) else 1
    if a.befehl == "grundmodelle":
        for m in grundmodelle.katalog():
            print(f"{'geladen' if m.vorhanden else 'fehlt  '}  {m.id}  {m.beschreibung}, {m.lizenz}")
        return 0
    if a.befehl == "lade":
        def zeige(fertig: int, gesamt: int) -> None:
            print(f"\r{fertig * 100 // gesamt} %", end="", flush=True)

        print("\n" + str(grundmodelle.lade(grundmodelle.finde(a.modell), zeige)))
        return 0
    if a.befehl == "erkennungsmodelle":
        for m in erkennung.katalog():
            stand = "gewählt" if m == erkennung.aktiv() else "geladen" if m.vorhanden else "fehlt  "
            print(f"{stand}  {m.id}  {m.bytes // 1_000_000} MB  {m.beschreibung}")
        return 0
    if a.befehl == "erkennung":
        erkennung.finde(a.modell).lade(
            lambda n, gesamt: print(f"\r{n * 100 // gesamt} %", end="", flush=True))
        erkennung.waehle(a.modell)
        print(f"\nGewählt: {a.modell}")
        return 0
    if a.befehl == "liste":
        for person in projekt.personen():
            print(f"{person.name}  ({person.ordner.name})")
            for stil in person.stile():
                print(f"  {stil.name}  ({stil.ordner.name}): {len(stil.clips())} Aufnahmen")
        return 0
    if a.befehl == "neue-person":
        print(projekt.neue_person(a.name, a.einverstanden).ordner)
        return 0
    if a.befehl == "neuer-stil":
        print(projekt.finde_person(a.person).neuer_stil(a.name, a.sprache).ordner)
        return 0
    if a.befehl in ("benenne-um", "loesche"):
        ziel = projekt.finde_stil(a.person, a.stil) if a.stil else projekt.finde_person(a.person)
        if a.befehl == "benenne-um":
            verwaltung.benenne_um(ziel, a.name)
            print(f"Heißt jetzt {ziel.name}, der Ordner bleibt {ziel.ordner}")
        elif a.ja:
            print(f"Im Papierkorb: {verwaltung.loesche(ziel).papierkorb}")
        else:
            anzahl = sum(len(s.clips()) for s in verwaltung.stile(ziel))
            print(f"{ziel.ordner}: {anzahl} Aufnahmen. Mit --ja in den Papierkorb legen.")
        return 0
    if a.befehl == "hoere-zu":
        erkenner = erkennung.Erkenner(a.sprache)
        for zeile in sys.stdin:
            clip = projekt.Clip(Path(zeile.strip()))
            try:
                erkenner.hoere(clip)
                print(f"FERTIG {clip.ordner}", flush=True)
            except (OSError, RuntimeError) as fehler:  # inzwischen gelöscht
                print(f"Übersprungen: {fehler}", file=sys.stderr, flush=True)
                print(f"FEHLER {clip.ordner}", flush=True)
        return 0
    if a.befehl == "umgebung":
        u = karte.suche(a.adresse, a.umkreis)
        print(u["gegend"], *(f"{art}: {len(u[art])}" for art in karte.HOECHSTENS), sep="\n")
        return 0
    if a.befehl == "sichere":
        print(sicherung.sichere(a.ordner))
        return 0
    if a.befehl == "speicher":
        def zeige_ast(eintraege: list[speicher.Eintrag], tiefe: int = 0) -> None:
            for e in eintraege:
                print(f"{e.groesse / 1e6:8.0f} MB  {'  ' * tiefe}{e.name}  {e.hinweis}")
                zeige_ast(e.kinder, tiefe + 1)

        zeige_ast(speicher.uebersicht())
        return 0
    if a.befehl == "modelle":
        for m in modelle.alle():
            print(f"{m.name}: {m.datei}")
        return 0
    if a.befehl == "vergleiche":
        a.ordner.mkdir(parents=True, exist_ok=True)
        sprecher = modelle.Sprecher()
        for nummer, datei in enumerate(a.modelle, 1):
            print(sprecher.sprich(datei, a.text, a.ordner / f"{nummer:02d}_{datei.stem}.wav"))
        return 0
    if a.befehl == "uebernimm":
        gesucht = a.modell.resolve()
        treffer = next((m for m in modelle.alle() if m.datei.resolve() == gesucht), None)
        if treffer is None:
            raise ValueError("Dieses Modell gehört zu keinem Sprechstil.")
        print(modelle.uebernimm(treffer))
        return 0
    if a.befehl == "wandle-stand":
        try:
            modelle.wandle_stand(a.checkpoint, a.ziel, a.config)
        finally:
            a.checkpoint.unlink(missing_ok=True)
        return 0

    stil = projekt.finde_stil(a.person, a.stil)
    if a.befehl == "plane":
        teile = texte.nach_thema(stil)
        plan = stil.textplan()
        neu = texte.mische(stil.sprache, a.anzahl, set(plan), a.laenge) if a.thema == "alle" else {
            a.thema: [s for s in texte.vorschlaege(a.thema, stil.sprache) 
                      if s not in plan and texte.passt(s, a.laenge)][: a.anzahl]}
        for thema, zeilen in neu.items():
            teile[thema] += zeilen
        texte.speichere(stil, teile)
        print(f"{sum(map(len, neu.values()))} neu, {texte.minuten(stil.textplan()):.0f} Minuten geplant")
    elif a.befehl == "pruefe-daten":
        p = training.pruefe_daten(stil)
        for clip, funde in p.probleme:
            print(f"{clip.nummer}: {' '.join(funde)}")
        for clip, funde in p.warnungen:
            print(f"{clip.nummer}: {' '.join(funde)}")
        verdacht = len({c for c, _ in p.warnungen} - {c for c, _ in p.probleme})
        print(f"{len(p.gut) - verdacht} gut, {verdacht} bitte anhören, "
              f"{len(p.probleme)} mit Problemen, {p.minuten:.1f} Minuten")
        return 0 if p.startklar else 1
    elif a.befehl == "rauschen":
        messungen = rauschen.miss_alle(stil)
        for m in messungen:
            if m.mit is not None:
                print(f"{m.clip.nummer}: {m.ohne:.0f} dB, mit Filter {m.mit:.0f} dB, {m.urteil}")
        noetig = [m.clip for m in messungen if m.urteil == rauschen.NOETIG]
        print(f"Der Filter lohnt sich bei {len(noetig)} von {len(messungen)} Aufnahmen")
        if a.senken:
            print(f"{rauschen.fuer_alle(rauschen.senke, noetig)} gefiltert")
    elif a.befehl == "pruefe-texte":
        # Die Oberfläche liest diese Zeilen für den Balken.
        if erkennung.aktiv() is None:
            erkennung.finde(erkennung.STANDARD).lade(
                lambda n, gesamt: print(f"Laden {n * 100 // gesamt} %", flush=True))
        erkennung.pruefe(stil, lambda clip, n: print(
            f"Abhören {clip.nummer} {n} %", flush=True))
        for fund in erkennung.funde(stil)[0]:
            print(f"{fund.clip.nummer}: „{fund.gehoert}“ statt „{fund.clip.text}“")
    elif a.befehl == "raeume-auf":
        weg = texte.finde_ueberfluessige(stil)
        print(*weg.doppelt, *weg.aehnlich, *(c.ordner for c in weg.leere), sep="\n")
        print(f"{len(weg.doppelt)} doppelt, {len(weg.aehnlich)} sehr ähnlich, {len(weg.leere)} leer")
        if a.entfernen:
            texte.raeume_auf(stil, weg)
    elif a.befehl == "pruefe-laute":
        e = laute.pruefe(stil.textplan(), stil.sprache)
        for laut, anzahl in e.fehlend.items():
            print(f"{laut}  {anzahl}  {e.beispiele.get(laut, '')}")
        print(f"{len(e.fehlend)} von {e.geprueft} Lauten sind selten")
    elif a.befehl == "trainiere":
        print("Prozess", training.starte(stil, a.grundmodell or next(
            m.id for m in grundmodelle.katalog() if m.sprache == stil.sprache), a.epochen, a.batch, a.fortsetzen))
    elif a.befehl == "status":
        print(training.status(stil))
        print(grafik.miss(projekt.lies_json(stil.training / "lauf.json").get("pid")))
        print({f"Batch {b}": f"{gb} GB" for b, gb in grafik.batchwerte(stil).items()})
    elif a.befehl == "stoppe":
        training.stoppe(stil)
    elif a.befehl in ("hole-stand", "exportiere"):
        m = modelle.hole_stand(stil, a.checkpoint)
        print(m.name, m.datei)
        if a.befehl == "exportiere":
            modelle.uebernimm(m)
            print(export.android_datei(stil))
    elif a.befehl == "sprich":
        print(export.sprich(stil, a.text or texte.testsatz(stil.sprache), a.android))
    return 0


if __name__ == "__main__":
    sys.exit(main())
