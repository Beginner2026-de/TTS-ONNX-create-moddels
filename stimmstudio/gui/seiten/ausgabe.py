"""Schritt 12 und 13: Modell erzeugen, anhören, aufs Handy bringen."""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QLineEdit

from ...core import export, training
from .. import ton
from ..bausteine import Befehl, Seite, knopf, melde, reihe, text


class ExportSeite(Seite):
    titel = "Modell erzeugen und anhören"
    kurz = "Export"
    braucht = "stil"
    hinweis = (
        "Nur nötig, wenn du beim Vergleichen kein Modell fürs Handy genommen hast. „Wie am Handy“ nutzt am PC dieselbe Technik "
        "wie die Android-App. Achte auf ei, au und eu."
    )

    def baue(self) -> None:
        self.auswahl = QComboBox()
        self.erzeugen = knopf("Modell erzeugen", self._erzeuge, "haupt")
        zeile = reihe(self.auswahl, self.erzeugen)
        zeile.setStretch(0, 1)
        self.layout_.addLayout(zeile)
        self.satz = QLineEdit(export.TESTSATZ)
        self.layout_.addWidget(self.satz)
        self.piper = knopf("Mit Piper anhören", lambda: self._sprich(False))
        self.android = knopf("Wie am Handy anhören", lambda: self._sprich(True))
        self.layout_.addLayout(reihe(self.piper, self.android, None))
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.befehl = Befehl()
        self.befehl.beendet.connect(self._fertig)
        self.befehl.hide()
        self.layout_.addWidget(self.befehl, 1)
        self.layout_.addStretch()
        self.spieler = ton.Spieler(self)
        self._probe = None

    def zeige(self) -> None:
        self.auswahl.clear()
        for c in training.checkpoints(self.zustand.stil):
            name = "Letzter Stand" if c.stem == "last" else c.stem
            self.auswahl.addItem(f"{name}  ({c.parent.parent.name})", str(c))
        letzter = training.letzter_checkpoint(self.zustand.stil)
        self.auswahl.setCurrentIndex(max(0, self.auswahl.findData(str(letzter))))
        self._schalte()

    def _schalte(self) -> None:
        frei = not self.befehl.laeuft
        da = export.piper_datei(self.zustand.stil).exists()
        self.erzeugen.setEnabled(frei and self.auswahl.count() > 0)
        self.piper.setEnabled(frei and da)
        self.android.setEnabled(frei and da)
        self.stand_geaendert.emit()

    def _cli(self, befehl: str, *rest: str) -> None:
        stil = self.zustand.stil
        self.befehl.cli(befehl, stil.ordner.parent.name, stil.ordner.name, *rest)
        self.befehl.hide()
        self._schalte()

    def _erzeuge(self) -> None:
        self._probe = None
        melde(self.meldung, "Modell wird erzeugt …")
        self._cli("exportiere", "--checkpoint", self.auswahl.currentData())

    def _sprich(self, android: bool) -> None:
        if not self.satz.text().strip():
            melde(self.meldung, "Gib einen Satz ein.", False)
            return
        name = "probe_android.wav" if android else "probe_piper.wav"
        self._probe = self.zustand.stil.export / name
        self.spieler.stoppe()
        melde(self.meldung, "Hörprobe wird erzeugt …")
        self._cli("sprich", *(["--android"] if android else []), "--", self.satz.text())

    def _fertig(self, gut: bool) -> None:
        self.befehl.setVisible(not gut)
        if not gut:
            melde(self.meldung, "Fehlgeschlagen. Die Ausgabe unten zeigt den Grund.", False)
        elif self._probe:
            melde(self.meldung, "Hörprobe läuft.", True)
            self.spieler.spiele(self._probe)
        else:
            melde(self.meldung, f"Fertig: {self.zustand.stil.export}", True)
        self._schalte()

    def verlasse(self) -> None:
        self.spieler.stoppe()

    def erledigt(self) -> bool:
        stil = self.zustand.stil
        return stil is not None and (export.android_ordner(stil) / "model.onnx").exists()

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft

    def brich_ab(self) -> None:
        self.befehl.beende()


class HandySeite(Seite):
    titel = "Aufs Handy bringen"
    kurz = "Handy"
    braucht = "stil"
    hinweis = (
        "1.  model.onnx eindeutig umbenennen, zum Beispiel anna-ruhig-1.onnx, und zusammen mit "
        "tokens.txt aufs Handy kopieren.<br><br>"
        "2.  In VoxSherpa TTS: Models → + → Import Local Model, beide Dateien wählen.<br><br>"
        "3.  Sprache German und Geschlecht wählen, dann Import to Library. Danach das Modell "
        "aktivieren.<br><br>"
        "4.  In den Android-Einstellungen nach „Sprachausgabe“ suchen und VoxSherpa als "
        "bevorzugte Engine wählen.<br><br>"
        "5.  HERE WeGo öffnen und eine kurze Route testen."
    )

    def baue(self) -> None:
        self.ort = text()
        self.layout_.addWidget(self.ort)
        self.layout_.addLayout(reihe(
            knopf("Ordner öffnen", self._oeffne, "haupt"),
            knopf("VoxSherpa-Seite öffnen", lambda: QDesktopServices.openUrl(
                QUrl("https://github.com/CodeBySonu95/VoxSherpa-TTS"))),
            None,
        ))
        self.layout_.addStretch()

    def zeige(self) -> None:
        ordner = export.android_ordner(self.zustand.stil)
        da = (ordner / "model.onnx").exists()
        melde(self.ort, str(ordner) if da else "Wähle zuerst im Schritt „Vergleichen“ ein Modell fürs Handy.", da)

    def _oeffne(self) -> None:
        ordner = export.android_ordner(self.zustand.stil)
        ordner.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(ordner)))
