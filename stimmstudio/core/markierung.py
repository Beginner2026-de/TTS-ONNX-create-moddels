"""Wo in einer Aufnahme könnte ein Fehler sein? Liefert Zeiten und betroffene Wörter."""

from dataclasses import dataclass

import numpy as np

from ..sprache import t
from . import audio, erkennung
from .projekt import Clip

ZEICHEN = ".,!?;:¿¡"
BREITE = 0.15  # Sekunden, die eine abgeschnittene Stelle in der Anzeige belegt


@dataclass(frozen=True)
class Stelle:
    von: float
    bis: float
    art: str  # "anfang", "ende", "laut" oder "wort"
    hinweis: str
    wort: int | None = None  # Stelle in text.split()


def wortzeiten(text: str, samples: np.ndarray, rate: int, sprache: str = "de_DE") -> list[tuple[float, float]]:
    """Schätzt je Wort Anfang und Ende: Buchstaben gleichmäßig auf die Sprechzeit verteilt."""
    laut, schritt = audio.sprechzeit(samples, rate)
    gewichte = np.array([max(1, len(erkennung.vereinfache(w, sprache))) for w in text.split()], dtype=float)
    if not len(gewichte) or not len(laut):
        return []
    grenzen = np.concatenate(([0], np.cumsum(gewichte))) / gewichte.sum() * len(laut)
    return [
        (float(laut[min(int(a), len(laut) - 1)]) * schritt,
         float(laut[max(0, min(int(np.ceil(b)), len(laut)) - 1)] + 1) * schritt)
        for a, b in zip(grenzen[:-1], grenzen[1:], strict=True)
    ]


def _versatz(original: np.ndarray, fassung: np.ndarray) -> int:
    """Ab welchem Sample des Originals beginnt die zugeschnittene Fassung?"""
    laenge = 1 << int(np.ceil(np.log2(len(original) + len(fassung))))
    treffer = np.fft.irfft(
        np.fft.rfft(original, laenge) * np.conj(np.fft.rfft(fassung, laenge)), laenge)
    return int(np.argmax(treffer[: max(1, len(original) - len(fassung) + 1)]))


def _tonstellen(samples: np.ndarray, rate: int) -> list[tuple[float, float, str]]:
    stellen = []
    for zeit, art in audio.abgehackt(samples, rate):
        stellen.append((zeit, zeit + BREITE, art) if art == "anfang" else (zeit - BREITE, zeit, art))
    laut = np.flatnonzero(np.abs(samples) >= 0.99)
    if len(laut) >= 3:
        for gruppe in np.split(laut, np.flatnonzero(np.diff(laut) > rate // 5) + 1):
            stellen.append((gruppe[0] / rate - 0.02, gruppe[-1] / rate + 0.02, "laut"))
    return stellen


HINWEISE = {
    "anfang": "Der Anfang von „{wort}“ könnte abgeschnitten sein.",
    "ende": "Das Ende von „{wort}“ könnte abgeschnitten sein.",
    "laut": "Bei „{wort}“ ist der Ton übersteuert.",
}


def finde(clip: Clip) -> list[Stelle]:
    """Alle verdächtigen Stellen der bearbeiteten Fassung, zeitlich sortiert."""
    if not clip.audio.exists():
        return []
    samples, rate = audio.lies(clip.audio)
    dauer, woerter = len(samples) / rate, clip.text.split()
    zeiten = wortzeiten(clip.text, samples, rate, clip.stil.sprache)
    roh = _tonstellen(samples, rate)
    if clip.original.exists():
        # Nach dem Entrauschen sind Sprünge nur noch im Original zu erkennen. Was beim
        # Zuschneiden weggefallen ist, zählt nicht mehr.
        original, rate_original = audio.lies(clip.original)
        if rate_original == rate and len(original) >= len(samples):
            ab = _versatz(original, samples) / rate
            for von, bis, art in _tonstellen(original, rate):
                mitte = (von + bis) / 2 - ab
                doppelt = any(art == a and abs(mitte - (v + b) / 2) < 0.1 for v, b, a in roh)
                if 0 <= mitte <= dauer and not doppelt:
                    roh.append((von - ab, bis - ab, art))
    stellen = []
    for von, bis, art in roh:
        mitte = (von + bis) / 2
        wort = min(range(len(zeiten)), default=None,
                   key=lambda i: max(zeiten[i][0] - mitte, mitte - zeiten[i][1], 0))
        name = woerter[wort].strip(ZEICHEN) if wort is not None else "?"
        stellen.append(Stelle(max(0, von), min(dauer, bis), art, t(HINWEISE[art], wort=name), wort))
    gehoert = erkennung.gehoert(clip)
    if gehoert is not None and zeiten:
        for i in erkennung.falsche_woerter(clip.text, gehoert, clip.stil.sprache):
            name = woerter[i].strip(ZEICHEN)
            stellen.append(Stelle(*zeiten[i], "wort", t("„{name}“ klingt anders als im Text.", name=name), i))
    return sorted(stellen, key=lambda s: s.von)
