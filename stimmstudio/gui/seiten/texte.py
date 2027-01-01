"""Schritt 7: Festlegen, was gesprochen wird."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QPlainTextEdit, QSpinBox

from ...core import texte
from ..bausteine import Seite, knopf, melde, reihe, text


class TexteSeite(Seite):
    titel = "Texte planen"
    kurz = "Texte"
    braucht = "stil"
    hinweis = (
        "Ein Satz pro Zeile. Schreib eigene Sätze oder füge Vorschläge ein. Gut ist eine Mischung "
        "aus Navigation und allgemeinen Sätzen. Ziel: etwa 60 Minuten."
    )

    def baue(self) -> None:
        self.thema = QComboBox()
        for schluessel, name in texte.THEMEN.items():
            self.thema.addItem(name, schluessel)
        self.anzahl = QSpinBox(minimum=5, maximum=500, value=50, singleStep=10, suffix=" Sätze")
        self.anzahl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_.addLayout(reihe(
            self.thema, self.anzahl, knopf("Vorschläge einfügen", self._vorschlagen), None
        ))
        self.feld = QPlainTextEdit(placeholderText="Eigene Sätze hier eingeben …")
        self.feld.textChanged.connect(self._zaehle)
        self.layout_.addWidget(self.feld, 1)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self) -> None:
        self.feld.setPlainText("\n".join(self.zustand.stil.textplan()))

    def _zeilen(self) -> list[str]:
        return [z.strip() for z in self.feld.toPlainText().splitlines() if z.strip()]

    def _vorschlagen(self) -> None:
        vorhanden = self._zeilen()
        neu = [t for t in texte.vorschlaege(self.thema.currentData()) if t not in vorhanden]
        self.feld.setPlainText("\n".join(vorhanden + neu[: self.anzahl.value()]))
        if not neu:
            melde(self.meldung, "Zu diesem Thema sind schon alle Vorschläge eingefügt.", False)

    def _zaehle(self) -> None:
        zeilen = self._zeilen()
        inhalt = f"{len(zeilen)} Sätze, ungefähr {texte.minuten(zeilen):.0f} Minuten Sprechzeit."
        funde = [(z, h) for z in zeilen for h in texte.hinweise(z)]
        if funde:
            melde(self.meldung, f"{inhalt} {funde[0][1]} („{funde[0][0][:60]}“)", False)
        else:
            melde(self.meldung, inhalt)
        self.stand_geaendert.emit()

    def verlasse(self) -> None:
        self.zustand.stil.setze_textplan(self._zeilen())

    def erledigt(self) -> bool:
        return bool(self._zeilen())
