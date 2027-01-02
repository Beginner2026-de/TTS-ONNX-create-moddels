"""Daten prüfen, trainieren."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QSpinBox,
    QVBoxLayout, QWidget,
)

from ...core import erkennung, grafik, grundmodelle, projekt, sicherung, training
from ...sprache import t
from .. import ton
from ..bausteine import Arbeit, Befehl, Seite, knopf, komma, melde, reihe, text
from ..rauschen import RauschDialog
from ..verlauf import Batchbalken, Verlauf
from ..leiste import AUFFAELLIG, BEKANNT, FEHLT, NEU, OFFEN, Pruefleiste


def _stand(stil: projekt.Stil) -> dict[projekt.Clip, tuple]:
    """Ändert sich, sobald eine Aufnahme oder ihr Text neu ist."""
    return {c: (c.audio.stat().st_mtime_ns if c.audio.exists() else 0, c.text) for c in stil.clips()}


class PruefSeite(Seite):
    schritt = Signal(int, bool)  # Stelle und ob gerade neu geprüft
    titel = "Aufnahmen prüfen und sichern"
    kurz = "Prüfen"
    braucht = "stil"
    hinweis = (
        "Geprüft werden Länge, Lautstärke, Rauschen und Text. Die Spracherkennung findet "
        "zusätzlich Vorlesefehler. Klick: anhören. Doppelklick: öffnen und die Stelle sehen."
    )

    def baue(self) -> None:
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.leiste = Pruefleiste()
        self.layout_.addWidget(self.leiste)
        self.schritt.connect(lambda i, neu: self.leiste.melde(i, NEU if neu else BEKANNT))
        self._abgehoerte: list[projekt.Clip] = []  # warten auf die Spracherkennung
        self._neu: set[projekt.Clip] = set()  # seit dem letzten Knopfdruck geprüft
        self.liste = QListWidget(wordWrap=True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.itemClicked.connect(self._hoere)
        self.liste.itemDoubleClicked.connect(self._bearbeite)
        self.layout_.addWidget(self.liste, 1)
        self.neu = knopf(t("Neu prüfen"), lambda: self._neu.clear() or self._pruefe())
        self.abhoeren = knopf(t("Vorlesefehler suchen"), self._hoere_ab)
        self.sichern = knopf(t("Aufnahmen sichern …"), self._sichere)
        self.rauschen = knopf(t("Rauschen prüfen …"), self._rauschen)
        self.layout_.addLayout(reihe(self.neu, self.abhoeren, None))
        self.layout_.addLayout(reihe(self.rauschen, self.sichern, None))
        self.stand = text()
        self.layout_.addWidget(self.stand)
        self.befehl = Befehl()
        self.befehl.hide()
        self.befehl.zeile.connect(self._fortschritt)
        self.befehl.beendet.connect(self._abgehoert)
        self.layout_.addWidget(self.befehl)
        self.layout_.addStretch()
        self.spieler = ton.Spieler(self)
        self.arbeit: Arbeit | None = None
        self.sicherung: Arbeit | None = None
        self.genug = False
        self.hinweise: dict[projekt.Clip, list[str]] = {}
        self.daten: training.Datenpruefung | None = None
        self.zustand.clip_gut.connect(self._behoben)
        self.geprueft: tuple[projekt.Stil, dict] | None = None  # Stil und Stand der letzten Prüfung

    def zeige(self) -> None:
        """Prüft nur beim ersten Öffnen von selbst, danach auf Knopfdruck."""
        if self.geprueft is None or self.geprueft[0] != self.zustand.stil:
            self._pruefe()
            return
        if self.geprueft[1] != _stand(self.zustand.stil):
            melde(self.stand, t("Seit der letzten Prüfung hat sich etwas geändert."))
        if self.neu.isEnabled() and not self.befehl.laeuft:  # sonst zeigt sie den Fortschritt
            self._zeige_leiste()  # Der Textplan kann gewachsen sein.

    def _setze_leiste(self, stand: dict[projekt.Clip, int]) -> None:
        """Ein Feld je Aufnahme, dahinter die geplanten Sätze ohne Aufnahme."""
        texte = {clip: clip.text for clip in stand}
        vorhanden = set(texte.values())
        fehlt = [satz for satz in self.zustand.stil.offene_texte() if satz not in vorhanden]
        self.leiste.setze([*stand.values(), *[FEHLT] * len(fehlt)],
                          [f"{clip.nummer}  {satz}" for clip, satz in texte.items()] + fehlt)

    def _pruefe(self) -> None:
        if self.arbeit and self.arbeit.isRunning():
            return
        self.liste.clear()
        self.neu.setEnabled(False)
        melde(self.stand, "")
        self.genug = False
        melde(self.meldung, t("Prüfe …"))
        stil = self.zustand.stil
        self._setze_leiste(dict.fromkeys(stil.clips(), OFFEN))

        def pruefe() -> tuple:
            stand = _stand(stil)
            neu = []

            def fortschritt(stelle: int, ist_neu: bool) -> None:
                neu.append(ist_neu)
                self.schritt.emit(stelle, ist_neu)

            daten = training.pruefe_daten(stil, fortschritt)
            return stil, stand, daten, erkennung.funde(stil), neu

        self.arbeit = Arbeit(pruefe, self)
        self.arbeit.ergebnis.connect(self._ergebnis)
        self.arbeit.fehler.connect(lambda f: melde(self.meldung, str(f), False))
        self.arbeit.finished.connect(lambda: self.neu.setEnabled(True))
        self.arbeit.start()

    def _ergebnis(self, teile: tuple) -> None:
        stil, stand, p, (verlesen, offen), neu = teile
        if stil != self.zustand.stil:
            QTimer.singleShot(0, self._pruefe)
            return
        self.geprueft, self.daten = (stil, stand), p
        self._neu |= {clip for clip, ist_neu in zip(stil.clips(), neu) if ist_neu}
        self.hinweise = hinweise = {}
        for clip, funde in p.probleme + p.warnungen:
            hinweise.setdefault(clip, []).extend(funde)
        for fund in verlesen:
            hinweise.setdefault(fund.clip, []).append(
                t("Vielleicht verlesen. Text: „{text}“ Verstanden: „{gehoert}“",
                  text=fund.clip.text, gehoert=fund.gehoert))
        self._fuelle()
        if not self.befehl.laeuft:
            self.abhoeren.setEnabled(offen > 0)
            modell = erkennung.aktiv()
            mb = erkennung.finde(erkennung.STANDARD).bytes // 1_000_000
            if not offen:
                self.abhoeren.setText(t("Alle Aufnahmen abgehört"))
            elif modell:
                self.abhoeren.setText(t("Vorlesefehler suchen ({offen} neu)", offen=offen))
            else:
                self.abhoeren.setText(t("Vorlesefehler suchen (lädt einmalig {mb} MB)", mb=mb))
        self.stand_geaendert.emit()

    def _behoben(self, clip: projekt.Clip) -> None:
        """Nimmt eine verbesserte Aufnahme ohne neue Prüfung aus der Liste."""
        if self.geprueft and self.hinweise.pop(clip, None):
            self.geprueft[1][clip] = _stand(clip.stil)[clip]
            self._neu.add(clip)
            self._fuelle()

    def _zeige_leiste(self) -> None:
        self._setze_leiste({
            clip: AUFFAELLIG if clip in self.hinweise else NEU if clip in self._neu else BEKANNT
            for clip in self.geprueft[1]})

    def _fuelle(self) -> None:
        p = self.daten
        self._zeige_leiste()
        self.liste.clear()
        for clip in sorted(self.hinweise, key=lambda c: c.nummer):
            self._eintrag(clip, " ".join(self.hinweise[clip]))
        self.liste.setVisible(self.liste.count() > 0)
        gesamt = len(p.gut) + len(p.probleme)
        self.genug = gesamt >= training.MIN_CLIPS
        auffaellig = len(self.hinweise)
        saetze = [t("{gut} von {gesamt} Aufnahmen sind ohne Auffälligkeit.",
                    gut=gesamt - auffaellig, gesamt=gesamt)]
        if auffaellig:
            saetze.append(t("{anzahl} bitte anhören.", anzahl=auffaellig))
        saetze.append(t("Zusammen {minuten} Minuten.", minuten=komma(p.minuten)))
        if not self.genug:
            saetze.append(t("Zum Starten braucht es mindestens {anzahl}, für eine gute Stimme "
                            "etwa 60 Minuten.", anzahl=training.MIN_CLIPS))
        elif p.minuten < 30:
            saetze.append(t("Für einen Probelauf reicht das. Eine gute Stimme braucht etwa 60 Minuten."))
        melde(self.meldung, " ".join(saetze), self.genug and not auffaellig)

    def _eintrag(self, clip, inhalt: str) -> None:
        eintrag = QListWidgetItem(f"{clip.nummer}  {inhalt}")
        eintrag.setData(Qt.ItemDataRole.UserRole, clip)
        self.liste.addItem(eintrag)

    def _hoere(self, eintrag: QListWidgetItem) -> None:
        clip = eintrag.data(Qt.ItemDataRole.UserRole)
        if clip.audio.exists():
            self.spieler.spiele(clip.audio)

    def _bearbeite(self, eintrag: QListWidgetItem) -> None:
        """Öffnet die Aufnahme. Die übrigen Auffälligen folgen, zuerst die darunter."""
        stelle = self.liste.row(eintrag)
        clips = [self.liste.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.liste.count())]
        self.zustand.clip = clips[stelle]
        self.zustand.auffaellige = clips[stelle + 1:] + clips[:stelle]
        self.gehe_zu.emit("Aufnahme")

    def _hoere_ab(self) -> None:
        stil = self.zustand.stil
        self.abhoeren.setEnabled(False)
        self.befehl.hide()
        self._neu.clear()
        offen = set(erkennung.offene(stil)) if erkennung.aktiv() else set(stil.clips())
        self._abgehoerte = stil.clips()
        self._setze_leiste({clip: OFFEN if clip in offen else BEKANNT for clip in self._abgehoerte})
        melde(self.stand, t("Spracherkennung startet …"))
        self.befehl.cli("pruefe-texte", stil.ordner.parent.name, stil.ordner.name)

    def _fortschritt(self, zeile: str) -> None:
        if zeile.endswith(" %"):
            art, *nummer, prozent, _ = zeile.split()
            if nummer:  # Mehrere Zeilen können zusammen ankommen, deshalb alle bis hierher.
                for i, clip in enumerate(self._abgehoerte):
                    if int(clip.nummer) <= int(nummer[0]) and self.leiste.stand[i] == OFFEN:
                        self.leiste.melde(i, NEU)
                        self._neu.add(clip)
            melde(self.stand, (t("Spracherkennung wird geladen …") if art == "Laden"
                               else t("Aufnahmen werden abgehört …")) + f" {prozent} %")

    def _abgehoert(self, gut: bool) -> None:
        self.befehl.setVisible(not gut)
        self.abhoeren.setEnabled(True)
        if self.zustand.stil:
            self._pruefe()
        melde(self.stand, t("Alle Aufnahmen sind abgehört.") if gut
              else t("Fehlgeschlagen. Die Ausgabe unten zeigt den Grund."), gut)

    def _rauschen(self) -> None:
        self.spieler.stoppe()
        dialog = RauschDialog(self, self.zustand.stil)
        dialog.exec()
        if dialog.geaendert:
            self._pruefe()
        dialog.deleteLater()

    def _sichere(self) -> None:
        ordner = QFileDialog.getExistingDirectory(self, t("Wohin sichern?"), str(Path.home()))
        if not ordner:
            return
        self.sichern.setEnabled(False)
        melde(self.stand, t("Sicherung läuft …"))
        self.sicherung = Arbeit(lambda: sicherung.sichere(Path(ordner)), self)
        self.sicherung.ergebnis.connect(lambda z: melde(self.stand, t("Gesichert: {z}", z=z), True))
        self.sicherung.fehler.connect(lambda f: melde(self.stand, str(f), False))
        self.sicherung.finished.connect(lambda: self.sichern.setEnabled(True))
        self.sicherung.start()

    def verlasse(self) -> None:
        self.spieler.stoppe()

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft or bool(self.sicherung and self.sicherung.isRunning())

    def brich_ab(self) -> None:
        self.befehl.beende()
        if self.sicherung:  # Eine halbe Sicherung wäre wertlos, deshalb zu Ende schreiben.
            self.sicherung.wait()

    def erledigt(self) -> bool:
        return self.genug


class TrainingSeite(Seite):
    titel = "Trainieren"
    kurz = "Training"
    braucht = "stil"
    hinweis = (
        "Das Training kann viele Stunden dauern und läuft weiter, wenn du dieses Fenster "
        "schließt. Der PC bleibt so lange wach. Zwischenstände hörst du im nächsten Schritt."
    )

    def baue(self) -> None:
        self.modell = QComboBox()
        self._eigenes: tuple | None = None  # zuletzt angebotener Stand der eigenen Stimme
        self.epochen = QSpinBox(minimum=10, maximum=10000, singleStep=10, value=2000)
        self.epochen.setPrefix(t("Epochen:") + " ")
        self.batch = QSpinBox(minimum=2, maximum=64, singleStep=2, value=16)
        self.batch.setPrefix("Batch: ")
        self.batch.setToolTip(t("Kleiner wählen, wenn der Grafikspeicher nicht reicht"))
        self.layout_.addLayout(reihe(self.modell, self.epochen, self.batch, None))
        self.neu = knopf(t("Training starten"), lambda: self._starte(False), "haupt")
        self.fortsetzen = knopf(t("Fortsetzen"), lambda: self._starte(True))
        self.stopp = knopf(t("Anhalten"), self._stoppe)
        self.layout_.addLayout(reihe(self.neu, self.fortsetzen, self.stopp, None))
        self.balken = QProgressBar()
        self.layout_.addWidget(self.balken)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.speicher = Verlauf(t("Grafikspeicher in GB"), t("GB"), 8)
        self.auslastung = Verlauf(t("Auslastung der Grafikkarte in %"), "%", 100)
        self.karte = QWidget()
        bilder = QVBoxLayout(self.karte)
        bilder.setContentsMargins(0, 0, 0, 0)
        bilder.setSpacing(10)
        bilder.addLayout(reihe(self.speicher, self.auslastung))
        self.kartentext = text("", "hinweis")
        bilder.addWidget(self.kartentext)
        self.batchtitel = text(t("So viel Speicher hat das Training je Batch-Größe gebraucht:"))
        bilder.addWidget(self.batchtitel)
        self.batches = Batchbalken()
        bilder.addWidget(self.batches)
        self.karte.hide()
        self.layout_.addWidget(self.karte)
        self.layout_.addStretch()
        self.messung: Arbeit | None = None
        self.messtakt = QTimer(self)
        self.messtakt.setInterval(2000)
        self.messtakt.timeout.connect(self._miss)
        self.takt = QTimer(self)
        self.takt.setInterval(3000)
        self.takt.timeout.connect(self._stand)

    def zeige(self) -> None:
        laeuft = training.status(self.zustand.stil).laeuft
        self._fuelle(laeuft)
        if laeuft:  # Die gesperrten Felder zeigen, womit gerade trainiert wird.
            lauf = projekt.lies_json(self.zustand.stil.training / "lauf.json")
            self.epochen.setValue(lauf["epochen"])
            self.batch.setValue(lauf["batch"])
        self._stand()
        self.takt.start()
        self._miss()
        self.messtakt.start()

    def _eigener_stand(self) -> tuple | None:
        datei = training.letzter_checkpoint(self.zustand.stil)
        return (datei, datei.stat().st_mtime) if datei else None

    def _fuelle(self, laeuft: bool) -> None:
        gewaehlt, eigenes = self.modell.currentData(), self._eigener_stand()
        if eigenes != self._eigenes and not laeuft:
            self._eigenes = eigenes
            gewaehlt = training.EIGENES  # Gerade fertig geworden: damit geht es meist weiter.
        self.modell.clear()
        if eigenes:
            stand = datetime.fromtimestamp(eigenes[1])
            self.modell.addItem(t("Mein Modell weiter trainieren ({stand})", stand=f"{stand:%d.%m. %H:%M}"),
                                training.EIGENES)
        for m in grundmodelle.katalog():
            if m.vorhanden and m.sprache == self.zustand.stil.sprache:
                self.modell.addItem(t("Start mit {name}", name=m.name), m.id)
        self.modell.setCurrentIndex(max(0, self.modell.findData(gewaehlt)))

    def verlasse(self) -> None:
        self.takt.stop()
        self.messtakt.stop()
        if self.messung:
            self.messung.wait(12000)

    def _miss(self) -> None:
        if self.messung:
            return  # Die Karte antwortet gerade langsam.
        stil = self.zustand.stil
        lauf = projekt.lies_json(stil.training / "lauf.json") if training.status(stil).laeuft else {}

        def miss() -> tuple:
            return stil, lauf, grafik.miss(lauf.get("pid"))

        self.messung = Arbeit(miss, self)
        self.messung.ergebnis.connect(self._gemessen)
        self.messung.finished.connect(self._messung_fertig)
        self.messung.start()

    def _messung_fertig(self) -> None:
        self.messung.deleteLater()
        self.messung = None

    def _gemessen(self, teile: tuple) -> None:
        stil, lauf, m = teile
        self.karte.setVisible(m is not None)
        if m is None or stil != self.zustand.stil:
            return
        self.speicher.fuege_an(m.belegt, m.gesamt)
        self.auslastung.fuege_an(m.auslastung)
        frei = t("Frei: {frei} GB.", frei=komma(m.gesamt - m.belegt))
        if m.training:
            grafik.merke_batch(stil, lauf["batch"], m.training)
            frei = t("Dein Training mit Batch {batch} belegt {training} GB, andere Programme {andere} GB.",
                     batch=lauf["batch"], training=komma(m.training),
                     andere=komma(max(0, m.belegt - m.training))) + " " + frei
        self.kartentext.setText(frei)
        werte = grafik.batchwerte(stil)
        self.batches.setze(werte, m.gesamt)
        self.batchtitel.setVisible(bool(werte))

    def _stand(self) -> None:
        stil = self.zustand.stil
        s = training.status(stil)
        if not s.laeuft and self._eigener_stand() != self._eigenes:
            self._fuelle(False)
        hat_modell = self.modell.count() > 0
        for teil in (self.modell, self.epochen, self.batch):
            teil.setEnabled(not s.laeuft)
        self.neu.setEnabled(not s.laeuft and hat_modell)
        self.stopp.setEnabled(s.laeuft)
        self.fortsetzen.setEnabled(
            not s.laeuft and not s.fertig and training.letzter_checkpoint(stil) is not None
        )
        self.balken.setMaximum(max(1, s.epochen))
        self.balken.setValue(s.epoche)
        if s.laeuft and not s.epoche:
            melde(self.meldung, t("Daten werden vorbereitet, die erste Epoche läuft …"))
        elif s.laeuft:
            rest = ""
            if s.rest_sekunden is not None:
                stunden = s.rest_sekunden / 3600
                rest = " " + t("Noch ungefähr {stunden} Stunden.", stunden=komma(stunden)) if stunden >= 1 else \
                    " " + t("Noch ungefähr {minuten} Minuten.", minuten=max(1, round(s.rest_sekunden / 60)))
            melde(self.meldung, t("Epoche {epoche} von {epochen}.", epoche=s.epoche, epochen=s.epochen) + rest)
        elif s.fertig:
            melde(self.meldung, t("Das Training ist fertig. Soll die Stimme noch weiter lernen? Wähle oben "
                                  "„Mein Modell weiter trainieren“ und starte."), True)
        elif s.fehler:
            melde(self.meldung, t("{fehler} Details: {datei}", fehler=s.fehler, datei=stil.training / "training.log"), False)
        elif s.epochen:
            melde(self.meldung, t("Angehalten bei Epoche {epoche} von {epochen}. Fortgesetzt wird ab dem letzten Speicherstand (alle 10 Epochen).", epoche=s.epoche, epochen=s.epochen))
        elif not hat_modell:
            melde(self.meldung, t("Lade zuerst ein Grundmodell für {sprache} (Einstellungen, „Grundmodelle“).",
                                  sprache=projekt.SPRACHEN[stil.sprache][0]), False)
        else:
            melde(self.meldung, t("Bereit."))
        self.stand_geaendert.emit()

    def _starte(self, fortsetzen: bool) -> None:
        stil = self.zustand.stil
        eigenes = self.modell.currentData() == training.EIGENES
        if not fortsetzen and not eigenes and training.checkpoints(stil):
            antwort = QMessageBox.question(
                self, "Stimmstudio",
                t("Es gibt schon ein Training. Wieder beim Grundmodell beginnen? Die alten Speicherstände "
                  "bleiben erhalten."),
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return
        try:
            training.starte(stil, self.modell.currentData(), self.epochen.value() // 10 * 10,
                            self.batch.value(), fortsetzen)
        except (ValueError, RuntimeError, OSError) as fehler:
            melde(self.meldung, str(fehler), False)
            return
        self._stand()

    def _stoppe(self) -> None:
        training.stoppe(self.zustand.stil)
        QTimer.singleShot(1500, self._stand)

    def erledigt(self) -> bool:
        return self.zustand.stil is not None and bool(training.checkpoints(self.zustand.stil))
