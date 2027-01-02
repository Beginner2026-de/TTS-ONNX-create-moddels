import time
from types import SimpleNamespace

import pytest
import shiboken6
from PySide6.QtCore import QByteArray, QEvent, Qt
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from stimmstudio.core import audio, papierkorb, training
from stimmstudio.gui import ton
from stimmstudio.gui.fenster import Fenster
from stimmstudio.gui.vorschau import VorschauDialog


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def raeume_weg(app, f):
    """Liegen gebliebene Fenster nehmen dem nächsten Test sonst den Fokus."""
    if shiboken6.isValid(f):
        f.close()
        f.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


@pytest.fixture
def fenster(app):
    f = Fenster()
    yield f
    raeume_weg(app, f)


@pytest.fixture(autouse=True)
def vorschau(monkeypatch):
    """Bestätigt die Vorschau neuer Sätze sofort und merkt sich die Fenster."""
    gezeigt = []
    monkeypatch.setattr(VorschauDialog, "exec", lambda d: gezeigt.append(
        d.layout().itemAt(0).widget().text()) or d.DialogCode.Accepted)
    return gezeigt


def seite(fenster, name):
    return next(s for s in fenster.seiten if s.kurz == name)


def test_gesperrt_ohne_person(fenster):
    fenster.oeffne(1)
    assert fenster.stapel.currentIndex() == 0


def test_stimme_umbenennen_loeschen_zurueckholen(fenster, stil, monkeypatch):
    clip, s, fragen = stil.neuer_clip("Hallo."), seite(fenster, "Stimme"), []
    fenster.oeffne(0)
    assert not s.loeschen.isEnabled()
    s.baum.setCurrentItem(s.baum.topLevelItem(0))  # die Person, auch wenn ihr einziger Stil gewählt ist
    monkeypatch.setattr(QInputDialog, "getText", lambda *_, **__: ("Anna", True))
    s._benenne_um()
    assert fenster.kontext.text() == "Anna  ›  Ruhig" and s._angeklickt().name == "Anna"

    antwort = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort)
    s._loesche()
    assert clip.text and "Person „Anna“" in fragen[0] and "Aufnahmen (1)" in fragen[0]
    antwort = QMessageBox.StandardButton.Yes
    fenster.zustand.beschaeftigt = lambda: True
    s._loesche()
    assert clip.text and len(fragen) == 1
    fenster.zustand.beschaeftigt = lambda: False
    s._loesche()
    assert not clip.text and fenster.zustand.person is None and s.baum.topLevelItemCount() == 0
    assert not fenster.weiter.isEnabled() and not s.zurueckholen.isHidden()
    s._hole_zurueck()
    assert clip.text == "Hallo." and s.zurueckholen.isHidden()
    s.baum.setCurrentItem(s.baum.topLevelItem(0).child(0))
    s._loesche()
    assert "Sprechstil „Ruhig“" in fragen[-1] and fenster.zustand.stil is None
    assert fenster.zustand.person.name == "Anna"


def test_vom_namen_bis_zur_bearbeiteten_aufnahme(fenster, daten, sprache, monkeypatch):
    samples, _ = sprache
    aktiv = []
    monkeypatch.setattr(ton.Rekorder, "laeuft", property(lambda self: bool(aktiv)))
    monkeypatch.setattr(ton.Rekorder, "starte", lambda self: aktiv.append(1) or True)
    monkeypatch.setattr(ton.Rekorder, "stoppe", lambda self: aktiv.clear() or samples)

    fenster.oeffne(0)
    s = seite(fenster, "Stimme")
    s.name.setText("Anna")
    s._person_anlegen()
    assert not s.stilknopf.isEnabled()  # ohne Zustimmung nicht
    s.zustimmung.setChecked(True)
    s._person_anlegen()
    assert not fenster.weiter.isEnabled()
    s.stilname.setText("Fröhlich")
    s._stil_anlegen()
    fenster.weiter.click()
    texte = seite(fenster, "Texte")
    texte.thema.setCurrentIndex(texte.thema.findData("eigene"))
    texte.feld.setPlainText("Erster Satz.\nZweiter Satz.")
    fenster.weiter.click()

    aufnahme = seite(fenster, "Aufnahme")
    assert aufnahme.anzeige.text() == "Erster Satz."
    aufnahme._umschalten()
    aufnahme._umschalten()
    ordner = daten / "anna/froehlich/trainingsdaten/0001"
    assert (ordner / "text.txt").read_text() == "Erster Satz.\n"
    assert audio.bewerte_datei(ordner / "audio.wav").dauer < audio.bewerte_datei(ordner / "original.wav").dauer

    aufnahme.welle._auswahl = (0.2, 0.7)
    aufnahme._auswahl()
    aufnahme._schneide()
    assert audio.bewerte_datei(ordner / "audio.wav").dauer == pytest.approx(1.15, abs=0.05)
    aufnahme._zuruecksetzen()
    assert audio.bewerte_datei(ordner / "audio.wav").dauer == pytest.approx(3)

    aufnahme._naechster()
    assert aufnahme.anzeige.text() == "Zweiter Satz."
    aufnahme._gewaehlt(1)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    with monkeypatch.context() as m:  # Ohne Papierkorb bleibt die Aufnahme da.
        m.setattr(papierkorb, "_verschiebe", lambda pfad: None)
        aufnahme._loesche()
        assert (ordner / "audio.wav").exists() and "Papierkorb" in aufnahme.meldung.text()
    weg = []
    verschiebe = papierkorb._verschiebe
    monkeypatch.setattr(papierkorb, "_verschiebe", lambda pfad: weg.append(verschiebe(pfad)) or weg[-1])
    aufnahme._loesche()
    assert not ordner.exists() and aufnahme.anzeige.text() == "Erster Satz."
    assert (weg[0] / "original.wav").exists() and (weg[0] / "text.txt").exists()


def test_alle_seiten_oeffnen(fenster, stil):
    from stimmstudio.core import projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    for i in range(len(fenster.seiten)):
        fenster.oeffne(i)
        assert fenster.stapel.currentIndex() == i
    fenster.oeffne(0)


