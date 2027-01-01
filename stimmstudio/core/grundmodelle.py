"""Basis-Checkpoints aus grundmodelle/katalog.json laden und prüfen."""

import hashlib
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import pfade
from ..sprache import t

BLOCK = 1 << 20


class Abgebrochen(Exception):
    """Der Download wurde angehalten und kann später weiterlaufen."""


@dataclass(frozen=True)
class Grundmodell:
    id: str
    name: str
    beschreibung: str
    sprache: str
    lizenz: str
    url: str
    bytes: int
    sha256: str
    probe: dict | None = field(default=None, hash=False)  # fertige ONNX-Stimme zum Anhören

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


class Stimmdatei(Grundmodell):
    """Datei einer fertigen Stimme, heißt wie im Piper-Archiv."""

    @property
    def datei(self) -> Path:
        return pfade.GRUNDMODELLE / "stimmen" / self.id

    @property
    def teil(self) -> Path:
        return pfade.GRUNDMODELLE / "stimmen" / f"{self.id}.teil"


def stimme(modell: Grundmodell) -> Path | None:
    """Ort der fertigen Stimme, auch wenn sie noch nicht geladen ist."""
    return pfade.GRUNDMODELLE / "stimmen" / f"{modell.id}.onnx" if modell.probe else None


def stimme_vorhanden(modell: Grundmodell) -> bool:
    datei = stimme(modell)
    return datei is not None and datei.exists() and Path(f"{datei}.json").exists()


def lade_stimme(modell: Grundmodell) -> Path:
    """Lädt die fertige Stimme (rund 63 MB) zum Probehören und Vergleichen."""
    datei, p = stimme(modell), modell.probe
    datei.parent.mkdir(parents=True, exist_ok=True)
    for name, url, groesse, summe in (
        (f"{datei.name}.json", p["url"] + ".json", p["json_bytes"], p["json_sha256"]),
        (datei.name, p["url"], p["bytes"], p["sha256"]),
    ):
        lade(Stimmdatei(name, "", "", modell.sprache, modell.lizenz, url, groesse, summe))
    return datei


def katalog() -> list[Grundmodell]:
    return [Grundmodell(**e) for e in json.loads(pfade.KATALOG.read_text(encoding="utf-8"))]


def finde(modell_id: str) -> Grundmodell:
    for modell in katalog():
        if modell.id == modell_id:
            return modell
    raise ValueError(t("Unbekanntes Grundmodell: {modell_id}", modell_id=modell_id))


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
        raise urllib.error.URLError(t("Verbindung unterbrochen, bitte erneut starten"))
    summe = hashlib.sha256()
    with modell.teil.open("rb") as quelle:
        while block := quelle.read(BLOCK):
            summe.update(block)
    if summe.hexdigest() != modell.sha256:
        modell.teil.unlink()
        raise RuntimeError(t("Prüfsumme falsch, die Datei wurde verworfen. Bitte erneut laden."))
    modell.teil.replace(modell.datei)
    return modell.datei
