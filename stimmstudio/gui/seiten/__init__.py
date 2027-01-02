"""Reihenfolge der Seiten. Eine neue Seite wird hier eingetragen."""

from .aufnahme import AufnahmeSeite
from .einrichtung import EinrichtungSeite, ErkennungSeite, GrundmodellSeite
from .handy import HandySeite
from .mikrofon import MikrofonSeite
from .modelle import ModelleSeite
from .speicher import SpeicherSeite
from .stimme import StimmeSeite
from .texte import TexteSeite
from .training import PruefSeite, TrainingSeite

# Der Ablauf, links in der Leiste
SCHRITTE = [
    StimmeSeite, TexteSeite, AufnahmeSeite, PruefSeite, TrainingSeite,
    ModelleSeite, HandySeite,
]
# Selten gebraucht, hinter dem Knopf „Einstellungen“
EINSTELLUNGEN = [MikrofonSeite, GrundmodellSeite, ErkennungSeite, SpeicherSeite, EinrichtungSeite]
SEITEN = SCHRITTE + EINSTELLUNGEN
