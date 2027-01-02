"""Kleine Schaubilder für die Grafikkarte: Verlauf der letzten Minuten und Balken je Batch-Größe."""

import time
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QToolTip, QWidget

from ..sprache import t
from .bausteine import komma

GRUND, LINIE, GITTER = QColor("#14161b"), QColor("#4f7fd1"), QColor("#2d323b")
SCHRIFT, LEISE = QColor("#e8eaed"), QColor("#aeb4be")
MINUTEN = 5
LUECKE = 10  # Sekunden ohne Messung, danach beginnt eine neue Linie


def _klein(maler: QPainter, fett: bool = False) -> None:
    schrift = QFont(maler.font())
    schrift.setPixelSize(13)
    schrift.setBold(fett)
    maler.setFont(schrift)


class Verlauf(QWidget):
    """Eine Linie über die letzten fünf Minuten, rechts ist jetzt."""

    def __init__(self, titel: str, einheit: str, hoechstens: float) -> None:
        super().__init__()
        self.titel, self.einheit, self.hoechstens = titel, einheit, hoechstens
        self.werte: deque[tuple[float, float]] = deque()
        self._maus: float | None = None
        self.setFixedHeight(150)
        self.setMouseTracking(True)

    def fuege_an(self, wert: float, hoechstens: float | None = None) -> None:
        jetzt = time.monotonic()
        self.hoechstens = hoechstens or self.hoechstens
        self.werte.append((jetzt, wert))
        while self.werte[0][0] < jetzt - MINUTEN * 60 - LUECKE:
            self.werte.popleft()
        self.update()

    def _text(self, wert: float) -> str:
        return f"{wert:.0f} %" if self.einheit == "%" else f"{komma(wert)} {self.einheit}"

    def _flaeche(self) -> QRectF:
        return QRectF(12, 34, self.width() - 66, self.height() - 62)

    def _punkt(self, zeit: float, wert: float) -> QPointF:
        f = self._flaeche()
        return QPointF(f.right() + (zeit - time.monotonic()) / (MINUTEN * 60) * f.width(),
                       f.bottom() - min(1, wert / self.hoechstens) * f.height())

    def _strecken(self) -> list[list[QPointF]]:
        strecken: list[list[QPointF]] = []
        vorher = None
        for zeit, wert in self.werte:
            if vorher is None or zeit - vorher > LUECKE:
                strecken.append([])
            strecken[-1].append(self._punkt(zeit, wert))
            vorher = zeit
        return strecken

    def paintEvent(self, _ereignis) -> None:
        m, f = QPainter(self), self._flaeche()
        m.setRenderHint(QPainter.RenderHint.Antialiasing)
        m.setPen(Qt.PenStyle.NoPen)
        m.setBrush(GRUND)
        m.drawRoundedRect(self.rect(), 8, 8)
        _klein(m)
        m.setPen(LEISE)
        m.drawText(QRectF(12, 8, f.width(), 20), Qt.AlignmentFlag.AlignLeft, self.titel)
        if self.werte:
            _klein(m, True)
            m.setPen(SCHRIFT)
            m.drawText(QRectF(12, 8, self.width() - 24, 20), Qt.AlignmentFlag.AlignRight,
                       self._text(self.werte[-1][1]))
        _klein(m)
        for anteil in (0, 0.5, 1):
            y = f.bottom() - anteil * f.height()
            m.setPen(QPen(GITTER, 1))
            m.drawLine(QPointF(f.left(), y), QPointF(f.right(), y))
            m.setPen(LEISE)
            m.drawText(QRectF(f.right() + 8, y - 9, 46, 18), Qt.AlignmentFlag.AlignLeft,
                       komma(anteil * self.hoechstens).removesuffix(",0").removesuffix(".0"))
        m.drawText(QRectF(f.left(), f.bottom() + 5, 120, 18), Qt.AlignmentFlag.AlignLeft,
                   t("vor {minuten} min", minuten=MINUTEN))
        m.drawText(QRectF(f.right() - 120, f.bottom() + 5, 120, 18), Qt.AlignmentFlag.AlignRight, t("jetzt"))
        m.setClipRect(f.adjusted(0, -4, 6, 6))
        for strecke in self._strecken():
            weg = QPainterPath(strecke[0])
            for p in strecke[1:]:
                weg.lineTo(p)
            flaeche = QPainterPath(weg)
            flaeche.lineTo(strecke[-1].x(), f.bottom())
            flaeche.lineTo(strecke[0].x(), f.bottom())
            hauch = QColor(LINIE)
            hauch.setAlphaF(0.1)
            m.fillPath(flaeche, hauch)
            m.strokePath(weg, QPen(LINIE, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                   Qt.PenJoinStyle.RoundJoin))
        if self.werte:
            m.setPen(QPen(GRUND, 2))
            m.setBrush(LINIE)
            naechste = self._naechste()
            if naechste:
                p = self._punkt(*naechste)
                m.setPen(QPen(LEISE, 1))
                m.drawLine(QPointF(p.x(), f.top()), QPointF(p.x(), f.bottom()))
                m.setPen(QPen(GRUND, 2))
            m.drawEllipse(self._punkt(*(naechste or self.werte[-1])), 5, 5)

    def _naechste(self) -> tuple[float, float] | None:
        """Die Messung unter der Maus."""
        if self._maus is None or not self.werte:
            return None
        return min(self.werte, key=lambda w: abs(self._punkt(*w).x() - self._maus))

    def mouseMoveEvent(self, ereignis) -> None:
        self._maus = ereignis.position().x()
        if n := self._naechste():
            QToolTip.showText(ereignis.globalPosition().toPoint(), t(
                "vor {sekunden} s: {wert}", sekunden=round(time.monotonic() - n[0]), wert=self._text(n[1])), self)
        self.update()

    def leaveEvent(self, _ereignis) -> None:
        self._maus = None
        self.update()


