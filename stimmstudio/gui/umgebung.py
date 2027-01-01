"""Fenster, das Straßen und Orte rund um eine Adresse holt."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget,
)

from ..core import karte
from ..sprache import t
from .bausteine import Arbeit, knopf, melde, reihe, text


class UmgebungDialog(QDialog):
    def __init__(self, eltern: QWidget) -> None:
        super().__init__(eltern)
        self.setObjectName("inhalt")
        self.setWindowTitle(t("Meine Umgebung"))
        self.setMinimumWidth(620)
        self.arbeit: Arbeit | None = None
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(28, 24, 28, 24)
        aufbau.setSpacing(16)
        aufbau.addWidget(text(t(
            "Aus der Karte kommen Hauptstraßen, Autobahnen, Ausfahrten und Orte, die du wirklich "
            "befährst. Ort oder Postleitzahl reicht, die genaue Adresse ist nicht nötig.")))
        self.adresse = QLineEdit(placeholderText=t("Adresse, Ort oder Postleitzahl"))
        self.umkreis = QSpinBox(minimum=5, maximum=60, value=25, singleStep=5, suffix=" km")
        self.umkreis.setAlignment(Qt.AlignmentFlag.AlignCenter)
        felder = QFormLayout()
        felder.setSpacing(10)
        felder.setLabelAlignment(Qt.AlignmentFlag.AlignVCenter)
        felder.addRow(t("Wo?"), self.adresse)
        felder.addRow(t("Umkreis"), self.umkreis)
        aufbau.addLayout(felder)
        self.meldung = text()
        aufbau.addWidget(self.meldung)
        aufbau.addWidget(text(t(
            "Die Eingabe geht zur Suche an OpenStreetMap und wird nicht gespeichert. Die gefundenen "
            "Namen bleiben auf diesem PC und kommen nie auf GitHub.") +
            "<br>© OpenStreetMap contributors", "hinweis"))
        aufbau.addWidget(text(t("Meine Ziele, eins pro Zeile:")))
        self.ziele = QPlainTextEdit("\n".join(karte.ziele()))
        self.ziele.setPlaceholderText(t("Zum Beispiel: Arbeit, Oma, Ostsee"))
        self.ziele.setFixedHeight(96)
        aufbau.addWidget(self.ziele)
        self.suchen = knopf(t("Orte suchen"), self._suche, "haupt")
        self.suchen.setDefault(True)
        self.loeschen = knopf(t("Löschen"), self._loesche)
        self.fertig = knopf(t("Fertig"), self.accept)
        for k in (self.loeschen, self.fertig):
            k.setAutoDefault(False)
        aufbau.addLayout(reihe(self.suchen, self.loeschen, None, self.fertig))
        self._zeige()

    def _zeige(self) -> None:
        u = karte.umgebung()
        self.loeschen.setEnabled(bool(u))
        if not u:
            melde(self.meldung, t("Noch keine Orte geladen."))
            return
        self.umkreis.setValue(u["umkreis"])
        melde(self.meldung, t(
            "{gegend}, {umkreis} km. Straßen: {strassen}, Orte: {orte}, Autobahnen: {autobahnen}, "
            "Ausfahrten: {ausfahrten}", gegend=u["gegend"], umkreis=u["umkreis"],
            **{art: len(u[art]) for art in ("strassen", "orte", "autobahnen", "ausfahrten")}), True)

    def _suche(self) -> None:
        if self.arbeit:
            return
        adresse, umkreis = self.adresse.text(), self.umkreis.value()
        melde(self.meldung, t("Karte wird geladen …"))
        self._sperre(True)
        self.arbeit = Arbeit(lambda: karte.suche(adresse, umkreis), self)
        self.arbeit.ergebnis.connect(lambda _: self._zeige())
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(self._ende)
        self.arbeit.start()

    def _sperre(self, an: bool) -> None:
        for teil in (self.suchen, self.adresse, self.umkreis, self.fertig):
            teil.setEnabled(not an)
        self.loeschen.setEnabled(not an and bool(karte.umgebung()))

    def _ende(self) -> None:
        self.arbeit = None
        self._sperre(False)

    def _loesche(self) -> None:
        karte.vergiss()
        self._zeige()

    def done(self, ergebnis: int) -> None:
        karte.setze_ziele(self.ziele.toPlainText().splitlines())
        super().done(ergebnis)

    def reject(self) -> None:
        if not self.arbeit:  # Der Abruf endet von selbst nach höchstens wenigen Minuten.
            super().reject()
