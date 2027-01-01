"""Basis-Checkpoints aus grundmodelle/katalog.json laden und prüfen."""

import hashlib
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .. import pfade

BLOCK = 1 << 20


class Abgebrochen(Exception):
    """Der Download wurde angehalten und kann später weiterlaufen."""


@dataclass(frozen=True)
class Grundmodell:
    id: str
    name: str
    beschreibung: str
    sprache: str
    url: str
    bytes: int
    sha256: str

    @property
    def datei(self) -> Path:
        return pfade.GRUNDMODELLE / f"{self.id}.ckpt"

    @property
    def teil(self) -> Path:
        return pfade.GRUNDMODELLE / f"{self.id}.teil"

    @property
    def vorhanden(self) -> bool:
        # Die Datei bekommt ihren Namen erst nach bestandener Prüfsumme.
        return self.datei.exists()

    @property
    def geladen(self) -> int:
        """Bytes eines angehaltenen Downloads."""
        return self.teil.stat().st_size if self.teil.exists() else 0

    def lade(self, fortschritt: Callable[[int, int], None], abbruch: Callable[[], bool]) -> None:
        lade(self, fortschritt, abbruch)


def katalog() -> list[Grundmodell]:
    return [Grundmodell(**e) for e in json.loads(pfade.KATALOG.read_text(encoding="utf-8"))]


def finde(modell_id: str) -> Grundmodell:
    for modell in katalog():
        if modell.id == modell_id:
            return modell
    raise ValueError(f"Unbekanntes Grundmodell: {modell_id}")


def lade(
    modell: Grundmodell,
    fortschritt: Callable[[int, int], None] = lambda fertig, gesamt: None,
    abbruch: Callable[[], bool] = lambda: False,
) -> Path:
    """Lädt mit Fortsetzung und prüft die Prüfsumme."""
    if modell.vorhanden:
        return modell.datei
    fertig = modell.teil.stat().st_size if modell.teil.exists() else 0
    if fertig > modell.bytes:
        modell.teil.unlink()
        fertig = 0
    if fertig < modell.bytes:
        anfrage = urllib.request.Request(modell.url, headers={"User-Agent": "python-urllib"})
        if fertig:
            anfrage.add_header("Range", f"bytes={fertig}-")
        with urllib.request.urlopen(anfrage, timeout=30) as antwort:
            if fertig and antwort.status != 206:
                fertig = 0  # Server kann nicht fortsetzen
            with modell.teil.open("ab" if fertig else "wb") as ziel:
                while block := antwort.read(BLOCK):
                    ziel.write(block)
                    fertig += len(block)
                    fortschritt(fertig, modell.bytes)
                    if abbruch():
                        raise Abgebrochen
    if fertig < modell.bytes:
        raise urllib.error.URLError("Verbindung unterbrochen, bitte erneut starten")
    summe = hashlib.sha256()
    with modell.teil.open("rb") as quelle:
        while block := quelle.read(BLOCK):
            summe.update(block)
    if summe.hexdigest() != modell.sha256:
        modell.teil.unlink()
        raise RuntimeError("Prüfsumme falsch, die Datei wurde verworfen. Bitte erneut laden.")
    modell.teil.replace(modell.datei)
    return modell.datei
