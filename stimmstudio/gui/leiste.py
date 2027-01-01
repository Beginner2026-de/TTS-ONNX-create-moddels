"""Leiste mit einem Feld je Aufnahme: was ist geprüft, auffällig oder noch nicht gesprochen?"""

from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QToolTip, QVBoxLayout, QWidget

from ..sprache import t
from .bausteine import text

OFFEN, BEKANNT, NEU, AUFFAELLIG, FEHLT = range(5)
FARBEN = ("#3a404b", "#4f7fd1", "#4fb870", "#ff9a4d", "#c58be0")
NAMEN = ("noch nicht geprüft", "schon früher geprüft, übersprungen", "gerade geprüft", "auffällig",
         "noch zu sprechen")


class _Felder(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.stand: list[int] = []
        self.texte: list[str] = []
        self.setFixedHeight(22)

    def paintEvent(self, _ereignis) -> None:
        maler = QPainter(self)
        maler.fillRect(self.rect(), QColor("#14161b"))
        if not self.stand:
            return
        breite = self.width() / len(self.stand)
        luecke = 1 if breite >= 4 else 0
        maler.setPen(Qt.PenStyle.NoPen)
        # Auffällige zuletzt, damit sie auch bei sehr vielen Aufnahmen sichtbar bleiben.
        for stufe in (OFFEN, BEKANNT, NEU, FEHLT, AUFFAELLIG):
            for i, wert in enumerate(self.stand):
                if wert == stufe:
                    rand = max(breite - luecke, 3 if stufe == AUFFAELLIG else 0)
                    maler.fillRect(QRectF(i * breite, 0, rand, self.height()), QColor(FARBEN[stufe]))

    def event(self, ereignis) -> bool:
        if ereignis.type() != QEvent.Type.ToolTip:
            return super().event(ereignis)
        stelle = int(ereignis.pos().x() * len(self.stand) / max(1, self.width()))
        if 0 <= stelle < len(self.texte):
            QToolTip.showText(ereignis.globalPos(),
                              f"{self.texte[stelle]}\n{t(NAMEN[self.stand[stelle]])}", self)
        return True


class Pruefleiste(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._felder = _Felder()
        self._legende = text()
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, 0)
        aufbau.setSpacing(6)
        aufbau.addWidget(self._felder)
        aufbau.addWidget(self._legende)
        self.setze([])

    @property
    def stand(self) -> list[int]:
        return self._felder.stand

    def setze(self, stand: list[int], texte: list[str] = ()) -> None:
        self._felder.stand, self._felder.texte = list(stand), list(texte)
        self._zeige()

    def melde(self, stelle: int, wert: int) -> None:
        if stelle < len(self.stand):
            self.stand[stelle] = wert
            self._zeige()

    def _zeige(self) -> None:
        self.setVisible(bool(self.stand))
        self._felder.update()
        self._legende.setText(" &nbsp; ".join(
            f'<span style="color:{FARBEN[wert] if wert else "#8b929e"}">■</span> '
            f"{self.stand.count(wert)} {t(NAMEN[wert])}"
            for wert in (BEKANNT, NEU, AUFFAELLIG, OFFEN, FEHLT) if wert in self.stand))
