"""Fenster mit einer Tabelle: Wie stark rauscht jede Aufnahme, und hilft der Filter?"""

from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..core import audio, rauschen
from ..core.projekt import Stil
from ..sprache import t
from . import ton
from .bausteine import Arbeit, knopf, melde, reihe, text

URTEILE = {
    rauschen.GESENKT: ("Rauschen gesenkt", "#6fd08c"),
    rauschen.LEISE: ("leise, alles gut", "#aeb4be"),
    rauschen.NOETIG: ("Filter empfohlen", "#ff9a4d"),
    rauschen.HILFT_KAUM: ("Filter hilft kaum", "#e8eaed"),
}


class RauschDialog(QDialog):
    fortschritt = Signal(int)

    def __init__(self, eltern: QWidget, stil: Stil) -> None:
        super().__init__(eltern)
        self.setObjectName("inhalt")
        self.setWindowTitle(t("Rauschen prüfen"))
        self.resize(940, 680)
        self.stil = stil
        self.geaendert = False
        self.arbeit: Arbeit | None = None
        self.messungen: list[rauschen.Messung] = []
        self._ordner = TemporaryDirectory()
        self.spieler = ton.Spieler(self)
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(28, 24, 28, 24)
        aufbau.setSpacing(12)
        aufbau.addWidget(text(t(
            "Die Zahl sagt, wie weit das Rauschen unter deiner Stimme liegt. Je größer, desto "
            "besser, ab {grenze} dB ist alles gut. Klick eine Zeile an und hör dir beides an.",
            grenze=rauschen.LEISE_AB)))
        self.tabelle = QTableWidget(0, 5)
        self.tabelle.setHorizontalHeaderLabels(
            [t("Nr."), t("Satz"), t("Ohne Filter"), t("Mit Filter"), t("Ergebnis")])
        self.tabelle.verticalHeader().hide()
        self.tabelle.setShowGrid(False)
        self.tabelle.setWordWrap(False)
        self.tabelle.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        kopf = self.tabelle.horizontalHeader()
        kopf.setHighlightSections(False)
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabelle.itemSelectionChanged.connect(self._knoepfe)
        aufbau.addWidget(self.tabelle, 1)
        self.ohne = knopf(t("Ohne Filter anhören"), lambda: self._hoere(False))
        self.mit = knopf(t("Mit Filter anhören"), lambda: self._hoere(True))
        self.senken = knopf(t("Auswahl filtern"), lambda: self._wende_an(
            rauschen.senke, [m for m in self._auswahl() if not m.gesenkt]))
        self.zurueck = knopf(t("Filter zurücknehmen"), lambda: self._wende_an(
            rauschen.nimm_zurueck, [m for m in self._auswahl() if m.gesenkt]))
        aufbau.addLayout(reihe(self.ohne, self.mit, None, self.senken, self.zurueck))
        self.meldung = text()
        self.meldung.setMinimumHeight(40)
        aufbau.addWidget(self.meldung)
        self.alle = knopf("", lambda: self._wende_an(rauschen.senke, self._noetige()), "haupt")
        self.fertig = knopf(t("Fertig"), self.accept)
        aufbau.addLayout(reihe(self.alle, None, self.fertig))
        for k in (self.ohne, self.mit, self.senken, self.zurueck, self.alle, self.fertig):
            k.setAutoDefault(False)
        self.fortschritt.connect(lambda n: melde(self.meldung, f"{self._was} {n} %"))
        self._starte(t("Rauschen wird gemessen …"), lambda: None)

    def _noetige(self) -> list[rauschen.Messung]:
        return [m for m in self.messungen if m.urteil == rauschen.NOETIG]

    def _auswahl(self) -> list[rauschen.Messung]:
        zeilen = sorted({i.row() for i in self.tabelle.selectedIndexes()})
        return [self.messungen[z] for z in zeilen]

    def _knoepfe(self) -> None:
        frei, auswahl = self.arbeit is None, self._auswahl()
        self.ohne.setEnabled(frei and len(auswahl) == 1)
        self.mit.setEnabled(frei and len(auswahl) == 1)
        self.senken.setEnabled(frei and any(not m.gesenkt for m in auswahl))
        self.zurueck.setEnabled(frei and any(m.gesenkt for m in auswahl))
        self.alle.setText(t("Alle empfohlenen filtern ({anzahl})", anzahl=len(self._noetige())))
        self.alle.setEnabled(frei and bool(self._noetige()))
        self.fertig.setEnabled(frei)

    def _wende_an(self, aktion: Callable, messungen: list[rauschen.Messung]) -> None:
        self.spieler.stoppe()
        self.geaendert = True
        clips = [m.clip for m in messungen]
        self._starte(t("Aufnahmen werden geändert …"),
                     lambda: rauschen.fuer_alle(aktion, clips, self.fortschritt.emit))

    def _starte(self, was: str, vorher: Callable) -> None:
        """Erst ändern, dann alles neu messen."""
        self._was = was
        melde(self.meldung, was)

        def arbeite() -> tuple:
            anzahl = vorher()
            return anzahl, rauschen.miss_alle(self.stil, self.fortschritt.emit)

        self.arbeit = Arbeit(arbeite, self)
        self.arbeit.ergebnis.connect(self._zeige)
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(self._ende)
        self._knoepfe()
        self.arbeit.start()

    def _ende(self) -> None:
        self.arbeit = None
        self._knoepfe()

    def _zeige(self, teile: tuple) -> None:
        anzahl, messungen = teile
        gewaehlt = {m.clip for m in self._auswahl()}
        self.tabelle.clearSelection()
        self.messungen = messungen
        self.tabelle.setRowCount(len(messungen))
        self.tabelle.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for zeile, m in enumerate(messungen):
            name, farbe = URTEILE[m.urteil]
            ohne = t("Pausen stumm") if m.stumm else f"{m.ohne:.0f} dB"
            mit = "–" if m.mit is None else f"{m.mit:.0f} dB"
            for spalte, inhalt in enumerate((m.clip.nummer, m.clip.text, ohne, mit, t(name))):
                feld = QTableWidgetItem(inhalt)
                if spalte == 4:
                    feld.setForeground(QColor(farbe))
                elif spalte == 1:
                    feld.setToolTip(inhalt)
                self.tabelle.setItem(zeile, spalte, feld)
            if m.clip in gewaehlt:
                self.tabelle.selectRow(zeile)
        self.tabelle.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        noetig = len(self._noetige())
        kaum = sum(m.urteil == rauschen.HILFT_KAUM for m in messungen)
        saetze = [t("{anzahl} geändert. Das gilt ab dem nächsten Start des Trainings.",
                    anzahl=anzahl)] if anzahl else []
        saetze.append(t("Bei {anzahl} von {gesamt} Aufnahmen lohnt sich der Filter.",
                        anzahl=noetig, gesamt=len(messungen)))
        if kaum:
            saetze.append(t("Bei {anzahl} hilft er kaum. Stört dort etwas, nimm den Satz neu auf.",
                            anzahl=kaum))
        melde(self.meldung, " ".join(saetze), noetig == 0)

    def _hoere(self, mit: bool) -> None:
        m = self._auswahl()[0]
        self.spieler.stoppe()
        datei = m.clip.ungefiltert if m.gesenkt and not mit else m.clip.audio
        if mit and not m.gesenkt:
            datei = Path(self._ordner.name) / f"{m.clip.nummer}.wav"
            try:
                samples, rate = audio.lies(m.clip.audio)
                audio.schreibe(datei, audio.entrausche(samples, rate), rate)
            except (RuntimeError, OSError) as fehler:
                melde(self.meldung, str(fehler), False)
                return
        self.spieler.spiele(datei)

    def done(self, ergebnis: int) -> None:
        self.spieler.stoppe()
        self._ordner.cleanup()
        super().done(ergebnis)

    def reject(self) -> None:
        if self.arbeit is None:  # Die Arbeit dauert nur Sekunden und soll nicht halb enden.
            super().reject()
