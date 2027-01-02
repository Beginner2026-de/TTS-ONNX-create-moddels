"""Dateien in den Papierkorb legen, statt sie endgültig zu löschen."""

import shutil
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QFile  # nur die Dateifunktion, keine Oberfläche

from ..sprache import t


def groesse(pfad: Path) -> int:
    """Bytes einer Datei oder eines ganzen Ordners. Verknüpfungen zählen nicht mit."""
    if pfad.is_symlink() or not pfad.exists():
        return 0
    if pfad.is_file():
        return pfad.stat().st_size
    return sum(groesse(p) for p in pfad.iterdir())


def _verschiebe(pfad: Path) -> Path | None:
    """Liefert den neuen Ort im Papierkorb."""
    datei = QFile(str(pfad))
    return Path(datei.fileName()) if datei.moveToTrash() else None


def wirf_weg(pfade: Iterable[Path]) -> list[Path]:
    orte = []
    for pfad in pfade:
        if not pfad.exists():
            continue
        if (ort := _verschiebe(pfad)) is None:
            raise OSError(t("Das lässt sich nicht in den Papierkorb legen: {datei}", datei=pfad.name))
        orte.append(ort)
    return orte


def hole_zurueck(ort: Path, ziel: Path) -> None:
    if not ort.exists() or not ziel.parent.exists():
        raise OSError(t("Das liegt nicht mehr im Papierkorb oder der Ordner darüber fehlt."))
    shutil.move(ort, ziel)
    (ort.parent.parent / "info" / f"{ort.name}.trashinfo").unlink(missing_ok=True)
