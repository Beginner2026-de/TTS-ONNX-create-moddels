"""Das gewählte Modell so anhören, wie das Handy es spricht, und hinüberbringen."""

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLineEdit

from ...core import export, modelle, projekt, texte
from ...sprache import t
from .. import ton
from ..bausteine import Befehl, Seite, knopf, melde, reihe, text


class HandySeite(Seite):
    titel = "Aufs Handy bringen"
    kurz = "Handy"
    braucht = "stil"
    anleitung = (
        "1.  {datei} und tokens.txt aus dem Ordner aufs Handy kopieren.<br><br>"
        "2.  In VoxSherpa TTS: Models → + → Import Local Model, beide Dateien wählen.<br><br>"
        "3.  Sprache {sprache} und Geschlecht wählen, dann Import to Library. Danach das Modell "
        "aktivieren.<br><br>"
        "4.  In den Android-Einstellungen nach „Sprachausgabe“ suchen und VoxSherpa als "
        "bevorzugte Engine wählen.<br><br>"
        "5.  HERE WeGo öffnen und eine kurze Route testen."
    )

    def baue(self) -> None:
        self.gewaehlt = text("", "gross")
        self.layout_.addWidget(self.gewaehlt)
        self.satz = QLineEdit()
        self.hoeren = knopf(t("Wie am Handy anhören"), self._sprich)
        zeile = reihe(self.satz, self.hoeren)
        zeile.setStretch(0, 1)
        self.layout_.addLayout(zeile)
        self.meldung = text()
        self.layout_.addWidget(self.meldung)
        self.schritte = text("", "hinweis")
        self.layout_.addWidget(self.schritte)
        self.ordner = knopf(t("Ordner öffnen"), self._oeffne, "haupt")
        self.layout_.addLayout(reihe(
            self.ordner,
            knopf(t("VoxSherpa-Seite öffnen"), lambda: QDesktopServices.openUrl(
                QUrl("https://github.com/CodeBySonu95/VoxSherpa-TTS"))),
            None,
        ))
        self.befehl = Befehl()
        self.befehl.beendet.connect(self._fertig)
        self.befehl.hide()
        self.layout_.addWidget(self.befehl, 1)
        self.layout_.addStretch()
        self.spieler = ton.Spieler(self)
        self._stil = None

    def zeige(self) -> None:
        stil = self.zustand.stil
        if self._stil != stil:
            self._stil = stil
            self.satz.setText(texte.testsatz(stil.sprache))
            melde(self.meldung, "")
        name, datei = modelle.handy_name(stil), export.android_datei(stil)
        da = bool(name and datei)
        self.gewaehlt.setText(name if da else t("Wähle zuerst im Schritt „Modelle“ ein Modell fürs Handy."))
        self.schritte.setText(t(self.anleitung, sprache=projekt.SPRACHEN[stil.sprache][2],
                                datei=f"<b>{datei.name}</b>") if da else "")
        self.ordner.setEnabled(da)
        self.hoeren.setEnabled(da and not self.befehl.laeuft)

    def _sprich(self) -> None:
        if not self.satz.text().strip():
            melde(self.meldung, t("Gib einen Satz ein."), False)
            return
        stil = self.zustand.stil
        self._probe = stil.export / "probe_android.wav"
        self.spieler.stoppe()
        self.befehl.hide()
        melde(self.meldung, t("Hörprobe wird erzeugt …"))
        self.befehl.cli("sprich", stil.ordner.parent.name, stil.ordner.name, "--android", "--",
                        self.satz.text())
        self.hoeren.setEnabled(False)

    def _fertig(self, gut: bool) -> None:
        self.befehl.setVisible(not gut)
        self.hoeren.setEnabled(True)
        if not gut:
            melde(self.meldung, t("Fehlgeschlagen. Die Ausgabe unten zeigt den Grund."), False)
        else:
            melde(self.meldung, t("Hörprobe läuft."), True)
            if self.isVisible():
                self.spieler.spiele(self._probe)

    def _oeffne(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(export.android_ordner(self.zustand.stil))))

    def verlasse(self) -> None:
        self.spieler.stoppe()

    def beschaeftigt(self) -> bool:
        return self.befehl.laeuft

    def brich_ab(self) -> None:
        self.befehl.beende()
