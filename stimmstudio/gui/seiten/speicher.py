"""Zeigt als Ordnerbaum, was das Programm auf der Festplatte belegt, und räumt auf Wunsch auf."""

import shutil
from html import escape

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHeaderView, QMessageBox, QStyle, QTreeWidget, QTreeWidgetItem

from ... import pfade
from ...core import speicher
from ...sprache import t
from ..bausteine import Arbeit, Seite, knopf, melde, platz, reihe, text

DATEN = Qt.ItemDataRole.UserRole


class SpeicherSeite(Seite):
    titel = "Speicher"
    kurz = "Speicher"
    hinweis = (
        "Alles, was geladen oder erzeugt wurde. Hake an, was du nicht mehr brauchst. Aufnahmen und "
        "ein laufendes Training sind geschützt."
    )

    def baue(self) -> None:
        self.baum = QTreeWidget()
        self.baum.setHeaderLabels([t("Was"), t("Größe"), t("Hinweis")])
        kopf = self.baum.header()
        kopf.setStretchLastSection(False)
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.baum.itemChanged.connect(lambda *_: self._zaehle())
        self.baum.currentItemChanged.connect(lambda *_: self._zaehle())
        self.layout_.addWidget(self.baum, 1)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.loeschen = knopf(t("Ausgewählte löschen …"), self._loesche)
        self.ordner = knopf(t("Ordner öffnen"), self._oeffne)
        self.layout_.addLayout(reihe(self.loeschen, self.ordner, None))
        self.arbeit: Arbeit | None = None
        self._danach = ""

    def zeige(self) -> None:
        if self.arbeit:
            return
        melde(self.meldung, t("Größen werden gemessen …"))
        self.loeschen.setEnabled(False)
        self.ordner.setEnabled(False)
        self.arbeit = Arbeit(speicher.uebersicht, self)
        self.arbeit.ergebnis.connect(self._fuelle)
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(self._fertig)
        self.arbeit.start()

    def _fertig(self) -> None:
        self.arbeit.deleteLater()
        self.arbeit = None

    def _fuelle(self, gruppen: list[speicher.Eintrag]) -> None:
        erstes_mal = self.baum.topLevelItemCount() == 0
        offen = {e.name for z, e in self._zeilen() if z.isExpanded()}
        self.baum.blockSignals(True)
        self.baum.clear()
        for gruppe in gruppen:
            self._haenge_an(self.baum, gruppe, offen, erstes_mal)
        self.baum.blockSignals(False)
        self._zaehle()

    def _haenge_an(self, oben, e: speicher.Eintrag, offen: set[str], auf: bool) -> None:
        zeile = QTreeWidgetItem(oben, [e.name, platz(e.groesse), e.hinweis])
        zeile.setData(0, DATEN, e)
        zeile.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if e.loeschbar:
            zeile.setFlags(zeile.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            zeile.setCheckState(0, Qt.CheckState.Unchecked)
        if e.kinder:
            zeile.setIcon(0, self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        for kind in e.kinder:
            self._haenge_an(zeile, kind, offen, auf and not e.pfade and kind.groesse > 2e9)
        zeile.setExpanded(auf or e.name in offen)

    def _zeilen(self) -> list[tuple[QTreeWidgetItem, speicher.Eintrag]]:
        stapel = [self.baum.topLevelItem(i) for i in range(self.baum.topLevelItemCount())]
        alle = []
        while stapel:
            zeile = stapel.pop(0)
            alle.append((zeile, zeile.data(0, DATEN)))
            stapel = [zeile.child(i) for i in range(zeile.childCount())] + stapel
        return alle

    def _auswahl(self) -> list[speicher.Eintrag]:
        return [e for z, e in self._zeilen()
                if not e.kinder and not e.fest and z.checkState(0) == Qt.CheckState.Checked]

    def _zaehle(self) -> None:
        auswahl = self._auswahl()
        frei = shutil.disk_usage(pfade.STIMMEN if pfade.STIMMEN.exists() else pfade.WURZEL).free
        gesamt = sum(self.baum.topLevelItem(i).data(0, DATEN).groesse
                     for i in range(self.baum.topLevelItemCount()))
        inhalt = t("Zusammen {gesamt}. Auf der Festplatte sind {frei} frei.",
                   gesamt=platz(gesamt), frei=platz(frei))
        if auswahl:
            inhalt += " " + t("Ausgewählt: {platz}.", platz=platz(sum(e.groesse for e in auswahl)))
        melde(self.meldung, f"{self._danach} {inhalt}".strip(), True if self._danach else None)
        self.loeschen.setEnabled(bool(auswahl))
        self.ordner.setEnabled(self._ordner() is not None)

    def _loesche(self) -> None:
        auswahl = self._auswahl()
        namen = [f"{z.parent().text(0)}: {e.name}" for z, e in self._zeilen()
                 if e in auswahl and z.parent()]
        liste = [f"• {escape(n)}" for n in namen[:12]] + (["…"] if len(namen) > 12 else [])
        frage = t("In den Papierkorb legen?") + "<br><br>" + "<br>".join(liste) + "<br><br>" + t(
            "Ausgewählt: {platz}.", platz=platz(sum(e.groesse for e in auswahl)))
        if any(e.letzter_stand for e in auswahl):
            frage += "<br><br><b>" + t("Ein „Letzter Stand“ ist dabei. Ohne ihn kann dieses Training "
                                       "nicht mehr weitergehen.") + "</b>"
        if QMessageBox.question(self, "Stimmstudio", frage) != QMessageBox.StandardButton.Yes:
            return
        try:
            speicher.loesche(auswahl)
        except (OSError, ValueError) as fehler:
            self.zeige()
            melde(self.meldung, str(fehler), False)
            return
        self._danach = t("Erledigt. Der Platz wird frei, wenn du den Papierkorb leerst.")
        self.zeige()

    def _ordner(self):
        """Ordner des angeklickten Eintrags, bei einer Gruppe der des ersten Inhalts."""
        zeile = self.baum.currentItem()
        e = zeile.data(0, DATEN) if zeile else None
        while e and not e.pfade and e.kinder:
            e = e.kinder[0]
        if not e or not e.pfade:
            return None
        return e.pfade[0] if e.pfade[0].is_dir() else e.pfade[0].parent

    def _oeffne(self) -> None:
        if ordner := self._ordner():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ordner)))

    def verlasse(self) -> None:
        self._danach = ""
        if self.arbeit:
            self.arbeit.wait(10000)
