"""Speicher und Auslastung der Grafikkarte, und wie viel jede Batch-Größe gebraucht hat."""

import subprocess
from dataclasses import dataclass

from .projekt import Stil, lies_json, schreibe_json


@dataclass(frozen=True)
class Messung:
    auslastung: int  # Prozent
    belegt: float  # GB, von allen Programmen zusammen
    gesamt: float  # GB
    training: float | None = None  # GB, die das eigene Training belegt


def _frage(*argumente: str) -> list[list[str]]:
    lauf = subprocess.run(["nvidia-smi", *argumente, "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, check=False, timeout=10)
    return [[w.strip() for w in z.split(",")] for z in lauf.stdout.splitlines()] if not lauf.returncode else []


def miss(pid: int | None = None) -> Messung | None:
    """None, wenn es keine NVIDIA-Karte gibt oder sie nicht antwortet."""
    try:
        karte = _frage("--query-gpu=utilization.gpu,memory.used,memory.total")
        programme = _frage("--query-compute-apps=pid,used_memory") if pid else []
        prozent, belegt, gesamt = karte[0]
        training = next((float(p[1]) / 1024 for p in programme if p[0] == str(pid)), None)
        return Messung(int(prozent), float(belegt) / 1024, float(gesamt) / 1024, training)
    except (OSError, subprocess.TimeoutExpired, IndexError, ValueError):
        return None


def _datei(stil: Stil):
    return stil.training / "batchspeicher.json"


def batchwerte(stil: Stil) -> dict[int, float]:
    """Höchster gemessener Speicher des Trainings in GB je Batch-Größe."""
    return {int(batch): gb for batch, gb in sorted(
        lies_json(_datei(stil)).items(), key=lambda e: int(e[0]))}


def merke_batch(stil: Stil, batch: int, gb: float) -> bool:
    """Merkt sich den Höchstwert. Liefert, ob er neu ist."""
    werte = batchwerte(stil)
    if gb <= werte.get(batch, 0) + 0.02:
        return False
    schreibe_json(_datei(stil), {str(b): w for b, w in (werte | {batch: round(gb, 2)}).items()})
    return True
