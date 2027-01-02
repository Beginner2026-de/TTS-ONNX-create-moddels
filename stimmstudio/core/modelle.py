"""Fertige und zwischengespeicherte ONNX-Modelle finden und sprechen lassen."""

import os
import shutil
import subprocess
import wave
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import pfade, sprache
from ..sprache import t
from . import einstellungen, export, grundmodelle, projekt
from .projekt import Stil


@dataclass(frozen=True)
class Modell:
    datei: Path
    name: str
    stil: Stil | None = None  # None: von Hand geladene Datei

    @property
    def ist_stand(self) -> bool:
        return self.stil is not None and self.datei != export.piper_datei(self.stil)


def _vollstaendig(datei: Path) -> bool:
    return datei.exists() and Path(f"{datei}.json").exists()


def von_stil(stil: Stil) -> list[Modell]:
    """Das fertige Modell, danach die Zwischenstände, neueste zuerst."""
    gefunden = []
    fertig = export.piper_datei(stil)
    if _vollstaendig(fertig):
        gefunden.append(Modell(fertig, t("Fertiges Modell"), stil))
    for datei in sorted((stil.export / "staende").glob("*/epoche-*.onnx"), reverse=True):
        if _vollstaendig(datei):
            start = datetime.strptime(datei.parent.name, "%Y-%m-%d_%H-%M-%S").strftime(
                "%d.%m.%Y %H:%M" if sprache.aktuell() == "de" else "%Y-%m-%d %H:%M")
            epoche = int(datei.stem.split("-")[1])
            gefunden.append(Modell(datei, t("Epoche {epoche}  (Training vom {start})", epoche=epoche, start=start), stil))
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
    export.wandle_fuer_android(ziel, export.android_ordner(modell.stil), modell.stil.sprache)
    return ziel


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
