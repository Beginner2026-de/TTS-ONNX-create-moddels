"""Kleine Karte von OpenStreetMap mit Markierung und Umkreis."""

from PySide6.QtCore import QCoreApplication, QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from ..core import karte
from ..sprache import t
from .bausteine import Arbeit, knopf

QUELLE = "© OpenStreetMap contributors"


class Kartenbild(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(210)
        self.ort: dict | None = None
        self.umkreis = 25
        self.naeher = 0  # Zoomstufen über dem Ausschnitt, der den Umkreis zeigt
        self.bilder: dict[tuple[int, int, int], QPixmap] = {}
        self.arbeit: Arbeit | None = None
        self._fehler = self._zu = False
        # Erst laden, wenn sich kurz nichts mehr ändert. Das schont den Kartendienst.
        self._warte = QTimer(self, singleShot=True, interval=300)
        self._warte.timeout.connect(self._lade)
        QCoreApplication.instance().aboutToQuit.connect(self._beende)
        self.plus = knopf("+", lambda: self._zoome(1), "karte")
        self.minus = knopf("−", lambda: self._zoome(-1), "karte")
        for stelle, (k, name) in enumerate(((self.plus, t("Näher")), (self.minus, t("Weiter weg")))):
            k.setParent(self)
            k.setAutoDefault(False)
            k.setToolTip(name)
            k.setAccessibleName(name)
            k.setGeometry(10, 10 + 38 * stelle, 32, 32)
        self.zeige(None, self.umkreis)

    def zeige(self, ort: dict | None, umkreis: int) -> None:
        if ort != self.ort:
            self.naeher = 0
        self.ort, self.umkreis = ort, umkreis
        self._neu()

    def _beende(self) -> None:
        """Ein Thread darf beim Programmende nicht mehr laufen, sonst stürzt Qt ab."""
        self.schliesse()
        if self.arbeit:
            self.arbeit.wait()

    def schliesse(self) -> None:
        self._zu = True
        self._warte.stop()

    @property
    def zoom(self) -> int:
        return min(18, karte.zoomstufe(self.ort["lat"], self.umkreis, self.height() - 24) + self.naeher)

    def _zoome(self, stufen: int) -> None:
        self.naeher += stufen
        self._neu()

    def _neu(self) -> None:
        self._fehler = False
        self.plus.setVisible(bool(self.ort))
        self.minus.setVisible(bool(self.ort))
        if self.ort:
            self.plus.setEnabled(self.zoom < 18)
            self.minus.setEnabled(self.naeher > 0)
            self._warte.start()
        self.update()

    def _kacheln(self) -> list[tuple[tuple[int, int, int], float, float]]:
        return karte.kacheln(self.ort["lat"], self.ort["lon"], self.zoom, self.width(), self.height())

    def _lade(self) -> None:
        if self.arbeit or not self.ort or self._zu:
            return
        fehlend = [k for k, *_ in self._kacheln() if k not in self.bilder]
        if fehlend:
            self.arbeit = Arbeit(lambda: [(k, karte.kachel(*k)) for k in fehlend if not self._zu], self)
            self.arbeit.ergebnis.connect(self._nimm)
            self.arbeit.fehler.connect(lambda _: setattr(self, "_fehler", True))
            self.arbeit.finished.connect(self._ende)
            self.arbeit.start()

    def _nimm(self, geladen: list[tuple[tuple[int, int, int], bytes]]) -> None:
        for k, roh in geladen:
            bild = QPixmap()
            bild.loadFromData(roh)
            self.bilder[k] = bild

    def _ende(self) -> None:
        self.arbeit = None
        self.update()
        if not self._fehler:
            self._lade()  # Inzwischen kann ein anderer Ausschnitt gefragt sein.

    def resizeEvent(self, _ereignis) -> None:
        self._neu()

    def paintEvent(self, _ereignis) -> None:
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.fillRect(self.rect(), QColor("#14161b"))
        grau = QColor("#9aa1ad")
        maler.setPen(grau)
        if not self.ort:
            maler.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                           t("Hier siehst du, ob die Stelle stimmt."))
            return
        fehlt = False
        for k, x, y in self._kacheln():
            if k in self.bilder:
                maler.drawPixmap(round(x), round(y), self.bilder[k])
            else:
                fehlt = True
        if fehlt:
            maler.drawText(self.rect().adjusted(0, 0, 0, -60), Qt.AlignmentFlag.AlignCenter,
                           t("Das Kartenbild ist gerade nicht erreichbar.") if self._fehler
                           else t("Karte wird geladen …"))
        mitte = QPointF(self.width() / 2, self.height() / 2)
        radius = self.umkreis * karte.punkte_je_km(self.ort["lat"], self.zoom)
        maler.setPen(QPen(QColor("#2f6fde"), 2))
        maler.setBrush(QColor(47, 111, 222, 30))
        maler.drawEllipse(mitte, radius, radius)
        maler.setPen(QPen(QColor("white"), 2))
        maler.setBrush(QColor("#d93025"))
        maler.drawEllipse(mitte, 7, 7)
        kasten = maler.fontMetrics().boundingRect(QUELLE).adjusted(-6, -3, 6, 3)
        kasten.moveBottomRight(self.rect().bottomRight())
        maler.fillRect(kasten, QColor(255, 255, 255, 215))
        maler.setPen(QColor("#222222"))
        maler.drawText(kasten, Qt.AlignmentFlag.AlignCenter, QUELLE)
