import hashlib
import http.server
import os
import sys
import threading
import time
import zipfile

import numpy as np
import pytest

from stimmstudio import pfade
from stimmstudio import sprache as oberflaeche
from stimmstudio.core import (
    audio, einstellungen, erkennung, grafik, karte, ortssaetze, export, grundmodelle, laute, markierung, modelle, projekt, rauschen, sicherung, speicher, texte, training, verwaltung,
)


def test_ordnerbaum(daten, stil):
    clip = stil.neuer_clip("  Hallo   Welt. ")
    assert clip.ordner == daten / "joerg-weiss/ruhig/trainingsdaten/0001"
    assert clip.text == "Hallo Welt."
    assert stil.neuer_clip("Zwei").nummer == "0002"
    assert stil.modellname == "de_DE-joerg_weiss_ruhig-medium"
    assert projekt.personen()[0].stile() == [stil]


def test_person_nur_mit_zustimmung_und_einmal():
    with pytest.raises(ValueError, match="Einverständnis"):
        projekt.neue_person("Anna", False)
    projekt.neue_person("Anna", True)
    with pytest.raises(ValueError, match="schon"):
        projekt.neue_person("anna", True)


def test_umbenennen_laesst_daten_und_ordner_in_ruhe(stil):
    person = projekt.personen()[0]
    clip = stil.neuer_clip("Hallo.")
    handy = stil.export / "android" / "joerg-weiss-ruhig_epoche-10_2027-01-01_22-01.onnx"
    handy.parent.mkdir()
    handy.write_text("modell")
    verwaltung.benenne_um(person, " Anna  Groß ")
    verwaltung.benenne_um(stil, "Navigation")
    assert (person.name, stil.name, stil.sprache) == ("Anna Groß", "Navigation", "de_DE")
    assert projekt.lies_json(person.ordner / "person.json")["einverstanden_am"]
    assert clip.text == "Hallo." and projekt.personen() == [person] and person.stile() == [stil]
    assert export.android_datei(stil).name == "anna-gross-navigation_epoche-10_2027-01-01_22-01.onnx"
    assert projekt.finde_stil("Anna Groß", "navigation") == projekt.finde_stil("joerg-weiss", "ruhig") == stil
    # Der alte Name ist wieder frei und landet in einem eigenen Ordner.
    neu = projekt.neue_person("Jörg Weiß", True)
    assert neu.ordner.name == "joerg-weiss-2"
    for name in ("anna gross", ""):
        with pytest.raises(ValueError):
            verwaltung.benenne_um(neu, name)
    assert neu.name == "Jörg Weiß"


def test_loeschen_und_zurueckholen(stil, monkeypatch):
    person, clip = projekt.personen()[0], stil.neuer_clip("Hallo.")
    with monkeypatch.context() as m:
        m.setattr(training, "status", lambda s: training.Status(laeuft=True))
        with pytest.raises(RuntimeError, match="Training"):
            verwaltung.loesche(person)
    assert clip.text == "Hallo."
    erst = verwaltung.loesche(stil)
    assert person.stile() == []
    dann = verwaltung.loesche(person)
    assert projekt.personen() == []
    with pytest.raises(OSError):
        verwaltung.hole_zurueck(erst)  # die Person fehlt noch
    neu = projekt.neue_person("Jörg Weiß", True)
    zurueck = verwaltung.hole_zurueck(dann)
    assert zurueck.ordner.name == "joerg-weiss-2" and neu.stile() == []
    verwaltung.benenne_um(neu, "Anna")


@pytest.mark.parametrize("name", ["", "../..", "   "])
def test_ungueltige_namen(name):
    with pytest.raises(ValueError):
        projekt.neue_person(name, True)


def test_textplan_zeigt_nur_offene(stil, sprache):
    stil.setze_textplan(["Eins.", "Zwei.", "Eins."])
    clip = stil.neuer_clip("Eins.")
    assert stil.offene_texte() == ["Eins.", "Zwei."]
    audio.schreibe(clip.audio, *sprache)
    assert stil.offene_texte() == ["Zwei."]


def test_bewertung(sprache):
    samples, rate = sprache
    assert audio.bewerte(samples, rate).gut
    assert "Übersteuert" in audio.bewerte(np.clip(samples * 9, -1, 1), rate).probleme[0]
    assert "leise" in audio.bewerte(samples * 0.03, rate).probleme[0]
    assert "nichts zu hören" in audio.bewerte(np.zeros(rate * 2, np.float32), rate).probleme[0]
    laut = samples + np.random.default_rng(1).normal(0, 0.05, len(samples)).astype(np.float32)
    assert "Hintergrund" in audio.bewerte(laut, rate).probleme[0]


def test_bearbeiten(sprache):
    samples, rate = sprache
    assert len(audio.kuerze_stille(samples, rate)) / rate == pytest.approx(2.3, abs=0.06)
    assert np.abs(audio.normalisiere(samples)).max() == pytest.approx(10 ** (-3 / 20), abs=1e-3)
    assert len(audio.schneide(samples, rate, 1, 2)) == rate
    laut = samples + np.random.default_rng(1).normal(0, 0.01, len(samples)).astype(np.float32)
    sauber = audio.entrausche(laut, rate)
    assert len(sauber) == len(laut)
    assert audio.bewerte(sauber, rate).rauschen_db < audio.bewerte(laut, rate).rauschen_db - 3


