"""Abwechslungsreiche Navigationssätze mit Namen aus der eigenen Umgebung."""

import random
import re

from .erkennung import zahlwort

KURZ = {  # Abgekürzte Namen spricht jeder anders, deshalb ausschreiben.
    "de": {"Dr.": "Doktor", "St.": "Sankt", "Prof.": "Professor", "Bgm.": "Bürgermeister"},
    "en": {"St.": "Saint", "Dr.": "Doctor"},
}
GESCHLECHT = (  # letztes Wortstück eines deutschen Straßennamens
    ("f", r"(straße|strasse|allee|gasse|chaussee|brücke|promenade|twiete|meile|zeile|achse|tangente)"),
    ("m", r"(weg|platz|ring|damm|wall|steig|pfad|graben|markt|bogen|stieg|kamp|zubringer)"),
    ("n", r"(ufer|tor)"),
)
ARTIKEL = {"f": ("die", "die", "der"), "m": ("der", "den", "dem"), "n": ("das", "das", "dem")}
EIGENSCHAFT = re.compile(
    r"^(Alt|Neu|Hoh|Breit|Groß|Klein|Lang|Grün|Ober|Unter|Mittler|Äußer|Inner|Rot|Weiß|Schwarz|"
    r"Kurz|Krumm|Nass)(e|er|es)(?= )")
ANDERE = {  # So beginnen Straßennamen, die in die Satzvorlagen passen.
    "es": {"Calle": "la calle", "Avenida": "la avenida", "Carretera": "la carretera",
           "Plaza": "la plaza", "Ronda": "la ronda", "Paseo": "el paseo", "Camino": "el camino",
           "Gran": "la Gran"},
    "fr": {"Rue": "la rue", "Avenue": "l'avenue", "Boulevard": "le boulevard",
           "Route": "la route", "Place": "la place", "Chemin": "le chemin", "Quai": "le quai",
           "Cours": "le cours", "Allée": "l'allée", "Pont": "le pont"},
    "it": {"Via": "via", "Viale": "viale", "Corso": "corso", "Piazza": "piazza",
           "Strada": "strada", "Largo": "largo"},
    "pt": {w: w for w in ("Rua", "Avenida", "Rodovia", "Estrada", "Praça", "Travessa")},
}


def sprechbar(name: str, sprache: str) -> str | None:
    """Name ohne Abkürzungen und Zusätze. None: lässt sich nicht eindeutig vorlesen."""
    name = re.split(r"[/(;,]", name)[0].strip()
    for kurz, lang in KURZ.get(sprache[:2], {}).items():
        name = re.sub(re.escape(kurz) + r"(?=[-\s])", lang, name)
    return name if name and not re.search(r"[\d.|{}]", name) else None


def nummer(ref: str, sprache: str) -> str | None:
    """„A 40“ wird zu „A vierzig“."""
    fund = re.fullmatch(r"([A-Z]{1,3})[ -]?(\d{1,4})", ref)
    return f"{' '.join(fund[1])} {zahlwort(int(fund[2]), sprache)}" if fund else None


def faelle(name: str) -> tuple[str, str, str]:
    """Deutscher Straßenname mit Artikel: wer, wen, wem."""
    art = next((g for g, muster in GESCHLECHT if re.search(muster + "$", name, re.IGNORECASE)), None)
    if art is None or re.match(r"(Am|An|Auf|Im|In|Zum|Zur|Unter|Hinter|Vor|Bei) ", name):
        return f"die Straße {name}", f"die Straße {name}", f"der Straße {name}"
    wer, wen, wem = ARTIKEL[art]
    schwach = EIGENSCHAFT.sub(r"\1e", name)
    gebeugt = EIGENSCHAFT.sub(r"\1en", name)
    return f"{wer} {schwach}", f"{wen} {gebeugt if art == 'm' else schwach}", f"{wem} {gebeugt}"


