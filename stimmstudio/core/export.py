"""Checkpoint nach ONNX wandeln, für Android umbauen, Hörprobe erzeugen."""

import json
import shutil
import subprocess
import wave
from pathlib import Path

from .. import pfade
from .projekt import SPRACHEN, Stil

TESTSATZ = "In dreihundert Metern rechts abbiegen und dann die zweite Ausfahrt nehmen."


def piper_datei(stil: Stil) -> Path:
    return stil.export / "piper" / f"{stil.modellname}.onnx"


def android_ordner(stil: Stil) -> Path:
    return stil.export / "android"


def exportiere(stil: Stil, checkpoint: Path) -> Path:
    config = stil.training / "config.json"
    if not config.exists():
        raise FileNotFoundError("Die config.json aus dem Training fehlt.")
    ziel = piper_datei(stil)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [str(pfade.PYTHON), "-m", "piper_tts.train.export_onnx",
         "--checkpoint", str(checkpoint), "--output-file", str(ziel)],
        cwd=pfade.WURZEL, check=True,
    )
    shutil.copyfile(config, f"{ziel}.json")
    wandle_fuer_android(ziel, android_ordner(stil), stil.sprache)
    return ziel


def tokens(config: dict) -> list[str]:
    """Zeilen für tokens.txt. Sherpa erlaubt nur ein Zeichen je Eintrag."""
    if config.get("vowel_clusters"):
        raise ValueError("Modell mit vowel_clusters: Doppellaute wären auf Android falsch.")
    return [
        f"{zeichen} {ids[0]}"
        for zeichen, ids in config["phoneme_id_map"].items()
        if len(zeichen) == 1 and zeichen != "\n"
    ]


def wandle_fuer_android(modell: Path, ziel: Path, sprache: str) -> None:
    import onnx

    config = json.loads(Path(f"{modell}.json").read_text(encoding="utf-8"))
    zeilen = tokens(config)
    netz = onnx.load(str(modell))
    del netz.metadata_props[:]
    angaben = {
        "model_type": "vits", "comment": "piper", "version": 1,
        "language": SPRACHEN[sprache][0].split()[0].replace("Deutsch", "German")
        .replace("Englisch", "English"),
        "voice": config["espeak"]["voice"], "has_espeak": 1, "has_g2pw": 0,
        "n_speakers": config["num_speakers"], "sample_rate": config["audio"]["sample_rate"],
    }
    for schluessel, wert in angaben.items():
        eintrag = netz.metadata_props.add()
        eintrag.key, eintrag.value = schluessel, str(wert)
    ziel.mkdir(parents=True, exist_ok=True)
    onnx.save(netz, str(ziel / "model.onnx"))
    (ziel / "tokens.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def sprich(stil: Stil, text: str, android: bool = False) -> Path:
    """Hörprobe mit Piper oder mit derselben Technik wie auf dem Handy."""
    ziel = stil.export / ("probe_android.wav" if android else "probe_piper.wav")
    if android:
        import sherpa_onnx
        import soundfile as sf

        ordner = android_ordner(stil)
        config = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(ordner / "model.onnx"), tokens=str(ordner / "tokens.txt"),
                data_dir=str(pfade.PIPER / "src/piper_tts/espeak-ng-data"),
            ),
            num_threads=2,
        ))
        ton = sherpa_onnx.OfflineTts(config).generate(text)
        if not len(ton.samples):
            raise RuntimeError("Sherpa hat keinen Ton erzeugt.")
        sf.write(ziel, ton.samples, ton.sample_rate, subtype="PCM_16")
    else:
        from piper_tts import PiperVoice

        stimme = PiperVoice.load(str(piper_datei(stil)))
        with wave.open(str(ziel), "wb") as datei:
            stimme.synthesize_wav(text, datei)
    return ziel
