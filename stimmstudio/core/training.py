"""Datensatz prüfen, Training starten, beobachten und anhalten."""

import csv
import hashlib
import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .. import pfade, sprache
from ..sprache import t
from . import audio, grundmodelle, markierung, texte, umgebung
from .projekt import Clip, Stil, lies_json, schreibe_json

MIN_CLIPS = 20
PRUEFREGELN = 1  # erhöhen, wenn sich an der Bewertung etwas ändert: Dann wird alles neu geprüft
EIGENES = "eigenes"  # statt eines Grundmodells: der letzte Stand der eigenen Stimme
SPEICHERN_ALLE = 10  # wie in piper_start.py
MODUL = "stimmstudio.core.piper_start"


@dataclass
class Datenpruefung:
    gut: list[Clip]
    probleme: list[tuple[Clip, list[str]]]
    minuten: float
    warnungen: list[tuple[Clip, list[str]]]

    @property
    def startklar(self) -> bool:
        return len(self.gut) >= MIN_CLIPS and not self.probleme


def _pruefe_ton(clip: Clip) -> tuple[dict, bool]:
    """Bewertung und ob sie neu ist. Sie liegt neben der Aufnahme und gilt, bis sich etwas ändert."""
    original = clip.original.stat().st_size if clip.original.exists() else 0
    stand = f"{PRUEFREGELN}-{sprache.aktuell()}-{clip.stand}-{original}-{clip.text}"
    datei = clip.ordner / "pruefung.json"
    try:
        bekannt = lies_json(datei)
    except ValueError:
        bekannt = {}
    if bekannt.get("stand") == stand:
        return bekannt, False
    bewertung = audio.bewerte_datei(clip.audio)
    ergebnis = {
        "stand": stand, "dauer": bewertung.dauer, "probleme": list(bewertung.probleme),
        "warnungen": [s.hinweis for s in markierung.finde(clip) if s.art in ("anfang", "ende")]}
    schreibe_json(datei, ergebnis)
    return ergebnis, True


def pruefe_daten(
    stil: Stil, fortschritt: Callable[[int, bool], None] = lambda stelle, neu: None
) -> Datenpruefung:
    gut, probleme, warnungen, sekunden = [], [], [], 0.0
    for stelle, clip in enumerate(stil.clips()):
        neu = False
        if not clip.audio.exists():
            funde = [t("Es fehlt die Aufnahme.")]
        else:
            ton, neu = _pruefe_ton(clip)
            funde = list(ton["probleme"])
            sekunden += ton["dauer"]
            if ton["warnungen"]:
                warnungen.append((clip, ton["warnungen"]))
        funde += [t("Es fehlt der Text.")] if not clip.text else texte.hinweise(clip.text)
        if funde:
            probleme.append((clip, funde))
        else:
            gut.append(clip)
        fortschritt(stelle, neu)
    return Datenpruefung(gut, probleme, sekunden / 60, warnungen)


def schreibe_metadaten(stil: Stil) -> tuple[Path, Path]:
    """Schreibt metadata.csv und liefert sie mit dem passenden Cache-Ordner.

    Piper erkennt geänderte Aufnahmen nicht: Sein Cache hängt nur an Zeile und Text.
    Darum bekommt jeder Stand der Daten einen eigenen Cache.
    """
    stand = hashlib.sha256()
    stil.training.mkdir(exist_ok=True)
    liste = stil.training / "metadata.csv"
    with liste.open("w", encoding="utf-8", newline="") as datei:
        schreiber = csv.writer(datei, delimiter="|", lineterminator="\n")
        for clip in stil.clips():
            if not (clip.audio.exists() and clip.text):
                continue
            schreiber.writerow([f"{clip.nummer}/audio.wav", clip.text])
            stand.update(f"{clip.nummer}|{clip.text}|".encode())
            stand.update(clip.audio.read_bytes())
    alle = stil.training / "cache"
    cache = alle / stand.hexdigest()[:16]
    if alle.exists():
        for alt in alle.iterdir():
            if alt != cache:
                shutil.rmtree(alt)
    cache.mkdir(parents=True, exist_ok=True)
    return liste, cache


