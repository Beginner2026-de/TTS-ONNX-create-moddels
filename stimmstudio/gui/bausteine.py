"""Wiederverwendbare Teile der Oberfläche."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QProcess, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from .. import pfade
from .. import sprache
from ..core import einstellungen, projekt
from ..core.projekt import Clip, Person, Stil
from ..sprache import t


class Zustand(QObject):
    """Gewählte Person und gewählter Sprechstil, gemeinsam für alle Seiten."""

    geaendert = Signal()
    clip_gut = Signal(object)  # eine auffällige Aufnahme ist jetzt fehlerfrei

    def __init__(self) -> None:
        super().__init__()
        self.person: Person | None = None
        self.stil: Stil | None = None
        self.clip: Clip | None = None  # soll als Nächstes zum Bearbeiten geöffnet werden
        self.auffaellige: list[Clip] = []  # kommen danach an die Reihe
        self.beschaeftigt: Callable[[], bool] = lambda: False  # läuft auf irgendeiner Seite etwas?

    def waehle(self, person: Person | None, stil: Stil | None = None) -> None:
        if (person, stil) != (self.person, self.stil):
            self.person, self.stil = person, stil
            self.clip, self.auffaellige = None, []
            einstellungen.setze("auswahl", [d.ordner.name for d in (person, stil) if d])
            self.geaendert.emit()

    def lade(self) -> None:
        """Die Auswahl vom letzten Mal, soweit es sie noch gibt."""
        namen = einstellungen.lies("auswahl", [])
        person = next((p for p in projekt.personen() if [p.ordner.name] == namen[:1]), None)
        if person:
            self.waehle(person, next(
                (s for s in person.stile() if [s.ordner.name] == namen[1:]), None))


class Seite(QWidget):
    """Ein Schritt. `erledigt` entscheidet, ob „Weiter“ frei ist."""

    titel = ""
    kurz = ""
    hinweis = ""
    braucht = ""  # "", "person" oder "stil"
    stand_geaendert = Signal()
    gehe_weiter = Signal()
    gehe_zu = Signal(str)  # Kurzname der Seite
    hilfe = Signal()

    def __init__(self, zustand: Zustand) -> None:
        super().__init__()
        self.zustand = zustand
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(40, 32, 40, 16)
        self.layout_.setSpacing(16)
        hilfe = knopf(t("Hilfe"), self.hilfe.emit)
        hilfe.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Die Leertaste gehört der Aufnahme.
        hilfe.setToolTip("F1")
        kopf = reihe(text(sprache.t(self.titel), "titel"), hilfe)
        kopf.setStretch(0, 1)
        self.layout_.addLayout(kopf)
        if self.hinweis:
            self.layout_.addWidget(text(sprache.t(self.hinweis), "hinweis"))
        self.baue()

    def baue(self) -> None: ...

    def zeige(self) -> None:
        """Wird bei jedem Öffnen der Seite aufgerufen."""

    def verlasse(self) -> None:
        """Wird beim Verlassen der Seite aufgerufen."""

    def erledigt(self) -> bool:
        return True


def text(inhalt: str = "", name: str = "") -> QLabel:
    label = QLabel(inhalt)
    label.setWordWrap(True)
    label.setObjectName(name)
    return label


def knopf(beschriftung: str, aktion: Callable, art: str = "") -> QPushButton:
    k = QPushButton(beschriftung)
    k.setProperty("art", art)
    k.clicked.connect(lambda _=False: aktion())
    return k


def komma(zahl: float) -> str:
    """Eine Nachkommastelle, geschrieben wie in der Sprache der Oberfläche."""
    wert = f"{zahl:.1f}"
    return wert if sprache.aktuell() == "en" else wert.replace(".", ",")


def platz(anzahl: int) -> str:
    """Dateigröße in MB oder GB."""
    if anzahl >= 1e9:
        return t("{zahl} GB", zahl=komma(anzahl / 1e9))
    return t("{zahl} MB", zahl=f"{anzahl / 1e6:.0f}")


def reihe(*teile: QWidget | None) -> QHBoxLayout:
    """Nebeneinander; None steht für einen dehnbaren Abstand."""
    zeile = QHBoxLayout()
    zeile.setSpacing(10)
    for teil in teile:
        if teil is None:
            zeile.addStretch()
        else:
            zeile.addWidget(teil)
    return zeile


def melde(label: QLabel, inhalt: str, gut: bool | None = None) -> None:
    label.setText(inhalt)
    label.setProperty("stand", {True: "gut", False: "schlecht", None: ""}[gut])
    label.style().unpolish(label)
    label.style().polish(label)


class Arbeit(QThread):
    """Führt eine Funktion im Hintergrund aus."""

    ergebnis = Signal(object)
    fehler = Signal(object)

    def __init__(self, funktion: Callable, eltern: QObject) -> None:
        super().__init__(eltern)
        self._funktion = funktion

    def run(self) -> None:
        try:
            self.ergebnis.emit(self._funktion())
        except Exception as fehler:  # noqa: BLE001 - wird auf der Seite angezeigt
            self.fehler.emit(fehler)


class Befehl(QPlainTextEdit):
    """Startet ein Programm und zeigt seine Ausgabe."""

    beendet = Signal(bool)
    zeile = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setMaximumBlockCount(1000)
        self._prozess = QProcess(self)
        self._prozess.setWorkingDirectory(str(pfade.WURZEL))
        self._prozess.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._prozess.readyReadStandardOutput.connect(self._lies)
        self._prozess.finished.connect(lambda code, _status: self.beendet.emit(code == 0))
        self._prozess.errorOccurred.connect(self._startfehler)

    @property
    def laeuft(self) -> bool:
        return self._prozess.state() != QProcess.ProcessState.NotRunning

    def starte(self, programm: str, argumente: list[str]) -> None:
        if not self.laeuft:
            self.clear()
            self._prozess.start(programm, argumente)

    def cli(self, *argumente: str) -> None:
        self.starte(str(pfade.PYTHON), ["-m", "stimmstudio.core.cli", *argumente])

    def beende(self) -> None:
        if self.laeuft:
            self._prozess.terminate()
            self._prozess.waitForFinished(5000)

    def _lies(self) -> None:
        roh = bytes(self._prozess.readAllStandardOutput().data()).decode(errors="replace")
        zeilen = roh.replace("\r", "\n").rstrip()
        self.appendPlainText(zeilen)
        self.zeile.emit(zeilen.rsplit("\n", 1)[-1])

    def _startfehler(self, fehler: QProcess.ProcessError) -> None:
        if fehler == QProcess.ProcessError.FailedToStart:
            self.appendPlainText(self._prozess.errorString())
            self.beendet.emit(False)