def test_einstellungen_fuehren_zurueck_zum_schritt(app, fenster, stil):
    from stimmstudio.core import projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    fenster.show()
    aufnahme = seite(fenster, "Aufnahme")
    fenster.oeffne(fenster.seiten.index(aufnahme))
    assert not fenster.reiter.isVisible()
    aufnahme.mikrofon.click()
    assert fenster.stapel.currentWidget() is seite(fenster, "Mikrofon") and fenster.reiter.isVisible()
    assert fenster.leiste.currentRow() == -1 and fenster.einstellungen.isChecked()
    fenster.reiter.setCurrentIndex(1)
    assert fenster.stapel.currentWidget() is seite(fenster, "Grundmodelle")
    assert fenster.weiter.text() == "Fertig" and not fenster.zurueck.isVisible()
    fenster.weiter.click()
    assert fenster.stapel.currentWidget() is aufnahme and not fenster.einstellungen.isChecked()
    fenster.einstellungen.click()  # merkt sich den Reiter
    assert fenster.stapel.currentWidget() is seite(fenster, "Grundmodelle")
    fenster.leiste.setCurrentRow(0)
    assert fenster.stapel.currentIndex() == 0


def test_geraete_werden_gemerkt(fenster, monkeypatch):
    class Geraet:
        def __init__(self, name):
            self.name = name

        def id(self):
            return QByteArray(self.name.encode())

        def description(self):
            return self.name

    angeschlossen = [Geraet("Boxen"), Geraet("Headset")]
    monkeypatch.setattr(ton, "geraete", lambda art: angeschlossen)
    monkeypatch.setattr(ton, "standard", lambda art: angeschlossen[0])
    wahl = seite(fenster, "Mikrofon").lautsprecher
    wahl.lade()
    assert wahl.count() == 3 and ton.geraet(ton.LAUTSPRECHER).name == "Boxen"
    wahl.setCurrentIndex(2)
    wahl.activated.emit(2)
    assert ton.geraet(ton.LAUTSPRECHER).name == "Headset"
    assert ton.geraet(ton.MIKROFON).name == "Boxen"
    angeschlossen.pop()  # Headset ausgesteckt
    assert ton.geraet(ton.LAUTSPRECHER).name == "Boxen"


def test_nicht_installieren_waehrend_training(fenster, stil, monkeypatch):
    monkeypatch.setattr(training, "status", lambda s: SimpleNamespace(laeuft=True))
    einrichten = seite(fenster, "Einrichten")
    monkeypatch.setattr(einrichten.befehl, "starte", lambda *a: pytest.fail("gestartet"))
    einrichten._installiere()
    assert "Training" in einrichten.meldung.text()


def warte_auf(app, bedingung):
    ende = time.monotonic() + 10
    while not bedingung():
        assert time.monotonic() < ende, "Zeit abgelaufen"
        app.processEvents()
        time.sleep(0.005)


def test_vergleich_spielt_der_reihe_nach(app, fenster, stil, monkeypatch):
    from stimmstudio.core import modelle, projekt
    ordner = stil.export / "staende/2027-01-02_18-30-00"
    for epoche in (10, 20, 30):
        datei = ordner / f"epoche-{epoche:05d}.onnx"
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_bytes(b"")
        datei.with_name(datei.name + ".json").write_text("{}")
    gesprochen, gespielt = [], []
    monkeypatch.setattr(modelle.Sprecher, "sprich",
                        lambda self, datei, satz, ziel: gesprochen.append((datei.stem, satz)))
    monkeypatch.setattr(ton.Spieler, "spiele", lambda self, pfad: gespielt.append(pfad))
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    v = seite(fenster, "Modelle")
    fenster.oeffne(fenster.seiten.index(v))
    v.feld.setPlainText("Mein\neigener Text.")
    v.alle.click()  # vorgewählt sind die zwei neuesten
    warte_auf(app, lambda: len(gespielt) == 1)
    v.spieler.zu_ende.emit()
    warte_auf(app, lambda: len(gespielt) == 2)
    v.spieler.zu_ende.emit()
    assert gesprochen == [("epoche-00030", "Mein eigener Text."), ("epoche-00020", "Mein eigener Text.")]

    # Während des Erzeugens umentscheiden: Nur das zuletzt gewählte wird abgespielt.
    v._spiele([v.eintraege[0]])
    v._spiele([v.eintraege[2]])
    warte_auf(app, lambda: len(gespielt) == 3)
    assert "Epoche 10," in v.meldung.text()

    # Stopp während des Erzeugens spielt nichts mehr.
    v._spiele([v.eintraege[0]])
    v._halte_an()
    warte_auf(app, lambda: v.arbeit is None)
    assert len(gespielt) == 3


def test_ausgewaehlte_modelle_loeschen(fenster, stil, monkeypatch):
    from stimmstudio.core import modelle, projekt
    monkeypatch.setattr(modelle, "fertige_stimmen", lambda: [])
    for epoche in (10, 20, 30):
        datei = stil.export / f"staende/2027-01-02_18-30-00/epoche-{epoche:05d}.onnx"
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_bytes(b"")
        datei.with_name(datei.name + ".json").write_text("{}")
    fragen, antwort = [], [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or antwort.pop(0))
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    v = seite(fenster, "Modelle")
    fenster.oeffne(fenster.seiten.index(v))
    v.umschalter.click()
    assert all(h.isChecked() for h in v.haken.values()) and v.umschalter.text() == "Keins auswählen"
    v.haken[v.eintraege[0].datei].setChecked(False)  # das neueste behalten
    v.haken[v.eintraege[2].datei].setChecked(False)  # das älteste behalten
    v.loeschen.click()
    assert "Epoche 20," in fragen[0] and "Epoche 30," not in fragen[0] and len(v.eintraege) == 3
    v.loeschen.click()
    assert [m.name.split(",")[0] for m in v.eintraege] == ["Epoche 30", "Epoche 10"]
    assert "Papierkorb" in v.meldung.text()


