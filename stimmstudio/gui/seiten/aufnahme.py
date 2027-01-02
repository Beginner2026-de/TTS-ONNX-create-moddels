"""Satz für Satz aufnehmen, anhören, bearbeiten."""

import shutil

from html import escape
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QMessageBox, QProgressBar, QVBoxLayout, QWidget,
)

from ... import pfade
from ...core import audio, einstellungen, erkennung, markierung, papierkorb, rauschen, texte
from ...core.projekt import Clip
from ...sprache import t
from .. import ton
from ..bausteine import Seite, knopf, komma, melde, reihe, text
from ..taste import Aufnahmetaste


class Zuhoerer(QObject):
    """Hält die Spracherkennung in einem eigenen Prozess bereit, solange die Seite offen ist."""

    fertig = Signal(object)  # Clip
    gescheitert = Signal()

    def __init__(self, eltern: QObject) -> None:
        super().__init__(eltern)
        self._prozess = QProcess(self)
        self._prozess.setWorkingDirectory(str(pfade.WURZEL))
        self._prozess.setStandardErrorFile(QProcess.nullDevice())
        self._prozess.readyReadStandardOutput.connect(self._lies)
        self._prozess.finished.connect(lambda *_: self.gescheitert.emit())
        self._prozess.errorOccurred.connect(lambda _: self.gescheitert.emit())

    def starte(self, sprache: str) -> None:
        """Lädt das Modell schon vor der ersten Aufnahme, das dauert einige Sekunden."""
        if erkennung.aktiv() and self._prozess.state() == QProcess.ProcessState.NotRunning:
            self._prozess.start(str(pfade.PYTHON), [
                "-m", "stimmstudio.core.cli", "hoere-zu", "--sprache", sprache])

    def frage(self, clip: Clip) -> None:
        if erkennung.aktiv() is None:
            return
        self.starte(clip.stil.sprache)
        self._prozess.write(f"{clip.ordner}\n".encode())

    def _lies(self) -> None:
        while self._prozess.canReadLine():
            zeile = bytes(self._prozess.readLine().data()).decode(errors="replace").strip()
            if zeile.startswith("FERTIG "):
                self.fertig.emit(Clip(Path(zeile[7:])))
            elif zeile.startswith("FEHLER "):
                self.gescheitert.emit()

    def beende(self) -> None:
        if self._prozess.state() != QProcess.ProcessState.NotRunning:
            self._prozess.kill()
            self._prozess.waitForFinished(2000)


def _markiert(woerter: list[str], betroffen: set[int]) -> str:
    return " ".join(
        f'<span style="background-color:#8a4a16; color:#ffffff;">&nbsp;{escape(w)}&nbsp;</span>'
        if i in betroffen else escape(w) for i, w in enumerate(woerter))


