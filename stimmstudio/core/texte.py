"""Vorlesetexte je Sprache: Navigationssätze werden erzeugt, der Rest liegt in prompts/."""

import json
import random
import re
from collections import Counter
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

from .. import pfade
from ..sprache import t
from . import karte, ortssaetze
from .projekt import Clip, Stil, lies_json, schreibe_json

WOERTER_PRO_MINUTE = 130

THEMEN = {
    "navigation": "Navigation",
    "umgebung": "Meine Umgebung",
    "ziele": "Meine Ziele",
    "allgemein": "Allgemein",
    "dialog": "Gespräch",
    "service": "Service",
    "ausdruck": "Fragen und Ausrufe",
    "eigene": "Eigene Sätze",
}

ENTFERNUNGEN = [
    "fünfzig Metern", "achtzig Metern", "hundert Metern", "hundertfünfzig Metern",
    "zweihundert Metern", "dreihundert Metern", "vierhundert Metern", "fünfhundert Metern",
    "sechshundert Metern", "siebenhundert Metern", "achthundert Metern", "neunhundert Metern",
    "einem Kilometer", "anderthalb Kilometern", "zwei Kilometern", "drei Kilometern",
    "fünf Kilometern", "sieben Kilometern", "zehn Kilometern", "zwölf Kilometern",
]
STRASSEN = [
    "die Hauptstraße", "die Bahnhofstraße", "die Goethestraße", "die Schillerstraße",
    "die Königsallee", "die Kreuzberger Straße", "die Münchner Straße", "die Zeughausstraße",
    "den Mühlenweg", "den Eichenweg", "den Kaiserdamm", "den Schlossplatz", "die Jülicher Straße",
    "die Friedrich-Ebert-Allee", "die Xantener Straße", "die Universitätsstraße",
    "den Europaring", "die Bürgermeister-Schmidt-Straße", "die Äußere Kanalstraße",
    "die Charlottenstraße", "die Joachimstaler Straße", "den Pfauenweg", "die Quellengasse",
]
ORTE = [
    "Köln", "Düsseldorf", "München", "Nürnberg", "Leipzig", "Braunschweig", "Würzburg",
    "Saarbrücken", "Lübeck", "Göttingen", "Gelsenkirchen", "Mönchengladbach", "Zwickau",
    "Aachen", "Freiburg", "Osnabrück", "Chemnitz", "Heidelberg", "Bayreuth", "Cuxhaven",
]
ZAHLEN = ["eins", "zwei", "drei", "vier", "fünf", "sieben", "acht", "neun", "zwölf",
          "vierundzwanzig", "einunddreißig", "fünfundvierzig", "sechsundsechzig"]
AUSFAHRTEN = ["erste", "zweite", "dritte", "vierte", "fünfte"]
FESTE = [
    "Sie haben Ihr Ziel erreicht.", "Ihr Ziel liegt auf der linken Seite.",
    "Ihr Ziel liegt auf der rechten Seite.", "Bitte wenden, wenn möglich.",
    "Die Route wird neu berechnet.", "Achtung, Stau auf Ihrer Strecke.",
    "Sie fahren zu schnell.", "Kein Satellitensignal.", "Das Satellitensignal ist wieder da.",
    "Eine schnellere Route ist verfügbar.", "Vorsicht, Baustelle.", "Folgen Sie dem Straßenverlauf.",
    "Jetzt links abbiegen.", "Jetzt rechts abbiegen.", "Jetzt scharf links abbiegen.",
    "Jetzt scharf rechts abbiegen.", "Links halten.", "Rechts halten.",
    "Fahren Sie auf die Fähre.", "Achtung, Blitzer voraus.",
]


def _navigation_deutsch() -> list[str]:
    """Immer dieselbe gemischte Liste, damit der Textplan nachvollziehbar bleibt."""
    zufall = random.Random(1)
    saetze = list(FESTE)
    for e in ENTFERNUNGEN:
        for richtung in ("links", "rechts"):
            saetze.append(f"In {e} {richtung} abbiegen auf {zufall.choice(STRASSEN)}.")
            saetze.append(f"In {e} {richtung} halten Richtung {zufall.choice(ORTE)}.")
        saetze.append(f"In {e} im Kreisverkehr die {zufall.choice(AUSFAHRTEN)} Ausfahrt nehmen.")
        saetze.append(f"Nach {e} haben Sie Ihr Ziel erreicht.")
    for s in STRASSEN:
        saetze.append(f"Biegen Sie {zufall.choice(['links', 'rechts'])} ab auf {s}.")
        saetze.append(f"Fahren Sie weiter geradeaus auf {s}.")
    for o in ORTE:
        saetze.append(f"Fahren Sie auf die A {zufall.choice(ZAHLEN)} Richtung {o}.")
        saetze.append(f"Nehmen Sie die Ausfahrt {zufall.choice(ZAHLEN)} nach {o}.")
    for z in ZAHLEN:
        saetze.append(f"Folgen Sie der B {z} für {zufall.choice(ENTFERNUNGEN[12:]).replace('einem', 'einen').replace('Kilometern', 'Kilometer')}.")
        saetze.append(f"Sie erreichen Ihr Ziel in {z if z != 'eins' else 'einer'} {'Minuten' if z != 'eins' else 'Minute'}.")
    saetze = list(dict.fromkeys(saetze))
    zufall.shuffle(saetze)
    return saetze


