"""Vorlesefehler finden: Whisper hört zu und der Text wird verglichen."""

import json
import os
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from num2words import num2words

from .. import pfade
from ..sprache import t
from . import audio, einstellungen, grundmodelle
from .projekt import Clip, Stil, lies_json, schreibe_json

AEHNLICH_AB = 0.85
STANDARD = "small"


class Teil(grundmodelle.Grundmodell):
    @property
    def datei(self) -> Path:
        return pfade.GRUNDMODELLE / "erkennung" / self.id

    @property
    def teil(self) -> Path:
        return pfade.GRUNDMODELLE / "erkennung" / f"{self.id}.teil"


@dataclass(frozen=True)
class Erkennungsmodell:
    """Whisper versteht rund 100 Sprachen. Welche gilt, bestimmt der Sprechstil."""

    id: str
    name: str
    beschreibung: str
    teile: tuple[Teil, ...]  # encoder, decoder, tokens

    @property
    def bytes(self) -> int:
        return sum(t.bytes for t in self.teile)

    @property
    def vorhanden(self) -> bool:
        return all(t.vorhanden for t in self.teile)

    @property
    def geladen(self) -> int:
        return sum(t.bytes if t.vorhanden else t.geladen for t in self.teile)

    def lade(self, fortschritt: Callable[[int, int], None] = lambda fertig, gesamt: None,
             abbruch: Callable[[], bool] = lambda: False) -> None:
        (pfade.GRUNDMODELLE / "erkennung").mkdir(parents=True, exist_ok=True)
        vorher = 0
        for teil in self.teile:
            grundmodelle.lade(
                teil, lambda n, _, v=vorher: fortschritt(v + n, self.bytes), abbruch)
            vorher += teil.bytes


def katalog() -> list[Erkennungsmodell]:
    return [
        Erkennungsmodell(e["id"], e["name"], e["beschreibung"], tuple(
            Teil(d["name"], e["name"], "", "", "", e["quelle"] + d["name"], d["bytes"], d["sha256"])
            for d in e["dateien"]))
        for e in json.loads(pfade.ERKENNUNG.read_text(encoding="utf-8"))
    ]


def finde(modell_id: str) -> Erkennungsmodell:
    for modell in katalog():
        if modell.id == modell_id:
            return modell
    raise ValueError(t("Unbekanntes Erkennungsmodell: {modell_id}", modell_id=modell_id))


def aktiv() -> Erkennungsmodell | None:
    """Das gewählte Modell. Fehlt es, das empfohlene, sonst irgendein geladenes."""
    da = [m for m in katalog() if m.vorhanden]
    wunsch = (einstellungen.lies("erkennung"), STANDARD)
    return next((m for w in wunsch for m in da if m.id == w), da[-1] if da else None)


def waehle(modell_id: str) -> None:
    if not finde(modell_id).vorhanden:
        raise ValueError(t("Dieses Erkennungsmodell ist noch nicht geladen."))
    einstellungen.setze("erkennung", modell_id)


@dataclass(frozen=True)
class Fund:
    clip: Clip
    gehoert: str
    aehnlich: float


EINHEITEN = {  # Whisper kürzt Entfernungen gern ab
    "de": ("Kilometer", "Meter"), "en": ("kilometers", "meters"), "es": ("kilómetros", "metros"),
    "fr": ("kilomètres", "mètres"), "it": ("chilometri", "metri"), "pt": ("quilômetros", "metros"),
}


def zahlwort(zahl: int, sprache: str) -> str:
    try:
        return num2words(zahl, lang=sprache if sprache == "pt_BR" else sprache[:2])
    except (NotImplementedError, OverflowError):
        return str(zahl)


def vereinfache(text: str, sprache: str = "de_DE") -> str:
    """Nur Buchstaben ohne Akzente, Zahlen als Wort: Whisper schreibt „300“ statt „dreihundert“."""
    kilometer, meter = EINHEITEN[sprache[:2]]
    text = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", text.lower())
    text = re.sub(r"(?<=\d) ?km\b", f" {kilometer}", text)
    text = re.sub(r"(?<=\d) ?m\b", f" {meter}", text)
    text = re.sub(r"\d+", lambda fund: zahlwort(int(fund.group()), sprache), text)
    text = unicodedata.normalize("NFKD", text.lower().replace("ß", "ss"))
    return re.sub(r"[^a-z]", "", text)


def aehnlichkeit(soll: str, ist: str, sprache: str = "de_DE") -> float:
    return SequenceMatcher(
        None, vereinfache(soll, sprache), vereinfache(ist, sprache), autojunk=False).ratio()


def _datei(clip: Clip) -> Path:
    return clip.ordner / "verstanden.json"


def merke(clip: Clip, stand: str, gehoert: str, modell_id: str) -> None:
    schreibe_json(_datei(clip), {"stand": stand, "modell": modell_id, "gehoert": gehoert})