def test_rauschen_senken_und_zuruecknehmen(stil, sprache):
    samples, rate = sprache
    zufall = np.random.default_rng(1)
    laut = samples + zufall.normal(0, 0.01, len(samples)).astype(np.float32)
    for satz, ton in (("Leise.", samples), ("Laut.", laut)):
        audio.schreibe(stil.neuer_clip(satz).audio, ton, rate)
    leise, clip = stil.clips()
    erkennung.merke(clip, clip.stand, "Laut.", "test")
    vorher = clip.audio.read_bytes()
    a, b = rauschen.miss_alle(stil)
    assert (a.clip, a.urteil) == (clip, rauschen.NOETIG) and a.mit > a.ohne + 3
    assert (b.clip, b.urteil, b.mit) == (leise, rauschen.LEISE, None)
    assert clip.audio.read_bytes() == vorher  # Messen ändert nichts.

    rauschen.senke(clip)
    nachher = rauschen.miss(clip)
    assert nachher.urteil == rauschen.GESENKT and nachher.mit == pytest.approx(a.mit, abs=0.5)
    assert nachher.ohne == a.ohne and clip.ungefiltert.read_bytes() == vorher
    assert erkennung.gehoert(clip) == "Laut."  # Die Worte sind gleich geblieben.
    rauschen.senke(clip)  # Auch zweimal gefiltert bleibt die erste Fassung erhalten.
    rauschen.nimm_zurueck(clip)
    assert clip.audio.read_bytes() == vorher and not clip.ungefiltert.exists()
    assert erkennung.gehoert(clip) == "Laut."


def test_filter_nur_wo_er_hilft(stil, sprache, monkeypatch):
    samples, rate = sprache
    audio.schreibe(stil.neuer_clip("Eins.").audio, samples + 0.01, rate)
    monkeypatch.setattr(audio, "entrausche", lambda s, r: s)
    assert rauschen.miss(stil.clips()[0]).urteil == rauschen.HILFT_KAUM


def test_vorschlaege_sind_sprechbar():
    for thema in set(texte.THEMEN) - {"umgebung", "ziele", "eigene"}:
        zeilen = texte.vorschlaege(thema)
        assert len(zeilen) == len(set(zeilen)) > 200
        assert not [z for z in zeilen if any(c.isdigit() for c in z) or "|" in z]


def test_cache_wechselt_wenn_sich_der_ton_aendert(stil, sprache):
    samples, rate = sprache
    clip = stil.neuer_clip('Er sagte: "Hallo".')
    audio.schreibe(clip.audio, samples, rate)
    liste, erster = training.schreibe_metadaten(stil)
    assert training.schreibe_metadaten(stil)[1] == erster
    audio.schreibe(clip.audio, samples * 0.5, rate)
    _, zweiter = training.schreibe_metadaten(stil)
    assert zweiter != erster and not erster.exists()
    import csv
    assert list(csv.reader(liste.open(encoding="utf-8"), delimiter="|")) == [
        ["0001/audio.wav", 'Er sagte: "Hallo".']]


def test_status_liest_fortschritt(stil):
    projekt.schreibe_json(stil.training / "lauf.json", {"pid": 0, "gestartet": 0, "epochen": 20})
    log = stil.training / "training.log"
    log.write_text("Epoch 3:  50%\rEpoch 4:   0%")
    s = training.status(stil)
    assert (s.laeuft, s.fertig, s.epoche) == (False, False, 4)
    log.write_text("Epoch 19: 100%\n`Trainer.fit` stopped: `max_epochs=20` reached.")
    assert training.status(stil).fertig
    log.write_text("Traceback\ntorch.OutOfMemoryError: CUDA out of memory.")
    assert "Grafikspeicher" in training.status(stil).fehler
    lauf = projekt.lies_json(stil.training / "lauf.json")
    projekt.schreibe_json(stil.training / "lauf.json", lauf | {"angehalten": True})
    assert training.status(stil).fehler == ""


def test_tokens_nur_einzelzeichen():
    config = {"phoneme_id_map": {"a": [14], "aɪ": [200], "\n": [5], " ": [3]}}
    assert export.tokens(config) == ["a 14", "  3"]
    with pytest.raises(ValueError):
        export.tokens(config | {"vowel_clusters": [["a", "ɪ"]]})


def test_katalog_hat_modelle_fuer_jede_sprache():
    modelle = grundmodelle.katalog()
    assert len({m.id for m in modelle}) == len(modelle) >= 2
    assert {m.sprache for m in modelle} == set(projekt.SPRACHEN)
    assert all(len(m.sha256) == 64 and m.lizenz for m in modelle)
    assert all(len(m.probe["sha256"]) == 64 for m in modelle if m.probe)


@pytest.fixture
def modell(tmp_path, monkeypatch):
    inhalt = bytes(range(256)) * 12000

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            bereich = self.headers.get("Range")
            ab = int(bereich[6:-1]) if bereich else 0
            self.send_response(206 if bereich else 200)
            self.end_headers()
            self.wfile.write(inhalt[ab:])

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(pfade, "GRUNDMODELLE", tmp_path)
    yield grundmodelle.Grundmodell(
        "test", "Test", "", "de_DE", "", f"http://127.0.0.1:{server.server_port}/", len(inhalt),
        hashlib.sha256(inhalt).hexdigest())
    server.shutdown()
    server.server_close()


