"""Vorlesetexte: Navigationssätze werden erzeugt, allgemeine Sätze liegen in prompts/."""

import random
import re

from .. import pfade

WOERTER_PRO_MINUTE = 130

THEMEN = {
    "navigation": "Navigation",
    "allgemein": "Allgemein",
    "dialog": "Gespräch",
    "service": "Service",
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


def navigationssaetze() -> list[str]:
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


def vorschlaege(thema: str) -> list[str]:
    if thema == "navigation":
        return navigationssaetze()
    if thema not in THEMEN:
        raise ValueError(f"Unbekanntes Thema: {thema}")
    zeilen = (pfade.TEXTE / f"{thema}.txt").read_text(encoding="utf-8").splitlines()
    # Ziffern werden je nach Sprecher verschieden gelesen, deshalb weglassen.
    return [z for z in zeilen if z and not any(c.isdigit() for c in z)]


def minuten(zeilen: list[str]) -> float:
    return sum(len(z.split()) for z in zeilen) / WOERTER_PRO_MINUTE


def hinweise(text: str) -> list[str]:
    """Warnt vor Texten, die leicht anders gesprochen als geschrieben werden."""
    funde = []
    if re.search(r"\d", text):
        funde.append("Zahlen bitte ausschreiben.")
    if re.search(r"\b(z\. ?B|d\. ?h|usw|bzw|Str|km|ca)\b", text):
        funde.append("Abkürzungen bitte ausschreiben.")
    if "|" in text:
        funde.append("Das Zeichen | ist nicht erlaubt.")
    return funde
