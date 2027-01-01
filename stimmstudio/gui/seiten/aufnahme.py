"""Schritt 8: Satz für Satz aufnehmen, anhören, bearbeiten."""

import shutil

from html import escape
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QMessageBox, QProgressBar, QVBoxLayout, QWidget,
)

from ... import pfade
from ...core import audio, einstellungen, erkennung, markierung
from ...core.projekt import Clip
from .. import ton
from ..bausteine import Seite, knopf, komma, melde, reihe, text


class Zuhoerer(QObject):
    """Hält die Spracherkennung in einem eigenen Prozess bereit, solange die Seite offen ist."""

    fertig = Signal(object)  # Clip

    def __init__(self, eltern: QObject) -> None:
        super().__init__(eltern)
        self._prozess = QProcess(self)
        self._prozess.setWorkingDirectory(str(pfade.WURZEL))
        self._prozess.setStandardErrorFile(QProcess.nullDevice())
        self._prozess.readyReadStandardOutput.connect(self._lies)

    def frage(self, clip: Clip) -> None:
        if erkennung.aktiv() is None:
            return
        if self._prozess.state() == QProcess.ProcessState.NotRunning:
            self._prozess.start(str(pfade.PYTHON), [
                "-m", "stimmstudio.core.cli", "hoere-zu", "--sprache", clip.stil.sprache])
        self._prozess.write(f"{clip.ordner}\n".encode())

    def _lies(self) -> None:
        while self._prozess.canReadLine():
            zeile = bytes(self._prozess.readLine().data()).decode(errors="replace").strip()
            if zeile.startswith("FERTIG "):
                self.fertig.emit(Clip(Path(zeile[7:])))

    def beende(self) -> None:
        if self._prozess.state() != QProcess.ProcessState.NotRunning:
            self._prozess.kill()
            self._prozess.waitForFinished(2000)


