"""Was liegt auf der Festplatte, wie groß ist es, und was davon darf weg?"""

import time
from dataclasses import dataclass, field
from pathlib import Path

from .. import pfade
from ..sprache import t
from . import erkennung, grundmodelle, modelle, papierkorb, projekt, training
from .projekt import Stil


@dataclass(eq=False)
class Eintrag:
    name: str
    pfade: list[Path] = field(default_factory=list)
    kinder: list["Eintrag"] = field(default_factory=list)
    hinweis: str = ""
    fest: bool = False  # lässt sich hier nicht löschen
    letzter_stand: bool = False  # ohne ihn kann ein Training nicht weitergehen
    modell: modelle.Modell | None = None
    groesse: int = 0

    def miss(self) -> int:
        self.groesse = sum(map(papierkorb.groesse, self.pfade)) + sum(k.miss() for k in self.kinder)
        return self.groesse

    @property
    def loeschbar(self) -> bool:
        """Eine Gruppe nur, wenn alles darin weg darf."""
        return all(k.loeschbar for k in self.kinder) if self.kinder else not self.fest


def _geladen(modell, hinweis: str = "") -> Eintrag | None:
    """Ein Modell aus dem Internet, auch ein angefangener Download."""
    teile = getattr(modell, "teile", (modell,))
    da = [p for teil in teile for p in (teil.datei, teil.teil) if p.exists()]
    if not da:
        return None
    laedt = any(p.suffix == ".teil" and time.time() - p.stat().st_mtime < 60 for p in da)
    if laedt:
        hinweis = t("wird gerade geladen")
    elif not modell.vorhanden:
        hinweis = t("angefangener Download")
    return Eintrag(modell.name, da, hinweis=hinweis, fest=laedt)


def _training(stil: Stil) -> list[Eintrag]:
    laeuft, gefunden = training.status(stil).laeuft, []
    versionen = sorted((stil.training / "lightning_logs").glob("version_*"),
                       key=lambda o: int(o.name.split("_")[1]), reverse=True)
    for nummer, ordner in enumerate(versionen):
        fest = laeuft and nummer == 0
        staende = []
        for datei in sorted((ordner / "checkpoints").glob("*.ckpt"),
                            key=lambda d: d.stat().st_mtime, reverse=True):
            letzter = datei.stem == "last"
            staende.append(Eintrag(
                t("Letzter Stand") if letzter else t(
                    "Nach {epoche} Epochen", epoche=int(datei.stem.split("-")[0].split("=")[1]) + 1),
                [datei], fest=fest, letzter_stand=letzter,
                hinweis=t("zum Weitertrainieren") if letzter else ""))
        if staende:
            gefunden.append(Eintrag(
                t("Training vom {start}", start=modelle.startzeit(modelle.lauf_von(stil, ordner))),
                kinder=staende, hinweis=t("läuft gerade") if fest else ""))
    return gefunden


def _stil(person: str, stil: Stil) -> Eintrag:
    laeuft = training.status(stil).laeuft
    fertige = [
        Eintrag(m.name, modelle.dateien(m), modell=m,
                hinweis=t("✓ fürs Handy gewählt") if m.handy else "")
        for m in modelle.von_stil(stil)]
    teile = [Eintrag(t("Aufnahmen"), [stil.daten], fest=True, hinweis=t("bleiben immer erhalten"))]
    if fertige:
        teile.append(Eintrag(t("Erzeugte Modelle"), kinder=fertige))
    if staende := _training(stil):
        teile.append(Eintrag(t("Speicherstände aus dem Training"), kinder=staende))
    if (stil.training / "cache").exists():
        teile.append(Eintrag(t("Zwischenspeicher"), [stil.training / "cache"], fest=laeuft,
                             hinweis=t("entsteht beim nächsten Training neu")))
    return Eintrag(f"{person}  ›  {stil.name}", kinder=teile)


def uebersicht() -> list[Eintrag]:
    aktiv = erkennung.aktiv()
    gruppen = [
        Eintrag(t("Spracherkennung"), kinder=list(filter(None, (
            _geladen(m, t("wird benutzt") if m == aktiv else "") for m in erkennung.katalog())))),
        Eintrag(t("Grundmodelle"), kinder=list(filter(None, map(_geladen, grundmodelle.katalog())))),
        Eintrag(t("Fertige Stimmen zum Probehören"), kinder=[
            Eintrag(m.name, modelle.dateien(m), modell=m) for m in modelle.fertige_stimmen()]),
        *(_stil(p.name, s) for p in projekt.personen() for s in p.stile()),
        Eintrag(t("Programm und Trainingspaket"), [pfade.WURZEL / ".venv", pfade.WURZEL / "tools"],
                fest=True, hinweis=t("wird gebraucht")),
    ]
    gruppen = [g for g in gruppen if g.kinder or g.pfade]
    for g in gruppen:
        g.miss()
    return gruppen


def loesche(auswahl: list[Eintrag]) -> None:
    """Legt einzelne Einträge in den Papierkorb. Gruppen müssen schon aufgelöst sein."""
    if any(e.fest or e.kinder for e in auswahl):
        raise ValueError(t("Das wird gerade gebraucht und lässt sich nicht löschen."))
    modelle.loesche([e.modell for e in auswahl if e.modell])
    for e in auswahl:
        if not e.modell:
            papierkorb.wirf_weg(e.pfade)
