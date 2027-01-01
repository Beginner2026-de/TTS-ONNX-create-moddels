"""Schritt 1 bis 3: PC einrichten, Grundmodelle und Spracherkennung laden."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QProgressBar, QVBoxLayout, QWidget

from ... import pfade
from ...core import erkennung, grundmodelle, projekt, training, umgebung
from ..bausteine import Arbeit, Befehl, Seite, knopf, melde, reihe, text


class EinrichtungSeite(Seite):
    titel = "PC einrichten"
    kurz = "Einrichten"
    hinweis = (
        "Für das Training braucht es Piper und PyTorch. Das sind mehrere Gigabyte und muss nur "
        "einmal geladen werden. Aufnehmen kannst du auch ohne."
    )

    def baue(self) -> None:
        self.liste = QVBoxLayout()
        self.layout_.addLayout(self.liste)
        self.zeilen = {}
        self.installieren = knopf("Trainingspaket installieren", self._installiere, "haupt")
        self.meldung = text()
        zeile = reihe(self.installieren, self.meldung)
        zeile.setStretch(1, 1)
        self.layout_.addLayout(zeile)
        self.befehl = Befehl()
        self.befehl.hide()
        self.befehl.beendet.connect(self._fertig)
        self.layout_.addWidget(self.befehl, 1)
        self.layout_.addStretch()

    def zeige(self) -> None:
        for p in umgebung.pruefe():
            if p.name not in self.zeilen:
                self.zeilen[p.name] = text()
                self.liste.addWidget(self.zeilen[p.name])
            melde(self.zeilen[p.name], f"{'✓' if p.ok else '!'}  {p.name}: {p.detail}", p.ok)
        bereit = umgebung.training_bereit()
        self.installieren.setText("Installation reparieren" if bereit else "Trainingspaket installieren")
        self.installieren.setProperty("art", "" if bereit else "haupt")
        self.installieren.style().unpolish(self.installieren)
        self.installieren.style().polish(self.installieren)

    def _installiere(self) -> None:
        # Pakete unter einem laufenden Training auszutauschen würde es abbrechen.
        if any(training.status(s).laeuft for p in projekt.personen() for s in p.stile()):
            melde(self.meldung, "Gerade läuft ein Training. Halte es zuerst an.", False)
            return
        self.befehl.show()
        self.installieren.setEnabled(False)
        melde(self.meldung, "Installation läuft …")
        self.befehl.starte("bash", [str(pfade.EINRICHTEN)])

    def _fertig(self, gut: bool) -> None:
        self.installieren.setEnabled(True)
        melde(self.meldung, "Fertig installiert." if gut
              else "Fehlgeschlagen. Die Ausgabe unten zeigt den Grund.", gut)
        self.zeige()

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft

    def brich_ab(self) -> None:
        self.befehl.beende()


class Modellzeile(QWidget):
    fortschritt = Signal(int, str)
    fertig = Signal()

    def __init__(self, modell: grundmodelle.Grundmodell | erkennung.Erkennungsmodell) -> None:
        super().__init__()
        self.modell = modell
        self.arbeit: Arbeit | None = None
        self._halt = False
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, 8)
        self.status = text()
        self.knopf = knopf("Herunterladen", self._klick)
        name = text(f"<b>{modell.name}</b><br>{modell.beschreibung}")
        zeile = reihe(name, self.status, self.knopf)
        zeile.setStretch(0, 2)
        zeile.setStretch(1, 1)
        aufbau.addLayout(zeile)
        self.balken = QProgressBar()
        self.balken.hide()
        aufbau.addWidget(self.balken)
        self.fortschritt.connect(self._zeige_fortschritt)
        self.zeige()

    @property
    def laeuft(self) -> bool:
        return self.arbeit is not None and self.arbeit.isRunning()

    def zeige(self) -> None:
        if self.laeuft:
            return
        da = self.modell.vorhanden
        self.knopf.setVisible(not da)
        self.balken.hide()
        if da:
            melde(self.status, "✓  Geladen", True)
        elif self.modell.geladen:
            anteil = self.modell.geladen * 100 // self.modell.bytes
            melde(self.status, f"Angehalten bei {anteil} %")
            self.knopf.setText("Weiterladen")
        else:
            melde(self.status, f"{self.modell.bytes / 1e6:.0f} MB")
            self.knopf.setText("Herunterladen")

    def _klick(self) -> None:
        if self.laeuft:
            self.halte_an()
            return
        self._halt = False
        self.knopf.setText("Anhalten")
        self.balken.setValue(0)
        self.balken.show()
        melde(self.status, "Verbinde …")

        def fortschritt(fertig: int, gesamt: int) -> None:
            rest = "Prüfe Datei …" if fertig >= gesamt else f"{fertig / 1e6:.0f} von {gesamt / 1e6:.0f} MB"
            self.fortschritt.emit(fertig * 100 // gesamt, rest)

        self.arbeit = Arbeit(
            lambda: self.modell.lade(fortschritt, lambda: self._halt), self
        )
        self.arbeit.fehler.connect(self._fehler)
        self.arbeit.finished.connect(self._ende)
        self._letzter_fehler = ""
        self.arbeit.start()

    def _zeige_fortschritt(self, prozent: int, inhalt: str) -> None:
        self.balken.setValue(prozent)
        melde(self.status, inhalt)

    def _fehler(self, fehler: Exception) -> None:
        if not isinstance(fehler, grundmodelle.Abgebrochen):
            self._letzter_fehler = str(fehler)

    def _ende(self) -> None:
        self.zeige()
        if self._letzter_fehler:
            melde(self.status, self._letzter_fehler, False)
        self.fertig.emit()

    def halte_an(self) -> None:
        self._halt = True


class Downloadseite(Seite):
    zeilen: list[Modellzeile]

    def zeige(self) -> None:
        for zeile in self.zeilen:
            zeile.zeige()

    def beschaeftigt(self) -> bool:
        return any(z.laeuft for z in self.zeilen)

    def brich_ab(self) -> None:
        for zeile in self.zeilen:
            zeile.halte_an()
        for zeile in self.zeilen:
            if zeile.laeuft:
                zeile.arbeit.wait(35000)


class GrundmodellSeite(Downloadseite):
    titel = "Deutsche Grundmodelle"
    kurz = "Grundmodelle"
    hinweis = (
        "Das Training startet von einer fertigen Stimme und lernt dann deine. Ein Modell "
        "reicht: Thorsten passt zu tieferen, Kerstin zu höheren Stimmen."
    )

    def baue(self) -> None:
        self.zeilen = [Modellzeile(m) for m in grundmodelle.katalog()]
        for zeile in self.zeilen:
            zeile.fertig.connect(self.stand_geaendert)
            self.layout_.addWidget(zeile)
        self.layout_.addStretch()
        self.layout_.addWidget(text(f"Ordner: {pfade.GRUNDMODELLE}", "hinweis"))


class ErkennungSeite(Downloadseite):
    titel = "Spracherkennung"
    kurz = "Spracherkennung"
    hinweis = (
        "Freiwillig: Sie hört deine Aufnahmen ab und markiert mögliche Vorlesefehler. Alles läuft "
        "auf deinem PC. Die Modelle verstehen viele Sprachen und nutzen die deines Sprechstils."
    )

    def baue(self) -> None:
        self.wahl = QComboBox()
        self.wahl.activated.connect(lambda _: erkennung.waehle(self.wahl.currentData()))
        zeile = reihe(text("Benutztes Modell"), self.wahl)
        zeile.setStretch(1, 1)
        self.layout_.addLayout(zeile)
        self.zeilen = [Modellzeile(m) for m in erkennung.katalog()]
        for z in self.zeilen:
            z.fertig.connect(self._fuelle)
            self.layout_.addWidget(z)
        self.layout_.addStretch()

    def zeige(self) -> None:
        super().zeige()
        self._fuelle()

    def _fuelle(self) -> None:
        self.wahl.clear()
        for m in erkennung.katalog():
            if m.vorhanden:
                self.wahl.addItem(m.name, m.id)
        self.wahl.setEnabled(self.wahl.count() > 0)
        if aktiv := erkennung.aktiv():
            self.wahl.setCurrentIndex(self.wahl.findData(aktiv.id))
        else:
            self.wahl.addItem("Noch keins geladen")
