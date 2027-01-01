"""Alle Aufnahmen und Texte in eine ZIP-Datei sichern, ohne Trainingsstände."""

import zipfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from .. import pfade
from ..sprache import t


def dateien() -> list[Path]:
    muster = ("*/person.json", "*/*/stil.json", "*/*/textplan.txt", "*/*/kategorien.json",
              "*/*/trainingsdaten/*/*")
    return sorted(p for m in muster for p in pfade.STIMMEN.glob(m) if p.is_file())


def sichere(ordner: Path, fortschritt: Callable[[int], None] = lambda prozent: None) -> Path:
    ordner = Path(ordner).resolve()
    if ordner.is_relative_to(pfade.WURZEL):
        raise ValueError(t("Wähle einen Ordner außerhalb des Projekts, am besten ein anderes Laufwerk."))
    quellen = dateien()
    if not quellen:
        raise ValueError(t("Es gibt noch nichts zu sichern."))
    ziel = ordner / f"stimmen-{datetime.now():%Y-%m-%d_%H-%M-%S}.zip"
    teil = ziel.with_suffix(".teil")
    try:
        with zipfile.ZipFile(teil, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archiv:
            for nummer, quelle in enumerate(quellen, 1):
                archiv.write(quelle, Path("stimmen") / quelle.relative_to(pfade.STIMMEN))
                fortschritt(nummer * 100 // len(quellen))
        with zipfile.ZipFile(teil) as archiv:
            if archiv.testzip():
                raise RuntimeError(t("Die Sicherung ist beschädigt. Bitte erneut versuchen."))
        teil.replace(ziel)
    finally:
        teil.unlink(missing_ok=True)
    return ziel
