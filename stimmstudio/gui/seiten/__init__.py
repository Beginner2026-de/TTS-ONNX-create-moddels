"""Reihenfolge der Schritte. Eine neue Seite wird hier eingetragen."""

from .aufnahme import AufnahmeSeite
from .ausgabe import ExportSeite, HandySeite
from .einrichtung import EinrichtungSeite, ErkennungSeite, GrundmodellSeite
from .mikrofon import MikrofonSeite
from .stimme import PersonSeite, StilSeite
from .texte import TexteSeite
from .training import PruefSeite, TrainingSeite
from .vergleich import VergleichSeite

SEITEN = [
    EinrichtungSeite, GrundmodellSeite, ErkennungSeite, PersonSeite, StilSeite, MikrofonSeite,
    TexteSeite, AufnahmeSeite, PruefSeite, TrainingSeite, VergleichSeite, ExportSeite,
    HandySeite,
]