def _eintrag(clip: Clip) -> dict:
    """Gespeichertes Ergebnis, leer, wenn die Aufnahme neuer ist."""
    try:
        eintrag = lies_json(_datei(clip))
    except ValueError:
        eintrag = {}
    if eintrag.get("stand") == clip.stand:
        return eintrag
    # Bis Januar 2027 lagen alle Ergebnisse zusammen im Trainingsordner.
    alt = lies_json(clip.stil.training / "erkennung.json").get(clip.nummer)
    s = clip.audio.stat()
    if alt and alt["stand"].startswith(f"{s.st_mtime_ns}-{s.st_size}-"):
        merke(clip, clip.stand, alt["gehoert"], alt["stand"].split("-", 2)[2])
        return lies_json(_datei(clip))
    return {}


def gehoert(clip: Clip) -> str | None:
    """Was die Erkennung verstanden hat. None: noch nicht oder in einer älteren Fassung gehört."""
    return _eintrag(clip).get("gehoert")


def ergebnis(clip: Clip) -> dict:
    """Zum Aufheben, bevor sich nur der Klang ändert und nicht die Worte."""
    return _eintrag(clip)


def uebertrage(clip: Clip, eintrag: dict) -> None:
    if eintrag:
        merke(clip, clip.stand, eintrag["gehoert"], eintrag["modell"])


def _verdacht(clip: Clip, gehoert: str, sprache: str) -> Fund | None:
    wert = aehnlichkeit(clip.text, gehoert, sprache)
    falsch = wert < AEHNLICH_AB or falsche_woerter(clip.text, gehoert, sprache)
    return Fund(clip, gehoert, wert) if falsch else None


def offene(stil: Stil) -> list[Clip]:
    """Was abzuhören ist: Neues, und Auffälliges nach einem Modellwechsel noch einmal."""
    modell, sprache, offen = aktiv(), stil.sprache, []
    for clip in stil.clips():
        if not clip.audio.exists():
            continue
        e = _eintrag(clip)
        anderes = modell is not None and e.get("modell") != modell.id
        if not e or (anderes and _verdacht(clip, e["gehoert"], sprache)):
            offen.append(clip)
    return offen


def falsche_woerter(soll: str, ist: str, sprache: str = "de_DE") -> list[int]:
    """Wörter aus dem Text, von denen höchstens die Hälfte wiederzufinden ist."""
    teile = [vereinfache(w, sprache) for w in soll.split()]
    ganz = "".join(teile)
    gefunden = [False] * len(ganz)
    for block in SequenceMatcher(None, ganz, vereinfache(ist, sprache),
                                 autojunk=False).get_matching_blocks():
        if block.size >= 2:  # einzelne Buchstaben passen oft nur zufällig
            gefunden[block.a : block.a + block.size] = [True] * block.size
    falsch, ab = [], 0
    for nummer, teil in enumerate(teile):
        if teil and sum(gefunden[ab : ab + len(teil)]) <= len(teil) / 2:
            falsch.append(nummer)
        ab += len(teil)
    return falsch


class Erkenner:
    def __init__(self, sprache: str) -> None:
        import sherpa_onnx

        self._modell = aktiv()
        if self._modell is None:
            raise RuntimeError(t("Lade zuerst ein Modell zur Spracherkennung."))
        encoder, decoder, tokens = (str(t.datei) for t in self._modell.teile)
        self._whisper = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=encoder, decoder=decoder, tokens=tokens, language=sprache[:2],
            num_threads=max(1, min(8, (os.cpu_count() or 2) // 2)),
        )

    def hoere(self, clip: Clip) -> None:
        stand = clip.stand
        strom = self._whisper.create_stream()
        samples, rate = audio.lies(clip.audio)
        strom.accept_waveform(rate, samples)
        self._whisper.decode_stream(strom)
        merke(clip, stand, strom.result.text.strip(), self._modell.id)


def pruefe(stil: Stil,
           fortschritt: Callable[[Clip, int], None] = lambda clip, prozent: None) -> None:
    """Hört alle neuen oder geänderten Aufnahmen ab und merkt sich das Ergebnis."""
    offen = offene(stil)
    if offen:
        erkenner = Erkenner(stil.sprache)
    for nummer, clip in enumerate(offen, 1):
        erkenner.hoere(clip)
        fortschritt(clip, nummer * 100 // len(offen))


def funde(stil: Stil) -> tuple[list[Fund], int]:
    """Verdächtige Aufnahmen und wie viele noch nicht abgehört sind."""
    verdacht = []
    for clip in stil.clips():
        gesagt = gehoert(clip) if clip.audio.exists() else None
        if gesagt is not None and (fund := _verdacht(clip, gesagt, stil.sprache)):
            verdacht.append(fund)
    return sorted(verdacht, key=lambda f: f.aehnlich), len(offene(stil))
