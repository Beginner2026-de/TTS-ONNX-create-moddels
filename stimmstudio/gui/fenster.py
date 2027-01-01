"""Hauptfenster: links die Schritte, rechts immer genau eine Seite."""

import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QTranslator
from PySide6.QtGui import QColor, QPalette, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QListWidget, QMainWindow, QMessageBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .. import sprache
from ..core import einstellungen
from ..sprache import t
from .bausteine import Seite, Zustand, knopf, reihe, text
from .hilfe import Hilfefenster
from .seiten import SEITEN


class Fenster(QMainWindow):
    offen: "Fenster | None" = None

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Stimmstudio")
        self.resize(1120, 780)
        self.zustand = Zustand()
        self.leiste = QListWidget(objectName="leiste")
        self.stapel = QStackedWidget()
        self.seiten: list[Seite] = [klasse(self.zustand) for klasse in SEITEN]
        for nummer, seite in enumerate(self.seiten, 1):
            self.leiste.addItem(f"{nummer}.  {t(seite.kurz)}")
            self.stapel.addWidget(seite)
            seite.stand_geaendert.connect(self._aktualisiere)
            seite.gehe_weiter.connect(lambda: self.oeffne(self.stapel.currentIndex() + 1))
            seite.gehe_zu.connect(self._gehe_zu)
            seite.hilfe.connect(self._hilfe)
        self.hilfe = Hilfefenster(self)
        QShortcut("F1", self, self._hilfe)
        self.sprachwahl = QComboBox(objectName="sprachwahl")
        for kuerzel, name in sprache.OBERFLAECHEN.items():
            self.sprachwahl.addItem(name, kuerzel)
        self.sprachwahl.setCurrentIndex(self.sprachwahl.findData(sprache.aktuell()))
        self.sprachwahl.activated.connect(lambda _: self._wechsle(self.sprachwahl.currentData()))
        links = QWidget(objectName="links")
        links.setFixedWidth(235)
        spalte = QVBoxLayout(links)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.addWidget(self.leiste, 1)
        unten = QVBoxLayout()
        unten.setContentsMargins(16, 0, 16, 24)
        # Zweisprachig, damit man die Auswahl auch in einer fremden Sprache wiederfindet.
        unten.addWidget(text("Sprache / Language", "kontext"))
        unten.addWidget(self.sprachwahl)
        spalte.addLayout(unten)
        self.kontext = text("", "kontext")
        self.zurueck = knopf(t("Zurück"), lambda: self.oeffne(self.stapel.currentIndex() - 1))
        self.weiter = knopf(t("Weiter"), lambda: self.oeffne(self.stapel.currentIndex() + 1), "haupt")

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
        ganz.addWidget(links)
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
        self.hilfe.zeige(self.seiten[nummer].kurz)
        self.seiten[nummer].zeige()
        self._aktualisiere()

    def _hilfe(self) -> None:
        self.hilfe.show()
        self.hilfe.raise_()
        self.hilfe.activateWindow()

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

    def _wechsle(self, kuerzel: str) -> None:
        """Baut das Fenster in der neuen Sprache neu auf, an derselben Stelle im Ablauf."""
        if kuerzel == sprache.aktuell():
            return
        if any(getattr(s, "beschaeftigt", lambda: False)() for s in self.seiten):
            self.sprachwahl.setCurrentIndex(self.sprachwahl.findData(sprache.aktuell()))
            QMessageBox.information(
                self, "Stimmstudio", t("Warte, bis der laufende Vorgang fertig ist."))
            return
        nummer = self.stapel.currentIndex()
        self.seiten[nummer].verlasse()
        einstellungen.setze("oberflaeche", kuerzel)
        sprache.setze(kuerzel)
        uebersetze_qt(QApplication.instance())
        neu = Fenster()
        neu.resize(self.size())
        neu.zustand.waehle(self.zustand.person, self.zustand.stil)
        neu.oeffne(nummer)
        neu.show()
        if self.hilfe.isVisible():
            neu._hilfe()
        self.hilfe.close()
        Fenster.offen = neu  # Python räumt das Fenster sonst sofort weg
        self.hide()
        self.deleteLater()

    def closeEvent(self, ereignis) -> None:
        for seite in self.seiten:
            beschaeftigt = getattr(seite, "beschaeftigt", None)
            if beschaeftigt and beschaeftigt():
                antwort = QMessageBox.question(
                    self, "Stimmstudio", t("„{kurz}“ läuft noch. Abbrechen und schließen?", kurz=t(seite.kurz))
                )
                if antwort != QMessageBox.StandardButton.Yes:
                    ereignis.ignore()
                    return
                seite.brich_ab()
        self.seiten[self.stapel.currentIndex()].verlasse()
        self.hilfe.close()  # Sonst läuft das Programm unsichtbar weiter.
        ereignis.accept()


def stil() -> str:
    ordner = Path(__file__).parent
    # Qt sucht Bilder sonst im Startordner statt neben der Stildatei.
    return (ordner / "stil.qss").read_text(encoding="utf-8").replace(
        "BILDER", (ordner / "bilder").as_posix()
    )


def farben() -> QPalette:
    """Dunkle Grundfarben für alles, was die Stildatei nicht kennt, etwa den Ordnerdialog."""
    p, rolle, aus = QPalette(), QPalette.ColorRole, QPalette.ColorGroup.Disabled
    for welche, farbe in {
        rolle.Window: "#1b1e24", rolle.Base: "#14161b", rolle.AlternateBase: "#1b1e24",
        rolle.Button: "#323843", rolle.ToolTipBase: "#242830", rolle.Highlight: "#2f6fde",
        rolle.Light: "#434a57", rolle.Midlight: "#3c4350", rolle.Mid: "#2d323b",
        rolle.Dark: "#14161b", rolle.Shadow: "#0c0d10", rolle.PlaceholderText: "#8b929e",
        rolle.Link: "#6ea8fe", rolle.LinkVisited: "#6ea8fe", rolle.BrightText: "#ffffff",
        rolle.HighlightedText: "#ffffff", rolle.WindowText: "#e8eaed", rolle.Text: "#e8eaed",
        rolle.ButtonText: "#e8eaed", rolle.ToolTipText: "#e8eaed",
    }.items():
        p.setColor(welche, QColor(farbe))
    for welche in (rolle.WindowText, rolle.Text, rolle.ButtonText):
        p.setColor(aus, welche, QColor("#6d7480"))
    return p


def uebersetze_qt(app: QApplication) -> None:
    """Übersetzt auch die Knöpfe in Qts eigenen Fenstern, zum Beispiel „Abbrechen“."""
    if alt := getattr(app, "uebersetzer", None):
        app.removeTranslator(alt)
    app.uebersetzer = QTranslator(app)
    ordner = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    ort = QLocale("pt_BR" if sprache.aktuell() == "pt" else sprache.aktuell())
    if app.uebersetzer.load(ort, "qtbase", "_", ordner):
        app.installTranslator(app.uebersetzer)


def gestalte(app: QApplication) -> None:
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    app.setStyle("Fusion")
    app.setPalette(farben())
    app.setStyleSheet(stil())
    uebersetze_qt(app)


def starte() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Stimmstudio")
    app.setDesktopFileName("stimmstudio")
    gestalte(app)
    Fenster.offen = Fenster()
    Fenster.offen.show()
    return app.exec()
