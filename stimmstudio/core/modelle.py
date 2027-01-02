"""Fertige und zwischengespeicherte ONNX-Modelle finden und sprechen lassen."""

import os
import shutil
import subprocess
import time
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import pfade, sprache
from ..sprache import t
from . import einstellungen, export, grundmodelle, papierkorb, projekt, training
from .projekt import Stil, lies_json, schreibe_json

ZEIT = "%Y-%m-%d_%H-%M-%S"  # so heißen die Ordner unter export/staende


@dataclass(frozen=True)
class Modell:
    datei: Path
    name: str
    stil: Stil | None = None  # None: von Hand geladene Datei
    handy: bool = False  # liegt gerade im Ordner fürs Handy

    @property
    def ist_stand(self) -> bool:
        return self.stil is not None and self.datei != export.piper_datei(self.stil)


def _vollstaendig(datei: Path) -> bool:
    return datei.exists() and Path(f"{datei}.json").exists()


def zeitpunkt(zeit: datetime) -> str:
    return zeit.strftime("%d.%m.%Y %H:%M" if sprache.aktuell() == "de" else "%Y-%m-%d %H:%M")


def name_des_stands(epoche: int, lauf: str) -> str:
    """So heißt ein Modell überall im Programm."""
    return t("Epoche {epoche}, Training vom {start}", epoche=epoche, start=startzeit(lauf))


def startzeit(lauf: str) -> str:
    return zeitpunkt(datetime.strptime(lauf, ZEIT))


def epoche_von(datei: Path) -> int:
    return int(datei.stem.split("-")[1])


def _herkunft(stil: Stil) -> Path:
    return stil.export / "handy.json"


def handy_name(stil: Stil) -> str | None:
    """Aus welchem Training und welcher Epoche das Modell fürs Handy stammt."""
    datei = export.piper_datei(stil)
    if not _vollstaendig(datei):
        return None
    if h := lies_json(_herkunft(stil)):
        return name_des_stands(h["epoche"], h["training"])
    return t("Modell vom {zeit}, Epoche unbekannt",
             zeit=zeitpunkt(datetime.fromtimestamp(datei.stat().st_mtime)))


def von_stil(stil: Stil) -> list[Modell]:
    """Alle Zwischenstände, neueste zuerst. Das fürs Handy ist markiert."""
    gefunden, h = [], lies_json(_herkunft(stil))
    for datei in sorted((stil.export / "staende").glob("*/epoche-*.onnx"), reverse=True):
        if _vollstaendig(datei):
            epoche, lauf = epoche_von(datei), datei.parent.name
            gefunden.append(Modell(datei, name_des_stands(epoche, lauf), stil,
                                   h == {"epoche": epoche, "training": lauf}))
    if not any(m.handy for m in gefunden) and (name := handy_name(stil)):
        gefunden.insert(0, Modell(export.piper_datei(stil), name, stil, True))
    return gefunden


def fertige_stimmen() -> list[Modell]:
    return [
        Modell(grundmodelle.stimme(m), f"{m.name} ({projekt.SPRACHEN[m.sprache][0]})")
        for m in grundmodelle.katalog() if grundmodelle.stimme_vorhanden(m)
    ]


def geladene() -> list[Modell]:
    dateien = [Path(d) for d in einstellungen.lies("fremde_modelle", [])]
    return [Modell(d, d.stem) for d in dateien if _vollstaendig(d)]


def alle(zuerst: Stil | None = None) -> list[Modell]:
    stile = [s for p in projekt.personen() for s in p.stile()]
    stile.sort(key=lambda s: s != zuerst)
    return [m for s in stile for m in von_stil(s)] + fertige_stimmen() + geladene()


def lade_datei(datei: Path) -> None:
    """Merkt sich ein ONNX-Modell von außerhalb."""
    datei = Path(datei).resolve()
    if not _vollstaendig(datei):
        raise ValueError(t("Neben dem Modell fehlt die Datei {name}.json.", name=datei.name))
    bisher = einstellungen.lies("fremde_modelle", [])
    einstellungen.setze("fremde_modelle", list(dict.fromkeys([*bisher, str(datei)])))