def bausteine(sprache: str) -> dict:
    return json.loads((pfade.TEXTE / sprache / "navigation.json").read_text(encoding="utf-8"))


def testsatz(sprache: str) -> str:
    if sprache == "de_DE":  # Für Deutsch ist die Grammatik der Sätze zu eigen für Vorlagen.
        return "In dreihundert Metern rechts abbiegen und dann die zweite Ausfahrt nehmen."
    return bausteine(sprache)["testsatz"]


def navigationssaetze(sprache: str) -> list[str]:
    if sprache == "de_DE":
        return _navigation_deutsch()
    b, zufall = bausteine(sprache), random.Random(1)
    saetze = list(dict.fromkeys(b["feste"] + fuelle(b["vorlagen"], b, zufall)))
    zufall.shuffle(saetze)
    return saetze


def fuelle(vorlagen: list[str], b: dict, zufall: random.Random, einmal: bool = False) -> list[str]:
    listen = {"entfernung": b["entfernungen"], "strasse": b["strassen"], "ort": b["orte"],
              "zahl": b["zahlen"], "ausfahrt": b["ausfahrten"]}
    saetze = []
    for vorlage in vorlagen:
        # Der erste Platzhalter läuft durch alle Werte, die übrigen werden gelost.
        erster = re.search(r"{(\w+)}", vorlage).group(1)
        for wert in [zufall.choice(listen[erster])] if einmal else listen[erster]:
            lose = {k: zufall.choice(v) for k, v in listen.items() if v}
            saetze.append(vorlage.format(**(lose | {erster: wert})))
    return saetze


def vorschlaege(thema: str, sprache: str = "de_DE") -> list[str]:
    if thema == "navigation":
        return navigationssaetze(sprache)
    if thema == "umgebung":
        return ortssaetze.saetze(karte.umgebung(), sprache)
    if thema == "ziele":
        return ortssaetze.zielsaetze(karte.ziele(), sprache)
    if thema == "eigene":
        return []
    if thema == "ausdruck":  # Die Stimme soll auch fragen und rufen lernen.
        alle = [s for quelle in ("allgemein", "dialog", "service") for s in vorschlaege(quelle, sprache)]
        rufe, fragen = ([s for s in dict.fromkeys(alle) if s.endswith(z)] for z in "!?")
        paare = [s for paar in zip_longest(fragen, rufe) for s in paar if s]
        return paare
    if thema not in THEMEN:
        raise ValueError(t("Unbekanntes Thema: {thema}", thema=thema))
    zeilen = (pfade.TEXTE / sprache / f"{thema}.txt").read_text(encoding="utf-8").splitlines()
    # Ziffern werden je nach Sprecher verschieden gelesen, deshalb weglassen.
    sauber = dict.fromkeys(" ".join(z.split()) for z in zeilen)
    return [z for z in sauber if z and not any(c.isdigit() or c == "|" for c in z)]


LAENGEN = {  # Anzahl Wörter
    "": ("Jede Länge", 1, 999),
    "kurz": ("Kurz", 1, 6),
    "mittel": ("Mittel", 7, 11),
    "lang": ("Lang", 12, 999),
}


def passt(satz: str, laenge: str) -> bool:
    _, von, bis = LAENGEN[laenge]
    return von <= len(satz.split()) <= bis


ANTEILE = {"navigation": 4, "umgebung": 6, "ziele": 2, "allgemein": 6, "dialog": 3, "service": 2,
           "ausdruck": 3}


def mische(sprache: str, anzahl: int, vorhanden: set[str], laenge: str = "") -> dict[str, list[str]]:
    """Neue Sätze aus allen Themen. Ist ein Thema leer, füllen die anderen auf."""
    vorrat, vergeben = {}, set(vorhanden)
    for thema in reversed(ANTEILE):  # Fragen zuerst, sie stehen auch in anderen Themen
        vorrat[thema] = [s for s in vorschlaege(thema, sprache)
                         if s not in vergeben and passt(s, laenge)]
        if thema == "ausdruck":
            vorrat[thema] = vorrat[thema][:max(anzahl, 1)]
        vergeben.update(vorrat[thema])
    neu: dict[str, list[str]] = {thema: [] for thema in ANTEILE}
    for _ in range(anzahl):
        offen = [thema for thema in ANTEILE if len(neu[thema]) < len(vorrat[thema])]
        if not offen:
            break
        # Das Thema, das am weitesten hinter seinem Anteil liegt.
        thema = min(offen, key=lambda name: (len(neu[name]) + 0.5) / ANTEILE[name])
        neu[thema].append(vorrat[thema][len(neu[thema])])
    return neu