def checkpoints(stil: Stil) -> list[Path]:
    """Neueste zuerst."""
    gefunden = stil.training.glob("lightning_logs/version_*/checkpoints/*.ckpt")
    return sorted(gefunden, key=lambda p: p.stat().st_mtime, reverse=True)


def letzter_checkpoint(stil: Stil) -> Path | None:
    return next((c for c in checkpoints(stil) if c.stem == "last"), None)


def befehl(stil: Stil, liste: Path, cache: Path, epochen: int, batch: int,
           start: Path, fortsetzen: bool) -> list[str]:
    return [
        str(pfade.PYTHON), "-m", MODUL, "fit",
        "--data.voice_name", stil.modellname,
        "--data.csv_path", str(liste),
        "--data.audio_dir", str(stil.daten),
        "--data.cache_dir", str(cache),
        "--data.config_path", str(stil.training / "config.json"),
        "--data.espeak_voice", stil.espeak,
        "--data.batch_size", str(batch),
        "--data.validation_split", "0.05",
        "--data.num_workers", "2",
        # Keine vowel_clusters: Sherpa auf Android kennt nur Einzelzeichen.
        "--model.sample_rate", "22050",
        # Die automatische Hörnote ist für Deutsch wenig aussagekräftig und lädt fremden Code.
        "--model.mos_metric", "none",
        "--trainer.max_epochs", str(epochen),
        "--trainer.accelerator", "gpu",
        "--trainer.devices", "1",
        "--trainer.default_root_dir", str(stil.training),
        "--ckpt_path" if fortsetzen else "--model.warmstart_ckpt", str(start),
    ]


