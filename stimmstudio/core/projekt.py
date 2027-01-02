"""Ordnerbaum der Stimmen: stimmen/<person>/<stil>/trainingsdaten/0001/{audio.wav,text.txt}."""

import hashlib
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from .. import pfade, sprache
from ..sprache import t

UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
# Name in der eigenen Sprache, Stimme in eSpeak, englischer Name für die Android-Apps
SPRACHEN = {
    "de_DE": ("Deutsch", "de", "German"),
    "en_US": ("English (US)", "en-us", "English"),
    "en_GB": ("English (UK)", "en-gb-x-rp", "English"),
    "es_ES": ("Español", "es", "Spanish"),
    "fr_FR": ("Français", "fr", "French"),
    "it_IT": ("Italiano", "it", "Italian"),
    "pt_BR": ("Português (Brasil)", "pt-br", "Portuguese"),
}


def standardsprache() -> str:
    """Stimmsprache, die zur Oberfläche passt."""
    return next(s for s in SPRACHEN if s.startswith(sprache.aktuell()))


def ordnername(name: str) -> str:
    """Macht aus einem Namen einen sicheren Ordnernamen."""
    text = unicodedata.normalize("NFC", name).lower().translate(UMLAUTE)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if not text:
        raise ValueError(t("Der Name braucht mindestens einen Buchstaben oder eine Zahl."))
    return text


def freier_ordner(wunsch: Path) -> Path:
    """Hängt eine Zahl an, wenn der Ordner schon belegt ist, etwa von jemandem mit neuem Namen."""
    ordner, nummer = wunsch, 2
    while ordner.exists():
        ordner, nummer = wunsch.with_name(f"{wunsch.name}-{nummer}"), nummer + 1
    return ordner