def _kategoriedatei(stil: Stil) -> Path:
    return stil.ordner / "kategorien.json"


def nach_thema(stil: Stil) -> dict[str, list[str]]:
    """Der Textplan, aufgeteilt nach Themen. Unbekannte Sätze sind eigene."""
    bekannt, plan = lies_json(_kategoriedatei(stil)), stil.textplan()
    if any(satz not in bekannt for satz in plan):  # Plan aus einer älteren Fassung
        for thema in THEMEN:
            for satz in vorschlaege(thema, stil.sprache):
                bekannt.setdefault(satz, thema)
    teile: dict[str, list[str]] = {thema: [] for thema in THEMEN}
    for satz in plan:
        teile[bekannt.get(satz, "eigene")].append(satz)
    return teile


def speichere(stil: Stil, teile: dict[str, list[str]]) -> None:
    """Schreibt alle Themen gleichmäßig gemischt in den Textplan."""
    themen: dict[str, str] = {}
    for thema, zeilen in teile.items():
        for satz in zeilen:
            themen.setdefault(" ".join(satz.split()), thema)
    themen.pop("", None)
    groesse = Counter(themen.values())
    gezaehlt: Counter = Counter()
    platz = {}
    for satz, thema in themen.items():
        platz[satz] = (gezaehlt[thema] + 0.5) / groesse[thema]
        gezaehlt[thema] += 1
    stil.setze_textplan(sorted(themen, key=platz.get))
    schreibe_json(_kategoriedatei(stil), themen)


@dataclass(frozen=True)
class Ueberfluessig:
    doppelt: list[str]  # gleicher Satz, nur anders geschrieben oder schon aufgenommen
    aehnlich: list[str]  # nur ein Wort anders als drei andere
    leere: list[Clip]  # Ordner ohne Aufnahme
    mehrfach: int  # Aufnahmen desselben Satzes, sie bleiben

    def __bool__(self) -> bool:
        return bool(self.doppelt or self.aehnlich or self.leere)


AEHNLICHE_BEHALTEN = 3
NAMEN = ("umgebung", "ziele", "eigene")  # Hier macht gerade der eine andere Name den Wert aus.


def _kern(satz: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\w+", satz.lower()))


def finde_ueberfluessige(stil: Stil) -> Ueberfluessig:
    """Nur Sätze ohne Aufnahme. Was gesprochen ist, geht nie verloren."""
    clips = stil.clips()
    fertig = [c.text for c in clips if c.audio.exists()]
    gesehen = {_kern(satz) for satz in fertig}
    muster: Counter = Counter()

    def luecken(kern: tuple[str, ...]) -> list[tuple]:
        return [kern[:i] + ("*",) + kern[i + 1:] for i in range(len(kern))]

    for kern in gesehen:
        muster.update(luecken(kern))
    doppelt, aehnlich = [], []
    for thema, saetze in nach_thema(stil).items():
        for satz in saetze:
            if satz in fertig:
                continue
            kern = _kern(satz)
            if kern in gesehen:
                doppelt.append(satz)
                continue
            if (thema not in NAMEN and len(kern) > 2
                    and max(muster[m] for m in luecken(kern)) >= AEHNLICHE_BEHALTEN):
                aehnlich.append(satz)
                continue
            gesehen.add(kern)
            muster.update(luecken(kern))
    leere = [c for c in clips if not c.audio.exists() and not c.original.exists()
             and {d.name for d in c.ordner.iterdir()} <= {
                 "text.txt", "pruefung.json", "verstanden.json"}]
    return Ueberfluessig(doppelt, aehnlich, leere, len(fertig) - len({_kern(s) for s in fertig}))


def raeume_auf(stil: Stil, weg: Ueberfluessig) -> None:
    teile, streichen = nach_thema(stil), {*weg.doppelt, *weg.aehnlich}
    geplant = set(stil.textplan())
    for clip in weg.leere:
        if clip.audio.exists():
            continue  # inzwischen aufgenommen
        if clip.text and clip.text not in geplant:  # Der Satz selbst bleibt im Plan.
            teile["eigene"].append(clip.text)
        for datei in clip.ordner.iterdir():
            datei.unlink()
        clip.ordner.rmdir()
    speichere(stil, {thema: [s for s in saetze if s not in streichen]
                     for thema, saetze in teile.items()})


def minuten(zeilen: list[str]) -> float:
    return sum(len(z.split()) for z in zeilen) / WOERTER_PRO_MINUTE


def hinweise(text: str) -> list[str]:
    """Warnt vor Texten, die leicht anders gesprochen als geschrieben werden."""
    funde = []
    if re.search(r"\d", text):
        funde.append(t("Zahlen bitte ausschreiben."))
    if re.search(r"\b(z\. ?B|d\. ?h|usw|bzw|Str|km|ca)\b", text):
        funde.append(t("Abkürzungen bitte ausschreiben."))
    if "|" in text:
        funde.append(t("Das Zeichen | ist nicht erlaubt."))
    return funde
