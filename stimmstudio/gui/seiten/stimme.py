"""Schritt 4 und 5: Person und Sprechstil wählen oder anlegen."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit, QListWidget, QListWidgetItem

from ...core import projekt
from ...sprache import t
from ..bausteine import Seite, knopf, melde, reihe, text


class PersonSeite(Seite):
    titel = "Wer spricht?"
    kurz = "Person"
    hinweis = "Doppelklick auf eine Person öffnet ihre Sprechstile. Oder lege eine neue an."

    def baue(self) -> None:
        self.liste = QListWidget()
        self.liste.currentItemChanged.connect(self._gewaehlt)
        self.liste.itemDoubleClicked.connect(self._nimm)
        self.layout_.addWidget(self.liste, 1)
        self.name = QLineEdit(placeholderText=t("Name der neuen Person"))
        self.name.returnPressed.connect(self._anlegen)
        self.layout_.addLayout(reihe(self.name, knopf(t("Anlegen"), self._anlegen)))
        self.zustimmung = QCheckBox(t("Ich bin es selbst, oder die Person hat ausdrücklich zugestimmt."))
        self.layout_.addWidget(self.zustimmung)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self) -> None:
        self.liste.blockSignals(True)
        self.liste.clear()
        for person in projekt.personen():
            eintrag = QListWidgetItem(t("{name}   (Sprechstile: {stile})", name=person.name, stile=len(person.stile())))
            eintrag.setData(Qt.ItemDataRole.UserRole, person)
            self.liste.addItem(eintrag)
            if person == self.zustand.person:
                self.liste.setCurrentItem(eintrag)
        self.liste.blockSignals(False)

    def _gewaehlt(self, eintrag: QListWidgetItem | None, _alt=None) -> None:
        if eintrag:
            person = eintrag.data(Qt.ItemDataRole.UserRole)
            if person != self.zustand.person:
                self.zustand.waehle(person)

    def _nimm(self, eintrag: QListWidgetItem) -> None:
        self._gewaehlt(eintrag)
        self.gehe_weiter.emit()

    def _anlegen(self) -> None:
        try:
            person = projekt.neue_person(self.name.text(), self.zustimmung.isChecked())
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.name.clear()
        self.zustimmung.setChecked(False)
        self.zustand.waehle(person)
        melde(self.meldung, t("{name} ist angelegt.", name=person.name), True)
        self.zeige()

    def erledigt(self) -> bool:
        return self.zustand.person is not None


class StilSeite(Seite):
    titel = "Welcher Sprechstil?"
    kurz = "Sprechstil"
    braucht = "person"
    hinweis = (
        "Zum Beispiel ruhig, fröhlich oder Navigation. Aus jedem Stil wird ein eigenes Modell. "
        "Sprich innerhalb eines Stils immer gleich. Doppelklick auf einen Stil führt weiter."
    )

    def baue(self) -> None:
        self.liste = QListWidget()
        self.liste.currentItemChanged.connect(self._gewaehlt)
        self.liste.itemDoubleClicked.connect(self._nimm)
        self.layout_.addWidget(self.liste, 1)
        self.name = QLineEdit(placeholderText=t("Name des neuen Sprechstils"))
        self.name.returnPressed.connect(self._anlegen)
        self.sprache = QComboBox()
        for kuerzel, angaben in projekt.SPRACHEN.items():
            self.sprache.addItem(angaben[0], kuerzel)
        self.sprache.setCurrentIndex(self.sprache.findData(projekt.standardsprache()))
        self.layout_.addLayout(reihe(
            self.name, text(t("Gesprochene Sprache")), self.sprache,
            knopf(t("Anlegen"), self._anlegen)))
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self) -> None:
        self.liste.blockSignals(True)
        self.liste.clear()
        for stil in self.zustand.person.stile():
            eintrag = QListWidgetItem(t(
                "{name}   ({sprache}, Aufnahmen: {clips})", name=stil.name, clips=len(stil.clips()),
                sprache=projekt.SPRACHEN[stil.sprache][0]))
            eintrag.setData(Qt.ItemDataRole.UserRole, stil)
            self.liste.addItem(eintrag)
            if stil == self.zustand.stil:
                self.liste.setCurrentItem(eintrag)
        self.liste.blockSignals(False)

    def _gewaehlt(self, eintrag: QListWidgetItem | None, _alt=None) -> None:
        if eintrag:
            self.zustand.waehle(self.zustand.person, eintrag.data(Qt.ItemDataRole.UserRole))

    def _nimm(self, eintrag: QListWidgetItem) -> None:
        self._gewaehlt(eintrag)
        self.gehe_weiter.emit()

    def _anlegen(self) -> None:
        try:
            stil = self.zustand.person.neuer_stil(self.name.text(), self.sprache.currentData())
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.name.clear()
        self.zustand.waehle(self.zustand.person, stil)
        melde(self.meldung, t("Ordner: {ordner}", ordner=stil.ordner), True)
        self.zeige()

    def erledigt(self) -> bool:
        return self.zustand.stil is not None
