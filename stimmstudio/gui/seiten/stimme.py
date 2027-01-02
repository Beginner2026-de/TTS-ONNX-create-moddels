"""Person und Sprechstil als Ordnerbaum wählen oder anlegen."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHeaderView, QLineEdit, QStyle, QTreeWidget, QTreeWidgetItem,
)

from ...core import projekt
from ...core.projekt import Person, Stil
from ...sprache import t
from ..bausteine import Seite, knopf, melde, reihe, text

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

    def zeige(self) -> None:
        self.baum.blockSignals(True)
        self.baum.clear()
        symbol = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        for person in projekt.personen():
            ast = QTreeWidgetItem(self.baum, [person.name])
            ast.setData(0, DATEN, person)
            ast.setIcon(0, symbol)
            ast.setExpanded(True)
            if person == self.zustand.person:
                self.baum.setCurrentItem(ast)
            for stil in person.stile():
                blatt = QTreeWidgetItem(
                    ast, [stil.name, projekt.SPRACHEN[stil.sprache][0], str(len(stil.clips()))])
                blatt.setData(0, DATEN, stil)
                blatt.setIcon(0, symbol)
                if stil == self.zustand.stil:
                    self.baum.setCurrentItem(blatt)
        self.baum.blockSignals(False)
        self._schalte()

    def _schalte(self) -> None:
        person = self.zustand.person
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
