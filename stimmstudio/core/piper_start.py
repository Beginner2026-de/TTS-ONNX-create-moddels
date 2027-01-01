"""Startet das Piper-Training mit drei Zusätzen.

- Checkpoints nur alle 10 Epochen. Piper schreibt sonst nach jeder Epoche rund 850 MB.
- Regelmäßig ein kleiner Zwischenstand als ONNX zum Vergleichen.
- Der PC geht währenddessen nicht in den Ruhezustand.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from lightning.pytorch.callbacks import Callback
from piper_tts.train import __main__ as piper

SPEICHERN_ALLE = 10


class Zwischenstand(Callback):
    """Wandelt in einem eigenen Prozess um, damit das Training weiterläuft."""

    def __init__(self, ordner: Path, config: Path, alle: int) -> None:
        self.ordner, self.config, self.alle = ordner, config, alle
        self.prozess: subprocess.Popen | None = None

    def on_train_epoch_end(self, trainer, pl_module) -> None:
        epoche = trainer.current_epoch + 1
        if epoche % self.alle and epoche != trainer.max_epochs:
            return
        self._warte()
        roh = self.ordner / f"epoche-{epoche:05d}.ckpt"
        try:
            self.ordner.mkdir(parents=True, exist_ok=True)
            trainer.save_checkpoint(roh, weights_only=True)
            self.prozess = subprocess.Popen(
                ["nice", "-n", "10", sys.executable, "-m", "stimmstudio.core.cli", "wandle-stand",
                 str(roh), str(roh.with_suffix(".onnx")), str(self.config)],
                stdin=subprocess.DEVNULL,
            )
        except OSError as fehler:  # Ein fehlender Zwischenstand darf das Training nicht stoppen.
            print(f"Zwischenstand nicht gespeichert: {fehler}", flush=True)

    def _warte(self) -> None:
        if self.prozess:
            self.prozess.wait()
            self.prozess = None

    def on_train_end(self, trainer, pl_module) -> None:
        self._warte()


def halte_wach() -> None:
    """Sperrt den Ruhezustand, bis dieser Prozess endet."""
    if shutil.which("systemd-inhibit"):
        subprocess.Popen(
            ["systemd-inhibit", "--what=idle:sleep", "--who=Stimmstudio", "--why=Training läuft",
             "tail", f"--pid={os.getpid()}", "-f", "/dev/null"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )


def main() -> None:
    vorgabe = piper._default_callbacks

    def angepasst():
        callbacks = vorgabe()
        for callback in callbacks:
            callback._every_n_epochs = SPEICHERN_ALLE
        ordner = os.environ.get("STIMMSTUDIO_STAENDE")
        if ordner:
            callbacks.append(Zwischenstand(
                Path(ordner), Path(os.environ["STIMMSTUDIO_CONFIG"]),
                int(os.environ["STIMMSTUDIO_STAND_ALLE"])))
        return callbacks

    piper._default_callbacks = angepasst
    halte_wach()
    piper.main()


if __name__ == "__main__":
    main()
