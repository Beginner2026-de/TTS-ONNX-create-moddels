"""Zeigt, welche Laute in den Texten fehlen, und sucht passende Sätze."""

import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import cache

from ..sprache import t
from . import texte
from .projekt import SPRACHEN

GENUG = 20  # so oft soll jeder Laut mindestens vorkommen
UEBLICH = 30  # seltenere Laute stammen meist aus Fremdwörtern
QUELLEN = ("allgemein", "dialog", "service", "navigation")


@dataclass(frozen=True)
class Ergebnis:
    fehlend: dict[str, int]  # Laut und wie oft er bisher vorkommt
    beispiele: dict[str, str]  # Laut und ein Wort dazu
    saetze: dict[str, list[str]]  # passende neue Sätze je Kategorie
    geprueft: int  # Anzahl verschiedener Laute


class Zerleger:
    def __init__(self, sprache: str) -> None:
        try:
            from piper_tts.phonemize_espeak import EspeakPhonemizer
        except ImportError as fehler:
            raise RuntimeError(
                t("Das Trainingspaket ist noch nicht installiert (Einstellungen, „Einrichten“).")) from fehler
        self._espeak, self._stimme = EspeakPhonemizer(), SPRACHEN[sprache][1]

    def __call__(self, satz: str) -> list[str]:
        """Einzelne Laute und dazu Doppellaute wie „aɪ“."""
        laute: list[str] = []
        vorher = ""
        for teil in self._espeak.phonemize(self._stimme, satz):
            for zeichen in teil:
                art = unicodedata.category(zeichen)
                if art == "Mn" and laute:  # gehört zum Zeichen davor, etwa beim ç
                    laute[-1] += zeichen
                    vorher = laute[-1]
                elif art in ("Ll", "Lo"):
                    if vorher in tuple("aɑɔoeəɛʌ") and zeichen in "ɪʊø":
                        laute.append(vorher + zeichen)
                    laute.append(zeichen)
                    vorher = zeichen
                elif zeichen not in "ˈˌ":
                    vorher = ""
        return laute


@cache
def _vorrat(sprache: str) -> dict[str, tuple[str, Counter]]:
    """Alle mitgelieferten Sätze mit Kategorie und Lauten."""
    zerlege = Zerleger(sprache)
    return {satz: (quelle, Counter(zerlege(satz)))
            for quelle in QUELLEN for satz in texte.vorschlaege(quelle, sprache)}


def pruefe(saetze: list[str], sprache: str, hoechstens: int = 60) -> Ergebnis:
    zerlege, vorrat = Zerleger(sprache), _vorrat(sprache)
    ueblich: Counter = Counter()
    for _, laute in vorrat.values():
        ueblich.update(laute)
    bisher: Counter = Counter()
    for satz in saetze:
        bisher.update(vorrat[satz][1] if satz in vorrat else zerlege(satz))
    alle = [laut for laut, anzahl in ueblich.items() if anzahl >= UEBLICH]
    fehlend = {laut: bisher[laut] for laut in alle if bisher[laut] < GENUG}

    brauche = Counter({laut: GENUG - anzahl for laut, anzahl in fehlend.items()})
    offen = {s: v for s, v in vorrat.items() if s not in set(saetze)}
    neu: dict[str, list[str]] = {}
    for _ in range(hoechstens):
        def nutzen(satz: str) -> float:  # fehlende Laute je Wort, damit kurze Sätze gewinnen
            return sum((offen[satz][1] & +brauche).values()) / (len(satz.split()) + 3)
        bester = max(offen, key=nutzen, default=None)
        if bester is None or nutzen(bester) == 0:
            break
        quelle, laute = offen.pop(bester)
        neu.setdefault(quelle, []).append(bester)
        brauche.subtract(laute)
    return Ergebnis(dict(sorted(fehlend.items(), key=lambda e: e[1])),
                    _beispiele(list(fehlend), vorrat, zerlege), neu, len(alle))


def _beispiele(laute: list[str], vorrat: dict, zerlege: Zerleger) -> dict[str, str]:
    """Zu jedem Laut das häufigste Wort, das ihn enthält."""
    offen, beispiele = set(laute), {}
    woerter = Counter(wort.strip(".,;:!?¿¡„“”«»\"'") for satz, (_, enthalten) in vorrat.items()
                      if offen & enthalten.keys() for wort in satz.split())
    for wort, _ in woerter.most_common():
        if not offen:
            break
        for laut in offen & set(zerlege(wort)):
            beispiele[laut] = wort
        offen -= beispiele.keys()
    return beispiele
