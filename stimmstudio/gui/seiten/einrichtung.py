"""Schritt 1 bis 3: PC einrichten, Grundmodelle und Spracherkennung laden."""

import tempfile
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QProgressBar, QVBoxLayout, QWidget

from ... import pfade
from ...core import erkennung, grundmodelle, modelle, projekt, texte, training, umgebung
from ...sprache import t
from .. import ton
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
        self.installieren = knopf(t("Trainingspaket installieren"), self._installiere, "haupt")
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
        self.installieren.setText(t("Installation reparieren") if bereit else t("Trainingspaket installieren"))
        self.installieren.setProperty("art", "" if bereit else "haupt")
        self.installieren.style().unpolish(self.installieren)
        self.installieren.style().polish(self.installieren)

    def _installiere(self) -> None:
        # Pakete unter einem laufenden Training auszutauschen würde es abbrechen.
        if any(training.status(s).laeuft for p in projekt.personen() for s in p.stile()):
            melde(self.meldung, t("Gerade läuft ein Training. Halte es zuerst an."), False)
            return
        self.befehl.show()
        self.installieren.setEnabled(False)
        melde(self.meldung, t("Installation läuft …"))
        self.befehl.starte("bash", [str(pfade.EINRICHTEN)])

    def _fertig(self, gut: bool) -> None:
        self.installieren.setEnabled(True)
        melde(self.meldung, t("Fertig installiert.") if gut
              else t("Fehlgeschlagen. Die Ausgabe unten zeigt den Grund."), gut)
        self.zeige()

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft

    def brich_ab(self) -> None:
        self.befehl.beende()


class Modellzeile(QWidget):
    fortschritt = Signal(int, str)
    fertig = Signal()
    probehoeren = Signal(object)

    def __init__(self, modell: grundmodelle.Grundmodell | erkennung.Erkennungsmodell) -> None:
        super().__init__()
        self.modell = modell
        self.arbeit: Arbeit | None = None
        self._halt = False
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(0, 0, 0, 8)
        self.status = text()
        self.knopf = knopf(t("Herunterladen"), self._klick)
        angaben = t(modell.beschreibung)
        if lizenz := getattr(modell, "lizenz", ""):
            angaben += f" · {t('Lizenz')}: {lizenz}"
        name = text(f"<b>{modell.name}</b><br>{angaben}")
        probe = knopf(t("Stimme anhören"), lambda: self.probehoeren.emit(modell))
        probe.setVisible(bool(getattr(modell, "probe", None)))
        zeile = reihe(name, self.status, probe, self.knopf)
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
            melde(self.status, t("✓  Geladen"), True)
        elif self.modell.geladen:
            anteil = self.modell.geladen * 100 // self.modell.bytes
            melde(self.status, t("Angehalten bei {anteil} %", anteil=anteil))
            self.knopf.setText(t("Weiterladen"))
        else:
            melde(self.status, f"{self.modell.bytes / 1e6:.0f} MB")
            self.knopf.setText(t("Herunterladen"))

    def _klick(self) -> None:
        if self.laeuft:
            self.halte_an()
            return
        self._halt = False
        self.knopf.setText(t("Anhalten"))
        self.balken.setValue(0)
        self.balken.show()
        melde(self.status, t("Verbinde …"))

        def fortschritt(fertig: int, gesamt: int) -> None:
            rest = t("Prüfe Datei …") if fertig >= gesamt else t(
                "{fertig:.0f} von {gesamt:.0f} MB", fertig=fertig / 1e6, gesamt=gesamt / 1e6)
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
    titel = "Grundmodelle"
    kurz = "Grundmodelle"
    hinweis = (
        "Das Training startet von einer fertigen Stimme und lernt dann deine. Ein Modell "
        "reicht. Nimm eins in der Sprache, die du sprichst, mit ähnlicher Stimmlage."
    )

    def baue(self) -> None:
        self.sprache = QComboBox()
        for kuerzel, angaben in projekt.SPRACHEN.items():
            self.sprache.addItem(angaben[0], kuerzel)
        self.sprache.setCurrentIndex(self.sprache.findData(projekt.standardsprache()))
        self.sprache.currentIndexChanged.connect(self._filtere)
        self.layout_.addLayout(reihe(text(t("Gesprochene Sprache")), self.sprache, None))
        self.zeilen = [Modellzeile(m) for m in grundmodelle.katalog()]
        for zeile in self.zeilen:
            zeile.fertig.connect(self.stand_geaendert)
            zeile.probehoeren.connect(self._hoere)
            self.layout_.addWidget(zeile)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.layout_.addStretch()
        self.layout_.addWidget(text(t("Ordner: {ordner}", ordner=pfade.GRUNDMODELLE), "hinweis"))
        self.spieler = ton.Spieler(self)
        self.sprecher = modelle.Sprecher()
        self.probe: Arbeit | None = None
        self._ordner = tempfile.TemporaryDirectory(prefix="stimmstudio-")
        self._stil = None
        self._filtere()  # Sonst wächst das Fenster auf die Höhe aller Sprachen.

    def zeige(self) -> None:
        super().zeige()
        if self.zustand.stil and self.zustand.stil != self._stil:
            self._stil = self.zustand.stil
            self.sprache.setCurrentIndex(self.sprache.findData(self._stil.sprache))
        self._filtere()

    def _filtere(self) -> None:
        for zeile in self.zeilen:
            zeile.setVisible(zeile.modell.sprache == self.sprache.currentData())

    def _hoere(self, modell: grundmodelle.Grundmodell) -> None:
        if self.probe:
            return
        self.spieler.stoppe()
        ziel = Path(self._ordner.name) / "probe.wav"
        melde(self.meldung, t("Erzeuge: {name} …", name=modell.name)
              if grundmodelle.stimme_vorhanden(modell)
              else t("Die fertige Stimme wird geladen (rund 63 MB) …"))

        def erzeuge() -> Path:
            return self.sprecher.sprich(
                grundmodelle.lade_stimme(modell), texte.testsatz(modell.sprache), ziel)

        def spiele(_pfad: Path) -> None:
            melde(self.meldung, t("Es spricht: {name}", name=modell.name), True)
            if self.isVisible():
                self.spieler.spiele(ziel)

        self.probe = Arbeit(erzeuge, self)
        self.probe.ergebnis.connect(spiele)
        self.probe.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.probe.finished.connect(self._probe_fertig)
        self.probe.start()

    def _probe_fertig(self) -> None:
        self.probe.deleteLater()
        self.probe = None

    def verlasse(self) -> None:
        self.spieler.stoppe()

    def beschaeftigt(self) -> bool:
        return super().beschaeftigt() or self.probe is not None

    def brich_ab(self) -> None:
        super().brich_ab()
        if self.probe:
            self.probe.wait(35000)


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
        zeile = reihe(text(t("Benutztes Modell")), self.wahl)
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
            self.wahl.addItem(t("Noch keins geladen"))
