"""Prüft, ob der PC bereit ist."""

import shutil
import subprocess
from dataclasses import dataclass

from .. import pfade
from ..sprache import t


BEFEHL = "sudo pacman -S --needed ffmpeg git uv base-devel"


@dataclass(frozen=True)
class Pruefung:
    name: str
    ok: bool
    detail: str


def grafikkarte() -> tuple[str, int] | None:
    """Name und Speicher in MiB."""
    if not shutil.which("nvidia-smi"):
        return None
    lauf = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=False,
    )
    if lauf.returncode != 0 or "," not in lauf.stdout:
        return None
    name, speicher = lauf.stdout.splitlines()[0].rsplit(",", 1)
    return name.strip(), int(speicher)


def training_bereit() -> bool:
    ausrichtung = pfade.PIPER / "src/piper_tts/train/vits/monotonic_align/monotonic_align"
    # Dateien statt Importe prüfen: So zählt auch, was seit dem Programmstart dazukam.
    pakete = next((pfade.WURZEL / ".venv/lib").glob("python*/site-packages"), None)
    return (
        pakete is not None
        and (pakete / "torch").is_dir()
        and any(pakete.glob("piper_tts-*.dist-info"))
        and any(ausrichtung.glob("core*.so"))
        and any((pfade.PIPER / "src/piper_tts").glob("espeakbridge*.so"))
    )


def pruefe() -> list[Pruefung]:
    karte = grafikkarte()
    frei = shutil.disk_usage(pfade.WURZEL).free / 1e9
    werkzeuge = [w for w in ("ffmpeg", "git", "uv", "gcc", "g++") if not shutil.which(w)]
    bereit = training_bereit()
    fehlt = t("Es fehlt: {programme}.", programme=", ".join(werkzeuge))
    if shutil.which("pacman"):
        fehlt += " " + t("Im Terminal: {befehl}", befehl=BEFEHL)
    venv = pfade.PYTHON.exists()
    return [
        Pruefung(
            t("Grafikkarte"), bool(karte and karte[1] >= 7500),
            f"{karte[0]}, {karte[1] / 1024:.0f} GB" if karte else t("Keine NVIDIA-Karte gefunden"),
        ),
        Pruefung(t("Speicherplatz"), frei >= 40, t("{frei:.0f} GB frei", frei=frei)),
        Pruefung(
            t("Programme"), not werkzeuge,
            t("Alles vorhanden") if not werkzeuge else fehlt,
        ),
        Pruefung(t("Python-Umgebung"), venv, t(".venv angelegt") if venv else t(".venv fehlt")),
        Pruefung(
            t("Trainingspaket"), bereit,
            t("Piper und PyTorch installiert") if bereit else t("Noch nicht installiert"),
        ),
    ]
