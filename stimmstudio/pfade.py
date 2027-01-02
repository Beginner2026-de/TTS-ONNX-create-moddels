"""Alle festen Orte des Projekts."""

import os
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
# STIMMSTUDIO_DATEN lenkt die Stimmdaten um, z. B. für Tests.
STIMMEN = Path(os.environ.get("STIMMSTUDIO_DATEN", WURZEL / "stimmen"))
GRUNDMODELLE = WURZEL / "grundmodelle"
KATALOG = GRUNDMODELLE / "katalog.json"
ERKENNUNG = GRUNDMODELLE / "erkennung.json"
TEXTE = WURZEL / "prompts"
PIPER = WURZEL / "tools" / "piper1-gpl"
PYTHON = WURZEL / ".venv" / "bin" / "python"
# Mit umgelenkten Daten bleiben auch die echten Einstellungen unberührt.
EINSTELLUNGEN = (STIMMEN if "STIMMSTUDIO_DATEN" in os.environ else WURZEL) / "einstellungen.json"
KARTE = WURZEL / "meine_orte.json"  # Straßen und Orte der Umgebung, nie auf GitHub
EINRICHTEN = WURZEL / "scripts" / "training_einrichten.sh"
