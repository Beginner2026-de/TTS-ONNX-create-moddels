"""Schritt 6: Anforderungen erklären und Mikrofon testen."""

import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QProgressBar

from ...core import audio
from .. import ton
from ..bausteine import Seite, knopf, melde, reihe, text


class MikrofonSeite(Seite):
    titel = "Mikrofon und Lautsprecher"
    kurz = "Mikrofon"
    hinweis = (
        "• Ruhiger Raum mit Teppich, Vorhang oder Sofa, Fenster zu<br>"
        "• Mikrofon eine Handbreit neben dem Mund, Abstand immer gleich<br>"
        "• Vor und nach dem Satz kurz still sein<br>"
        "• Normal laut und gleichmäßig sprechen"
    )

    def baue(self) -> None:
        self.mikrofon = ton.GeraeteWahl(ton.MIKROFON)
        self.lautsprecher = ton.GeraeteWahl(ton.LAUTSPRECHER)
        felder = QFormLayout()
        felder.setSpacing(10)
        felder.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        felder.setLabelAlignment(Qt.AlignmentFlag.AlignVCenter)
        felder.addRow("Aufnehmen mit", self.mikrofon)
        felder.addRow("Abspielen über", self.lautsprecher)
        self.layout_.addLayout(felder)
        self.layout_.addWidget(text("In dreihundert Metern rechts abbiegen auf die Hauptstraße.", "gross"))
        self.pegel = QProgressBar(textVisible=False)
        self.layout_.addWidget(self.pegel)
        self.aufnehmen = knopf("Testaufnahme starten", self._umschalten, "aufnahme")
        self.anhoeren = knopf("Anhören", self._anhoeren)
        self.anhoeren.setEnabled(False)
        self.layout_.addLayout(reihe(self.aufnehmen, self.anhoeren, None))
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.layout_.addStretch()
        self.rekorder = ton.Rekorder(self)
        self.rekorder.pegel.connect(lambda p: self.pegel.setValue(int(p * 100)))
        self.rekorder.fehler.connect(lambda f: melde(self.meldung, f, False))
        self.spieler = ton.Spieler(self)
        self._ordner = tempfile.TemporaryDirectory(prefix="stimmstudio-")
        self.datei = Path(self._ordner.name) / "test.wav"

    def zeige(self) -> None:
        self.mikrofon.lade()
        self.lautsprecher.lade()
        if not ton.geraete(ton.MIKROFON):
            melde(self.meldung, "Kein Mikrofon gefunden. Ist das Headset eingeschaltet?", False)

    def _umschalten(self) -> None:
        if not self.rekorder.laeuft:
            self.spieler.stoppe()
            if self.rekorder.starte():
                self.aufnehmen.setText("Stopp")
                self.mikrofon.setEnabled(False)
                melde(self.meldung, "Aufnahme läuft …")
            return
        samples = self.rekorder.stoppe()
        self.aufnehmen.setText("Testaufnahme starten")
        self.mikrofon.setEnabled(True)
        b = audio.bewerte(samples, audio.AUFNAHMERATE)
        if len(samples):
            audio.schreibe(self.datei, samples, audio.AUFNAHMERATE)
        self.anhoeren.setEnabled(len(samples) > 0)
        werte = f"Sprache {b.sprache_db:.0f} dB, Hintergrund {b.rauschen_db:.0f} dB."
        melde(self.meldung, "Gute Aufnahme. " + werte if b.gut
              else " ".join(b.probleme) + " " + werte, b.gut)

    def _anhoeren(self) -> None:
        self.spieler.spiele(self.datei)

    def verlasse(self) -> None:
        if self.rekorder.laeuft:
            self._umschalten()
        self.spieler.stoppe()
