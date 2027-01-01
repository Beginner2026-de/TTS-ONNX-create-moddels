"""Aufnehmen, Abspielen und Wellenform."""

import numpy as np
from PySide6.QtCore import QElapsedTimer, QObject, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtMultimedia import (
    QAudioFormat, QAudioOutput, QAudioSource, QMediaDevices, QMediaPlayer,
)
from PySide6.QtWidgets import QComboBox, QWidget

from ..core import einstellungen
from ..core.audio import AUFNAHMERATE
from ..core.markierung import Stelle
from ..sprache import t

MIKROFON, LAUTSPRECHER = "mikrofon", "lautsprecher"


def geraete(art: str) -> list:
    if art == LAUTSPRECHER:
        return QMediaDevices.audioOutputs()
    # „Monitor“-Quellen nehmen den PC-Ton auf, nicht die Stimme.
    return [g for g in QMediaDevices.audioInputs() if b".monitor" not in g.id().data()]


def standard(art: str):
    return (QMediaDevices.defaultAudioOutput() if art == LAUTSPRECHER
            else QMediaDevices.defaultAudioInput())


def gewaehlt(art: str) -> str:
    """Kennung des gewählten Geräts, leer für die Systemeinstellung."""
    return einstellungen.lies(art, "")


def geraet(art: str):
    """Das gewählte Gerät. Ist es nicht angeschlossen, gilt die Systemeinstellung."""
    kennung = gewaehlt(art)
    return next((g for g in geraete(art) if g.id().data().decode() == kennung), standard(art))


class GeraeteWahl(QComboBox):
    """Liste aller angeschlossenen Geräte. Aktualisiert sich beim Ein- und Ausstecken."""

    def __init__(self, art: str) -> None:
        super().__init__()
        self._art = art
        self._melder = QMediaDevices(self)
        (self._melder.audioOutputsChanged if art == LAUTSPRECHER
         else self._melder.audioInputsChanged).connect(self.lade)
        self.activated.connect(lambda _: einstellungen.setze(art, self.currentData()))
        self.lade()

    def lade(self) -> None:
        self.clear()
        name = standard(self._art).description() or t("kein Gerät")
        self.addItem(t("Wie im System eingestellt ({name})", name=name), "")
        for g in geraete(self._art):
            self.addItem(g.description(), g.id().data().decode())
        self.setCurrentIndex(max(0, self.findData(gewaehlt(self._art))))