def lies_json(pfad: Path) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def schreibe_json(pfad: Path, daten: dict) -> None:
    """Erst daneben schreiben, damit andere Prozesse nie eine halbe Datei lesen."""
    neu = pfad.with_name(f"{pfad.name}.{os.getpid()}.neu")
    neu.write_text(json.dumps(daten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    neu.replace(pfad)


@lru_cache(maxsize=10000)
def _pruefsumme(pfad: Path, _geaendert: int, _groesse: int) -> str:
    with pfad.open("rb") as datei:
        return hashlib.file_digest(datei, "sha1").hexdigest()


@dataclass(frozen=True)
class Clip:
    ordner: Path

    @property
    def nummer(self) -> str:
        return self.ordner.name

    @property
    def original(self) -> Path:
        """Unveränderte Aufnahme."""
        return self.ordner / "original.wav"

    @property
    def audio(self) -> Path:
        """Bearbeitete Fassung, mit der trainiert wird."""
        return self.ordner / "audio.wav"

    @property
    def ungefiltert(self) -> Path:
        """Fassung vor dem Rauschfilter. Es gibt sie nur, solange der Filter angewendet ist."""
        return self.ordner / "ohne_filter.wav"

    @property
    def stand(self) -> str:
        """Ändert sich nur mit dem Ton selbst, nicht beim Kopieren oder Zurückspielen."""
        s = self.audio.stat()
        return _pruefsumme(self.audio, s.st_mtime_ns, s.st_size)

    @property
    def text(self) -> str:
        datei = self.ordner / "text.txt"
        return datei.read_text(encoding="utf-8").strip() if datei.exists() else ""

    @property
    def stil(self) -> "Stil":
        return Stil(self.ordner.parent.parent)

    def setze_text(self, text: str) -> None:
        (self.ordner / "text.txt").write_text(" ".join(text.split()) + "\n", encoding="utf-8")


@dataclass(frozen=True)
class Stil:
    ordner: Path

    @property
    def info(self) -> dict:
        return lies_json(self.ordner / "stil.json")

    @property
    def name(self) -> str:
        return self.info.get("name", self.ordner.name)

    @property
    def sprache(self) -> str:
        return self.info.get("sprache", "de_DE")

    @property
    def espeak(self) -> str:
        return SPRACHEN[self.sprache][1]

    @property
    def modellname(self) -> str:
        """Dateiname nach Piper-Schema, z. B. de_DE-anna_ruhig-medium."""
        stimme = f"{self.ordner.parent.name}_{self.ordner.name}".replace("-", "_")
        return f"{self.sprache}-{stimme}-medium"

    @property
    def handyname(self) -> str:
        """Anfang des Dateinamens fürs Handy, aus den angezeigten Namen."""
        return f"{ordnername(Person(self.ordner.parent).name)}-{ordnername(self.name)}"

    @property
    def daten(self) -> Path:
        return self.ordner / "trainingsdaten"

    @property
    def training(self) -> Path:
        return self.ordner / "training"

    @property
    def export(self) -> Path:
        return self.ordner / "export"

    def clips(self) -> list[Clip]:
        if not self.daten.exists():
            return []
        ordner = [o for o in self.daten.iterdir() if o.is_dir() and o.name.isdigit()]
        return [Clip(o) for o in sorted(ordner, key=lambda o: int(o.name))]

    def neuer_clip(self, text: str) -> Clip:
        nummer = max((int(c.nummer) for c in self.clips()), default=0) + 1
        clip = Clip(self.daten / f"{nummer:04d}")
        clip.ordner.mkdir(parents=True)
        clip.setze_text(text)
        return clip

    # Textplan: ein Satz pro Zeile
    def textplan(self) -> list[str]:
        datei = self.ordner / "textplan.txt"
        if not datei.exists():
            return []
        return [z.strip() for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]

    def setze_textplan(self, zeilen: list[str]) -> None:
        sauber = dict.fromkeys(" ".join(z.split()) for z in zeilen if z.strip())
        (self.ordner / "textplan.txt").write_text(
            "".join(z + "\n" for z in sauber), encoding="utf-8"
        )

    def offene_texte(self) -> list[str]:
        fertig = {c.text for c in self.clips() if c.audio.exists()}
        return [t for t in self.textplan() if t not in fertig]


@dataclass(frozen=True)
class Person:
    ordner: Path

    @property
    def name(self) -> str:
        return lies_json(self.ordner / "person.json").get("name", self.ordner.name)

    def stile(self) -> list[Stil]:
        return [Stil(d.parent) for d in sorted(self.ordner.glob("*/stil.json"))]

    def neuer_stil(self, name: str, sprache: str = "de_DE") -> Stil:
        if sprache not in SPRACHEN:
            raise ValueError(t("Unbekannte Sprache: {sprache}", sprache=sprache))
        kurz = ordnername(name)
        if any(ordnername(s.name) == kurz for s in self.stile()):
            raise ValueError(t("Den Sprechstil „{name}“ gibt es schon.", name=name))
        stil = Stil(freier_ordner(self.ordner / kurz))
        for unterordner in (stil.daten, stil.training, stil.export):
            unterordner.mkdir(parents=True)
        schreibe_json(
            stil.ordner / "stil.json",
            {"name": name.strip(), "sprache": sprache, "angelegt": date.today().isoformat()},
        )
        return stil


def personen() -> list[Person]:
    return [Person(d.parent) for d in sorted(pfade.STIMMEN.glob("*/person.json"))]


def neue_person(name: str, einverstanden: bool) -> Person:
    if not einverstanden:
        raise ValueError(t("Ohne Einverständnis der Person darf keine Stimme angelegt werden."))
    kurz = ordnername(name)
    if any(ordnername(p.name) == kurz for p in personen()):
        raise ValueError(t("Die Person „{name}“ gibt es schon.", name=name))
    person = Person(freier_ordner(pfade.STIMMEN / kurz))
    person.ordner.mkdir(parents=True)
    schreibe_json(
        person.ordner / "person.json",
        {"name": name.strip(), "einverstanden_am": date.today().isoformat()},
    )
    return person


def _finde(auswahl: list, name: str):
    """Nach Ordner, sonst nach angezeigtem Namen. Nach dem Umbenennen sind sie verschieden."""
    kurz = ordnername(name)
    return next((a for a in auswahl if a.ordner.name == kurz), None) or next(
        (a for a in auswahl if ordnername(a.name) == kurz), None)


def finde_person(name: str) -> Person:
    if gefunden := _finde(personen(), name):
        return gefunden
    raise ValueError(t("Person nicht gefunden: {name}", name=name))


def finde_stil(person: str, stil: str) -> Stil:
    if gefunden := _finde(finde_person(person).stile(), stil):
        return gefunden
    raise ValueError(t("Nicht gefunden: {person} / {stil}", person=person, stil=stil))
