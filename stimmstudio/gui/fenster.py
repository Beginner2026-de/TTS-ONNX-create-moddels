"""Hauptfenster: links die Schritte, rechts immer genau eine Seite."""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QListWidget, QMainWindow, QMessageBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .bausteine import Seite, Zustand, knopf, reihe, text
from .seiten import SEITEN


class Fenster(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Stimmstudio")
        self.resize(1120, 780)
        self.zustand = Zustand()
        self.leiste = QListWidget(objectName="leiste")
        self.leiste.setFixedWidth(235)
        self.stapel = QStackedWidget()
        self.seiten: list[Seite] = [klasse(self.zustand) for klasse in SEITEN]
        for nummer, seite in enumerate(self.seiten, 1):
            self.leiste.addItem(f"{nummer}.  {seite.kurz}")
            self.stapel.addWidget(seite)
            seite.stand_geaendert.connect(self._aktualisiere)
            seite.gehe_weiter.connect(lambda: self.oeffne(self.stapel.currentIndex() + 1))
            seite.gehe_zu.connect(self._gehe_zu)
        self.kontext = text("", "kontext")
        self.zurueck = knopf("Zurück", lambda: self.oeffne(self.stapel.currentIndex() - 1))
        self.weiter = knopf("Weiter", lambda: self.oeffne(self.stapel.currentIndex() + 1), "haupt")

        rechts = QVBoxLayout()
        rechts.setContentsMargins(0, 0, 0, 0)
        rechts.addWidget(self.stapel, 1)
        fuss = reihe(self.zurueck, self.kontext, self.weiter)
        fuss.setStretch(1, 1)
        fuss.setContentsMargins(40, 8, 40, 24)
        self.kontext.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rechts.addLayout(fuss)
        mitte = QWidget(objectName="inhalt")
        ganz = QHBoxLayout(mitte)
        ganz.setContentsMargins(0, 0, 0, 0)
        ganz.setSpacing(0)
        ganz.addWidget(self.leiste)
        ganz.addLayout(rechts, 1)
        self.setCentralWidget(mitte)

        self.leiste.currentRowChanged.connect(self.oeffne)
        self.zustand.geaendert.connect(self._aktualisiere)
        self.oeffne(0)

    def _erlaubt(self, seite: Seite) -> bool:
        return not seite.braucht or getattr(self.zustand, seite.braucht) is not None

    def oeffne(self, nummer: int) -> None:
        if not 0 <= nummer < len(self.seiten) or not self._erlaubt(self.seiten[nummer]):
            return
        alt = self.stapel.currentIndex()
        if alt != nummer:
            self.seiten[alt].verlasse()
        self.stapel.setCurrentIndex(nummer)
        self.leiste.blockSignals(True)
        self.leiste.setCurrentRow(nummer)
        self.leiste.blockSignals(False)
        self.seiten[nummer].zeige()
        self._aktualisiere()

    def _gehe_zu(self, kurz: str) -> None:
        self.oeffne(next(i for i, s in enumerate(self.seiten) if s.kurz == kurz))

    def _aktualisiere(self) -> None:
        nummer = self.stapel.currentIndex()
        for i, seite in enumerate(self.seiten):
            eintrag = self.leiste.item(i)
            schalter = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            eintrag.setFlags(schalter if self._erlaubt(seite) else Qt.ItemFlag.NoItemFlags)
        letzte = nummer == len(self.seiten) - 1
        self.zurueck.setEnabled(nummer > 0)
        self.weiter.setVisible(not letzte)
        self.weiter.setEnabled(
            not letzte and self.seiten[nummer].erledigt()
            and self._erlaubt(self.seiten[nummer + 1])
        )
        teile = [t.name for t in (self.zustand.person, self.zustand.stil) if t]
        self.kontext.setText("  ›  ".join(teile))

    def closeEvent(self, ereignis) -> None:
        for seite in self.seiten:
            beschaeftigt = getattr(seite, "beschaeftigt", None)
            if beschaeftigt and beschaeftigt():
                antwort = QMessageBox.question(
                    self, "Stimmstudio", f"„{seite.kurz}“ läuft noch. Abbrechen und schließen?"
                )
                if antwort != QMessageBox.StandardButton.Yes:
                    ereignis.ignore()
                    return
                seite.brich_ab()
        self.seiten[self.stapel.currentIndex()].verlasse()
        ereignis.accept()


def stil() -> str:
    ordner = Path(__file__).parent
    # Qt sucht Bilder sonst im Startordner statt neben der Stildatei.
    return (ordner / "stil.qss").read_text(encoding="utf-8").replace(
        "BILDER", (ordner / "bilder").as_posix()
    )


def starte() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Stimmstudio")
    app.setDesktopFileName("stimmstudio")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyle("Fusion")
    app.setStyleSheet(stil())
    fenster = Fenster()
    fenster.show()
    return app.exec()
