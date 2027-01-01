"""Aufnahmen lesen, bewerten und bearbeiten. Samples sind float32, mono, -1 bis 1."""

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf

from ..sprache import t

AUFNAHMERATE = 48000
MIN_DAUER, MAX_DAUER = 1.0, 15.0
RAND = 0.15  # Sekunden Stille, die beim Zuschneiden stehen bleiben


@dataclass
class Bewertung:
    dauer: float
    spitze_db: float
    sprache_db: float
    rauschen_db: float
    probleme: list[str] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)  # nur nach Gehör zu entscheiden

    @property
    def abstand_db(self) -> float:
        return self.sprache_db - self.rauschen_db

    @property
    def gut(self) -> bool:
        return not self.probleme


def lies(pfad: Path) -> tuple[np.ndarray, int]:
    daten, rate = sf.read(pfad, dtype="float32", always_2d=True)
    return daten.mean(axis=1), rate


def schreibe(pfad: Path, samples: np.ndarray, rate: int) -> None:
    """Schreibt erst daneben und tauscht dann, damit nie eine halbe Datei liegen bleibt."""
    neu = pfad.with_suffix(".neu.wav")
    sf.write(neu, np.clip(samples, -1, 1), rate, subtype="PCM_16")
    neu.replace(pfad)


def _db(wert: float) -> float:
    return float(20 * np.log10(max(wert, 1e-6)))