def test_speicher_auswaehlen_und_loeschen(app, fenster, stil, monkeypatch):
    from stimmstudio.core import speicher
    geloescht, fragen = [], []
    a, b, c = (speicher.Eintrag(n, [stil.ordner / n], letzter_stand=n == "a", groesse=10**9) for n in "abc")
    fest = speicher.Eintrag("fest", [stil.daten], fest=True)
    monkeypatch.setattr(speicher, "uebersicht", lambda: [
        speicher.Eintrag("Gruppe", kinder=[a, b]), speicher.Eintrag("Rest", kinder=[c, fest])])
    monkeypatch.setattr(speicher, "loesche", geloescht.extend)
    monkeypatch.setattr(QMessageBox, "question", lambda *x: fragen.append(x[2]) or QMessageBox.StandardButton.Yes)
    s = seite(fenster, "Speicher")
    fenster.oeffne(fenster.seiten.index(s))
    warte_auf(app, lambda: s.arbeit is None)
    assert not s.loeschen.isEnabled()
    gruppe = s.baum.topLevelItem(0)
    gruppe.setCheckState(0, Qt.CheckState.Checked)  # hakt alles darunter an
    rest = s.baum.topLevelItem(1)
    assert rest.data(0, Qt.ItemDataRole.CheckStateRole) is None  # enthält Geschütztes
    assert rest.child(1).data(0, Qt.ItemDataRole.CheckStateRole) is None
    assert "2,0 GB" in s.meldung.text() and s.loeschen.isEnabled()
    s.loeschen.click()
    assert geloescht == [a, b] and "Letzter Stand" in fragen[0] and "fest" not in fragen[0]
    warte_auf(app, lambda: s.arbeit is None)
    assert s.meldung.text().startswith("Erledigt") and not s.loeschen.isEnabled()


def test_automatisch_weiter(fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import projekt
    aktiv = []
    monkeypatch.setattr(ton.Rekorder, "laeuft", property(lambda self: bool(aktiv)))
    monkeypatch.setattr(ton.Rekorder, "starte", lambda self: aktiv.append(1) or True)
    monkeypatch.setattr(ton.Rekorder, "stoppe", lambda self: aktiv.clear() or sprache[0])
    stil.setze_textplan(["Eins.", "Zwei."])
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    a = seite(fenster, "Aufnahme")
    fenster.oeffne(fenster.seiten.index(a))
    a.automatisch.setChecked(True)
    a._umschalten()
    a._umschalten()
    assert a.anzeige.text() == "Zwei." and "0001 ist gut" in a.meldung.text()


def test_warnung_bleibt_beim_oeffnen_sichtbar(fenster, stil, sprache):
    from stimmstudio.core import projekt
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    clip = stil.neuer_clip("Eins.")
    audio.schreibe(clip.original, hart, rate)
    audio.schreibe(clip.audio, samples, rate)  # bearbeitet: Sprung nicht mehr erkennbar
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    a = seite(fenster, "Aufnahme")
    fenster.oeffne(fenster.seiten.index(a))
    a._gewaehlt(1)
    assert "Anfang von „Eins“" in a.meldung.text()


def test_doppelklick_geht_weiter(fenster, stil):
    fenster.oeffne(0)
    baum = seite(fenster, "Stimme").baum
    ast = baum.topLevelItem(0)
    baum.itemDoubleClicked.emit(ast, 0)  # klappt nur auf und zu
    assert fenster.stapel.currentIndex() == 0
    baum.itemDoubleClicked.emit(ast.child(0), 0)
    assert fenster.stapel.currentWidget() is seite(fenster, "Texte")
    assert fenster.zustand.stil == stil


def test_auswahl_ist_beim_naechsten_start_wieder_da(app, fenster, stil):
    from stimmstudio.core import einstellungen, projekt
    person = projekt.Person(stil.ordner.parent)
    zweiter = person.neuer_stil("Navigation")
    fenster.zustand.waehle(person, zweiter)
    fenster.oeffne(fenster.seiten.index(seite(fenster, "Texte")))
    fenster.close()
    neu = Fenster()
    neu.gehe_zum_letzten_schritt()
    assert neu.zustand.person == person and neu.zustand.stil == zweiter
    assert neu.stapel.currentWidget() is seite(neu, "Texte")
    baum = seite(neu, "Stimme").baum
    neu.oeffne(0)
    assert baum.currentItem().text(0) == "Navigation"
    raeume_weg(app, neu)
    einstellungen.setze("auswahl", ["joerg-weiss", "gibt-es-nicht"])  # inzwischen gelöscht
    neu = Fenster()
    assert neu.zustand.person == person and neu.zustand.stil is None
    raeume_weg(app, neu)


def test_doppelklick_beim_pruefen_oeffnet_die_aufnahme(fenster, stil, sprache):
    from stimmstudio.core import projekt
    clips = [stil.neuer_clip(t) for t in ("Eins.", "Zwei <b>.")]
    for clip in clips:
        audio.schreibe(clip.audio, *sprache)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p = seite(fenster, "Prüfen")
    p._eintrag(clips[1], "Test")
    p.liste.itemDoubleClicked.emit(p.liste.item(0))
    a = seite(fenster, "Aufnahme")
    assert fenster.stapel.currentWidget() is a and a.clip == clips[1]
    assert "&lt;b&gt;" in a.anzeige.text()


def test_pruefen_zaehlt_verdachtsfaelle_nicht_als_gut(app, fenster, stil, sprache):
    from stimmstudio.core import projekt
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    for ton_ in (samples, hart):
        audio.schreibe(stil.neuer_clip("Eins.").audio, ton_, rate)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p = seite(fenster, "Prüfen")
    fenster.oeffne(fenster.seiten.index(p))
    warte_auf(app, lambda: p.liste.count() == 1)
    assert p.meldung.text().startswith("1 von 2 Aufnahmen sind ohne Auffälligkeit. 1 bitte anhören.")


@pytest.mark.parametrize("kuerzel", ["en", "es", "fr", "it", "pt"])
def test_sprachwechsel_behaelt_stil_und_schritt(app, fenster, stil, kuerzel):
    from stimmstudio import sprache as oberflaeche
    from stimmstudio.core import einstellungen, projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    nummer = fenster.seiten.index(seite(fenster, "Prüfen"))
    fenster.oeffne(nummer)
    fenster._wechsle(kuerzel)
    neu = Fenster.offen
    try:
        assert neu is not fenster and neu.zustand.stil == stil
        assert neu.stapel.currentIndex() == nummer
        assert neu.weiter.text() == oberflaeche.t("Weiter") != "Weiter"
        assert einstellungen.lies("oberflaeche") == kuerzel
        for i in range(len(neu.seiten)):
            neu.oeffne(i)
            assert neu.stapel.currentIndex() == i
    finally:
        Fenster.offen = None
        raeume_weg(app, neu)


def test_grundmodelle_passen_zum_sprechstil(fenster):
    from stimmstudio.core import projekt
    person = projekt.neue_person("Ana", True)
    fenster.zustand.waehle(person, person.neuer_stil("Calma", "es_ES"))
    s = seite(fenster, "Grundmodelle")
    fenster.oeffne(fenster.seiten.index(s))
    sichtbar = [z.modell.sprache for z in s.zeilen if not z.isHidden()]
    assert sichtbar and set(sichtbar) == {"es_ES"}


@pytest.mark.parametrize("name", ["Mikrofon", "Aufnahme"])
def test_eigene_aufnahmetaste(app, fenster, stil, name):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from stimmstudio.core import einstellungen, projekt
    stil.setze_textplan(["Eins."])
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, name)
    gedrueckt = []
    s._umschalten = lambda: gedrueckt.append(1)
    s.taste._kuerzel.activated.disconnect()
    s.taste._kuerzel.activated.connect(lambda: s._umschalten())
    fenster.show()
    fenster.oeffne(fenster.seiten.index(s))
    QTest.qWait(50)  # Das Schließen des vorigen Testfensters wird verspätet gemeldet.
    fenster.activateWindow()
    assert QTest.qWaitForWindowActive(fenster)

    fenster.leiste.setFocus()  # wirkt auch, wenn gerade etwas anderes angeklickt war
    QTest.keyClick(fenster.leiste, Qt.Key.Key_Space)
    assert len(gedrueckt) == 1

    def waehle(taste, zusatz=Qt.KeyboardModifier.NoModifier):
        QTest.mouseClick(s.taste, Qt.MouseButton.LeftButton)
        QTest.keyClick(s.taste, taste, zusatz)

    waehle(Qt.Key.Key_Space)  # die bisherige Taste darf dabei nichts auslösen
    waehle(Qt.Key.Key_Escape)
    assert len(gedrueckt) == 1 and s.taste.text() == "Taste: Leertaste"
    for taste, zusatz, gemerkt in (
        (Qt.Key.Key_F9, Qt.KeyboardModifier.NoModifier, "F9"),
        (Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier, "Tab"),
        (Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier, "Enter"),
        (Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier, "Ctrl+R"),
    ):
        gedrueckt.clear()
        waehle(taste, zusatz)
        assert einstellungen.lies("aufnahmetaste") == gemerkt and not gedrueckt
        QTest.keyClick(s, taste, zusatz)
        assert len(gedrueckt) == 1, gemerkt
        QTest.keyClick(s, Qt.Key.Key_Space)
        assert len(gedrueckt) == 1, gemerkt
    andere = seite(fenster, "Aufnahme" if name == "Mikrofon" else "Mikrofon")
    fenster.oeffne(fenster.seiten.index(andere))
    assert andere.taste.name == "Ctrl+R"