class AufnahmeSeite(Seite):
    titel = "Aufnehmen"
    kurz = "Aufnahme"
    braucht = "stil"

    def baue(self) -> None:
        self.stellen: list[markierung.Stelle] = []
        self.clip: Clip | None = None  # None: neuer Satz ohne Aufnahme
        self.satz = ""
        self.auffaellige: list[Clip] | None = None  # None: normal aufnehmen, sonst Liste aus „Prüfen“
        self._wartet = False  # Springt weiter, sobald die Erkennung den Satz bestätigt.
        self.auswahl = QComboBox()
        self.auswahl.activated.connect(self._gewaehlt)
        self.layout_.addWidget(self.auswahl)
        self.anzeige = text("", "gross")
        self.anzeige.setMinimumHeight(110)
        self.layout_.addWidget(self.anzeige)
        self.verstanden = text()
        self.verstanden.hide()
        self.layout_.addWidget(self.verstanden)
        self.pegel = QProgressBar(textVisible=False)
        self.layout_.addWidget(self.pegel)
        self.aufnehmen = knopf(t("Aufnehmen"), self._umschalten, "aufnahme")
        self.anhoeren = knopf(t("Anhören"), self._spiele)
        self.naechster = knopf(t("Nächster Satz"), self._weiter, "haupt")
        self.layout_.addLayout(reihe(self.aufnehmen, self.anhoeren, None, self.naechster))
        self.automatisch = QCheckBox(t("Nach einer guten Aufnahme gleich zum nächsten Satz"))
        self.automatisch.setChecked(einstellungen.lies("automatisch_weiter", False))
        self.automatisch.toggled.connect(lambda an: einstellungen.setze("automatisch_weiter", an))
        self.taste = Aufnahmetaste(self, self._umschalten)
        self.mikrofon = knopf(t("Mikrofon …"), lambda: self.gehe_zu.emit("Mikrofon"))
        self.layout_.addLayout(reihe(self.automatisch, None, self.mikrofon, self.taste))
        self.meldung = text()
        self.layout_.addWidget(self.meldung)

        # Bearbeiten erscheint erst, wenn es eine Aufnahme gibt.
        self.werkzeuge = QWidget()
        unten = QVBoxLayout(self.werkzeuge)
        unten.setContentsMargins(0, 0, 0, 0)
        self.welle = ton.Wellenform()
        self.welle.auswahl_geaendert.connect(self._auswahl)
        unten.addWidget(self.welle)
        self.schneiden = knopf(t("Auswahl behalten"), self._schneide)
        self.schneiden.setToolTip(t("Mit der Maus einen Bereich in der Wellenform markieren"))
        unten.addLayout(reihe(
            self.schneiden,
            knopf(t("Rauschen senken"), self._senke_rauschen),
            knopf(t("Lautstärke anpassen"), lambda: self._bearbeite(lambda s, r: audio.normalisiere(s))),
            knopf(t("Original zurückholen"), self._zuruecksetzen),
            None,
            knopf(t("Löschen"), self._loesche),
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
        self.zuhoerer.gescheitert.connect(self._nicht_gehoert)
        for k in (self.aufnehmen, self.anhoeren, self.naechster, self.automatisch, self.mikrofon):
            k.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def zeige(self) -> None:
        self.taste.lade()
        self.zuhoerer.starte(self.zustand.stil.sprache)
        clip, self.zustand.clip = self.zustand.clip, None
        rest, self.zustand.auffaellige = self.zustand.auffaellige, []
        self.auffaellige = None
        if clip and clip.ordner.exists() and clip.stil == self.zustand.stil:
            self.auffaellige = rest
            self._oeffne(clip, clip.text)
        else:
            self._naechster()
        self.setFocus()

    def _spiele(self) -> None:
        self._wartet = False  # Wer selbst anhört, entscheidet auch selbst.
        self.spieler.spiele(self.clip.audio)

    def _liste(self) -> None:
        stil = self.zustand.stil
        offen, clips = stil.offene_texte(), stil.clips()
        self.auswahl.clear()
        self.auswahl.addItem(t("Nächster offener Satz ({offen} offen, {clips} aufgenommen)", offen=len(offen), clips=len(clips)))
        for clip in reversed(clips):
            self.auswahl.addItem(f"{clip.nummer}  {clip.text[:80]}", clip)
        stelle = clips[::-1].index(self.clip) + 1 if self.clip in clips else 0
        self.auswahl.setCurrentIndex(stelle)

    def _weiter(self) -> None:
        """Zum nächsten offenen Satz, oder beim Prüfen zur nächsten auffälligen Aufnahme."""
        if self.auffaellige is None:
            self._naechster()
            return
        while self.auffaellige:
            clip = self.auffaellige.pop(0)
            if clip.audio.exists():
                self._oeffne(clip, clip.text)
                return
        self.gehe_zu.emit("Prüfen")

    def _gewaehlt(self, stelle: int) -> None:
        self.auffaellige = None  # Wer selbst auswählt, verlässt die Liste aus „Prüfen“.
        clip = self.auswahl.itemData(stelle)
        self._naechster() if clip is None else self._oeffne(clip, clip.text)

    def _naechster(self) -> None:
        offen = self.zustand.stil.offene_texte()
        self._oeffne(None, offen[0] if offen else "")
        if not offen:
            melde(self.meldung, t("Alle geplanten Sätze sind aufgenommen."), True)

    def _oeffne(self, clip: Clip | None, satz: str) -> None:
        self._wartet = False
        self.spieler.stoppe()
        self.clip, self.satz = clip, satz
        self.anzeige.setText(escape(satz) or t("Kein offener Satz. Weitere Texte gibt es im Schritt davor."))
        melde(self.meldung, "")
        self._liste()
        self._zeige_ton()

    def _zeige_ton(self) -> None:
        da = self.clip is not None and self.clip.audio.exists()
        self.werkzeuge.setVisible(da)
        self.verstanden.setVisible(False)
        self.anhoeren.setEnabled(da)
        self.naechster.setEnabled(da)
        self.naechster.setText(
            t("Nächster Satz") if self.auffaellige is None
            else t("Nächste auffällige ({anzahl})", anzahl=len(self.auffaellige)) if self.auffaellige
            else t("Zurück zu „Prüfen“"))
        self.aufnehmen.setEnabled(bool(self.satz))
        self.aufnehmen.setText(t("Neu aufnehmen") if da else t("Aufnehmen"))
        if da:
            samples, rate = audio.lies(self.clip.audio)
            self.welle.setze(samples, rate)
            self._zeige_fehler()
            if erkennung.gehoert(self.clip) is None:
                self.zuhoerer.frage(self.clip)
            self._melde_behoben()
        self.stand_geaendert.emit()

    def _zeige_fehler(self) -> None:
        """Markiert verdächtige Stellen in Text und Welle."""
        b = audio.bewerte_datei(self.clip.audio)
        self.stellen = markierung.finde(self.clip)
        self.welle.markiere(self.stellen)
        betroffen = {s.wort for s in self.stellen}
        self.anzeige.setText(_markiert(self.satz.split(), betroffen))
        self._zeige_verstanden()
        funde = list(dict.fromkeys(b.probleme + [s.hinweis for s in self.stellen]))
        melde(self.meldung, " ".join(funde) or t("Gut, {dauer} Sekunden. Zum Zuschneiden einen Bereich in der Wellenform markieren.", dauer=komma(b.dauer)), not funde)

    def _melde_behoben(self) -> None:
        """Streicht die Aufnahme aus der Liste in „Prüfen“, sobald nichts mehr auffällt."""
        geprueft = erkennung.aktiv() is None or erkennung.gehoert(self.clip) is not None
        if (self.auffaellige is not None and geprueft and not self.stellen
                and not texte.hinweise(self.clip.text)
                and not audio.bewerte_datei(self.clip.audio).probleme):
            self.zustand.clip_gut.emit(self.clip)

    def _zeige_verstanden(self) -> None:
        """Was die Erkennung gehört hat. Markiert ist, was so nicht im Text steht."""
        gehoert = erkennung.gehoert(self.clip)
        if gehoert is None:
            inhalt = escape(t("wird geprüft …"))
        elif not gehoert:
            inhalt = escape(t("nichts"))
        else:
            inhalt = _markiert(gehoert.split(), set(
                erkennung.falsche_woerter(gehoert, self.satz, self.clip.stil.sprache)))
        self.verstanden.setText(f"<b>{escape(t('Verstanden:'))}</b> {inhalt}")
        self.verstanden.setVisible(gehoert is not None or erkennung.aktiv() is not None)

    def _gehoert(self, clip: Clip) -> None:
        if self.rekorder.laeuft:
            return  # Beim Sprechen nicht ablenken. Der Schritt „Prüfen“ zeigt es später auch.
        if clip == self.clip:
            if not clip.audio.exists() or erkennung.gehoert(clip) is None:
                return  # Ergebnis einer älteren Fassung, die neue wird noch geprüft
            self._zeige_fehler()
            self._melde_behoben()
            if self._wartet:
                self._wartet = False
                if self.stellen:
                    melde(self.meldung, self.meldung.text() + " " + t(
                        "Nimm den Satz neu auf. Klingt er richtig, geht es mit „{knopf}“ weiter.",
                        knopf=self.naechster.text()), False)
                else:
                    self._springe()
        elif any(s.art == "wort" for s in markierung.finde(clip)):
            melde(self.meldung, t("Aufnahme {nummer} ist vielleicht verlesen. Oben auswählen und anhören.", nummer=clip.nummer), False)

    def _nicht_gehoert(self) -> None:
        if self.clip and self.clip.audio.exists() and erkennung.gehoert(self.clip) is None:
            self.verstanden.hide()
        if self._wartet:
            self._wartet = False
            melde(self.meldung, t("Der Text konnte nicht geprüft werden. Bitte selbst anhören."), False)

    def _springe(self) -> None:
        nummer = self.clip.nummer
        self._weiter()
        if self.auffaellige is not None:
            return  # Dort steht schon, was an der nächsten Aufnahme auffällt.
        melde(self.meldung, t(
            "Aufnahme {nummer} ist gut. Weiter mit: {taste}", nummer=nummer, taste=self.taste.name), True)

    def _umschalten(self) -> None:
        if not self.satz:
            return
        self._wartet = False
        if not self.rekorder.laeuft:
            self.spieler.stoppe()
            if self.rekorder.starte():
                self.aufnehmen.setText(t("Stopp"))
                for teil in (self.auswahl, self.anhoeren, self.naechster, self.werkzeuge, self.taste, self.mikrofon):
                    teil.setEnabled(False)
                self.verstanden.hide()
                melde(self.meldung, t("Aufnahme läuft …"))
            return
        samples = self.rekorder.stoppe()
        self.auswahl.setEnabled(True)
        self.taste.setEnabled(True)
        self.mikrofon.setEnabled(True)
        self.werkzeuge.setEnabled(True)
        b = audio.bewerte(samples, audio.AUFNAHMERATE)
        if not len(samples) or b.sprache_db < -60:
            self._zeige_ton()
            melde(self.meldung, b.probleme[0] + " " + t("Es wurde nichts gespeichert."), False)
            return
        if self.clip is None:
            self.clip = self.zustand.stil.neuer_clip(self.satz)
        self.clip.ungefiltert.unlink(missing_ok=True)
        audio.schreibe(self.clip.original, samples, audio.AUFNAHMERATE)
        audio.schreibe(self.clip.audio, audio.kuerze_stille(samples, audio.AUFNAHMERATE),
                       audio.AUFNAHMERATE)
        self._liste()
        self._zeige_ton()
        if not b.gut:  # Rauschen und Übersteuern am ungekürzten Original messen
            melde(self.meldung, " ".join(b.probleme), False)
        elif self.stellen:
            pass  # _zeige_fehler hat sie schon gemeldet
        elif self.automatisch.isChecked() and (
                self.auffaellige is not None or self.zustand.stil.offene_texte()):
            if erkennung.aktiv():
                self._wartet = True
                melde(self.meldung, t("Der Ton ist gut. Jetzt wird geprüft, ob der Text stimmt …"))
            else:
                self._springe()

    def _auswahl(self) -> None:
        self.schneiden.setEnabled(self.welle.auswahl is not None)

    def _bearbeite(self, funktion) -> None:
        self._wartet = False
        self.spieler.stoppe()
        try:
            # Auch die Fassung ohne Filter, damit beide vergleichbar bleiben.
            for datei in (self.clip.audio, self.clip.ungefiltert):
                if datei.exists():
                    samples, rate = audio.lies(datei)
                    audio.schreibe(datei, funktion(samples, rate), rate)
        except (ValueError, RuntimeError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self._zeige_ton()

    def _senke_rauschen(self) -> None:
        self._wartet = False
        self.spieler.stoppe()
        try:
            rauschen.senke(self.clip)
        except (RuntimeError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self._zeige_ton()

    def _schneide(self) -> None:
        von, bis = self.welle.auswahl
        self._bearbeite(lambda s, r: audio.schneide(s, r, von, bis))

    def _zuruecksetzen(self) -> None:
        self._wartet = False
        self.spieler.stoppe()
        self.clip.ungefiltert.unlink(missing_ok=True)
        shutil.copyfile(self.clip.original, self.clip.audio)
        self._zeige_ton()

    def _loesche(self) -> None:
        frage = t("Aufnahme {nummer} in den Papierkorb legen?", nummer=self.clip.nummer)
        if QMessageBox.question(self, "Stimmstudio", frage) == QMessageBox.StandardButton.Yes:
            self.spieler.stoppe()
            try:
                papierkorb.wirf_weg([self.clip.ordner])
            except OSError as fehler:
                melde(self.meldung, str(fehler), False)
                return
            self._weiter()

    def verlasse(self) -> None:
        if self.rekorder.laeuft:
            self._umschalten()
        self._wartet = False
        self.spieler.stoppe()
        self.zuhoerer.beende()

    def erledigt(self) -> bool:
        return self.zustand.stil is not None and bool(self.zustand.stil.clips())