class AufnahmeSeite(Seite):
    titel = "Aufnehmen"
    kurz = "Aufnahme"
    braucht = "stil"

    def baue(self) -> None:
        self.stellen: list[markierung.Stelle] = []
        self.clip: Clip | None = None  # None: neuer Satz ohne Aufnahme
        self.satz = ""
        self.auswahl = QComboBox()
        self.auswahl.activated.connect(self._gewaehlt)
        self.layout_.addWidget(self.auswahl)
        self.anzeige = text("", "gross")
        self.anzeige.setMinimumHeight(110)
        self.layout_.addWidget(self.anzeige)
        self.pegel = QProgressBar(textVisible=False)
        self.layout_.addWidget(self.pegel)
        self.aufnehmen = knopf("Aufnehmen", self._umschalten, "aufnahme")
        self.aufnehmen.setToolTip("Leertaste")
        self.anhoeren = knopf("Anhören", lambda: self.spieler.spiele(self.clip.audio))
        self.naechster = knopf("Nächster Satz", self._naechster, "haupt")
        self.layout_.addLayout(reihe(self.aufnehmen, self.anhoeren, None, self.naechster))
        self.automatisch = QCheckBox("Nach einer guten Aufnahme gleich zum nächsten Satz")
        self.automatisch.setChecked(einstellungen.lies("automatisch_weiter", False))
        self.automatisch.toggled.connect(lambda an: einstellungen.setze("automatisch_weiter", an))
        self.layout_.addWidget(self.automatisch)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

        # Bearbeiten erscheint erst, wenn es eine Aufnahme gibt.
        self.werkzeuge = QWidget()
        unten = QVBoxLayout(self.werkzeuge)
        unten.setContentsMargins(0, 0, 0, 0)
        self.welle = ton.Wellenform()
        self.welle.auswahl_geaendert.connect(self._auswahl)
        unten.addWidget(self.welle)
        self.schneiden = knopf("Auswahl behalten", self._schneide)
        self.schneiden.setToolTip("Mit der Maus einen Bereich in der Wellenform markieren")
        unten.addLayout(reihe(
            self.schneiden,
            knopf("Rauschen senken", lambda: self._bearbeite(audio.entrausche)),
            knopf("Lautstärke anpassen", lambda: self._bearbeite(lambda s, r: audio.normalisiere(s))),
            knopf("Original zurückholen", self._zuruecksetzen),
            None,
            knopf("Löschen", self._loesche),
        ))
        self.layout_.addWidget(self.werkzeuge)
        self.layout_.addStretch()

        self.rekorder = ton.Rekorder(self)
        self.rekorder.pegel.connect(lambda p: self.pegel.setValue(int(p * 100)))
        self.rekorder.fehler.connect(lambda f: melde(self.meldung, f, False))
        self.spieler = ton.Spieler(self)
        self.spieler.position.connect(self.welle.setze_position)
        self.zuhoerer = Zuhoerer(self)
        self.zuhoerer.fertig.connect(self._gehoert)
        for k in (self.aufnehmen, self.anhoeren, self.naechster, self.automatisch):
            k.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        kuerzel = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        kuerzel.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        kuerzel.activated.connect(self._umschalten)

    def zeige(self) -> None:
        clip, self.zustand.clip = self.zustand.clip, None
        if clip and clip.ordner.exists() and clip.stil == self.zustand.stil:
            self._oeffne(clip, clip.text)
        else:
            self._naechster()
        self.setFocus()

    def _liste(self) -> None:
        stil = self.zustand.stil
        offen, clips = stil.offene_texte(), stil.clips()
        self.auswahl.clear()
        self.auswahl.addItem(f"Nächster offener Satz ({len(offen)} offen, {len(clips)} aufgenommen)")
        for clip in reversed(clips):
            self.auswahl.addItem(f"{clip.nummer}  {clip.text[:80]}", clip)
        stelle = clips[::-1].index(self.clip) + 1 if self.clip in clips else 0
        self.auswahl.setCurrentIndex(stelle)

    def _gewaehlt(self, stelle: int) -> None:
        clip = self.auswahl.itemData(stelle)
        self._naechster() if clip is None else self._oeffne(clip, clip.text)

    def _naechster(self) -> None:
        offen = self.zustand.stil.offene_texte()
        self._oeffne(None, offen[0] if offen else "")
        if not offen:
            melde(self.meldung, "Alle geplanten Sätze sind aufgenommen.", True)

    def _oeffne(self, clip: Clip | None, satz: str) -> None:
        self.spieler.stoppe()
        self.clip, self.satz = clip, satz
        self.anzeige.setText(escape(satz) or "Kein offener Satz. Weitere Texte gibt es im Schritt davor.")
        melde(self.meldung, "Taste zum Starten und Stoppen: Leertaste")
        self._liste()
        self._zeige_ton()

    def _zeige_ton(self) -> None:
        da = self.clip is not None and self.clip.audio.exists()
        self.werkzeuge.setVisible(da)
        self.anhoeren.setEnabled(da)
        self.naechster.setEnabled(da)
        self.aufnehmen.setEnabled(bool(self.satz))
        self.aufnehmen.setText("Neu aufnehmen" if da else "Aufnehmen")
        if da:
            samples, rate = audio.lies(self.clip.audio)
            self.welle.setze(samples, rate)
            self._zeige_fehler()
            if erkennung.gehoert(self.clip) is None:
                self.zuhoerer.frage(self.clip)
        self.stand_geaendert.emit()

    def _zeige_fehler(self) -> None:
        """Markiert verdächtige Stellen in Text und Welle."""
        b = audio.bewerte_datei(self.clip.audio)
        self.stellen = markierung.finde(self.clip)
        self.welle.markiere(self.stellen)
        betroffen = {s.wort for s in self.stellen}
        self.anzeige.setText(" ".join(
            f'<span style="background-color:#8a4a16; color:#ffffff;">&nbsp;{escape(w)}&nbsp;</span>'
            if i in betroffen else escape(w) for i, w in enumerate(self.satz.split())))
        funde = list(dict.fromkeys(b.probleme + [s.hinweis for s in self.stellen]))
        melde(self.meldung, " ".join(funde) or f"Gut, {komma(b.dauer)} Sekunden. Zum "
              "Zuschneiden einen Bereich in der Wellenform markieren.", not funde)

    def _gehoert(self, clip: Clip) -> None:
        if self.rekorder.laeuft:
            return  # Beim Sprechen nicht ablenken. Der Schritt „Prüfen“ zeigt es später auch.
        if clip == self.clip:
            if clip.audio.exists():
                self._zeige_fehler()
        elif any(s.art == "wort" for s in markierung.finde(clip)):
            melde(self.meldung, f"Aufnahme {clip.nummer} ist vielleicht verlesen. Oben auswählen "
                  "und anhören.", False)

    def _umschalten(self) -> None:
        if not self.satz:
            return
        if not self.rekorder.laeuft:
            self.spieler.stoppe()
            if self.rekorder.starte():
                self.aufnehmen.setText("Stopp")
                for teil in (self.auswahl, self.anhoeren, self.naechster, self.werkzeuge):
                    teil.setEnabled(False)
                melde(self.meldung, "Aufnahme läuft …")
            return
        samples = self.rekorder.stoppe()
        self.auswahl.setEnabled(True)
        self.werkzeuge.setEnabled(True)
        b = audio.bewerte(samples, audio.AUFNAHMERATE)
        if not len(samples) or b.sprache_db < -60:
            self._zeige_ton()
            melde(self.meldung, b.probleme[0] + " Es wurde nichts gespeichert.", False)
            return
        if self.clip is None:
            self.clip = self.zustand.stil.neuer_clip(self.satz)
        audio.schreibe(self.clip.original, samples, audio.AUFNAHMERATE)
        audio.schreibe(self.clip.audio, audio.kuerze_stille(samples, audio.AUFNAHMERATE),
                       audio.AUFNAHMERATE)
        self._liste()
        self._zeige_ton()
        if not b.gut:  # Rauschen und Übersteuern am ungekürzten Original messen
            melde(self.meldung, " ".join(b.probleme), False)
        elif self.stellen:
            pass  # _zeige_fehler hat sie schon gemeldet
        elif self.automatisch.isChecked() and self.zustand.stil.offene_texte():
            nummer = self.clip.nummer
            self._naechster()
            melde(self.meldung, f"Aufnahme {nummer} ist gut. Weiter mit der Leertaste.", True)

    def _auswahl(self) -> None:
        self.schneiden.setEnabled(self.welle.auswahl is not None)

    def _bearbeite(self, funktion) -> None:
        self.spieler.stoppe()
        samples, rate = audio.lies(self.clip.audio)
        try:
            audio.schreibe(self.clip.audio, funktion(samples, rate), rate)
        except (ValueError, RuntimeError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self._zeige_ton()

    def _schneide(self) -> None:
        von, bis = self.welle.auswahl
        self._bearbeite(lambda s, r: audio.schneide(s, r, von, bis))

    def _zuruecksetzen(self) -> None:
        self.spieler.stoppe()
        shutil.copyfile(self.clip.original, self.clip.audio)
        self._zeige_ton()

    def _loesche(self) -> None:
        frage = f"Aufnahme {self.clip.nummer} endgültig löschen?"
        if QMessageBox.question(self, "Stimmstudio", frage) == QMessageBox.StandardButton.Yes:
            self.spieler.stoppe()
            shutil.rmtree(self.clip.ordner)
            self._naechster()

    def verlasse(self) -> None:
        if self.rekorder.laeuft:
            self._umschalten()
        self.spieler.stoppe()
        self.zuhoerer.beende()

    def erledigt(self) -> bool:
        return self.zustand.stil is not None and bool(self.zustand.stil.clips())
