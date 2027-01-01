"""Schritt 7: Festlegen, was gesprochen wird."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QPlainTextEdit, QSpinBox

from ...core import karte, texte
from ...sprache import t
from ..bausteine import Seite, knopf, melde, reihe, text
from ..umgebung import UmgebungDialog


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
            self.thema.addItem(t(name), schluessel)
        self.anzahl = QSpinBox(minimum=5, maximum=500, value=50, singleStep=10, suffix=" " + t("Sätze"))
        self.anzahl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout_.addLayout(reihe(
            self.thema, self.anzahl, knopf(t("Vorschläge einfügen"), self._vorschlagen), None,
            knopf(t("Meine Umgebung …"), self._umgebung)
        ))
        self.feld = QPlainTextEdit(placeholderText=t("Eigene Sätze hier eingeben …"))
        self.feld.textChanged.connect(self._zaehle)
        self.layout_.addWidget(self.feld, 1)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self) -> None:
        self.feld.setPlainText("\n".join(self.zustand.stil.textplan()))

    def _zeilen(self) -> list[str]:
        return [z.strip() for z in self.feld.toPlainText().splitlines() if z.strip()]

    def _umgebung(self) -> None:
        UmgebungDialog(self).exec()
        if karte.umgebung():
            self.thema.setCurrentIndex(self.thema.findData("umgebung"))

    def _vorschlagen(self) -> None:
        if self.thema.currentData() == "umgebung" and not karte.umgebung():
            self._umgebung()
            if not karte.umgebung():
                return
        vorhanden = self._zeilen()
        alle = texte.vorschlaege(self.thema.currentData(), self.zustand.stil.sprache)
        neu = [satz for satz in alle if satz not in vorhanden]
        self.feld.setPlainText("\n".join(vorhanden + neu[: self.anzahl.value()]))
        if not neu:
            melde(self.meldung, t("Zu diesem Thema sind schon alle Vorschläge eingefügt."), False)

    def _zaehle(self) -> None:
        zeilen = self._zeilen()
        inhalt = t("{zeilen} Sätze, ungefähr {minuten:.0f} Minuten Sprechzeit.", zeilen=len(zeilen), minuten=texte.minuten(zeilen))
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