def test_download_anhalten_und_fortsetzen(modell):
    with pytest.raises(grundmodelle.Abgebrochen):
        grundmodelle.lade(modell, abbruch=lambda: True)
    assert 0 < modell.teil.stat().st_size < modell.bytes
    grundmodelle.lade(modell)
    assert modell.vorhanden and not modell.teil.exists()


def test_download_verwirft_falsche_pruefsumme(modell):
    import dataclasses
    falsch = dataclasses.replace(modell, sha256="0" * 64)
    with pytest.raises(RuntimeError, match="Prüfsumme"):
        grundmodelle.lade(falsch)
    assert not falsch.vorhanden and not falsch.teil.exists()


def test_abgeschnittene_woerter(sprache):
    samples, rate = sprache
    assert audio.bewerte(samples, rate).warnungen == []
    hart = samples.copy()
    hart[: rate // 2] = 0  # das Headset öffnet erst mitten im Wort
    assert [("anfang" in w, "ende" in w) for w in audio.bewerte(hart, rate).warnungen] == [(True, False)]
    zu_frueh_gestoppt = samples[: rate * 2]
    assert "Wortende" in audio.bewerte(zu_frueh_gestoppt, rate).warnungen[0]


@pytest.mark.parametrize("soll, ist, gut", [
    ("In dreihundert Metern rechts abbiegen.", "In 300 m rechts abbiegen", True),
    ("Fahren Sie auf die Mozartstraße.", "Fahren Sie auf die Mozartstrasse.", True),
    ("In dreihundert Metern rechts abbiegen.", "In 300 Metern links einordnen.", False),
])
def test_vorlesefehler(soll, ist, gut):
    assert (erkennung.aehnlichkeit(soll, ist) >= erkennung.AEHNLICH_AB) == gut


def test_zahlwoerter():
    assert [erkennung.zahlwort(n, "de_DE") for n in (0, 17, 21, 101, 2300)] == [
        "null", "siebzehn", "einundzwanzig", "einhunderteins", "zweitausenddreihundert"]


def test_funde_verfallen_bei_neuer_aufnahme(stil, sprache):
    clip = stil.neuer_clip("Hallo Welt.")
    audio.schreibe(clip.audio, *sprache)
    assert erkennung.funde(stil) == ([], 1)
    erkennung.merke(clip, clip.stand, "Guten Morgen", "")
    verdacht, offen = erkennung.funde(stil)
    assert verdacht[0].clip == clip and offen == 0
    audio.schreibe(clip.audio, sprache[0][:-100], sprache[1])
    assert erkennung.funde(stil) == ([], 1)


def test_sicherung(stil, sprache, tmp_path):
    clip = stil.neuer_clip("Hallo Welt.")
    audio.schreibe(clip.audio, *sprache)
    (stil.training / "last.ckpt").write_bytes(b"gross")
    ziel = sicherung.sichere(tmp_path)
    with zipfile.ZipFile(ziel) as archiv:
        namen = archiv.namelist()
    assert "stimmen/joerg-weiss/ruhig/trainingsdaten/0001/audio.wav" in namen
    assert "stimmen/joerg-weiss/person.json" in namen and not [n for n in namen if "ckpt" in n]
    with pytest.raises(ValueError, match="außerhalb"):
        sicherung.sichere(pfade.WURZEL)


def lege_modell(datei):
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_bytes(b"onnx")
    datei.with_name(datei.name + ".json").write_text("{}")
    return datei


def test_modelle_finden(stil, tmp_path, monkeypatch):
    monkeypatch.setattr(modelle, "fertige_stimmen", lambda: [])  # hängt davon ab, was geladen ist
    ordner = stil.export / "staende/2027-01-02_18-30-00"
    for epoche in (100, 1000, 200):
        lege_modell(ordner / f"epoche-{epoche:05d}.onnx")
    (ordner / "epoche-00300.onnx").write_bytes(b"ohne json")
    lege_modell(export.piper_datei(stil))
    fremd = lege_modell(tmp_path / "andere.onnx")
    modelle.lade_datei(fremd)
    modelle.lade_datei(fremd)
    namen = [m.name for m in modelle.alle(stil)]
    assert namen[0].startswith("Modell vom ") and namen[0].endswith("Epoche unbekannt")
    assert namen[1:] == ["Epoche 1000, Training vom 02.01.2027 18:30",
                         "Epoche 200, Training vom 02.01.2027 18:30",
                         "Epoche 100, Training vom 02.01.2027 18:30", "andere"]
    with pytest.raises(ValueError, match="json"):
        modelle.lade_datei(ordner / "epoche-00300.onnx")


def test_handymodell_behaelt_seinen_namen(stil, monkeypatch):
    monkeypatch.setattr(export, "wandle_fuer_android", lambda m, ziel, s: (
        ziel.parent.mkdir(parents=True, exist_ok=True), ziel.write_bytes(m.read_bytes())))
    ordner = stil.export / "staende/2027-01-02_18-30-00"
    for epoche in (100, 200):
        lege_modell(ordner / f"epoche-{epoche:05d}.onnx")
    zweihundert, hundert = modelle.von_stil(stil)
    assert modelle.handy_name(stil) is None
    modelle.uebernimm(zweihundert)
    modelle.uebernimm(hundert)  # Es liegt immer nur ein Modell im Handy-Ordner.
    dateien = [d.name for d in export.android_ordner(stil).iterdir()]
    assert dateien == ["joerg-weiss-ruhig_epoche-100_2027-01-02_18-30.onnx"]
    assert modelle.handy_name(stil) == hundert.name == "Epoche 100, Training vom 02.01.2027 18:30"
    assert [m.handy for m in modelle.von_stil(stil)] == [False, True]

    modelle.loesche([m for m in modelle.von_stil(stil) if m.handy])
    kopie, rest = modelle.von_stil(stil)  # Die Kopie fürs Handy bleibt und behält den Namen.
    assert kopie.handy and not kopie.ist_stand and kopie.name == hundert.name
    assert not hundert.datei.exists() and export.android_datei(stil).exists()
    modelle.loesche([kopie])
    assert modelle.von_stil(stil) == [rest] and export.android_datei(stil) is None


def test_fremdes_modell_loeschen_laesst_die_datei_liegen(tmp_path, monkeypatch):
    monkeypatch.setattr(modelle, "fertige_stimmen", lambda: [])
    fremd = lege_modell(tmp_path / "andere.onnx")
    modelle.lade_datei(fremd)
    modelle.loesche(modelle.geladene())
    assert modelle.geladene() == [] and fremd.exists()


def test_neuesten_stand_holen(stil, monkeypatch):
    import torch
    monkeypatch.setattr(modelle, "wandle_stand", lambda c, ziel, config: lege_modell(ziel))
    monkeypatch.setattr(torch, "load", lambda *a, **w: {"epoch": 139})
    assert not modelle.neuer_speicherstand(stil)
    letzter = stil.training / "lightning_logs/version_0/checkpoints/last.ckpt"
    letzter.parent.mkdir(parents=True)
    letzter.write_bytes(b"x")
    (stil.training / "config.json").write_text("{}")
    # Das laufende Training hat schon begonnen, als dieser Stand entstand, das nächste noch nicht.
    projekt.schreibe_json(stil.training / "lauf.json", {"staende": "2020-01-01_10-00-00", "gestartet": time.time() - 5})
    lege_modell(stil.export / "staende/2099-01-01_10-00-00/epoche-00010.onnx")
    os.utime(stil.export / "staende/2099-01-01_10-00-00/epoche-00010.onnx", (0, 0))
    assert modelle.neuer_speicherstand(stil)
    m = modelle.hole_stand(stil)
    assert m.name == "Epoche 140, Training vom 01.01.2020 10:00" and m in modelle.von_stil(stil)
    assert not modelle.neuer_speicherstand(stil)


def test_speicher_zeigt_und_loescht(stil, sprache, tmp_path, monkeypatch):
    monkeypatch.setattr(pfade, "GRUNDMODELLE", tmp_path / "grund")
    monkeypatch.setattr(pfade, "WURZEL", tmp_path / "programm")
    monkeypatch.setattr(erkennung, "aktiv", lambda: None)
    (tmp_path / "grund").mkdir()
    (tmp_path / "grund/de_DE-thorsten-medium.ckpt").write_bytes(b"x" * 100)
    audio.schreibe(stil.neuer_clip("Eins.").audio, *sprache)
    for version, zeit in ((0, 1_600_000_000), (1, 1_700_000_000)):
        ordner = stil.training / f"lightning_logs/version_{version}"
        (ordner / "checkpoints").mkdir(parents=True)
        (ordner / "hparams.yaml").write_text("")
        os.utime(ordner / "hparams.yaml", (zeit, zeit))
        (ordner / "checkpoints/epoch=9-val_mel=0.4.ckpt").write_bytes(b"x" * 10)
        (ordner / "checkpoints/last.ckpt").write_bytes(b"x" * 10)
    laeuft = []
    monkeypatch.setattr(training, "status", lambda s: training.Status(laeuft=bool(laeuft)))

    def finde(name, liste=None):
        for e in speicher.uebersicht() if liste is None else liste:
            if e.name.startswith(name):
                return e
            if treffer := finde(name, e.kinder):
                return treffer

    assert finde("Thorsten").groesse == 100
    neu, alt = finde("Speicherstände").kinder
    assert alt.groesse == 20 and {e.name for e in alt.kinder} == {"Letzter Stand", "Nach 10 Epochen"}
    aufnahmen = finde("Aufnahmen")
    assert aufnahmen.groesse > 1000 and not aufnahmen.loeschbar
    with pytest.raises(ValueError):
        speicher.loesche([aufnahmen])
    laeuft.append(1)
    neu, alt = finde("Speicherstände").kinder
    assert not neu.loeschbar and alt.loeschbar  # Das laufende Training ist geschützt.
    speicher.loesche([*alt.kinder, finde("Thorsten")])
    assert len(finde("Speicherstände").kinder) == 1 and finde("Thorsten") is None
    assert stil.clips()[0].audio.exists()


def test_speicher_je_batch(stil, monkeypatch):
    assert grafik.batchwerte(stil) == {}
    assert grafik.merke_batch(stil, 16, 6.4) and grafik.merke_batch(stil, 8, 4.0)
    assert not grafik.merke_batch(stil, 16, 6.0)  # nur der Höchstwert zählt
    assert grafik.merke_batch(stil, 16, 6.8)
    assert grafik.batchwerte(stil) == {8: 4.0, 16: 6.8}


def test_grafikkarte_lesen(monkeypatch):
    monkeypatch.undo()  # die Attrappe aus conftest
    antwort = {"gpu": [["91", "10240", "11264"]], "apps": [["12", "512"], ["77", "7168"]]}
    monkeypatch.setattr(grafik, "_frage", lambda a: antwort["gpu" if "query-gpu" in a else "apps"])
    assert grafik.miss(77) == grafik.Messung(91, 10.0, 11.0, 7.0)
    assert grafik.miss(5).training is None
    antwort["gpu"] = []
    assert grafik.miss(77) is None


def test_abstand_der_zwischenstaende():
    assert [training.stand_alle(n) for n in (10, 200, 500, 2000)] == [10, 10, 30, 100]


def test_falsche_woerter():
    soll = "In dreihundert Metern rechts abbiegen auf die A eins."
    assert erkennung.falsche_woerter(soll, "In 300 Metern rechts abbiegen auf die A1.") == []
    assert erkennung.falsche_woerter(soll, "In 300 Metern links abbiegen auf die A1.") == [3]
    assert erkennung.falsche_woerter(soll, "In 300 Metern rechts auf die A1.") == [4]


def test_markierung_folgt_dem_zuschnitt(stil, sprache):
    samples, rate = sprache
    hart = samples.copy()
    hart[: rate // 2] = 0
    clip = stil.neuer_clip("Eins zwei.")
    audio.schreibe(clip.original, hart, rate)
    audio.schreibe(clip.audio, samples[rate * 2 // 5 :], rate)
    stelle, = markierung.finde(clip)
    assert (stelle.art, stelle.wort) == ("anfang", 0) and stelle.von == pytest.approx(0.1, abs=0.01)
    # Wird der Anfang weggeschnitten, bleibt nur die neue harte Kante.
    audio.schreibe(clip.audio, samples[int(rate * 2.6) :], rate)
    assert markierung.finde(clip) == []


def test_markierung_zeigt_das_falsche_wort(stil, sprache):
    clip = stil.neuer_clip("Jetzt rechts abbiegen.")
    audio.schreibe(clip.audio, *sprache)
    erster, zweiter, dritter = markierung.wortzeiten(clip.text, *sprache)
    assert erster[0] == pytest.approx(0.5, abs=0.05) and dritter[1] == pytest.approx(2.5, abs=0.05)
    erkennung.merke(clip, clip.stand, "Jetzt links abbiegen.", "")
    stelle, = markierung.finde(clip)
    assert (stelle.art, stelle.wort, (stelle.von, stelle.bis)) == ("wort", 1, zweiter)


def test_erkennungsmodelle_waehlen(tmp_path, monkeypatch):
    monkeypatch.undo()  # das echte aktiv() prüfen
    monkeypatch.setattr(pfade, "GRUNDMODELLE", tmp_path)
    monkeypatch.setattr(pfade, "EINSTELLUNGEN", tmp_path / "einstellungen.json")
    assert erkennung.aktiv() is None
    (tmp_path / "erkennung").mkdir()
    for name in ("tiny", "small"):
        for teil in erkennung.finde(name).teile:
            teil.datei.write_bytes(b"")
    assert erkennung.aktiv().id == "small"
    erkennung.waehle("tiny")
    assert erkennung.aktiv().id == "tiny"
    with pytest.raises(ValueError, match="noch nicht geladen"):
        erkennung.waehle("turbo")


def test_uebersetzungen_sind_vollstaendig():
    sys.path.insert(0, str(pfade.WURZEL / "scripts"))
    import uebersetzung_pruefen
    for kuerzel in set(oberflaeche.OBERFLAECHEN) - {"de"}:
        assert uebersetzung_pruefen.fehler(oberflaeche.ORDNER / f"{kuerzel}.json") == []


def test_oberflaeche_folgt_einstellung_dann_system(monkeypatch):
    monkeypatch.setenv("LC_ALL", "fr_FR.UTF-8")
    oberflaeche.setze(None)
    assert oberflaeche.t("Anhören") == "Écouter"
    monkeypatch.setenv("LC_ALL", "ja_JP.UTF-8")
    oberflaeche.setze(None)
    assert oberflaeche.aktuell() == "en"
    einstellungen.setze("oberflaeche", "es")
    oberflaeche.setze(None)
    assert oberflaeche.aktuell() == "es"


@pytest.mark.parametrize("sprache", projekt.SPRACHEN)
def test_vorschlaege_in_jeder_sprache(sprache):
    for thema in set(texte.THEMEN) - {"umgebung", "ziele", "eigene"}:
        zeilen = texte.vorschlaege(thema, sprache)
        assert len(zeilen) == len(set(zeilen)) or thema != "navigation"
        assert len(set(zeilen)) > 100, thema
        assert not any("{" in z or texte.hinweise(z) for z in zeilen if thema == "navigation")
    assert texte.testsatz(sprache)


@pytest.mark.parametrize("sprache, soll, ist", [
    ("en_US", "In three hundred feet, turn right.", "In 300 feet turn right."),
    ("en_GB", "In two miles, keep left.", "In 2 miles, keep left."),
    ("es_ES", "En trescientos metros, gire a la derecha.", "En 300 metros gire a la derecha."),
    ("fr_FR", "Dans trois cents mètres, tournez à droite.", "Dans 300 mètres, tournez à droite."),
    ("it_IT", "Tra trecento metri, gira a destra.", "Tra 300 metri gira a destra."),
    ("pt_BR", "Em trezentos metros, vire à direita.", "Em 300 metros, vire à direita."),
])
def test_vorlesefehler_in_anderen_sprachen(sprache, soll, ist):
    assert erkennung.aehnlichkeit(soll, ist, sprache) >= 0.97


def _weg(klasse, name="", ref="", lat=50.0, lon=8.0):
    return {"type": "way", "center": {"lat": lat, "lon": lon},
            "tags": {"highway": klasse} | ({"name": name} if name else {}) | ({"ref": ref} if ref else {})}


def _punkt(name, lat=50.0, **angaben):
    return {"type": "node", "lat": lat, "lon": 8.0, "tags": {"name": name} | angaben}


ELEMENTE = [
    _weg("primary", "Kreuzberger Straße", "B 1", lat=50.1), _weg("secondary", "Hoher Weg"),
    _weg("secondary", "Hoher Weg", lat=50.2), _weg("tertiary", "Am Stadtpark"),
    _weg("secondary", "St.-Anna-Straße"), _weg("secondary", "Straße des 17. Juni"),
    _weg("motorway", ref="A 40;B 1"), _punkt("Kleindorf", place="village"),
    _punkt("Großstadt", 50.3, place="city"),
    _punkt("Essen-Kray", highway="motorway_junction"),
    _punkt("Kreuz Kaiserberg;Duisburg-Nord", highway="motorway_junction"),
]


def test_karte_sortiert_und_trennt():
    u = karte.werte_aus(ELEMENTE, (50.0, 8.0))
    assert u["strassen"][0] == "Hoher Weg" and u["strassen"].count("Hoher Weg") == 1
    assert u["orte"][0] == "Kleindorf" and "A 40" in u["autobahnen"] and u["bundesstrassen"] == ["B 1"]
    assert u["ausfahrten"] == ["Essen-Kray", "Duisburg-Nord"] and u["kreuze"] == ["Kreuz Kaiserberg"]


@pytest.mark.parametrize("name, wer, wen, wem", [
    ("Kreuzberger Straße", "die Kreuzberger Straße", "die Kreuzberger Straße", "der Kreuzberger Straße"),
    ("Alte Straße", "die Alte Straße", "die Alte Straße", "der Alten Straße"),
    ("Hoher Weg", "der Hohe Weg", "den Hohen Weg", "dem Hohen Weg"),
    ("Kölner Platz", "der Kölner Platz", "den Kölner Platz", "dem Kölner Platz"),
    ("Schaumainkai-Ufer", "das Schaumainkai-Ufer", "das Schaumainkai-Ufer", "dem Schaumainkai-Ufer"),
    ("Am Alten Markt", "die Straße Am Alten Markt", "die Straße Am Alten Markt",
     "der Straße Am Alten Markt"),
])
def test_deutsche_faelle(name, wer, wen, wem):
    assert ortssaetze.faelle(name) == (wer, wen, wem)


def test_saetze_aus_der_umgebung():
    assert texte.vorschlaege("umgebung") == []
    projekt.schreibe_json(pfade.KARTE, karte.werte_aus(ELEMENTE, (50.0, 8.0)))
    saetze = texte.vorschlaege("umgebung")
    alles = " ".join(saetze)
    for teil in ("Kreuzberger Straße", "Sankt-Anna-Straße", "A vierzig", "Essen-Kray", "Großstadt",
                 "Kreuz Kaiserberg"):
        assert teil in alles, teil
    assert "Juni" not in alles and not any(texte.hinweise(z) or "{" in z for z in saetze)
    assert saetze == texte.vorschlaege("umgebung")


@pytest.mark.parametrize("sprache, strasse, erwartet", [
    ("en_US", "Oak Avenue", "Oak Avenue"), ("es_ES", "Calle Mayor", "la calle Mayor"),
    ("fr_FR", "Avenue Foch", "l'avenue Foch"), ("it_IT", "Via Dante", "via Dante"),
    ("pt_BR", "Rua Augusta", "Rua Augusta"),
])
def test_umgebung_in_anderen_sprachen(sprache, strasse, erwartet):
    projekt.schreibe_json(pfade.KARTE, karte.werte_aus(
        [_weg("primary", strasse), _weg("primary", "Xyz 3"), _weg("motorway", ref="A 7"),
         _punkt("Testort", place="town")], (50.0, 8.0)))
    alles = " ".join(texte.vorschlaege("umgebung", sprache))
    assert erwartet in alles and "Testort" in alles and "Xyz" not in alles and "{" not in alles


def test_adresse_wird_nicht_gespeichert(monkeypatch):
    antworten = [[{"lat": "50.0", "lon": "8.0", "address": {"town": "Musterstadt", "road": "Geheimweg"}}],
                 {"elements": [], "remark": "runtime error: timed out"}, {"elements": ELEMENTE}]
    monkeypatch.setattr(karte, "_lade", lambda *_: antworten.pop(0))
    assert karte.suche("Geheimweg 5, Musterstadt", 20)["gegend"] == "Musterstadt"
    assert not antworten and "Geheimweg" not in pfade.KARTE.read_text()
    karte.vergiss()
    assert karte.umgebung() == {}


def test_kartenausschnitt_passt_zum_umkreis():
    zoom = karte.zoomstufe(48.137, 25, 216)
    assert 25 * 2 * karte.punkte_je_km(48.137, zoom) <= 216 < 25 * 4 * karte.punkte_je_km(48.137, zoom)
    teile = karte.kacheln(48.137, 11.575, 9, 600, 240)
    assert (9, 272, 177) in [k for k, *_ in teile]
    assert min(x for _, x, _ in teile) <= 0 and max(x for _, x, _ in teile) + 256 >= 600
    assert min(y for *_, y in teile) <= 0 and max(y for *_, y in teile) + 256 >= 240


def test_karte_meldet_fehler_verstaendlich(monkeypatch):
    monkeypatch.setattr(karte, "_lade", lambda *_: [])
    with pytest.raises(ValueError, match="nicht gefunden"):
        karte.suche("gibt es nicht")

    def kaputt(*_):
        raise TimeoutError
    monkeypatch.setattr(karte, "_lade", kaputt)
    with pytest.raises(RuntimeError, match="antwortet"):
        karte.suche("Musterstadt")


def test_textplan_nach_kategorien(stil):
    navi, allgemein = texte.vorschlaege("navigation")[:4], texte.vorschlaege("allgemein")[:2]
    stil.setze_textplan(navi + ["Mein Satz."] + allgemein)  # alter Plan ohne Kategorien
    teile = texte.nach_thema(stil)
    assert teile["navigation"] == navi and teile["allgemein"] == allgemein
    assert teile["eigene"] == ["Mein Satz."]
    teile["service"] = ["  Neu   hier. ", "Mein Satz."]
    texte.speichere(stil, teile)
    plan = stil.textplan()
    assert sorted(plan) == sorted([*navi, *allgemein, "Mein Satz.", "Neu hier."])
    assert plan[:4] != navi  # Kategorien wechseln sich ab
    assert [z for z in plan if z in navi] == navi
    assert texte.nach_thema(stil)["service"] == ["Neu hier.", "Mein Satz."]


@pytest.mark.parametrize("sprache", ["de_DE", "fr_FR"])
def test_bunt_gemischt(sprache):
    neu = texte.mische(sprache, 60, set())
    assert sum(map(len, neu.values())) == 60 and not neu["umgebung"]
    assert len(neu["allgemein"]) > len(neu["service"]) > 3
    satz = neu["navigation"][0]
    assert satz not in texte.mische(sprache, 60, {satz})["navigation"]
    assert sum(map(len, texte.mische(sprache, 99999, set()).values())) > 800


@pytest.mark.parametrize("sprache", projekt.SPRACHEN)
def test_fragen_und_ausrufe(sprache):
    saetze = texte.vorschlaege("ausdruck", sprache)
    assert {s[-1] for s in saetze} == {"?", "!"} and len(saetze) > 200
    assert {s[-1] for s in saetze[:10]} == {"?", "!"}
    neu = texte.mische(sprache, 100, set())
    alle = [s for zeilen in neu.values() for s in zeilen]
    assert len(alle) == len(set(alle)) == 100 and neu["ausdruck"]


def test_satzlaenge():
    for laenge, von, bis in (("kurz", 1, 6), ("mittel", 7, 11), ("lang", 12, 999)):
        neu = [s for z in texte.mische("de_DE", 80, set(), laenge).values() for s in z]
        assert len(neu) == 80 and all(von <= len(s.split()) <= bis for s in neu)


@pytest.mark.parametrize("sprache", projekt.SPRACHEN)
def test_eigene_ziele(sprache):
    assert texte.vorschlaege("ziele", sprache) == []
    karte.setze_ziele(["  Oma ", "Ostsee", "", "Oma"])
    saetze = texte.vorschlaege("ziele", sprache)
    assert karte.ziele() == ["Oma", "Ostsee"] and len(saetze) == 12 and "Ostsee" in " ".join(saetze)
    assert karte.umgebung() == {} and not any(texte.hinweise(s) for s in saetze)
    karte.vergiss()
    assert karte.ziele() == ["Oma", "Ostsee"]


@pytest.mark.parametrize("sprache", projekt.SPRACHEN)
def test_laute_finden_und_ergaenzen(sprache):
    pytest.importorskip("piper_tts")
    plan = texte.vorschlaege("navigation", sprache)[:15]
    e = laute.pruefe(plan, sprache)
    assert e.fehlend and e.beispiele.keys() <= e.fehlend.keys() and e.beispiele and e.geprueft > 20
    neu = [s for zeilen in e.saetze.values() for s in zeilen]
    assert 0 < len(neu) <= 60 and not set(neu) & set(plan)
    danach = laute.pruefe(plan + neu, sprache)
    assert len(danach.fehlend) < len(e.fehlend) / 2


def test_zerleger_kennt_doppellaute_und_ich_laut():
    pytest.importorskip("piper_tts")
    zerlege = laute.Zerleger("de_DE")
    assert "aɪ" in zerlege("weiter") and "aʊ" in zerlege("Ausfahrt") and "c\u0327" in zerlege("ich")


def test_aufraeumen_schont_aufnahmen(stil, sprache):
    for satz in ("Fahren Sie nach Köln.", "Fahren Sie nach Köln.", "Fahren Sie nach Bonn."):
        audio.schreibe(stil.neuer_clip(satz).audio, *sprache)
    leer = stil.neuer_clip("Nur geplant.")
    halb = stil.neuer_clip("Halb fertig.")
    audio.schreibe(halb.original, *sprache)
    texte.speichere(stil, {"service": [
        "Fahren Sie nach Köln.", "Fahren Sie nach Bonn.", "fahren sie nach Köln!",
        "Fahren Sie nach Mainz.", "Fahren Sie nach Trier.", "Etwas ganz anderes."],
        "umgebung": ["Fahren Sie nach Essen."]})
    weg = texte.finde_ueberfluessige(stil)
    assert weg.doppelt == ["fahren sie nach Köln!"] and weg.aehnlich == [
        "Fahren Sie nach Mainz.", "Fahren Sie nach Trier."]
    assert weg.leere == [leer] and weg.mehrfach == 1
    texte.raeume_auf(stil, weg)
    assert not leer.ordner.exists() and halb.original.exists() and len(stil.clips()) == 4
    teile = texte.nach_thema(stil)
    assert teile["eigene"] == ["Nur geplant."] and teile["umgebung"] == ["Fahren Sie nach Essen."]
    assert "Fahren Sie nach Köln." in teile["service"] and len(teile["service"]) == 3
    assert not texte.finde_ueberfluessige(stil)


def test_ergebnisse_liegen_bei_der_aufnahme(stil, sprache, monkeypatch, tmp_path):
    import os
    clip = stil.neuer_clip("Hallo Welt.")
    audio.schreibe(clip.audio, *sprache)
    s = clip.audio.stat()
    projekt.schreibe_json(stil.training / "erkennung.json", {  # so lag es früher
        "0001": {"stand": f"{s.st_mtime_ns}-{s.st_size}-turbo", "gehoert": "Hallo Welt"}})
    assert erkennung.gehoert(clip) == "Hallo Welt"
    (stil.training / "erkennung.json").unlink()
    assert projekt.lies_json(clip.ordner / "verstanden.json")["modell"] == "turbo"
    os.utime(clip.audio, (1, 1))  # zurückgespielte Sicherung: gleicher Ton, andere Zeit
    assert erkennung.gehoert(clip) == "Hallo Welt" and erkennung.offene(stil) == []

    laeufe, echt = [], audio.bewerte_datei
    monkeypatch.setattr(audio, "bewerte_datei", lambda d: laeufe.append(d) or echt(d))
    erst = training.pruefe_daten(stil)
    assert training.pruefe_daten(stil) == erst and len(laeufe) == 1
    clip.setze_text("Anderer Text.")
    training.pruefe_daten(stil)
    audio.schreibe(clip.audio, sprache[0] * 0.5, sprache[1])
    training.pruefe_daten(stil)
    assert len(laeufe) == 3 and erkennung.gehoert(clip) is None


def test_modellwechsel_hoert_nur_auffaellige_neu(stil, sprache, monkeypatch):
    from types import SimpleNamespace
    for satz in ("Hallo Welt.", "Guten Morgen."):
        clip = stil.neuer_clip(satz)
        audio.schreibe(clip.audio, *sprache)
        erkennung.merke(clip, clip.stand, "Hallo Welt", "small")
    monkeypatch.setattr(erkennung, "aktiv", lambda: SimpleNamespace(id="small"))
    assert erkennung.offene(stil) == []
    monkeypatch.setattr(erkennung, "aktiv", lambda: SimpleNamespace(id="turbo"))
    assert [c.nummer for c in erkennung.offene(stil)] == ["0002"]


def test_training_startet_vom_eigenen_modell(stil, monkeypatch):
    befehle = []
    monkeypatch.setattr(training.umgebung, "training_bereit", lambda: True)
    monkeypatch.setattr(training, "MIN_CLIPS", 0)
    monkeypatch.setattr(training.subprocess, "Popen",
                        lambda befehl, **_: befehle.append(befehl) or type("P", (), {"pid": 0}))
    with pytest.raises(ValueError, match="kein eigenes Modell"):
        training.starte(stil, training.EIGENES, 10)
    stand = stil.training / "lightning_logs/version_0/checkpoints/last.ckpt"
    stand.parent.mkdir(parents=True)
    stand.write_bytes(b"x")
    training.starte(stil, training.EIGENES, 10)
    assert befehle[0][-2:] == ["--model.warmstart_ckpt", str(stand)]
    assert projekt.lies_json(stil.training / "lauf.json")["epochen"] == 10
