"""Alle Modelle mit eigenem Text vergleichen, eins fürs Handy wählen, Überflüssiges löschen."""

import tempfile
from collections.abc import Callable
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QMessageBox, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget,
)

from ...core import export, modelle, papierkorb, texte
from ...core.modelle import Modell
from ...sprache import t
from .. import ton
from ..bausteine import Arbeit, Befehl, Seite, knopf, komma, melde, reihe, text


class ModelleSeite(Seite):
    titel = "Modelle vergleichen"
    kurz = "Modelle"
    braucht = "stil"
    hinweis = (
        "Schreib einen Text und hör ihn mit jedem Modell. Das Training legt hier regelmäßig neue "
        "Modelle ab. Nimm das, was dir am besten gefällt, fürs Handy. Mehr Epochen klingen nicht "
        "immer besser."
    )

    def baue(self) -> None:
        self.feld = QPlainTextEdit()
        self.feld.setFixedHeight(84)
        self.layout_.addWidget(self.feld)
        self.alle = knopf(t("Ausgewählte nacheinander anhören"), self._spiele_auswahl, "haupt")
        self.stopp = knopf(t("Stopp"), self._halte_an)
        self.layout_.addLayout(reihe(
            self.alle, self.stopp, None, knopf(t("Anderes ONNX laden …"), self._lade_datei)
        ))
        self.umschalter = knopf(t("Alle auswählen"), self._waehle_alle)
        self.loeschen = knopf(t("Ausgewählte löschen …"), self._loesche)
        self.holen = knopf(t("Neuesten Stand holen"), self._hole)
        self.holen.setToolTip(t("Macht den letzten Speicherstand aus dem Training anhörbar"))
        self.layout_.addLayout(reihe(self.umschalter, self.loeschen, None, self.holen))
        self.befehl = Befehl()
        self.befehl.setFixedHeight(120)
        self.befehl.hide()
        self.befehl.beendet.connect(self._geholt)
        self.layout_.addWidget(self.befehl)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.rollen = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame)
        self.rollen.setObjectName("rollen")
        self.layout_.addWidget(self.rollen, 1)
        self.haken: dict[Path, QCheckBox] = {}
        self.eintraege: list[Modell] = []
        self.sprecher = modelle.Sprecher()
        self.spieler = ton.Spieler(self)
        self.spieler.zu_ende.connect(self._naechstes)
        self.arbeit: Arbeit | None = None
        self._folge: list[Modell] = []
        self._stil = None
        self._danach: Callable | None = None
        self._ordner = tempfile.TemporaryDirectory(prefix="stimmstudio-")

    def zeige(self) -> None:
        if self._stil != self.zustand.stil:
            self._stil = self.zustand.stil
            self.feld.setPlainText(texte.testsatz(self._stil.sprache))
        self.eintraege = modelle.alle(self.zustand.stil)
        gewaehlt = {d for d, h in self.haken.items() if h.isChecked()}
        if not gewaehlt & {m.datei for m in self.eintraege}:
            gewaehlt = {m.datei for m in self.eintraege[:2]}
        self.haken = {}
        inhalt = QWidget(objectName="inhalt")
        spalte = QVBoxLayout(inhalt)
        spalte.setContentsMargins(0, 0, 8, 0)
        for m in self.eintraege:
            haken = QCheckBox(self._name(m))
            haken.setToolTip(f"{m.datei}\n{self._mb(m.datei.stat().st_size)}")
            haken.setChecked(m.datei in gewaehlt)
            haken.toggled.connect(self._schalte)
            self.haken[m.datei] = haken
            teile = [haken, None]
            if m.handy:
                marke = text(t("✓ fürs Handy gewählt"))
                marke.setWordWrap(False)
                melde(marke, marke.text(), True)
                teile.append(marke)
            elif m.ist_stand:
                teile.append(knopf(t("Fürs Handy nehmen"), lambda m=m: self._uebernimm(m)))
            teile.append(knopf(t("▶  Anhören"), lambda m=m: self._spiele([m])))
            spalte.addLayout(reihe(*teile))
        spalte.addStretch()
        self.rollen.setWidget(inhalt)
        if self.eintraege:
            melde(self.meldung, "")
        else:
            melde(self.meldung, t("Noch kein Modell da. Starte das Training oder lade eine ONNX-Datei."))
        self._schalte()

    def _name(self, m: Modell) -> str:
        if m.stil is None:
            return t("Geladen: {name}", name=m.name)
        if m.stil == self.zustand.stil:
            return m.name
        # Andere Personen und Stile lassen sich mitvergleichen.
        return f"{next(p.name for p in modelle.projekt.personen() if p.ordner == m.stil.ordner.parent)} › {m.stil.name} › {m.name}"

    def _schalte(self) -> None:
        an = [h.isChecked() for h in self.haken.values()]
        self.alle.setEnabled(any(an))
        self.loeschen.setEnabled(any(an))
        self.umschalter.setEnabled(bool(an))
        self.umschalter.setText(t("Keins auswählen") if an and all(an) else t("Alle auswählen"))
        self.holen.setEnabled(not self.befehl.laeuft and modelle.neuer_speicherstand(self.zustand.stil))

    @staticmethod
    def _mb(anzahl: int) -> str:
        return f"{komma(anzahl / 1e9)} GB" if anzahl >= 1e9 else f"{anzahl / 1e6:.0f} MB"

    def _waehle_alle(self) -> None:
        an = not all(h.isChecked() for h in self.haken.values())
        for h in self.haken.values():
            h.setChecked(an)

    def _loesche(self) -> None:
        if self._laeuft():
            return
        weg = [m for m in self.eintraege if self.haken[m.datei].isChecked()]
        namen = [self._name(m) for m in weg[:12]] + (["…"] if len(weg) > 12 else [])
        platz = sum(papierkorb.groesse(d) for m in weg for d in modelle.dateien(m))
        frage = t("Diese Modelle in den Papierkorb legen?") + "<br><br>" + "<br>".join(
            f"• {escape(n)}" for n in namen) + "<br><br>" + t(
            "{anzahl} Modelle, {platz}. Aufnahmen und Training bleiben erhalten.",
            anzahl=len(weg), platz=self._mb(platz))
        if any(m.stil and not m.ist_stand for m in weg):
            frage += " " + t("Das Modell fürs Handy ist dabei.")
        if QMessageBox.question(self, "Stimmstudio", frage) != QMessageBox.StandardButton.Yes:
            return
        self._halte_an()
        try:
            modelle.loesche(weg)
        except OSError as fehler:
            self.zeige()
            melde(self.meldung, str(fehler), False)
            return
        self.zeige()
        melde(self.meldung, t("{anzahl} gelöscht. Der Platz wird frei, wenn du den Papierkorb leerst.",
                              anzahl=len(weg)), True)

    def _hole(self) -> None:
        stil = self.zustand.stil
        self.befehl.hide()
        self.befehl.cli("hole-stand", stil.ordner.parent.name, stil.ordner.name)
        self.holen.setEnabled(False)
        melde(self.meldung, t("Der neueste Stand wird umgewandelt. Das dauert einen Moment …"))

    def _geholt(self, gut: bool) -> None:
        self.befehl.setVisible(not gut)
        if self.zustand.stil and self.isVisible():
            self.zeige()
        melde(self.meldung, t("Der neueste Stand steht jetzt in der Liste.") if gut
              else t("Fehlgeschlagen. Die Ausgabe unten zeigt den Grund."), gut)

    def _spiele_auswahl(self) -> None:
        self._spiele([m for m in self.eintraege if self.haken[m.datei].isChecked()])

    def _spiele(self, folge: list[Modell]) -> None:
        if not self.feld.toPlainText().strip():
            melde(self.meldung, t("Schreib zuerst einen Text."), False)
            return
        self.spieler.stoppe()
        self._folge = list(folge)
        self._naechstes()

    def _naechstes(self) -> None:
        if self._laeuft():
            return  # _bereit macht danach mit der aktuellen Folge weiter
        if not self._folge:
            melde(self.meldung, "")
            return
        m, folge = self._folge.pop(0), self._folge
        satz = " ".join(self.feld.toPlainText().split())
        ziel = Path(self._ordner.name) / "vergleich.wav"
        melde(self.meldung, t("Erzeuge: {name} …", name=self._name(m)))

        def spiele() -> None:
            if folge is not self._folge:  # inzwischen etwas anderes gewählt oder gestoppt
                self._naechstes()
                return
            melde(self.meldung, t("Es spricht: {name}", name=self._name(m)), True)
            self.spieler.spiele(ziel)

        self._arbeite(lambda: self.sprecher.sprich(m.datei, satz, ziel), spiele)

    def _uebernimm(self, m: Modell) -> None:
        if self._laeuft():
            return
        if export.piper_datei(m.stil).exists():
            frage = t("Fürs Handy ist gerade gewählt: {alt}. Durch „{name}“ ersetzen?",
                      alt=modelle.handy_name(m.stil) or "?", name=m.name)
            if QMessageBox.question(self, "Stimmstudio", frage) != QMessageBox.StandardButton.Yes:
                return
        self._halte_an()
        melde(self.meldung, t("Modell wird fürs Handy vorbereitet …"))

        def fertig() -> None:
            self.zeige()
            melde(self.meldung, t("Fürs Handy gewählt: {name}. Weiter geht es im Schritt „Handy“.",
                                  name=m.name), True)
            self.stand_geaendert.emit()

        self._arbeite(lambda: modelle.uebernimm(m), fertig)

    def _laeuft(self) -> bool:
        return self.arbeit is not None

    def _arbeite(self, funktion: Callable, danach: Callable) -> None:
        self._danach = danach
        self.arbeit = Arbeit(funktion, self)
        self.arbeit.fehler.connect(self._fehler)
        self.arbeit.finished.connect(self._bereit)
        self.arbeit.start()

    def _fehler(self, fehler: Exception) -> None:
        self._danach, self._folge = None, []
        melde(self.meldung, t("Das Modell lässt sich nicht nutzen: {fehler}", fehler=fehler), False)

    def _bereit(self) -> None:
        self.arbeit.deleteLater()
        self.arbeit = None
        danach, self._danach = self._danach, None
        if danach:
            danach()

    def _halte_an(self) -> None:
        self._folge = []
        self.spieler.stoppe()
        melde(self.meldung, "")

    def _lade_datei(self) -> None:
        datei, _ = QFileDialog.getOpenFileName(self, t("ONNX-Modell wählen"), str(Path.home()),
                                               t("Piper-Modelle (*.onnx)"))
        if not datei:
            return
        try:
            modelle.lade_datei(Path(datei))
        except (ValueError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self.zeige()
        self.rollen.widget().setFocus(Qt.FocusReason.OtherFocusReason)

    def verlasse(self) -> None:
        self._halte_an()
        if self.arbeit:
            self.arbeit.wait(20000)

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft

    def brich_ab(self) -> None:
        self.befehl.beende()
