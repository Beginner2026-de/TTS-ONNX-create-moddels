"""Schritt 6: Anforderungen erklären und Mikrofon testen."""

import tempfile
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QProgressBar

from ...core import audio, projekt, texte
from ...sprache import t
from .. import ton
from ..bausteine import Seite, knopf, melde, reihe, text
from ..taste import Aufnahmetaste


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
        felder.addRow(t("Aufnehmen mit"), self.mikrofon)
        felder.addRow(t("Abspielen über"), self.lautsprecher)
        self.layout_.addLayout(felder)
        self.satz = text("", "gross")
        self.layout_.addWidget(self.satz)
        self.pegel = QProgressBar(textVisible=False)
        self.layout_.addWidget(self.pegel)
        self.aufnehmen = knopf(t("Testaufnahme starten"), self._umschalten, "aufnahme")
        self.anhoeren = knopf(t("Anhören"), self._anhoeren)
        self.anhoeren.setEnabled(False)
        self.taste = Aufnahmetaste(self, self._umschalten)
        self.layout_.addLayout(reihe(self.aufnehmen, self.anhoeren, None, self.taste))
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
        self.taste.lade()
        stil = self.zustand.stil
        self.satz.setText(texte.testsatz(stil.sprache if stil else projekt.standardsprache()))
        self.mikrofon.lade()
        self.lautsprecher.lade()
        if not ton.geraete(ton.MIKROFON):
            melde(self.meldung, t("Kein Mikrofon gefunden. Ist das Headset eingeschaltet?"), False)

    def _umschalten(self) -> None:
        if not self.rekorder.laeuft:
            self.spieler.stoppe()
            if self.rekorder.starte():
                self.aufnehmen.setText(t("Stopp"))
                self.mikrofon.setEnabled(False)
                self.taste.setEnabled(False)
                melde(self.meldung, t("Aufnahme läuft …"))
            return
        samples = self.rekorder.stoppe()
        self.aufnehmen.setText(t("Testaufnahme starten"))
        self.mikrofon.setEnabled(True)
        self.taste.setEnabled(True)
        b = audio.bewerte(samples, audio.AUFNAHMERATE)
        if len(samples):
            audio.schreibe(self.datei, samples, audio.AUFNAHMERATE)
        self.anhoeren.setEnabled(len(samples) > 0)
        werte = t("Sprache {sprache_db:.0f} dB, Hintergrund {rauschen_db:.0f} dB.", sprache_db=b.sprache_db, rauschen_db=b.rauschen_db)
        melde(self.meldung, t("Gute Aufnahme.") + " " + werte if b.gut
              else " ".join(b.probleme) + " " + werte, b.gut)

    def _anhoeren(self) -> None:
        self.spieler.spiele(self.datei)

    def verlasse(self) -> None:
        if self.rekorder.laeuft:
            self._umschalten()
        self.spieler.stoppe()