STRASSE = [
    "In {e} {r} abbiegen auf {wen}.",
    "Biegen Sie {r} ab auf {wen}.",
    "An der nächsten Ampel {r} auf {wen}.",
    "Nach der Brücke {r} auf {wen} fahren.",
    "Folgen Sie {wem} für {strecke}.",
    "Bleiben Sie auf {wem}.",
    "Fahren Sie geradeaus weiter auf {wem}.",
    "Auf {wem} stockt der Verkehr.",
    "Achtung, Unfall auf {wem}.",
    "Wegen einer Baustelle ist {wer} gesperrt.",
    "Im Kreisverkehr die {a} Ausfahrt auf {wen} nehmen.",
    "Möchten Sie {wen} lieber umfahren?",
    "Jetzt {r} abbiegen, dann sind Sie auf {wem}.",
    "Auf {wem} gilt Tempo {tempo}.",
    "{Wer} ist wieder frei.",
]
ORT = [
    "In {e} {r} halten Richtung {ort}.",
    "Folgen Sie der Beschilderung nach {ort}.",
    "Bis {ort} sind es noch {km} Kilometer.",
    "Die Route über {ort} ist {min} Minuten schneller.",
    "Möchten Sie lieber über {ort} fahren?",
    "Nehmen Sie an der Gabelung den {seite} Fahrstreifen nach {ort}.",
    "Sie erreichen {ort} in {min} Minuten.",
    "Vor {ort} gibt es {min} Minuten Stau.",
    "In {ort} ist die Tankstelle noch geöffnet.",
]
AUTOBAHN = [
    "Fahren Sie auf die {nr} Richtung {ort}.",
    "Bleiben Sie für {strecke} auf der {nr}.",
    "In {e} {r} halten, auf die {nr} Richtung {ort}.",
    "Auf der {nr} liegen Gegenstände auf der Fahrbahn.",
    "Die {nr} ist Richtung {ort} gesperrt.",
]
BUNDESSTRASSE = [
    "Folgen Sie der {nr} Richtung {ort}.",
    "In {e} {r} abbiegen auf die {nr}.",
    "Auf der {nr} dauert es {min} Minuten länger.",
]
AUSFAHRT = [
    "Nehmen Sie die Ausfahrt {name}.",
    "In {e} die Ausfahrt {name} nehmen.",
    "Die Ausfahrt {name} ist gesperrt, fahren Sie weiter bis {ort}.",
]
KREUZ = ["Am {name} {r} halten Richtung {ort}.", "Am {name} auf die {nr} wechseln."]


ZIEL = {  # Das Ziel steht allein, damit jeder Name ohne Beugung passt.
    "de": ["Neues Ziel: {ziel}.", "{ziel}, noch {min} Minuten.", "Möchten Sie die Route starten, Ziel {ziel}?",
           "Sie haben Ihr Ziel erreicht: {ziel}.", "{ziel} ist als Favorit gespeichert.",
           "Zwischenziel {ziel} hinzugefügt."],
    "en": ["New destination: {ziel}.", "{ziel}, {min} minutes to go.", "Would you like to start the route to {ziel}?",
           "You have arrived: {ziel}.", "{ziel} has been saved as a favorite.", "Stopover added: {ziel}."],
    "es": ["Nuevo destino: {ziel}.", "{ziel}, faltan {min} minutos.", "¿Desea iniciar la ruta, destino {ziel}?",
           "Ha llegado a su destino: {ziel}.", "{ziel} se ha guardado en favoritos.", "Parada añadida: {ziel}."],
    "fr": ["Nouvelle destination : {ziel}.", "{ziel}, encore {min} minutes.", "Voulez-vous démarrer l'itinéraire, destination {ziel} ?",
           "Vous êtes arrivé : {ziel}.", "{ziel} est enregistré dans les favoris.", "Étape ajoutée : {ziel}."],
    "it": ["Nuova destinazione: {ziel}.", "{ziel}, ancora {min} minuti.", "Vuole avviare il percorso, destinazione {ziel}?",
           "Siete arrivati: {ziel}.", "{ziel} è salvato nei preferiti.", "Tappa aggiunta: {ziel}."],
    "pt": ["Novo destino: {ziel}.", "{ziel}, faltam {min} minutos.", "Deseja iniciar a rota, destino {ziel}?",
           "Você chegou: {ziel}.", "{ziel} foi salvo nos favoritos.", "Parada adicionada: {ziel}."],
}


def zielsaetze(ziele: list[str], sprache: str) -> list[str]:
    zufall = random.Random(1)
    liste = [v.format(ziel=ziel, min=zahlwort(zufall.randint(3, 59), sprache))
             for v in ZIEL[sprache[:2]] for ziel in ziele]
    return [satz[0].upper() + satz[1:] for satz in dict.fromkeys(liste)]