class Batchbalken(QWidget):
    """Ein Balken je Batch-Größe, die schon einmal gelaufen ist. Die volle Breite ist die Karte."""

    ZEILE = 26

    def __init__(self) -> None:
        super().__init__()
        self.werte: dict[int, float] = {}
        self.gesamt = 1.0
        self.hide()

    def setze(self, werte: dict[int, float], gesamt: float) -> None:
        self.werte, self.gesamt = werte, gesamt
        self.setFixedHeight(len(werte) * self.ZEILE)
        self.setVisible(bool(werte))
        self.update()

    def paintEvent(self, _ereignis) -> None:
        m = QPainter(self)
        m.setRenderHint(QPainter.RenderHint.Antialiasing)
        _klein(m)
        links, breite = 90, self.width() - 90 - 70
        for i, (batch, gb) in enumerate(self.werte.items()):
            y = i * self.ZEILE
            m.setPen(LEISE)
            m.drawText(QRectF(0, y, links, self.ZEILE), Qt.AlignmentFlag.AlignVCenter, f"Batch {batch}")
            m.setPen(Qt.PenStyle.NoPen)
            m.fillRect(QRectF(links, y + 6, breite, 14), GRUND)
            laenge = min(1, gb / self.gesamt) * breite
            balken = QPainterPath()
            balken.setFillRule(Qt.FillRule.WindingFill)
            balken.addRoundedRect(QRectF(links, y + 6, laenge, 14), 4, 4)
            balken.addRect(QRectF(links, y + 6, min(6, laenge), 14))  # links gerade
            m.fillPath(balken, LINIE)
            m.setPen(SCHRIFT)
            m.drawText(QRectF(links + laenge + 8, y, 70, self.ZEILE), Qt.AlignmentFlag.AlignVCenter,
                       t("{zahl} GB", zahl=komma(gb)))
