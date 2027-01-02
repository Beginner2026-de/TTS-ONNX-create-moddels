"""Personen und Sprechstile umbenennen, löschen und zurückholen, ohne dass Daten verloren gehen."""

from dataclasses import dataclass
from pathlib import Path

from .. import pfade
from ..sprache import t
from . import export, papierkorb, projekt, training
from .projekt import Person, Stil, lies_json, schreibe_json


def stile(ziel: Person | Stil) -> list[Stil]:
    return ziel.stile() if isinstance(ziel, Person) else [ziel]


def benenne_um(ziel: Person | Stil, name: str) -> None:
    """Ändert nur den angezeigten Namen.

    Der Ordner bleibt, denn ein laufendes Training und seine Speicherstände nennen seinen Pfad.
    """
    name = " ".join(name.split())
    kurz = projekt.ordnername(name)
    if isinstance(ziel, Person):
        datei, andere = ziel.ordner / "person.json", projekt.personen()
        meldung = t("Die Person „{name}“ gibt es schon.", name=name)
    else:
        datei, andere = ziel.ordner / "stil.json", Person(ziel.ordner.parent).stile()
        meldung = t("Den Sprechstil „{name}“ gibt es schon.", name=name)
    if any(a != ziel and projekt.ordnername(a.name) == kurz for a in andere):
        raise ValueError(meldung)
    alt = {stil: stil.handyname for stil in stile(ziel)}
    schreibe_json(datei, lies_json(datei) | {"name": name})
    for stil, vorher in alt.items():
        modell = export.android_datei(stil)
        if modell and modell.name.startswith(f"{vorher}_epoche-"):
            modell.rename(modell.with_name(stil.handyname + modell.name[len(vorher):]))


@dataclass(frozen=True)
class Geloescht:
    name: str
    ordner: Path
    papierkorb: Path


def loesche(ziel: Person | Stil) -> Geloescht:
    """Legt den ganzen Ordner mit allen Aufnahmen und Modellen in den Papierkorb."""
    if any(training.status(stil).laeuft for stil in stile(ziel)):
        raise RuntimeError(t("Hier läuft gerade ein Training. Halte es zuerst an."))
    name = ziel.name
    return Geloescht(name, ziel.ordner, papierkorb.wirf_weg([ziel.ordner])[0])


def hole_zurueck(weg: Geloescht) -> Person | Stil:
    ist_person = weg.ordner.parent == pfade.STIMMEN
    # Inzwischen kann dort etwas Neues mit gleichem Namen liegen. Das bleibt unberührt.
    ordner = projekt.freier_ordner(weg.ordner)
    papierkorb.hole_zurueck(weg.papierkorb, ordner)
    return Person(ordner) if ist_person else Stil(ordner)