def _deutsch(u: dict, zufall: random.Random) -> list[str]:
    from .texte import AUSFAHRTEN, ENTFERNUNGEN, ORTE
    orte = u["orte"] or ORTE

    def satz(vorlage: str, **werte: str) -> str:
        return vorlage.format(**({
            "e": zufall.choice(ENTFERNUNGEN), "r": zufall.choice(["links", "rechts"]),
            "a": zufall.choice(AUSFAHRTEN), "ort": zufall.choice(orte),
            "seite": zufall.choice(["linken", "rechten"]),
            "strecke": zufall.choice(["einen Kilometer", "zwei Kilometer", "vier Kilometer",
                                      "achthundert Meter", "neun Kilometer"]),
            "km": zahlwort(zufall.randint(2, 99), "de_DE"),
            "min": zahlwort(zufall.randint(2, 45), "de_DE"),
            "tempo": zufall.choice(["dreißig", "fünfzig", "siebzig"]),
            "nr": zufall.choice(u["autobahnen"] or ["A eins"]),
        } | werte))

    def reihum(vorlagen: list[str], namen: list[str], anzahl: int, werte) -> list[str]:
        """Jeder Name kommt `anzahl`-mal vor, immer in anderen Satzarten."""
        saetze, stelle = [], zufall.randrange(len(vorlagen))
        for name in namen * anzahl:
            saetze.append(satz(vorlagen[stelle % len(vorlagen)], **werte(name)))
            stelle += 1 if len(namen) % len(vorlagen) else zufall.randint(1, 2)
        return saetze

    def strasse(name: str) -> dict:
        wer, wen, wem = faelle(name)
        return {"wer": wer, "wen": wen, "wem": wem, "Wer": wer[0].upper() + wer[1:]}

    return (
        reihum(STRASSE, u["strassen"], 2, strasse)
        + reihum(ORT, u["orte"], 2, lambda n: {"ort": n})
        + reihum(AUTOBAHN, u["autobahnen"], 3, lambda n: {"nr": n})
        + reihum(BUNDESSTRASSE, u["bundesstrassen"], 2, lambda n: {"nr": n})
        + reihum(AUSFAHRT, u["ausfahrten"], 1, lambda n: {"name": n})
        + reihum(KREUZ, u["kreuze"] if u["autobahnen"] else [], 1, lambda n: {"name": n})
    )


def _andere(u: dict, sprache: str, zufall: random.Random) -> list[str]:
    from .texte import bausteine, fuelle
    b, anfang = bausteine(sprache), ANDERE.get(sprache[:2])
    strassen = []
    for name in u["strassen"]:
        erstes, _, rest = name.partition(" ")
        if anfang is None:
            strassen.append(name)
        elif erstes in anfang and rest:
            strassen.append(f"{anfang[erstes]} {rest}")
    listen = b | {"strassen": strassen, "orte": u["orte"] or b["orte"]}
    nummern = [n for n in u["autobahnen"] if sprache != "fr_FR" or n.startswith("A ")]
    eigene = [v for v in b["vorlagen"] if ("{strasse}" in v and strassen) or ("{ort}" in v and u["orte"])]
    saetze = fuelle(eigene, listen, zufall)
    saetze += [v.format(autobahn=n, ort=o) for v in b["autobahn"] for n in nummern
               for o in zufall.sample(listen["orte"], min(3, len(listen["orte"])))]
    # Jeden Namen mindestens einmal, auch wenn die Vorlagen mit der Entfernung beginnen.
    for name in strassen + (u["orte"] or []):
        art = "strasse" if name in strassen else "ort"
        vorlage = zufall.choice([v for v in eigene if f"{{{art}}}" in v])
        saetze += fuelle([vorlage], listen | {{"strasse": "strassen", "ort": "orte"}[art]: [name]},
                         zufall, einmal=True)
    return saetze


def saetze(umgebung: dict, sprache: str) -> list[str]:
    """Immer dieselbe gemischte Liste, solange die Umgebung gleich bleibt."""
    if not umgebung:
        return []
    zufall = random.Random(1)
    u = {art: list(dict.fromkeys(filter(None, (sprechbar(n, sprache) for n in umgebung.get(art, [])))))
         for art in ("strassen", "orte", "ausfahrten", "kreuze")}
    for art in ("autobahnen", "bundesstrassen"):
        u[art] = list(dict.fromkeys(filter(None, (nummer(n, sprache) for n in umgebung.get(art, [])))))
    if sprache == "de_DE":  # Manche Strecken tragen beide Nummern.
        for art, buchstabe in (("autobahnen", "A "), ("bundesstrassen", "B ")):
            u[art] = [n for n in u[art] if n.startswith(buchstabe)]
    liste = _deutsch(u, zufall) if sprache == "de_DE" else _andere(u, sprache, zufall)
    liste = list(dict.fromkeys(liste))
    zufall.shuffle(liste)
    return liste