class Rekorder(QObject):
    pegel = Signal(float)  # 0 bis 1
    fehler = Signal(str)

    def __init__(self, eltern: QObject) -> None:
        super().__init__(eltern)
        self._quelle: QAudioSource | None = None
        self._geraet = None
        self._daten = bytearray()

    @property
    def laeuft(self) -> bool:
        return self._quelle is not None

    def starte(self) -> bool:
        mikrofon = geraet(MIKROFON)
        if mikrofon.isNull():
            self.fehler.emit(t("Kein Mikrofon gefunden."))
            return False
        format_ = QAudioFormat()
        format_.setSampleRate(AUFNAHMERATE)
        format_.setChannelCount(1)
        format_.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self._daten = bytearray()
        self._quelle = QAudioSource(mikrofon, format_, self)
        self._geraet = self._quelle.start()
        # Über den Namen vergleichen: PySide6 kennt zwei Fehlertypen, die nie gleich sind.
        if self._geraet is None or self._quelle.error().name != "NoError":
            self._quelle.deleteLater()
            self._quelle = None
            self.fehler.emit(t("Das Mikrofon lässt sich nicht öffnen."))
            return False
        self._geraet.readyRead.connect(self._lies)
        return True

    def _lies(self) -> None:
        block = self._geraet.readAll().data()
        self._daten += block
        werte = np.frombuffer(block[: len(block) // 2 * 2], dtype="<i2")
        if len(werte):
            self.pegel.emit(float(np.abs(werte.astype(np.int32)).max()) / 32768)

    def stoppe(self) -> np.ndarray:
        if self._quelle is None:
            return np.zeros(0, dtype=np.float32)
        self._lies()
        self._quelle.stop()
        self._quelle.deleteLater()
        self._quelle = self._geraet = None
        self.pegel.emit(0)
        ganze = len(self._daten) // 2 * 2
        return np.frombuffer(bytes(self._daten[:ganze]), dtype="<i2").astype(np.float32) / 32768


class Spieler(QObject):
    zu_ende = Signal()
    position = Signal(float)  # Sekunden, -1 wenn nichts läuft

    def __init__(self, eltern: QObject) -> None:
        super().__init__(eltern)
        self._ausgabe = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._ausgabe)
        self._player.mediaStatusChanged.connect(self._stand)
        self._takt = QTimer(self, interval=25)
        self._takt.timeout.connect(self._melde_position)
        self._uhr = QElapsedTimer()
        self._gemeldet = -1
        self._player.playbackStateChanged.connect(self._laeuft)

    def _melde_position(self) -> None:
        # Der Player zählt in groben Schritten. Dazwischen läuft die Uhr weiter.
        stand = self._player.position()
        if stand != self._gemeldet:
            self._gemeldet = stand
            self._uhr.restart()
        weiter = min(self._uhr.elapsed(), 150) if stand else 0
        self.position.emit(min(stand + weiter, self._player.duration()) / 1000)

    def _laeuft(self, zustand: QMediaPlayer.PlaybackState) -> None:
        if zustand == QMediaPlayer.PlaybackState.PlayingState:
            self._takt.start()
        else:
            self._takt.stop()
            self.position.emit(-1)

    def _stand(self, stand: QMediaPlayer.MediaStatus) -> None:
        if stand in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            self.zu_ende.emit()

    def spiele(self, pfad) -> None:
        self._ausgabe.setDevice(geraet(LAUTSPRECHER))
        # Neu setzen, weil sich die Datei unter gleichem Namen ändern kann.
        self._player.setSource(QUrl())
        self._player.setSource(QUrl.fromLocalFile(str(pfad)))
        self._player.play()

    def stoppe(self) -> None:
        self._player.stop()
        self._player.setSource(QUrl())


class Wellenform(QWidget):
    """Zeigt den Ton. Mit der Maus wird ein Bereich markiert."""

    auswahl_geaendert = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(110)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self._samples = np.zeros(0, dtype=np.float32)
        self._rate = AUFNAHMERATE
        self._auswahl: tuple[float, float] | None = None
        self._start = 0.0
        self._stellen: list[Stelle] = []
        self._position = -1.0

    def setze(self, samples: np.ndarray, rate: int) -> None:
        self._samples, self._rate, self._auswahl = samples, rate, None
        self._stellen = []
        self.update()
        self.auswahl_geaendert.emit()

    def markiere(self, stellen: list[Stelle]) -> None:
        self._stellen = stellen
        self.setToolTip("\n".join(s.hinweis for s in stellen))
        self.update()

    def setze_position(self, sekunden: float) -> None:
        self._position = sekunden
        self.update()

    @property
    def auswahl(self) -> tuple[float, float] | None:
        """Markierter Bereich in Sekunden."""
        if self._auswahl is None or not len(self._samples):
            return None
        von, bis = sorted(self._auswahl)
        dauer = len(self._samples) / self._rate
        return (von * dauer, bis * dauer) if bis - von > 0.005 else None

    def _anteil(self, ereignis) -> float:
        return min(1.0, max(0.0, ereignis.position().x() / max(1, self.width())))

    def mousePressEvent(self, ereignis) -> None:
        self._start = self._anteil(ereignis)
        self._auswahl = None
        self.update()

    def mouseMoveEvent(self, ereignis) -> None:
        self._auswahl = (self._start, self._anteil(ereignis))
        self.update()

    def mouseReleaseEvent(self, _ereignis) -> None:
        self.auswahl_geaendert.emit()

    def paintEvent(self, _ereignis) -> None:
        maler = QPainter(self)
        maler.fillRect(self.rect(), QColor("#14161b"))
        breite, mitte = self.width(), self.height() / 2
        dauer = max(len(self._samples) / self._rate, 0.001)
        for stelle in self._stellen:
            von = stelle.von / dauer * breite
            feld = QRectF(von, 0, max(6, stelle.bis / dauer * breite - von), self.height())
            maler.fillRect(feld, QColor(255, 140, 60, 70))
            feld.setHeight(5)
            maler.fillRect(feld, QColor("#ff8c3c"))
        if len(self._samples) >= breite:
            grenzen = np.linspace(0, len(self._samples), breite + 1).astype(int)[:-1]
            oben = np.maximum.reduceat(self._samples, grenzen)
            unten = np.minimum.reduceat(self._samples, grenzen)
            maler.setPen(QColor("#6ea8fe"))
            for x in range(breite):
                maler.drawLine(x, int(mitte - oben[x] * mitte), x, int(mitte - unten[x] * mitte))
        if self._auswahl:
            von, bis = sorted(self._auswahl)
            farbe = QColor("#ffffff")
            farbe.setAlpha(50)
            maler.fillRect(QRectF(von * breite, 0, (bis - von) * breite, self.height()), farbe)
        if self._position >= 0:
            x = self._position / dauer * breite
            trifft = any(s.von <= self._position <= s.bis for s in self._stellen)
            farbe = QColor("#ff8c3c" if trifft else "#ffffff")
            schein = QColor(farbe)
            schein.setAlpha(60)
            maler.fillRect(QRectF(x - 7, 0, 14, self.height()), schein)
            maler.setPen(QPen(farbe, 3))
            maler.drawLine(int(x), 0, int(x), self.height())