def stand_alle(epochen: int) -> int:
    """Abstand der Zwischenstände: höchstens etwa 20 je Training."""
    return max(SPEICHERN_ALLE, -(-epochen // 200) * 10)


def starte(stil: Stil, modell_id: str, epochen: int = 2000, batch: int = 16,
           fortsetzen: bool = False) -> int:
    """Startet das Training losgelöst: Es läuft weiter, wenn das Fenster zugeht."""
    if status(stil).laeuft:
        raise RuntimeError(t("Für diesen Sprechstil läuft schon ein Training."))
    if not umgebung.training_bereit():
        raise RuntimeError(t("Das Trainingspaket ist noch nicht installiert (Einstellungen, „Einrichten“)."))
    if epochen < SPEICHERN_ALLE or epochen % SPEICHERN_ALLE:
        raise ValueError(t("Die Epochen müssen ein Vielfaches von {SPEICHERN_ALLE} sein.", SPEICHERN_ALLE=SPEICHERN_ALLE))
    pruefung = pruefe_daten(stil)
    if len(pruefung.gut) + len(pruefung.probleme) < MIN_CLIPS:
        raise ValueError(t("Es braucht mindestens {MIN_CLIPS} Aufnahmen.", MIN_CLIPS=MIN_CLIPS))
    staende = time.strftime("%Y-%m-%d_%H-%M-%S")
    if fortsetzen:
        start = letzter_checkpoint(stil)
        if start is None:
            raise ValueError(t("Es gibt noch keinen Stand zum Fortsetzen."))
        # Piper leitet die Lernrate aus den Epochen ab, deshalb gilt der alte Zielwert.
        alt = lies_json(stil.training / "lauf.json")
        epochen, staende = alt.get("epochen", epochen), alt.get("staende", staende)
    elif modell_id == EIGENES:
        start = letzter_checkpoint(stil)
        if start is None:
            raise ValueError(t("Es gibt noch kein eigenes Modell zum Weitertrainieren."))
    else:
        modell = grundmodelle.finde(modell_id)
        if not modell.vorhanden:
            raise ValueError(t("Das Grundmodell {name} ist noch nicht geladen.", name=modell.name))
        start = modell.datei
    liste, cache = schreibe_metadaten(stil)
    kommando = befehl(stil, liste, cache, epochen, batch, start, fortsetzen)
    ordner = stil.export / "staende" / staende
    for rest in ordner.glob("*.ckpt"):  # von einem abgebrochenen Umwandeln
        rest.unlink()
    umgebungsvariablen = os.environ | {
        "PYTHONUNBUFFERED": "1", "TQDM_MININTERVAL": "5",
        "STIMMSTUDIO_STAENDE": str(ordner),
        "STIMMSTUDIO_STAND_ALLE": str(stand_alle(epochen)),
        "STIMMSTUDIO_CONFIG": str(stil.training / "config.json"),
    }
    with (stil.training / "training.log").open("wb") as log:
        prozess = subprocess.Popen(
            kommando, cwd=pfade.WURZEL, env=umgebungsvariablen, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
    schreibe_json(stil.training / "lauf.json", {
        "pid": prozess.pid, "gestartet": time.time(), "epochen": epochen, "batch": batch,
        "start_checkpoint": str(start), "fortgesetzt": fortsetzen, "staende": staende,
    })
    return prozess.pid


@dataclass
class Status:
    laeuft: bool = False
    fertig: bool = False
    epoche: int = 0
    epochen: int = 0
    rest_sekunden: float | None = None
    fehler: str = ""


def _prozess_lebt(pid: int) -> bool:
    try:
        return MODUL.encode() in Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return False


def logende(stil: Stil, laenge: int = 60000) -> str:
    log = stil.training / "training.log"
    if not log.exists():
        return ""
    with log.open("rb") as datei:
        datei.seek(max(0, log.stat().st_size - laenge))
        return datei.read().decode(errors="replace").replace("\r", "\n")


def status(stil: Stil) -> Status:
    lauf = lies_json(stil.training / "lauf.json")
    if not lauf:
        return Status()
    ende = logende(stil)
    # Der Balken nennt die laufende Epoche, gezählt ab 0: So viele sind fertig.
    nummern = [int(n) for n in re.findall(r"Epoch (\d+)", ende)]
    s = Status(laeuft=_prozess_lebt(lauf["pid"]), epochen=lauf["epochen"],
               epoche=nummern[-1] if nummern else 0)
    s.fertig = not s.laeuft and f"`max_epochs={s.epochen}` reached" in ende
    if s.fertig:
        s.epoche = s.epochen
    elif s.laeuft:
        log = stil.training / "training.log"
        anfang = b""
        if log.exists():
            with log.open("rb") as datei:
                anfang = datei.read(400000)
        erste = re.search(rb"Epoch (\d+)", anfang)
        geschafft = s.epoche - int(erste.group(1)) if erste else 0
        if geschafft >= 2:
            je_epoche = (time.time() - lauf["gestartet"]) / geschafft
            s.rest_sekunden = je_epoche * (s.epochen - s.epoche)
    elif lauf.get("angehalten"):
        pass  # Beim Anhalten melden Piper-Helfer Fehler, die keine sind.
    elif "out of memory" in ende.lower():
        s.fehler = t("Der Grafikspeicher reicht nicht. Wähle eine kleinere Batch-Größe.")
    elif "Traceback" in ende:
        s.fehler = ende.strip().splitlines()[-1][:300]
    return s


def stoppe(stil: Stil) -> None:
    """Hält nur das eigene Training an. Fortsetzen geht ab dem letzten Checkpoint."""
    lauf = lies_json(stil.training / "lauf.json")
    pid = lauf.get("pid")
    if pid and _prozess_lebt(pid):
        schreibe_json(stil.training / "lauf.json", lauf | {"angehalten": True})
        os.killpg(pid, signal.SIGTERM)
