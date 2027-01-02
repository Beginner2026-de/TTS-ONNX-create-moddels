"""Reihenfolge der Seiten. Eine neue Seite wird hier eingetragen."""

from .aufnahme import AufnahmeSeite
from .ausgabe import ExportSeite, HandySeite
from .einrichtung import EinrichtungSeite, ErkennungSeite, GrundmodellSeite
from .mikrofon import MikrofonSeite
from .stimme import PersonSeite, StilSeite
from .texte import TexteSeite
from .training import PruefSeite, TrainingSeite
from .vergleich import VergleichSeite

# Der Ablauf, links in der Leiste
SCHRITTE = [
    PersonSeite, StilSeite, TexteSeite, AufnahmeSeite, PruefSeite, TrainingSeite,
    VergleichSeite, ExportSeite, HandySeite,
]
# Selten gebraucht, hinter dem Knopf „Einstellungen“
EINSTELLUNGEN = [MikrofonSeite, GrundmodellSeite, ErkennungSeite, EinrichtungSeite]
SEITEN = SCHRITTE + EINSTELLUNGEN