def _pegel(samples: np.ndarray, rate: int) -> np.ndarray:
    """Lautstärke in dB für Abschnitte von 20 ms."""
    breite = max(1, rate // 50)
    anzahl = len(samples) // breite
    if anzahl == 0:
        return np.array([-120.0])
    bloecke = samples[: anzahl * breite].reshape(anzahl, breite)
    return 20 * np.log10(np.maximum(np.sqrt((bloecke**2).mean(axis=1)), 1e-6))


def bewerte(samples: np.ndarray, rate: int) -> Bewertung:
    dauer = len(samples) / rate
    if len(samples) == 0:
        return Bewertung(0, -120, -120, -120, [t("Die Aufnahme ist leer.")])
    pegel = _pegel(samples, rate)
    b = Bewertung(
        dauer=dauer,
        spitze_db=_db(float(np.abs(samples).max())),
        sprache_db=float(np.percentile(pegel, 90)),
        rauschen_db=float(np.percentile(pegel, 5)),
    )
    if b.sprache_db < -60:
        b.probleme.append(t("Es ist nichts zu hören. Ist das richtige Mikrofon gewählt?"))
        return b
    if dauer < MIN_DAUER:
        b.probleme.append(t("Zu kurz: mindestens 1 Sekunde."))
    if dauer > MAX_DAUER:
        b.probleme.append(t("Zu lang: höchstens 15 Sekunden. Teile den Satz auf."))
    if int((np.abs(samples) >= 0.99).sum()) >= 3:
        b.probleme.append(t("Übersteuert: Mikrofon leiser stellen oder mehr Abstand halten."))
    elif b.sprache_db < -36:
        b.probleme.append(t("Zu leise: Mikrofon lauter stellen oder näher herangehen."))
    if b.abstand_db < 25:
        b.probleme.append(
            t("Zu viel Hintergrundgeräusch, oder vor und nach dem Satz fehlt eine kurze Pause.")
        )
    arten = {art for _, art in abgehackt(samples, rate)}
    if "anfang" in arten:
        b.warnungen.append(t("Ein Wortanfang könnte abgeschnitten sein. Bitte genau anhören."))
    if "ende" in arten:
        b.warnungen.append(t("Ein Wortende könnte abgeschnitten sein. Bitte genau anhören."))
    return b


def abgehackt(samples: np.ndarray, rate: int) -> list[tuple[float, str]]:
    """Sekunden, an denen der Ton direkt aus völliger Stille auf Sprechlautstärke springt.

    So klingt es, wenn ein Headset in Pausen stummschaltet und zu spät öffnet. Dasselbe gilt am
    Rand der Datei, wenn zu spät gestartet oder zu früh gestoppt wurde.
    """
    stumm = np.concatenate(([1], (np.abs(samples) < 1e-7).astype(np.int8), [1]))
    wechsel = np.flatnonzero(np.diff(stumm))
    fenster, grenze = rate * 3 // 100, float(np.percentile(_pegel(samples, rate), 90)) - 12
    stellen = []
    if grenze < -72:  # nur Rauschen, keine Sprache
        return stellen
    # Töne zwischen zwei stummen Strecken; einzelne Nullen mitten im Ton zählen nicht.
    toene: list[list[int]] = []
    for von, bis in zip(wechsel[::2], wechsel[1::2], strict=True):
        if toene and von - toene[-1][1] < rate // 20:
            toene[-1][1] = bis
        else:
            toene.append([von, bis])
    for von, bis in toene:
        if bis - von >= fenster:
            if _pegel_kurz(samples[von : von + fenster], rate) > grenze:
                stellen.append((von / rate, "anfang"))
            if _pegel_kurz(samples[bis - fenster : bis], rate) > grenze:
                stellen.append((bis / rate, "ende"))
    return stellen


def _pegel_kurz(samples: np.ndarray, rate: int) -> float:
    """Lautester Abschnitt von 10 ms."""
    breite = rate // 100
    teile = samples[: len(samples) // breite * breite].reshape(-1, breite)
    return _db(float(np.sqrt((teile**2).mean(axis=1)).max()))


def bewerte_datei(pfad: Path) -> Bewertung:
    return bewerte(*lies(pfad))


def schneide(samples: np.ndarray, rate: int, von: float, bis: float) -> np.ndarray:
    """Behält nur den Bereich von/bis (Sekunden)."""
    teil = samples[max(0, int(von * rate)) : int(bis * rate)]
    if len(teil) < rate * 0.2:
        raise ValueError(t("Der gewählte Bereich ist zu kurz."))
    return teil


def sprechzeit(samples: np.ndarray, rate: int) -> tuple[np.ndarray, float]:
    """Nummern der lauten Abschnitte und deren Länge in Sekunden."""
    pegel = _pegel(samples, rate)
    unten, oben = np.percentile(pegel, 5), np.percentile(pegel, 90)
    if oben - unten < 6:
        return np.arange(len(pegel)), 0.02
    return np.flatnonzero(pegel > unten + 0.35 * (oben - unten)), 0.02


def kuerze_stille(samples: np.ndarray, rate: int) -> np.ndarray:
    """Entfernt Stille am Anfang und Ende."""
    laut, _ = sprechzeit(samples, rate)
    if len(laut) == 0:
        return samples
    breite, rand = rate // 50, int(RAND * rate)
    return samples[max(0, laut[0] * breite - rand) : (laut[-1] + 1) * breite + rand]


def normalisiere(samples: np.ndarray, ziel_db: float = -3.0) -> np.ndarray:
    """Hebt oder senkt die lauteste Stelle auf ziel_db."""
    spitze = float(np.abs(samples).max()) if len(samples) else 0
    return samples if spitze < 1e-4 else samples * (10 ** (ziel_db / 20) / spitze)


def entrausche(samples: np.ndarray, rate: int, staerke: int = 12) -> np.ndarray:
    """Senkt gleichmäßiges Rauschen und tiefes Brummen mit ffmpeg."""
    # Ohne den gemessenen Pegel wirkt der Filter bei lauterem Rauschen kaum.
    boden = min(-20, max(-80, round(bewerte(samples, rate).rauschen_db)))
    ergebnis = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
         "-af", f"highpass=f=70,afftdn=nr={staerke}:nf={boden}", "-f", "f32le", "-"],
        input=samples.astype("<f4").tobytes(), capture_output=True, check=False,
    )
    if ergebnis.returncode != 0:
        raise RuntimeError(ergebnis.stderr.decode(errors="replace") or t("ffmpeg ist fehlgeschlagen"))
    return np.frombuffer(ergebnis.stdout, dtype="<f4").copy()