def wandle_stand(checkpoint: Path, ziel: Path, config: Path) -> None:
    """Checkpoint nach ONNX, ohne die Grafikkarte zu belegen."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    teil = ziel.with_suffix(".teil")
    try:
        subprocess.run(
            [str(pfade.PYTHON), "-m", "piper_tts.train.export_onnx",
             "--checkpoint", str(checkpoint), "--output-file", str(teil)],
            cwd=pfade.WURZEL, check=True, env=os.environ | {"CUDA_VISIBLE_DEVICES": ""},
        )
        shutil.copyfile(config, f"{ziel}.json")
        teil.replace(ziel)
    finally:
        teil.unlink(missing_ok=True)


def uebernimm(modell: Modell) -> Path:
    """Macht einen Zwischenstand zum fertigen Modell für PC und Handy."""
    if not modell.ist_stand:
        raise ValueError(t("Das geht nur mit einem Zwischenstand."))
    ziel = export.piper_datei(modell.stil)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(modell.datei, ziel)
    shutil.copyfile(f"{modell.datei}.json", f"{ziel}.json")
    stil, epoche, lauf = modell.stil, epoche_von(modell.datei), modell.datei.parent.name
    # Eindeutig, denn VoxSherpa lehnt ein zweites Modell mit gleichem Namen ab.
    name = f"{stil.ordner.parent.name}-{stil.ordner.name}_epoche-{epoche}_{lauf[:16]}.onnx"
    neu = export.android_ordner(stil) / name
    export.wandle_fuer_android(ziel, neu, stil.sprache)
    for alt in export.android_ordner(stil).glob("*.onnx"):
        if alt != neu:
            alt.unlink()
    schreibe_json(_herkunft(stil), {"epoche": epoche, "training": lauf})
    return ziel


def lauf_von(stil: Stil, ordner: Path) -> str:
    """Zu welchem Training gehört ein Ordner version_N? Er entsteht kurz nach dem Start."""
    datei = ordner / "hparams.yaml"
    beginn = (datei if datei.exists() else ordner).stat().st_mtime
    lauf = lies_json(stil.training / "lauf.json")
    if lauf and 0 <= beginn - lauf["gestartet"] < 600:
        return lauf["staende"]  # auch nach „Fortsetzen“ der erste Start
    laeufe = [o.name for o in (stil.export / "staende").glob("*") if o.is_dir()]
    abstand = {n: beginn - datetime.strptime(n, ZEIT).timestamp() for n in laeufe}
    passend = [n for n in laeufe if 0 <= abstand[n] < 180]
    return max(passend, default=time.strftime(ZEIT, time.localtime(beginn)))


def neuer_speicherstand(stil: Stil) -> bool:
    """Hat das Training weiter gelernt, als man schon anhören kann?"""
    letzter = training.letzter_checkpoint(stil)
    staende = [d.stat().st_mtime for d in (stil.export / "staende").glob("*/epoche-*.onnx")]
    # Ein regulärer Zwischenstand ist erst kurz nach seinem Speicherstand fertig umgewandelt.
    return letzter is not None and letzter.stat().st_mtime > max(staende, default=0)


def hole_stand(stil: Stil, checkpoint: Path | None = None) -> Modell:
    """Macht einen Speicherstand aus dem Training anhörbar, im Normalfall den neuesten."""
    import torch

    checkpoint = checkpoint or training.letzter_checkpoint(stil)
    if checkpoint is None:
        raise ValueError(t("Es gibt noch keinen Speicherstand. Der erste kommt nach 10 Epochen."))
    config = stil.training / "config.json"
    if not config.exists():
        raise FileNotFoundError(t("Die config.json aus dem Training fehlt."))
    lauf = lauf_von(stil, checkpoint.parent.parent)
    epoche = torch.load(checkpoint, map_location="cpu", mmap=True, weights_only=False)["epoch"] + 1
    ziel = stil.export / "staende" / lauf / f"epoche-{epoche:05d}.onnx"
    wandle_stand(checkpoint, ziel, config)
    return Modell(ziel, name_des_stands(epoche, lauf), stil)


def dateien(modell: Modell) -> list[Path]:
    """Was beim Löschen in den Papierkorb kommt. Von Hand geladene Dateien bleiben liegen."""
    if modell.datei in {m.datei for m in geladene()}:
        return []
    eigene = [modell.datei, Path(f"{modell.datei}.json")]
    if modell.stil and not modell.ist_stand:
        eigene += [export.android_ordner(modell.stil), _herkunft(modell.stil)]
    return eigene


def loesche(auswahl: list[Modell]) -> None:
    """Das Modell fürs Handy ist eine eigene Kopie und bleibt, wenn nur sein Stand gelöscht wird."""
    for modell in auswahl:
        papierkorb.wirf_weg(dateien(modell))
    weg = {str(m.datei) for m in auswahl}
    bisher = einstellungen.lies("fremde_modelle", [])
    if weg & set(bisher):
        einstellungen.setze("fremde_modelle", [d for d in bisher if d not in weg])


class Sprecher:
    """Hält die zuletzt benutzten Stimmen im Speicher, damit Umschalten schnell geht."""

    PLAETZE = 4

    def __init__(self) -> None:
        self._stimmen: dict = {}

    def sprich(self, datei: Path, text: str, ziel: Path) -> Path:
        try:
            from piper_tts import PiperVoice
        except ImportError as fehler:
            raise RuntimeError(t("Das Trainingspaket ist noch nicht installiert (Einstellungen, „Einrichten“).")) from fehler
        schluessel = (datei, datei.stat().st_mtime_ns)
        stimme = self._stimmen.pop(schluessel, None) or PiperVoice.load(str(datei))
        self._stimmen[schluessel] = stimme
        while len(self._stimmen) > self.PLAETZE:
            self._stimmen.pop(next(iter(self._stimmen)))
        with wave.open(str(ziel), "wb") as ausgabe:
            stimme.synthesize_wav(text, ausgabe)
        return ziel
