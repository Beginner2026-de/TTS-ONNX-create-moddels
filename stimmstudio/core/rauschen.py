"""Rauschen aller Aufnahmen messen und dort senken, wo der Filter wirklich hilft."""

import shutil
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from . import audio, erkennung
from .projekt import Clip, Stil

LEISE_AB = 40  # dB, die das Rauschen unter der Stimme liegt
LOHNT_AB = 2  # dB Gewinn, sonst verändert der Filter nur die Stimme
STUMM = -100  # dB, leiser rauscht kein Mikrofon: Das Headset schaltet in Pausen ab

GESENKT, LEISE, NOETIG, HILFT_KAUM = "gesenkt", "leise", "noetig", "hilft_kaum"


@dataclass(frozen=True)
class Messung:
    clip: Clip
    ohne: float  # Abstand zwischen Stimme und Rauschen in dB
    mit: float | None  # None: Der Filter ist nicht nötig.
    stumm: bool  # In den Pausen ist gar nichts zu hören.
    gesenkt: bool

    @property
    def urteil(self) -> str:
        if self.gesenkt:
            return GESENKT
        if self.mit is None:
            return LEISE
        return NOETIG if self.mit - self.ohne >= LOHNT_AB else HILFT_KAUM


def miss(clip: Clip) -> Messung:
    gesenkt = clip.ungefiltert.exists()
    samples, rate = audio.lies(clip.ungefiltert if gesenkt else clip.audio)
    ohne, mit = audio.bewerte(samples, rate), None
    if gesenkt:
        mit = audio.bewerte_datei(clip.audio).abstand_db
    elif ohne.abstand_db < LEISE_AB:
        mit = audio.bewerte(audio.entrausche(samples, rate), rate).abstand_db
    return Messung(clip, ohne.abstand_db, mit, ohne.rauschen_db < STUMM, gesenkt)


def miss_alle(stil: Stil, fortschritt: Callable[[int], None] = lambda prozent: None) -> list[Messung]:
    """Die lauteste Störung zuerst."""
    clips, messungen = [c for c in stil.clips() if c.audio.exists()], []
    for nummer, clip in enumerate(clips, 1):
        messungen.append(miss(clip))
        fortschritt(nummer * 100 // len(clips))
    return sorted(messungen, key=lambda m: m.ohne)


def senke(clip: Clip) -> None:
    """Filtert die Aufnahme. Die Fassung davor bleibt zum Vergleichen und Zurücknehmen liegen."""
    gehoert = erkennung.ergebnis(clip)
    samples, rate = audio.lies(clip.audio)
    gefiltert = audio.entrausche(samples, rate)
    if not clip.ungefiltert.exists():
        neu = clip.ungefiltert.with_suffix(".neu")
        shutil.copyfile(clip.audio, neu)
        neu.replace(clip.ungefiltert)
    audio.schreibe(clip.audio, gefiltert, rate)
    erkennung.uebertrage(clip, gehoert)


def nimm_zurueck(clip: Clip) -> None:
    if clip.ungefiltert.exists():
        gehoert = erkennung.ergebnis(clip)
        clip.ungefiltert.replace(clip.audio)
        erkennung.uebertrage(clip, gehoert)


def fuer_alle(aktion: Callable[[Clip], None], clips: Iterable[Clip],
              fortschritt: Callable[[int], None] = lambda prozent: None) -> int:
    clips = list(clips)
    for nummer, clip in enumerate(clips, 1):
        aktion(clip)
        fortschritt(nummer * 100 // len(clips))
    return len(clips)
