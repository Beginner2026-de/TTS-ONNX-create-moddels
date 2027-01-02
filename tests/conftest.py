import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from stimmstudio import pfade
from stimmstudio import sprache as oberflaeche
from stimmstudio.core import erkennung, grafik, karte, papierkorb, projekt


def kein_netz(*_):
    raise OSError("Tests gehen nie ins Internet.")


@pytest.fixture(autouse=True)
def daten(tmp_path, monkeypatch):
    """Tests arbeiten nie im echten Stimmenordner."""
    monkeypatch.setattr(pfade, "STIMMEN", tmp_path / "stimmen")
    monkeypatch.setattr(pfade, "EINSTELLUNGEN", tmp_path / "einstellungen.json")
    monkeypatch.setattr(pfade, "KARTE", tmp_path / "meine_orte.json")
    monkeypatch.setattr(erkennung, "aktiv", lambda: None)
    monkeypatch.setattr(karte, "_hole", kein_netz)
    # Nie in den echten Papierkorb: hier verschwindet es einfach.
    monkeypatch.setattr(papierkorb, "_verschiebe", lambda pfad: bool(
        pfad.rename(tmp_path / f"weg-{len(list(tmp_path.iterdir()))}")))
    monkeypatch.setattr(grafik, "miss", lambda pid=None: None)
    oberflaeche.setze("de")
    return tmp_path / "stimmen"


@pytest.fixture(autouse=True)
def keine_stillen_fehler(monkeypatch):
    """Qt verschluckt Fehler in Knopfdrücken und Signalen. Im Test sollen sie auffallen."""
    fehler = []
    monkeypatch.setattr(sys, "excepthook", lambda art, wert, spur: fehler.append(repr(wert)))
    yield
    assert fehler == []


@pytest.fixture
def stil():
    return projekt.neue_person("Jörg Weiß", True).neuer_stil("Ruhig", "de_DE")


@pytest.fixture
def sprache():
    """Zwei Sekunden Ton mit je 0,5 s fast stillem Rand."""
    rate = 48000
    rauschen = np.random.default_rng(0).normal(0, 0.0005, rate * 3).astype(np.float32)
    t = np.arange(rate * 2) / rate
    rauschen[rate // 2 : rate // 2 + rate * 2] += (0.3 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
    return rauschen, rate
