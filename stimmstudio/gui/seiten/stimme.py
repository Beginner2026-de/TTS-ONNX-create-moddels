"""Person und Sprechstil als Ordnerbaum wählen oder anlegen."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHeaderView, QInputDialog, QLineEdit, QMessageBox, QStyle, QTreeWidget,
    QTreeWidgetItem,
)

from ...core import papierkorb, projekt, verwaltung
from ...core.projekt import Person, Stil
from ...sprache import t
from ..bausteine import Seite, knopf, melde, platz, reihe, text

DATEN = Qt.ItemDataRole.UserRole


class StimmeSeite(Seite):
    titel = "Wer spricht, und wie?"
    kurz = "Stimme"
    hinweis = (
        "Jede Person hat einen Ordner, darin liegen ihre Sprechstile, zum Beispiel ruhig oder "
        "Navigation. Aus jedem Stil wird ein eigenes Modell. Doppelklick auf einen Stil führt "
        "weiter. Deine Auswahl ist beim nächsten Start wieder da."
    )

    def baue(self) -> None:
        self.baum = QTreeWidget()
        self.baum.setHeaderLabels([t("Ordner"), t("Gesprochene Sprache"), t("Aufnahmen")])
        kopf = self.baum.header()
        kopf.setStretchLastSection(False)
        kopf.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.baum.currentItemChanged.connect(self._gewaehlt)
        self.baum.itemDoubleClicked.connect(self._nimm)
        self.layout_.addWidget(self.baum, 1)

        self.umbenennen = knopf(t("Umbenennen …"), self._benenne_um)
        self.loeschen = knopf(t("Löschen …"), self._loesche)
        self.zurueckholen = knopf(t("Löschen rückgängig"), self._hole_zurueck)
        self.zurueckholen.hide()
        self.layout_.addLayout(reihe(self.umbenennen, self.loeschen, self.zurueckholen, None))
        for taste, aktion in (("F2", self._benenne_um), ("Del", self._loesche)):
            QShortcut(taste, self.baum, aktion, context=Qt.ShortcutContext.WidgetShortcut)
        self.geloescht: list[verwaltung.Geloescht] = []

        self.stilname = QLineEdit()
        self.stilname.returnPressed.connect(self._stil_anlegen)
        self.sprache = QComboBox()
        for kuerzel, angaben in projekt.SPRACHEN.items():
            self.sprache.addItem(angaben[0], kuerzel)
        self.sprache.setCurrentIndex(self.sprache.findData(projekt.standardsprache()))
        self.stilknopf = knopf(t("Sprechstil anlegen"), self._stil_anlegen)
        self.layout_.addLayout(reihe(self.stilname, self.sprache, self.stilknopf))

        self.name = QLineEdit(placeholderText=t("Name der neuen Person"))
        self.name.returnPressed.connect(self._person_anlegen)
        self.zustimmung = QCheckBox(t("Ich bin es selbst, oder die Person hat ausdrücklich zugestimmt."))
        self.layout_.addLayout(reihe(self.name, knopf(t("Person anlegen"), self._person_anlegen)))
        self.layout_.addWidget(self.zustimmung)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self, auswahl: Person | Stil | None = None) -> None:
        auswahl = auswahl or self.zustand.stil or self.zustand.person
        self.baum.blockSignals(True)
        self.baum.clear()
        symbol = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        for person in projekt.personen():
            ast = QTreeWidgetItem(self.baum, [person.name])
            ast.setData(0, DATEN, person)
            ast.setIcon(0, symbol)
            ast.setExpanded(True)
            if person == auswahl:
                self.baum.setCurrentItem(ast)
            for stil in person.stile():
                blatt = QTreeWidgetItem(
                    ast, [stil.name, projekt.SPRACHEN[stil.sprache][0], str(len(stil.clips()))])
                blatt.setData(0, DATEN, stil)
                blatt.setIcon(0, symbol)
                if stil == auswahl:
                    self.baum.setCurrentItem(blatt)
        self.baum.blockSignals(False)
        self._schalte()

    def _schalte(self) -> None:
        person = self.zustand.person
        for k in (self.umbenennen, self.loeschen):
            k.setEnabled(self.baum.currentItem() is not None)
        self.stilname.setEnabled(person is not None)
        self.stilknopf.setEnabled(person is not None)
        self.stilname.setPlaceholderText(
            t("Neuer Sprechstil für {name}", name=person.name) if person
            else t("Lege zuerst eine Person an."))

    def _gewaehlt(self, eintrag: QTreeWidgetItem | None, _alt=None) -> None:
        if not eintrag:
            return
        daten = eintrag.data(0, DATEN)
        if isinstance(daten, Stil):
            self.zustand.waehle(Person(daten.ordner.parent), daten)
        elif daten != self.zustand.person:
            stile = daten.stile()  # Gibt es nur einen, ist er gemeint.
            self.zustand.waehle(daten, stile[0] if len(stile) == 1 else None)
        self._schalte()

    def _nimm(self, eintrag: QTreeWidgetItem) -> None:
        if isinstance(eintrag.data(0, DATEN), Stil):
            self._gewaehlt(eintrag)
            self.gehe_weiter.emit()

    def _angeklickt(self) -> Person | Stil | None:
        """Was im Baum markiert ist. Bei nur einem Stil ist das nicht immer der gewählte Stil."""
        eintrag = self.baum.currentItem()
        return eintrag.data(0, DATEN) if eintrag else None

    def _benenne_um(self) -> None:
        if not (ziel := self._angeklickt()):
            return
        name, ok = QInputDialog.getText(
            self, "Stimmstudio", t("Neuer Name für „{name}“:", name=ziel.name), text=ziel.name)
        if not ok or name.strip() == ziel.name:
            return
        try:
            verwaltung.benenne_um(ziel, name)
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.zeige(ziel)
        self.zustand.geaendert.emit()
        melde(self.meldung, t("Heißt jetzt „{name}“. Alle Daten sind unverändert, auch der Ordner auf "
                              "der Festplatte heißt noch {ordner}.",
                              name=ziel.name, ordner=ziel.ordner.name), True)

    def _loesche(self) -> None:
        if not (ziel := self._angeklickt()):
            return
        if self.zustand.beschaeftigt():
            melde(self.meldung, t("Warte, bis der laufende Vorgang fertig ist."), False)
            return
        stile = verwaltung.stile(ziel)
        frage = (t("Die Person „{name}“ mit allen Sprechstilen löschen?", name=ziel.name)
                 if isinstance(ziel, Person)
                 else t("Den Sprechstil „{name}“ löschen?", name=ziel.name))
        frage += "\n\n" + t(
            "Dazu gehören alle Aufnahmen ({anzahl}) und Modelle, zusammen {platz}.",
            anzahl=sum(len(s.clips()) for s in stile), platz=platz(papierkorb.groesse(ziel.ordner)))
        frage += "\n\n" + t(
            "Alles kommt in den Papierkorb und lässt sich zurückholen, bis du ihn leerst. Sichern "
            "kannst du die Aufnahmen vorher im Schritt „Prüfen“.")
        ja, nein = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(self, "Stimmstudio", frage, ja | nein, nein) != ja:
            return
        try:
            weg = verwaltung.loesche(ziel)
        except (RuntimeError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.geloescht.append(weg)
        self.zustand.waehle(None if isinstance(ziel, Person) else Person(ziel.ordner.parent))
        self.zeige()
        self._zeige_rueckgaengig()
        melde(self.meldung, t("„{name}“ liegt im Papierkorb.", name=weg.name), True)

    def _zeige_rueckgaengig(self) -> None:
        self.zurueckholen.setVisible(bool(self.geloescht))
        if self.geloescht:
            self.zurueckholen.setToolTip(self.geloescht[-1].name)

    def _hole_zurueck(self) -> None:
        try:
            ziel = verwaltung.hole_zurueck(self.geloescht[-1])
        except OSError as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.geloescht.pop()
        if isinstance(ziel, Stil):
            self.zustand.waehle(Person(ziel.ordner.parent), ziel)
        else:
            self.zustand.waehle(ziel)
        self.zeige()
        self._zeige_rueckgaengig()
        melde(self.meldung, t("„{name}“ ist wieder da.", name=ziel.name), True)

    def _person_anlegen(self) -> None:
        try:
            person = projekt.neue_person(self.name.text(), self.zustimmung.isChecked())
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.name.clear()
        self.zustimmung.setChecked(False)
        self.zustand.waehle(person)
        self.zeige()
        self.stilname.setFocus()
        melde(self.meldung, t("{name} ist angelegt. Lege jetzt einen Sprechstil an, zum Beispiel "
                              "Navigation.", name=person.name), True)

    def _stil_anlegen(self) -> None:
        if not self.zustand.person:
            return
        try:
            stil = self.zustand.person.neuer_stil(self.stilname.text(), self.sprache.currentData())
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.stilname.clear()
        self.zustand.waehle(self.zustand.person, stil)
        self.zeige()
        melde(self.meldung, t("Ordner: {ordner}", ordner=stil.ordner), True)

    def erledigt(self) -> bool:
        return self.zustand.stil is not None
