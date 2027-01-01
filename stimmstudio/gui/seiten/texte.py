"""Schritt 7: Festlegen, was gesprochen wird."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QMessageBox, QPlainTextEdit, QSpinBox

from ...core import karte, laute, texte
from ...sprache import t
from ..bausteine import Arbeit, Seite, knopf, melde, reihe, text
from ..umgebung import UmgebungDialog


ALLE = "alle"
KEINE = "Hier gibt es keine weiteren Vorschläge. Wähle eine andere Kategorie oder Länge."


class TexteSeite(Seite):
    titel = "Texte planen"
    kurz = "Texte"
    braucht = "stil"
    hinweis = (
        "Jede Kategorie hat ihre eigene Liste, ein Satz pro Zeile. Gut ist eine Mischung aus mehreren. "
        "Beim Aufnehmen wechseln sie sich ab. Ziel: etwa 60 Minuten."
    )

    def baue(self) -> None:
        self.teile: dict[str, list[str]] = {}
        self._offen = ""  # Kategorie, deren Sätze gerade im Feld stehen
        self._aufgenommen: set[str] = set()
        self.thema = QComboBox()
        self.thema.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        for schluessel in (ALLE, *texte.THEMEN):
            self.thema.addItem("", schluessel)
        self.thema.currentIndexChanged.connect(lambda _: self._wechsle())
        self.anzahl = QSpinBox(minimum=5, maximum=500, value=50, singleStep=10, suffix=" " + t("Sätze"))
        self.anzahl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.laenge = QComboBox()
        for schluessel, (name, *_) in texte.LAENGEN.items():
            self.laenge.addItem(t(name), schluessel)
        self.einfuegen = knopf(t("Vorschläge einfügen"), self._vorschlagen)
        self.lautknopf = knopf(t("Laute prüfen"), self._pruefe_laute)
        self.arbeit: Arbeit | None = None
        self.layout_.addLayout(reihe(self.thema, self.laenge, self.anzahl, self.einfuegen, None))
        self.layout_.addLayout(reihe(
            knopf(t("Meine Umgebung …"), self._umgebung), self.lautknopf,
            knopf(t("Aufräumen …"), self._raeume_auf), None))
        self.feld = QPlainTextEdit(placeholderText=t("Eigene Sätze hier eingeben …"))
        self.feld.textChanged.connect(self._zaehle)
        self.layout_.addWidget(self.feld, 1)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

    def zeige(self) -> None:
        stil = self.zustand.stil
        self.teile = texte.nach_thema(stil)
        self._aufgenommen = {c.text for c in stil.clips() if c.audio.exists()}
        self._oeffne()

    def _oeffne(self) -> None:
        self._offen = ""
        thema = self.thema.currentData()
        zeilen = self._alle() if thema == ALLE else self.teile[thema]
        self.feld.setPlainText("\n".join(zeilen))
        self.feld.setReadOnly(thema == ALLE)  # Geändert wird in den einzelnen Kategorien.
        self._offen = thema
        self.einfuegen.setEnabled(self._offen != "eigene")
        self._zaehle()

    def _alle(self) -> list[str]:
        return list(dict.fromkeys(satz for zeilen in self.teile.values() for satz in zeilen))

    def _wechsle(self) -> None:
        if self.teile:
            self._oeffne()

    def _zeilen(self) -> list[str]:
        return [" ".join(z.split()) for z in self.feld.toPlainText().splitlines() if z.strip()]

    def _umgebung(self) -> None:
        UmgebungDialog(self).exec()
        da = [n for n, daten in (("umgebung", karte.umgebung()), ("ziele", karte.ziele())) if daten]
        if da and self._offen not in da:
            self.thema.setCurrentIndex(self.thema.findData(da[0]))

    def _vorschlagen(self) -> None:
        daten = {"umgebung": karte.umgebung, "ziele": karte.ziele}.get(self._offen)
        if daten and not daten():
            self._umgebung()
            if not daten():
                return
        vorhanden = set(self._alle()) | self._aufgenommen
        if self._offen == ALLE:
            gemischt = texte.mische(self.zustand.stil.sprache, self.anzahl.value(), vorhanden,
                                    self.laenge.currentData())
            for thema, zeilen in gemischt.items():
                self.teile[thema] = self.teile[thema] + zeilen
            self._oeffne()
            if not any(gemischt.values()):
                melde(self.meldung, t(KEINE), False)
            return
        alle = texte.vorschlaege(self._offen, self.zustand.stil.sprache)
        neu = [satz for satz in alle
               if satz not in vorhanden and texte.passt(satz, self.laenge.currentData())]
        self.feld.setPlainText("\n".join(self._zeilen() + neu[: self.anzahl.value()]))
        if not neu:
            melde(self.meldung, t(KEINE), False)

    def _raeume_auf(self) -> None:
        stil = self.zustand.stil
        texte.speichere(stil, self.teile)
        weg = texte.finde_ueberfluessige(stil)
        mehrfach = t("Mehrfach aufgenommene Sätze: {anzahl}. Sie bleiben, sie schaden dem Training nicht.",
                     anzahl=weg.mehrfach) if weg.mehrfach else ""
        if not weg:
            melde(self.meldung, (t("Nichts aufzuräumen.") + " " + mehrfach).strip(), True)
            return
        frage = "<br>".join(filter(None, (
            t("Doppelte Sätze: {anzahl}", anzahl=len(weg.doppelt)),
            t("Sehr ähnliche Sätze, nur ein Wort anders als drei andere: {anzahl}",
              anzahl=len(weg.aehnlich)),
            t("Leere Ordner ohne Aufnahme: {anzahl}", anzahl=len(weg.leere)), mehrfach,
            "<br>" + t("Diese entfernen? Deine Aufnahmen bleiben alle erhalten."))))
        if QMessageBox.question(self, "Stimmstudio", frage) == QMessageBox.StandardButton.Yes:
            texte.raeume_auf(stil, weg)
            self.zeige()

    def _pruefe_laute(self) -> None:
        if self.arbeit:
            return
        stil, saetze = self.zustand.stil, list(set(self._alle()) | self._aufgenommen)
        self.lautknopf.setEnabled(False)
        melde(self.meldung, t("Laute werden gezählt …"))
        self.arbeit = Arbeit(lambda: laute.pruefe(saetze, stil.sprache), self)
        self.arbeit.ergebnis.connect(lambda e: stil == self.zustand.stil and self._zeige_laute(e))
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(self._laute_fertig)
        self.arbeit.start()

    def _laute_fertig(self) -> None:
        self.arbeit = None
        self.lautknopf.setEnabled(True)

    def _zeige_laute(self, e: laute.Ergebnis) -> None:
        self._zaehle()
        if not self.isVisible():
            return
        if not e.fehlend:
            melde(self.meldung, t("Sehr gut: Alle {anzahl} Laute kommen mindestens {genug}-mal vor.",
                                  anzahl=e.geprueft, genug=laute.GENUG), True)
            return
        liste = "<br>".join(
            f"• {wort}: {e.fehlend[laut]}" + (f" ({laut})" if laut != wort else "")
            for laut, wort in list(e.beispiele.items())[:12])
        anzahl = sum(map(len, e.saetze.values()))
        frage = t("{fehlend} von {anzahl} Lauten kommen seltener als {genug}-mal vor. "
                  "Beispielwörter und bisherige Anzahl:", fehlend=len(e.fehlend),
                  anzahl=e.geprueft, genug=laute.GENUG) + f"<br><br>{liste}<br><br>" + t(
                  "{saetze} passende Sätze einfügen?", saetze=anzahl)
        if anzahl and QMessageBox.question(self, "Stimmstudio", frage) == QMessageBox.StandardButton.Yes:
            for thema, zeilen in e.saetze.items():
                self.teile[thema] = self.teile[thema] + zeilen
            self._oeffne()

    def _zaehle(self) -> None:
        if not self._offen:
            return
        zeilen = self._zeilen()
        if self._offen != ALLE:
            self.teile[self._offen] = zeilen
        alle = self._alle()
        self.thema.setItemText(0, f"{t('Alle, bunt gemischt')} ({len(alle)})")
        for i in range(1, self.thema.count()):
            schluessel = self.thema.itemData(i)
            self.thema.setItemText(i, f"{t(texte.THEMEN[schluessel])} ({len(self.teile[schluessel])})")
        inhalt = t("Hier {hier} Sätze, davon {fertig} aufgenommen. Alle Kategorien: {alle} Sätze, "
                   "ungefähr {minuten:.0f} Minuten.", hier=len(zeilen),
                   fertig=sum(z in self._aufgenommen for z in zeilen), alle=len(alle),
                   minuten=texte.minuten(alle))
        funde = [(z, h) for z in zeilen for h in texte.hinweise(z)]
        if funde:
            melde(self.meldung, f"{inhalt} {funde[0][1]} („{funde[0][0][:60]}“)", False)
        else:
            melde(self.meldung, inhalt)
        self.stand_geaendert.emit()

    def verlasse(self) -> None:
        texte.speichere(self.zustand.stil, self.teile)

    def erledigt(self) -> bool:
        return any(self.teile.values())
