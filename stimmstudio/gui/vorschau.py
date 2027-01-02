"""Zeigt vor dem Einfügen, welche Sätze schon da sind und welche dazukommen."""

from collections.abc import Callable
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QTextEdit, QVBoxLayout, QWidget

from ..core import texte
from ..sprache import t
from .bausteine import knopf, reihe, text

AUFGENOMMEN, FRISCH = QColor("#6fd08c"), QColor("#24406e")
DATEN = Qt.ItemDataRole.UserRole
Vorschlag = dict[str, list[str]]  # Kategorie → Sätze


class VorschauDialog(QDialog):
    def __init__(self, eltern: QWidget, da: list[str], aufgenommen: set[str],
                 hole: Callable[[set[str]], Vorschlag] | Vorschlag, einleitung: str = "") -> None:
        """hole liefert Vorschläge ohne die schon gezeigten. Ein festes Ergebnis geht auch."""
        super().__init__(eltern)
        self.setObjectName("inhalt")
        self.setWindowTitle(t("Vorschläge ansehen"))
        self.resize(1000, 640)
        self._hole = hole if callable(hole) else None
        self._gezeigt: set[str] = set()
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(28, 24, 28, 24)
        aufbau.setSpacing(12)
        aufbau.addWidget(text(einleitung or t(
            "Links steht, was du schon hast, rechts, was dazukommt. Nimm den Haken weg, wenn du "
            "einen Satz nicht möchtest.")))
        self.da = QTextEdit(readOnly=True, focusPolicy=Qt.FocusPolicy.NoFocus)
        self.da.setHtml("".join(
            f'<p style="margin:0 0 10px 0{f"; color:{AUFGENOMMEN.name()}" if s in aufgenommen else ""}">'
            f'{escape(s)}</p>' for s in da))
        self.neu = QListWidget()
        self.neu.setWordWrap(True)
        self.neu.setResizeMode(QListWidget.ResizeMode.Adjust)  # sonst stimmt die Zeilenhöhe nicht
        self.neu.itemChanged.connect(lambda _: self._zaehle())
        self.neukopf = text()
        spalten = QHBoxLayout()
        spalten.setSpacing(20)
        for kopf, liste in (
            (text(t("Schon da: {anzahl}, davon {fertig} aufgenommen (grün)", anzahl=len(da),
                    fertig=sum(s in aufgenommen for s in da))), self.da),
            (self.neukopf, self.neu),
        ):
            liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            spalte = QVBoxLayout()
            spalte.addWidget(kopf)
            spalte.addWidget(liste, 1)
            spalten.addLayout(spalte, 1)
        aufbau.addLayout(spalten, 1)
        self.andere = knopf(t("Andere Vorschläge"), self._mehr)
        self.andere.setVisible(self._hole is not None)
        self.dazu = knopf("", self.accept, "haupt")
        aufbau.addLayout(reihe(self.andere, None, knopf(t("Abbrechen"), self.reject), self.dazu))
        self._zeige(self._hole(set()) if self._hole else hole)

    def _zeige(self, vorschlag: Vorschlag) -> None:
        self.neu.blockSignals(True)
        self.neu.clear()
        for thema, zeilen in vorschlag.items():
            for satz in zeilen:
                zeile = QListWidgetItem(satz, self.neu)
                zeile.setData(DATEN, thema)
                zeile.setToolTip(f"{satz}\n{t(texte.THEMEN[thema])}")
                zeile.setFlags(zeile.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                zeile.setCheckState(Qt.CheckState.Checked)
                self._gezeigt.add(satz)
        self.neu.blockSignals(False)
        self._zaehle()

    def _mehr(self) -> None:
        """Ist alles durchgeblättert, geht es wieder von vorn los."""
        naechste = self._hole(self._gezeigt)
        if not any(naechste.values()):
            self._gezeigt.clear()
            naechste = self._hole(set())
        self._zeige(naechste)

    def _zaehle(self) -> None:
        anzahl = sum(map(len, self.auswahl().values()))
        self.neukopf.setText(t("Kommt dazu: {anzahl}", anzahl=anzahl))
        self.dazu.setText(t("{anzahl} Sätze hinzufügen", anzahl=anzahl))
        self.dazu.setEnabled(anzahl > 0)

    def auswahl(self) -> Vorschlag:
        gewaehlt: Vorschlag = {}
        for i in range(self.neu.count()):
            zeile = self.neu.item(i)
            if zeile.checkState() == Qt.CheckState.Checked:
                gewaehlt.setdefault(zeile.data(DATEN), []).append(zeile.text())
        return gewaehlt
