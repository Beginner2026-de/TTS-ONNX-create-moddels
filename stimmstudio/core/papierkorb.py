"""Dateien in den Papierkorb legen, statt sie endgültig zu löschen."""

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


def _verschiebe(pfad: Path) -> bool:
    return QFile.moveToTrash(str(pfad))


def wirf_weg(pfade: Iterable[Path]) -> None:
    for pfad in pfade:
        if pfad.exists() and not _verschiebe(pfad):
            raise OSError(t("Das lässt sich nicht in den Papierkorb legen: {datei}", datei=pfad.name))
