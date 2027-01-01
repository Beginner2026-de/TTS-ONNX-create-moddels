"""Sprache der Oberfläche. Die deutschen Texte im Code sind zugleich die Schlüssel."""

import json
import locale
import os
from pathlib import Path

from . import pfade

ORDNER = Path(__file__).parent / "sprachen"
OBERFLAECHEN = {
    "de": "Deutsch", "en": "English", "es": "Español", "fr": "Français", "it": "Italiano",
    "pt": "Português (Brasil)",
}
_aktuell: str | None = None
_texte: dict[str, str] = {}


def _wunsch() -> str:
    try:
        gemerkt = json.loads(pfade.EINSTELLUNGEN.read_text(encoding="utf-8")).get("oberflaeche")
    except (OSError, ValueError):
        gemerkt = None
    system = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG")
              or locale.getlocale()[0] or "en")[:2]
    return next((s for s in (gemerkt, system) if s in OBERFLAECHEN), "en")


def setze(kuerzel: str | None) -> None:
    """Wählt die Sprache. None: wie eingestellt, sonst wie im System."""
    global _aktuell, _texte
    _aktuell = kuerzel or _wunsch()
    datei = ORDNER / f"{_aktuell}.json"
    _texte = json.loads(datei.read_text(encoding="utf-8")) if _aktuell != "de" else {}


def aktuell() -> str:
    if _aktuell is None:
        setze(None)
    return _aktuell


def t(text: str, /, **werte) -> str:  # „/“: Platzhalter dürfen auch {text} heißen
    aktuell()
    vorlage = _texte.get(text, text)
    return vorlage.format(**werte) if werte else vorlage
