"""Schritt 11: Zwischenstände und fertige Modelle mit eigenem Text vergleichen."""

import tempfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QMessageBox, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget,
)

from ...core import export, modelle, texte
from ...core.modelle import Modell
from ...sprache import t
from .. import ton
from ..bausteine import Arbeit, Seite, knopf, melde, reihe, text


class VergleichSeite(Seite):
    titel = "Modelle vergleichen"
    kurz = "Vergleichen"
    braucht = "stil"
    hinweis = (
        "Schreib einen Text und hör ihn mit jedem Modell. Während des Trainings kommen hier "
        "regelmäßig neue Zwischenstände dazu. Mehr Epochen klingen nicht immer besser."
    )

    def baue(self) -> None:
        self.feld = QPlainTextEdit()
        self.feld.setFixedHeight(84)
        self.layout_.addWidget(self.feld)
        self.alle = knopf(t("Ausgewählte nacheinander anhören"), self._spiele_auswahl, "haupt")
        self.stopp = knopf(t("Stopp"), self._halte_an)
        self.layout_.addLayout(reihe(
            self.alle, self.stopp, None, knopf(t("Anderes ONNX laden …"), self._lade_datei)
        ))
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.rollen = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame)
        self.rollen.setObjectName("rollen")
        self.layout_.addWidget(self.rollen, 1)
        self.haken: dict[Path, QCheckBox] = {}
        self.eintraege: list[Modell] = []
        self.sprecher = modelle.Sprecher()
        self.spieler = ton.Spieler(self)
        self.spieler.zu_ende.connect(self._naechstes)
        self.arbeit: Arbeit | None = None
        self._folge: list[Modell] = []
        self._stil = None
        self._danach: Callable | None = None
        self._ordner = tempfile.TemporaryDirectory(prefix="stimmstudio-")

    def zeige(self) -> None:
        if self._stil != self.zustand.stil:
            self._stil = self.zustand.stil
            self.feld.setPlainText(texte.testsatz(self._stil.sprache))
        self.eintraege = modelle.alle(self.zustand.stil)
        gewaehlt = {d for d, h in self.haken.items() if h.isChecked()}
        if not gewaehlt & {m.datei for m in self.eintraege}:
            gewaehlt = {m.datei for m in self.eintraege[:2]}
        self.haken = {}
        inhalt = QWidget(objectName="inhalt")
        spalte = QVBoxLayout(inhalt)
        spalte.setContentsMargins(0, 0, 8, 0)
        for m in self.eintraege:
            haken = QCheckBox(self._name(m))
            haken.setToolTip(str(m.datei))
            haken.setChecked(m.datei in gewaehlt)
            haken.toggled.connect(self._schalte)
            self.haken[m.datei] = haken
            teile = [haken, None]
            if m.ist_stand:
                teile.append(knopf(t("Fürs Handy nehmen"), lambda m=m: self._uebernimm(m)))
            teile.append(knopf(t("▶  Anhören"), lambda m=m: self._spiele([m])))
            spalte.addLayout(reihe(*teile))
        spalte.addStretch()
        self.rollen.setWidget(inhalt)
        if self.eintraege:
            melde(self.meldung, "")
        else:
            melde(self.meldung, t("Noch kein Modell da. Starte das Training oder lade eine ONNX-Datei."))
        self._schalte()

    def _name(self, m: Modell) -> str:
        if m.stil is None:
            return t("Geladen: {name}", name=m.name)
        if m.stil == self.zustand.stil:
            return m.name
        # Andere Personen und Stile lassen sich mitvergleichen.
        return f"{next(p.name for p in modelle.projekt.personen() if p.ordner == m.stil.ordner.parent)} › {m.stil.name} › {m.name}"

    def _schalte(self) -> None:
        self.alle.setEnabled(any(h.isChecked() for h in self.haken.values()))

    def _spiele_auswahl(self) -> None:
        self._spiele([m for m in self.eintraege if self.haken[m.datei].isChecked()])

    def _spiele(self, folge: list[Modell]) -> None:
        if not self.feld.toPlainText().strip():
            melde(self.meldung, t("Schreib zuerst einen Text."), False)
            return
        self.spieler.stoppe()
        self._folge = list(folge)
        self._naechstes()

    def _naechstes(self) -> None:
        if self._laeuft():
            return  # _bereit macht danach mit der aktuellen Folge weiter
        if not self._folge:
            melde(self.meldung, "")
            return
        m, folge = self._folge.pop(0), self._folge
        satz = " ".join(self.feld.toPlainText().split())
        ziel = Path(self._ordner.name) / "vergleich.wav"
        melde(self.meldung, t("Erzeuge: {name} …", name=self._name(m)))

        def spiele() -> None:
            if folge is not self._folge:  # inzwischen etwas anderes gewählt oder gestoppt
                self._naechstes()
                return
            melde(self.meldung, t("Es spricht: {name}", name=self._name(m)), True)
            self.spieler.spiele(ziel)

        self._arbeite(lambda: self.sprecher.sprich(m.datei, satz, ziel), spiele)

    def _uebernimm(self, m: Modell) -> None:
        if self._laeuft():
            return
        if export.piper_datei(m.stil).exists():
            frage = t("Das bisherige fertige Modell durch „{name}“ ersetzen?", name=m.name)
            if QMessageBox.question(self, "Stimmstudio", frage) != QMessageBox.StandardButton.Yes:
                return
        self._halte_an()
        melde(self.meldung, t("Modell wird fürs Handy vorbereitet …"))

        def fertig() -> None:
            self.zeige()
            melde(self.meldung, t("Übernommen: {name}. Weiter geht es im Schritt „Handy“.", name=m.name), True)
            self.stand_geaendert.emit()

        self._arbeite(lambda: modelle.uebernimm(m), fertig)

    def _laeuft(self) -> bool:
        return self.arbeit is not None

    def _arbeite(self, funktion: Callable, danach: Callable) -> None:
        self._danach = danach
        self.arbeit = Arbeit(funktion, self)
        self.arbeit.fehler.connect(self._fehler)
        self.arbeit.finished.connect(self._bereit)
        self.arbeit.start()

    def _fehler(self, fehler: Exception) -> None:
        self._danach, self._folge = None, []
        melde(self.meldung, t("Das Modell lässt sich nicht nutzen: {fehler}", fehler=fehler), False)

    def _bereit(self) -> None:
        self.arbeit.deleteLater()
        self.arbeit = None
        danach, self._danach = self._danach, None
        if danach:
            danach()

    def _halte_an(self) -> None:
        self._folge = []
        self.spieler.stoppe()
        melde(self.meldung, "")

    def _lade_datei(self) -> None:
        datei, _ = QFileDialog.getOpenFileName(self, t("ONNX-Modell wählen"), str(Path.home()),
                                               t("Piper-Modelle (*.onnx)"))
        if not datei:
            return
        try:
            modelle.lade_datei(Path(datei))
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.zeige()
        self.rollen.widget().setFocus(Qt.FocusReason.OtherFocusReason)

    def verlasse(self) -> None:
        self._halte_an()
        if self.arbeit:
            self.arbeit.wait(20000)
