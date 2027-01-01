"""Fenster, das Straßen und Orte rund um eine Adresse holt."""

from collections.abc import Callable
from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QLineEdit, QPlainTextEdit, QSpinBox, QVBoxLayout,
    QWidget,
)

from ..core import karte
from ..sprache import t
from .bausteine import Arbeit, knopf, melde, reihe, text
from .kartenbild import Kartenbild


class UmgebungDialog(QDialog):
    def __init__(self, eltern: QWidget) -> None:
        super().__init__(eltern)
        self.setObjectName("inhalt")
        self.setWindowTitle(t("Meine Umgebung"))
        self.setMinimumWidth(700)
        self.arbeit: Arbeit | None = None
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(28, 24, 28, 24)
        aufbau.setSpacing(12)
        aufbau.addWidget(text(t(
            "Aus der Karte kommen Hauptstraßen, Autobahnen, Ausfahrten und Orte, die du wirklich "
            "befährst. Ort oder Postleitzahl reicht, die genaue Adresse ist nicht nötig.")))
        self.adresse = QLineEdit(placeholderText=t("Marienplatz 1, 80331 München"))
        self.adresse.textEdited.connect(lambda _: self._setze_treffer([]))
        self.zeigen = knopf(t("Auf der Karte zeigen"), self._finde)
        self.zeigen.setDefault(True)
        self.treffer = QComboBox()
        self.treffer.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.treffer.setMinimumContentsLength(30)
        self.treffer.currentIndexChanged.connect(lambda _: self._zeige_karte())
        self.umkreis = QSpinBox(minimum=5, maximum=60, value=25, singleStep=5, suffix=" km")
        self.umkreis.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.umkreis.valueChanged.connect(lambda _: self._zeige_karte())
        felder = QFormLayout()
        felder.setSpacing(10)
        felder.setLabelAlignment(Qt.AlignmentFlag.AlignVCenter)
        felder.addRow(t("Wo?"), reihe(self.adresse, self.zeigen))
        self.hilfe = text(t("Schreibweise: Straße Hausnummer, Postleitzahl Ort. Nichts gefunden?") +
                          f'<br><a href="osm" style="color:#6ea8fe">{t("Auf OpenStreetMap suchen")}</a>',
                          "hinweis")
        self.hilfe.setWordWrap(False)
        self.hilfe.linkActivated.connect(lambda _: self._oeffne_osm())
        felder.addRow("", self.hilfe)
        felder.addRow(t("Gefunden"), self.treffer)
        felder.addRow(t("Umkreis"), self.umkreis)
        aufbau.addLayout(felder)
        self.karte = Kartenbild()
        aufbau.addWidget(self.karte, 1)
        self.meldung = text()
        self.meldung.setMinimumHeight(40)  # Zwei Zeilen, sonst schiebt sich die Karte darüber.
        aufbau.addWidget(self.meldung)
        aufbau.addWidget(text(t(
            "Suche und Karte kommen von OpenStreetMap. Deine Eingabe geht nur dorthin und wird nicht "
            "gespeichert. Die gefundenen Namen bleiben auf diesem PC und kommen nie auf GitHub."), "hinweis"))
        aufbau.addWidget(text(t("Meine Ziele, eins pro Zeile:")))
        self.ziele = QPlainTextEdit("\n".join(karte.ziele()))
        self.ziele.setPlaceholderText(t("Zum Beispiel: Arbeit, Oma, Ostsee"))
        self.ziele.setFixedHeight(76)
        aufbau.addWidget(self.ziele)
        self.suchen = knopf(t("Orte suchen"), self._suche, "haupt")
        self.loeschen = knopf(t("Löschen"), self._loesche)
        self.fertig = knopf(t("Fertig"), self.accept)
        for k in (self.suchen, self.loeschen, self.fertig):
            k.setAutoDefault(False)
        aufbau.addLayout(reihe(self.suchen, self.loeschen, None, self.fertig))
        self._setze_treffer([])
        self._zeige()
        self.adresse.setFocus()

    def _setze_treffer(self, orte: list[dict]) -> None:
        self.orte = orte
        self.treffer.clear()
        self.treffer.addItems([o["name"] for o in orte])
        self.treffer.setEnabled(len(orte) > 1)
        self._zeige_karte()

    def _ort(self) -> dict | None:
        stelle = self.treffer.currentIndex()
        return self.orte[stelle] if 0 <= stelle < len(self.orte) else None

    def _zeige_karte(self) -> None:
        self.karte.zeige(self._ort(), self.umkreis.value())

    def _oeffne_osm(self) -> None:
        adresse = self.adresse.text().strip()
        QDesktopServices.openUrl(QUrl("https://www.openstreetmap.org/" + (
            f"search?query={quote(adresse)}" if adresse else "")))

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

    def _finde(self) -> None:
        adresse = self.adresse.text()
        self._starte(lambda: karte.finde(adresse), t("Stelle wird gesucht …"), self._gefunden)

    def _gefunden(self, orte: list[dict]) -> None:
        self._setze_treffer(orte)
        melde(self.meldung, t("Stimmt die Stelle? Dann „Orte suchen“.") if len(orte) == 1 else
              t("Mehrere Stellen passen. Wähle bei „Gefunden“ die richtige, dann „Orte suchen“."))

    def _suche(self) -> None:
        adresse, umkreis, ort = self.adresse.text(), self.umkreis.value(), self._ort()

        def hole() -> list[dict]:
            orte = [ort] if ort else karte.finde(adresse)
            karte.lade(orte[0], umkreis)
            return orte

        def fertig(orte: list[dict]) -> None:
            if not ort:
                self._setze_treffer(orte)
            self._zeige()

        self._starte(hole, t("Straßen und Orte werden geladen …"), fertig)

    def _starte(self, aufgabe: Callable, meldung: str, danach: Callable) -> None:
        if self.arbeit:
            return
        melde(self.meldung, meldung)
        self._sperre(True)
        self.arbeit = Arbeit(aufgabe, self)
        self.arbeit.ergebnis.connect(danach)
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(self._ende)
        self.arbeit.start()

    def _sperre(self, an: bool) -> None:
        self.treffer.setEnabled(not an and len(self.orte) > 1)
        for teil in (self.zeigen, self.suchen, self.adresse, self.umkreis, self.fertig):
            teil.setEnabled(not an)
        self.loeschen.setEnabled(not an and bool(karte.umgebung()))

    def _ende(self) -> None:
        self.arbeit = None
        self._sperre(False)

    def _loesche(self) -> None:
        karte.vergiss()
        self._zeige()

    def showEvent(self, ereignis) -> None:
        # Qt rechnet umbrochene Texte sonst zu niedrig, und die Karte liegt über der Meldung.
        super().showEvent(ereignis)
        self.setMinimumHeight(self.layout().totalMinimumHeightForWidth(self.minimumWidth()))

    def done(self, ergebnis: int) -> None:
        karte.setze_ziele(self.ziele.toPlainText().splitlines())
        self.karte.schliesse()
        super().done(ergebnis)

    def reject(self) -> None:
        if not self.arbeit:  # Der Abruf endet von selbst nach höchstens wenigen Minuten.
            super().reject()