def test_weiter_erst_wenn_der_text_bestaetigt_ist(app, fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import erkennung, projekt
    from stimmstudio.gui.seiten.aufnahme import Zuhoerer
    aktiv, gefragt, lauter = [], [], [1.1, 1.05, 1.0]  # keine Aufnahme gleicht der anderen
    monkeypatch.setattr(ton.Rekorder, "laeuft", property(lambda self: bool(aktiv)))
    monkeypatch.setattr(ton.Rekorder, "starte", lambda self: aktiv.append(1) or True)
    monkeypatch.setattr(ton.Rekorder, "stoppe", lambda self: aktiv.clear() or sprache[0] * lauter.pop())
    monkeypatch.setattr(erkennung, "aktiv", lambda: SimpleNamespace(id="test"))
    monkeypatch.setattr(Zuhoerer, "starte", lambda self, sprache: None)
    monkeypatch.setattr(Zuhoerer, "frage", lambda self, clip: gefragt.append(clip))

    def antworte(clip, gehoert):
        erkennung.merke(clip, clip.stand, gehoert, "test")
        a.zuhoerer.fertig.emit(clip)

    stil.setze_textplan(["Jetzt links abbiegen.", "Zwei.", "Drei."])
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    a = seite(fenster, "Aufnahme")
    fenster.oeffne(fenster.seiten.index(a))
    a.automatisch.setChecked(True)

    def nimm_auf():
        a._umschalten()
        a._umschalten()

    nimm_auf()
    clip = a.clip
    assert clip is not None and gefragt == [clip] and "geprüft" in a.meldung.text()
    assert not a.verstanden.isHidden() and "wird geprüft" in a.verstanden.text()
    a.zuhoerer.fertig.emit(clip)  # Antwort zu einer älteren Fassung
    assert a.clip == clip and a._wartet
    antworte(clip, "Jetzt rechts abbiegen.")
    assert a.clip == clip and "„links“" in a.meldung.text() and "Nächster Satz" in a.meldung.text()
    assert "&nbsp;rechts&nbsp;" in a.verstanden.text() and "&nbsp;Jetzt" not in a.verstanden.text()
    nimm_auf()  # dieselbe Aufnahme, neu gesprochen
    assert a.clip == clip and len(stil.clips()) == 1
    antworte(clip, "Jetzt links abbiegen.")
    assert a.clip is None and a.anzeige.text() == "Zwei." and "0001 ist gut" in a.meldung.text()
    assert a.verstanden.isHidden()

    nimm_auf()
    a.zuhoerer.gescheitert.emit()
    assert a.clip is not None and "selbst anhören" in a.meldung.text()
    assert a.verstanden.isHidden()


def test_pruefen_zeigt_vorlesefehler(app, fenster, stil, sprache):
    from stimmstudio.core import erkennung, projekt
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    for satz, ton_, gehoert in (
        ("Jetzt links abbiegen.", hart, "Jetzt rechts abbiegen."),
        ("Rechts halten.", samples, "Rechts halten."),
        ("Richtung Cuxhaven.", samples, "Richtung."),
    ):
        clip = stil.neuer_clip(satz)
        audio.schreibe(clip.audio, ton_, rate)
        erkennung.merke(clip, clip.stand, gehoert, "")
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p = seite(fenster, "Prüfen")
    fenster.oeffne(fenster.seiten.index(p))
    warte_auf(app, lambda: p.meldung.text() != "Prüfe …")
    zeilen = [p.liste.item(i).text() for i in range(p.liste.count())]
    assert [z[:4] for z in zeilen] == ["0001", "0003"]  # je Aufnahme nur eine Zeile
    assert "abgeschnitten" in zeilen[0] and "Jetzt rechts abbiegen." in zeilen[0]
    assert p.meldung.text().startswith("1 von 3 Aufnahmen sind ohne Auffälligkeit. 2 bitte")


def test_pruefen_startet_nur_einmal_von_selbst(app, fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import projekt
    laeufe = []
    echt = training.pruefe_daten
    monkeypatch.setattr(training, "pruefe_daten", lambda s, *w: laeufe.append(s) or echt(s, *w))
    audio.schreibe(stil.neuer_clip("Eins.").audio, *sprache)
    person = projekt.Person(stil.ordner.parent)
    fenster.zustand.waehle(person, stil)
    p = seite(fenster, "Prüfen")
    nummer = fenster.seiten.index(p)

    def fertig(anzahl):
        warte_auf(app, lambda: len(laeufe) == anzahl and p.neu.isEnabled())

    fenster.oeffne(nummer)
    fertig(1)
    fenster.oeffne(0)
    fenster.oeffne(nummer)
    assert len(laeufe) == 1 and p.meldung.text().startswith("1 von 1") and not p.stand.text()
    audio.schreibe(stil.neuer_clip("Zwei.").audio, *sprache)
    fenster.oeffne(0)
    fenster.oeffne(nummer)
    assert len(laeufe) == 1 and "etwas geändert" in p.stand.text()
    p.neu.click()
    fertig(2)
    assert p.meldung.text().startswith("2 von 2") and not p.stand.text()
    fenster.zustand.waehle(person, person.neuer_stil("Anders", "de_DE"))  # anderer Stil: neu prüfen
    fenster.oeffne(nummer)
    fertig(3)


def test_auffaellige_nacheinander_verbessern(app, fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import projekt
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    neu, aktiv = [], []
    monkeypatch.setattr(ton.Rekorder, "laeuft", property(lambda self: bool(aktiv)))
    monkeypatch.setattr(ton.Rekorder, "starte", lambda self: aktiv.append(1) or True)
    monkeypatch.setattr(ton.Rekorder, "stoppe", lambda self: aktiv.clear() or neu.pop(0))
    for satz, ton_ in (("Eins.", hart), ("Zwei.", samples), ("Drei.", hart), ("Vier.", hart)):
        clip = stil.neuer_clip(satz)
        audio.schreibe(clip.original, ton_, rate)
        audio.schreibe(clip.audio, ton_, rate)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p, a = seite(fenster, "Prüfen"), seite(fenster, "Aufnahme")
    a.automatisch.setChecked(True)
    fenster.oeffne(fenster.seiten.index(p))
    warte_auf(app, lambda: p.liste.count() == 3 and p.neu.isEnabled())

    p.liste.itemDoubleClicked.emit(p.liste.item(1))  # in der Mitte anfangen
    assert a.clip.nummer == "0003" and a.naechster.text() == "Nächste auffällige (2)"
    neu += [hart, samples]
    a._umschalten()
    a._umschalten()
    assert a.clip.nummer == "0003"  # noch abgeschnitten: hierbleiben
    a._umschalten()
    a._umschalten()
    assert a.clip.nummer == "0004" and "abgeschnitten" in a.meldung.text()
    a.naechster.click()  # so lassen und weiter
    assert a.clip.nummer == "0001" and a.naechster.text() == "Zurück zu „Prüfen“"
    neu += [samples]
    a._umschalten()
    a._umschalten()
    assert fenster.stapel.currentWidget() is p
    assert [p.liste.item(i).text()[:4] for i in range(p.liste.count())] == ["0004"]
    assert p.meldung.text().startswith("3 von 4") and not p.stand.text()

    fenster.oeffne(fenster.seiten.index(a))  # über die Leiste: wieder normal aufnehmen
    assert a.auffaellige is None and a.clip is None and a.naechster.text() == "Nächster Satz"


def test_umgebung_laden_und_einfuegen(app, fenster, stil, monkeypatch):
    from stimmstudio import pfade
    from stimmstudio.core import karte, projekt
    from stimmstudio.gui.umgebung import UmgebungDialog
    daten = {art: [] for art in karte.HOECHSTENS} | {
        "gegend": "Musterstadt", "umkreis": 20, "strassen": ["Hoher Weg"], "orte": ["Kleindorf"]}

    orte = [{"name": n, "gegend": n, "lat": 50.0, "lon": 8.0 + i} for i, n in enumerate(("Musterstadt", "Musterdorf"))]
    geladen = []

    def finde(adresse):
        if adresse != "Musterstadt":
            raise ValueError("unbekannt")
        return orte

    def lade(ort, umkreis):
        geladen.append(ort["name"])
        projekt.schreibe_json(pfade.KARTE, daten | {"umkreis": umkreis})

    def bediene(dialog):
        dialog.adresse.setText("Falsch")
        dialog.suchen.click()
        warte_auf(app, lambda: dialog.arbeit is None)
        assert dialog.meldung.text() == "unbekannt" and dialog.suchen.isEnabled()
        dialog.adresse.setText("Musterstadt")
        dialog.umkreis.setValue(20)
        dialog.zeigen.click()
        warte_auf(app, lambda: dialog.arbeit is None)
        assert "Mehrere Stellen" in dialog.meldung.text() and dialog.karte.ort == orte[0] and not geladen
        dialog.hilfe.linkActivated.emit("osm")
        assert seiten == ["https://www.openstreetmap.org/search?query=Musterstadt"]
        dialog.treffer.setCurrentIndex(1)
        assert dialog.karte.ort == orte[1] and dialog.karte.umkreis == 20
        dialog.suchen.click()
        warte_auf(app, lambda: dialog.arbeit is None)
        assert geladen == ["Musterdorf"] and "Musterstadt, 20 km. Straßen: 1" in dialog.meldung.text()
        dialog.accept()

    monkeypatch.setattr(karte, "finde", finde)
    seiten = []
    monkeypatch.setattr("stimmstudio.gui.umgebung.QDesktopServices.openUrl", lambda u: seiten.append(u.toString()))
    monkeypatch.setattr(karte, "lade", lade)
    monkeypatch.setattr(UmgebungDialog, "exec", bediene)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    s.thema.setCurrentIndex(s.thema.findData("umgebung"))
    s._vorschlagen()  # ohne Daten öffnet sich zuerst das Fenster
    assert "Hohen Weg" in s.feld.toPlainText() and "Kleindorf" in s.feld.toPlainText()


@pytest.mark.parametrize("kuerzel", ["de", "fr", "es"])
def test_karte_verdeckt_keinen_text(app, kuerzel):
    from PySide6.QtWidgets import QLabel
    from stimmstudio import sprache as oberflaeche
    from stimmstudio.gui.umgebung import UmgebungDialog
    oberflaeche.setze(kuerzel)
    d = UmgebungDialog(None)
    d.show()
    d._gefunden([{"name": str(i), "gegend": "", "lat": 50.0, "lon": 8.0} for i in range(2)])
    app.processEvents()
    for label in d.findChildren(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly):
        assert not label.geometry().intersects(d.karte.geometry()), label.text()
        assert label.height() >= label.heightForWidth(label.width()), label.text()
    d.close()


def test_kartenbild_laedt_jede_kachel_nur_einmal(app, monkeypatch):
    from PySide6.QtCore import QBuffer
    from PySide6.QtGui import QColor, QPixmap
    from stimmstudio.core import karte
    from stimmstudio.gui.kartenbild import Kartenbild
    bild, puffer, geholt = QPixmap(256, 256), QBuffer(), []
    bild.fill(QColor("#00ff00"))
    bild.save(puffer, "PNG")
    monkeypatch.setattr(karte, "kachel", lambda *k: geholt.append(k) or bytes(puffer.data().data()))
    k = Kartenbild()
    k._warte.setInterval(0)
    k.resize(600, 240)
    k.zeige({"lat": 48.137, "lon": 11.575}, 25)
    warte_auf(app, lambda: geholt and k.arbeit is None)
    farbe = k.grab().toImage().pixelColor(580, 20)
    assert farbe.green() > 200 and farbe.red() < 60  # Karte bis in die Ecke
    weit = k.zoom
    k.plus.click()
    warte_auf(app, lambda: k.zoom == weit + 1 and any(z == weit + 1 for z, *_ in geholt) and k.arbeit is None)
    k.minus.click()
    app.processEvents()
    assert len(geholt) == len(set(geholt)) <= 24 and not k.minus.isEnabled()

    def kaputt(*_):
        raise OSError
    monkeypatch.setattr(karte, "kachel", kaputt)
    k.zeige({"lat": -33.9, "lon": 18.4}, 25)
    warte_auf(app, lambda: k._fehler and k.arbeit is None)
    k.grab()
    k._beende()


def test_auch_qt_fenster_sind_dunkel_und_uebersetzt(app):
    from PySide6.QtGui import QPalette
    from PySide6.QtWidgets import QDialogButtonBox
    from stimmstudio import sprache as oberflaeche
    from stimmstudio.gui import fenster as f
    p = f.farben()
    for grund, schrift in ((QPalette.ColorRole.Window, QPalette.ColorRole.WindowText),
                           (QPalette.ColorRole.Base, QPalette.ColorRole.Text),
                           (QPalette.ColorRole.Button, QPalette.ColorRole.ButtonText)):
        assert p.color(schrift).lightness() - p.color(grund).lightness() > 120
    for kuerzel, erwartet in (("de", "Abbrechen"), ("fr", "Annuler"), ("en", "Cancel")):
        oberflaeche.setze(kuerzel)
        f.uebersetze_qt(app)
        kasten = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        assert kasten.buttons()[0].text().replace("&", "") == erwartet


def test_texte_zeigen_nur_die_gewaehlte_kategorie(fenster, stil, sprache):
    from stimmstudio.core import projekt, texte
    navi = texte.vorschlaege("navigation")[:2]
    stil.setze_textplan(navi)
    audio.schreibe(stil.neuer_clip(navi[0]).audio, *sprache)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    assert s.feld.toPlainText().splitlines() == navi and "davon 1 aufgenommen" in s.meldung.text()
    s.thema.setCurrentIndex(s.thema.findData("allgemein"))
    assert s.feld.toPlainText() == ""
    s.anzahl.setValue(5)
    s.einfuegen.click()
    s.einfuegen.click()
    assert len(set(s._zeilen())) == 10 and s.thema.currentText() == "Allgemein (10)"
    s.thema.setCurrentIndex(s.thema.findData("navigation"))
    assert s._zeilen() == navi
    fenster.oeffne(0)
    assert len(stil.textplan()) == 12 and len(stil.offene_texte()) == 11
    fenster.oeffne(fenster.seiten.index(s))
    assert len(s.teile["allgemein"]) == 10


def test_bunt_gemischt_verteilt_auf_die_kategorien(fenster, stil):
    from stimmstudio.core import projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    assert s.thema.currentData() == "alle" and s.feld.isReadOnly()
    s.anzahl.setValue(30)
    s.einfuegen.click()
    assert len(s._zeilen()) == 30 and s.thema.currentText() == "Alle gemischt (30)"
    assert sum(bool(zeilen) for zeilen in s.teile.values()) >= 4
    s.thema.setCurrentIndex(s.thema.findData("dialog"))
    assert not s.feld.isReadOnly() and 0 < len(s._zeilen()) < 30


def test_vorschau_zeigt_was_dazukommt(app, fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import projekt, texte
    navi = texte.vorschlaege("navigation")
    stil.setze_textplan(navi[:2])
    audio.schreibe(stil.neuer_clip(navi[0]).audio, *sprache)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    s.thema.setCurrentIndex(s.thema.findData("navigation"))
    s.anzahl.setValue(5)
    assert len(s.feld.extraSelections()) == 1  # aufgenommen: grün
    gesehen = []

    def bediene(d):
        assert d.da.toPlainText().splitlines() == navi[:2]
        erste = d.auswahl()["navigation"]
        assert len(erste) == 5 and not set(erste) & set(navi[:2])
        d.andere.click()
        zweite = d.auswahl()["navigation"]
        assert len(zweite) == 5 and not set(zweite) & set(erste)
        d.neu.item(0).setCheckState(Qt.CheckState.Unchecked)
        assert d.dazu.text() == "4 Sätze hinzufügen"
        gesehen.append(zweite[1:])
        return d.DialogCode.Accepted if len(gesehen) > 1 else d.DialogCode.Rejected

    monkeypatch.setattr(VorschauDialog, "exec", bediene)
    s.einfuegen.click()
    assert s._zeilen() == navi[:2]  # Abbrechen ändert nichts.
    s.einfuegen.click()
    assert s._zeilen() == navi[:2] + gesehen[1] and s.meldung.text().startswith("4 Sätze hinzugefügt")
    assert len(s.feld.extraSelections()) == 5


def test_satzlaenge_waehlen(fenster, stil):
    from stimmstudio.core import projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    s.thema.setCurrentIndex(s.thema.findData("allgemein"))
    s.laenge.setCurrentIndex(s.laenge.findData("lang"))
    s.anzahl.setValue(500)
    s.einfuegen.click()
    assert s._zeilen() and all(len(z.split()) >= 12 for z in s._zeilen())
    s.einfuegen.click()
    assert "keine weiteren Vorschläge" in s.meldung.text()


def test_ziele_eintragen(fenster, stil, monkeypatch):
    from stimmstudio.core import projekt
    from stimmstudio.gui.umgebung import UmgebungDialog
    monkeypatch.setattr(UmgebungDialog, "exec", lambda d: (d.ziele.setPlainText("Arbeit\nOma"), d.accept()))
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    s.thema.setCurrentIndex(s.thema.findData("ziele"))
    s.einfuegen.click()
    assert s.thema.currentData() == "ziele" and "Neues Ziel: Oma." in s._zeilen()


def test_laute_pruefen_fuegt_saetze_ein(app, fenster, stil, monkeypatch, vorschau):
    from stimmstudio.core import laute, projekt
    ergebnisse = [laute.Ergebnis({"ʏ": 1}, {"ʏ": "fünf"}, {"dialog": ["Fünf Hütten."]}, 40),
                  laute.Ergebnis({}, {}, {}, 40)]
    monkeypatch.setattr(laute, "pruefe", lambda *_: ergebnisse.pop(0))
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.show()
    fenster.oeffne(fenster.seiten.index(s))
    s.lautknopf.click()
    warte_auf(app, lambda: s.arbeit is None)
    assert "fünf: 1" in vorschau[0] and s.teile["dialog"] == ["Fünf Hütten."]
    s.lautknopf.click()
    warte_auf(app, lambda: s.arbeit is None)
    assert "Alle 40 Laute" in s.meldung.text() and len(vorschau) == 1


def test_aufraeumen_fragt_vorher(fenster, stil, monkeypatch):
    from stimmstudio.core import projekt
    antwort = [QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes]
    monkeypatch.setattr(QMessageBox, "question", lambda *a: antwort.pop(0))
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Texte")
    fenster.oeffne(fenster.seiten.index(s))
    s.thema.setCurrentIndex(s.thema.findData("eigene"))
    s.feld.setPlainText("Eins zwei.\neins, zwei!")
    s._raeume_auf()
    assert len(stil.textplan()) == 2
    s._raeume_auf()
    assert s._zeilen() == ["Eins zwei."] and stil.textplan() == ["Eins zwei."]
    s._raeume_auf()
    assert "Nichts aufzuräumen" in s.meldung.text()


def test_leiste_zeigt_geprueft_und_uebersprungen(app, fenster, stil, sprache, monkeypatch):
    from stimmstudio.core import erkennung, projekt
    from stimmstudio.gui.leiste import AUFFAELLIG, BEKANNT, NEU, OFFEN
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    for satz, ton_ in (("Eins.", samples), ("Zwei.", hart), ("Drei.", samples)):
        audio.schreibe(stil.neuer_clip(satz).audio, ton_, rate)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p = seite(fenster, "Prüfen")

    def fertig():
        warte_auf(app, lambda: p.geprueft and p.neu.isEnabled())

    fenster.oeffne(fenster.seiten.index(p))
    assert p.leiste.stand == [OFFEN] * 3
    fertig()
    assert p.leiste.stand == [NEU, AUFFAELLIG, NEU]
    p.neu.click()
    warte_auf(app, lambda: p.leiste.stand == [BEKANNT, AUFFAELLIG, BEKANNT] and p.neu.isEnabled())
    assert "2 schon früher geprüft" in p.leiste._legende.text()

    clips = stil.clips()
    erkennung.merke(clips[1], clips[1].stand, "Zwei.", "test")
    monkeypatch.setattr(erkennung, "aktiv", lambda: SimpleNamespace(id="test"))
    monkeypatch.setattr(p.befehl, "cli", lambda *_: None)
    p._hoere_ab()
    assert p.leiste.stand == [OFFEN, BEKANNT, OFFEN]
    p._fortschritt("Abhören 0001 50 %")
    assert p.leiste.stand == [NEU, BEKANNT, OFFEN] and p.stand.text().endswith("50 %")
    p._fortschritt("Abhören 0003 100 %")
    for clip in (clips[0], clips[2]):
        erkennung.merke(clip, clip.stand, clip.text, "test")
    p._abgehoert(True)
    warte_auf(app, lambda: p.leiste.stand == [NEU, AUFFAELLIG, NEU] and p.neu.isEnabled())


def test_leiste_zeigt_was_noch_zu_sprechen_ist(app, fenster, stil, sprache):
    from stimmstudio.core import projekt
    from stimmstudio.gui.leiste import FEHLT, NEU, OFFEN
    audio.schreibe(stil.neuer_clip("Eins.").audio, *sprache)
    stil.setze_textplan(["Eins.", "Zwei.", "Drei."])
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    p = seite(fenster, "Prüfen")
    fenster.oeffne(fenster.seiten.index(p))
    assert p.leiste.stand == [OFFEN, FEHLT, FEHLT]
    warte_auf(app, lambda: p.geprueft and p.neu.isEnabled())
    assert p.leiste.stand == [NEU, FEHLT, FEHLT]
    assert p.leiste._felder.texte == ["0001  Eins.", "Zwei.", "Drei."]
    assert "2 noch zu sprechen" in p.leiste._legende.text()
    stil.setze_textplan(["Eins.", "Zwei.", "Drei.", "Vier."])  # ohne neue Prüfung
    p.zeige()
    assert p.leiste.stand == [NEU, FEHLT, FEHLT, FEHLT]


def test_rauschen_tabelle(app, fenster, stil, sprache, monkeypatch):
    import numpy as np
    from stimmstudio.core import projekt
    from stimmstudio.gui.rauschen import RauschDialog
    samples, rate = sprache
    laut = samples + np.random.default_rng(1).normal(0, 0.01, len(samples)).astype(np.float32)
    for satz, ton_ in (("Eins.", samples), ("Zwei.", laut), ("Drei.", laut)):
        audio.schreibe(stil.neuer_clip(satz).audio, ton_, rate)
    eins, zwei, drei = stil.clips()
    gespielt = []
    monkeypatch.setattr(ton.Spieler, "spiele", lambda self, pfad: gespielt.append((pfad, pfad.read_bytes())))
    d = RauschDialog(fenster, stil)
    d.show()
    d.reject()  # Während der Messung bleibt es offen.
    assert d.isVisible()
    warte_auf(app, lambda: d.arbeit is None)
    assert d.tabelle.rowCount() == 3 and d.alle.text().endswith("(2)") and not d.mit.isEnabled()
    zeile = next(i for i, m in enumerate(d.messungen) if m.clip == zwei)
    d.tabelle.selectRow(zeile)
    vorher = zwei.audio.read_bytes()
    d.ohne.click()
    d.mit.click()
    assert gespielt[0] == (zwei.audio, vorher) and gespielt[1][1] != vorher
    assert zwei.audio.read_bytes() == vorher and not d.geaendert  # Probehören ändert nichts.
    d.alle.click()
    warte_auf(app, lambda: d.arbeit is None)
    assert zwei.ungefiltert.exists() and drei.ungefiltert.exists() and not eins.ungefiltert.exists()
    assert not d.alle.isEnabled() and d.zurueck.isEnabled() and not d.senken.isEnabled()
    assert [m.clip for m in d._auswahl()] == [zwei]
    d.zurueck.click()
    warte_auf(app, lambda: d.arbeit is None)
    assert zwei.audio.read_bytes() == vorher and drei.ungefiltert.exists() and d.geaendert
    d.accept()

    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    a = seite(fenster, "Aufnahme")
    fenster.oeffne(fenster.seiten.index(a))
    a._oeffne(drei, drei.text)
    a.welle._auswahl = (0.1, 0.9)
    a._schneide()  # Beide Fassungen bleiben gleich lang.
    assert audio.bewerte_datei(drei.audio).dauer == audio.bewerte_datei(drei.ungefiltert).dauer
    audio.schreibe(drei.original, samples, rate)
    a._zuruecksetzen()
    assert not drei.ungefiltert.exists()
    a._senke_rauschen()
    assert drei.ungefiltert.exists()


def test_hilfe_erklaert_jede_seite(app, fenster, stil):
    from stimmstudio.core import projekt
    from stimmstudio.gui.hilfe import HILFE
    assert set(HILFE) == {s.kurz for s in fenster.seiten}
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    fenster.show()
    fenster.oeffne(fenster.seiten.index(seite(fenster, "Training")))
    seite(fenster, "Training").hilfe.emit()
    assert fenster.hilfe.isVisible() and not fenster.hilfe.isModal()
    assert "alle deine Aufnahmen einmal" in fenster.hilfe.inhalt.toPlainText().replace("\n", " ")
    fenster.oeffne(fenster.seiten.index(seite(fenster, "Texte")))  # wechselt mit
    assert "Laute prüfen" in fenster.hilfe.inhalt.toPlainText()
    fenster.close()
    assert not fenster.hilfe.isVisible()


def test_verlauf_der_grafikkarte(app, fenster, stil, monkeypatch):
    from stimmstudio.core import grafik, projekt
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Training")
    fenster.show()
    fenster.oeffne(fenster.seiten.index(s))
    warte_auf(app, lambda: s.messung is None)
    assert not s.karte.isVisible()  # ohne NVIDIA-Karte kein leeres Schaubild
    monkeypatch.setattr(grafik, "miss", lambda pid=None: grafik.Messung(90, 9.0, 11.0, 7.5 if pid else None))
    monkeypatch.setattr(training, "status", lambda _: training.Status(laeuft=True, epoche=3, epochen=10))
    projekt.schreibe_json(stil.training / "lauf.json", {"pid": 1, "batch": 20, "gestartet": 0, "epochen": 10})
    for _ in range(2):
        s._miss()
        warte_auf(app, lambda: s.messung is None)
    assert s.karte.isVisible() and [w for _, w in s.speicher.werte] == [9.0, 9.0]
    assert s.batches.werte == {20: 7.5} == grafik.batchwerte(stil)
    assert "Batch 20 belegt 7,5 GB, andere Programme 1,5 GB. Frei: 2,0 GB" in s.kartentext.text()
    s.speicher.werte[0] = (s.speicher.werte[0][0] - 60, 5.0)
    assert len(s.speicher._strecken()) == 2  # Eine Pause wird nicht als Linie überbrückt.
    fenster.oeffne(0)
    assert not s.messtakt.isActive()
    fenster.oeffne(fenster.seiten.index(s))
    assert (s.batch.value(), s.epochen.value()) == (20, 10) and not s.batch.isEnabled()


def test_eigenes_modell_weiter_trainieren(fenster, stil, monkeypatch):
    from stimmstudio.core import projekt
    gestartet, fragen = [], []
    monkeypatch.setattr(training, "starte", lambda *a: gestartet.append(a[1:]))
    monkeypatch.setattr(QMessageBox, "question", lambda *a: fragen.append(a[2]) or QMessageBox.StandardButton.No)
    fenster.zustand.waehle(projekt.Person(stil.ordner.parent), stil)
    s = seite(fenster, "Training")
    fenster.oeffne(fenster.seiten.index(s))
    assert s.modell.findData(training.EIGENES) < 0
    stand = stil.training / "lightning_logs/version_0/checkpoints/last.ckpt"
    stand.parent.mkdir(parents=True)
    stand.write_bytes(b"x")
    projekt.schreibe_json(stil.training / "lauf.json", {"pid": 0, "gestartet": 0, "epochen": 10})
    (stil.training / "training.log").write_text("Epoch 9\n`max_epochs=10` reached")
    s._stand()  # das Training endet, während die Seite offen ist
    assert s.modell.currentData() == training.EIGENES and s.neu.isEnabled() and not s.fortsetzen.isEnabled()
    assert "weiter lernen" in s.meldung.text()
    s.epochen.setValue(500)
    s.neu.click()
    assert gestartet == [(training.EIGENES, 500, 16, False)] and not fragen
    s.modell.setCurrentIndex(1)  # Die eigene Wahl bleibt danach stehen.
    s._stand()
    s.zeige()
    assert s.modell.currentData() != training.EIGENES
