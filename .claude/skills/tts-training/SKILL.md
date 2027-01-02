---
name: tts-training
description: Piper-Training starten, beobachten, anhalten, fortsetzen oder Fehler beheben. Nutzen bei Epochen, Batch-Größe, Checkpoints, Grafikspeicher und Trainingsdauer.
---

# Training

- Starten: `.venv/bin/python -m stimmstudio.core.cli` `trainiere <person> <stil> --grundmodell de_DE-thorsten-medium --epochen 2000 --batch 16`
- Stand: `.venv/bin/python -m stimmstudio.core.cli` `status <person> <stil>`
- Anhalten und weiter: `stoppe`, dann `trainiere ... --fortsetzen`
- Fertiges Modell weiter trainieren: `trainiere ... --grundmodell eigenes --epochen N`. Startet mit den Gewichten des letzten Stands, die Epochen zählen neu. `--fortsetzen` gilt nur für angehaltene Läufe.
- Protokoll: `training/training.log`, Kurven: `.venv/bin/tensorboard --logdir stimmen/<person>/<stil>/training`

Das Training läuft losgelöst und überlebt das Schließen der Oberfläche.

`piper_start.py` sperrt dabei den Ruhezustand und legt höchstens etwa 20 Zwischenstände als ONNX unter `export/staende/<start>/` ab. Das Umwandeln läuft auf dem Prozessor.

## Regeln

- Platz zeigen: `.venv/bin/python -m stimmstudio.core.cli` `speicher`. Was löschbar ist, steht in `core/speicher.py`. Das laufende Training und Aufnahmen sind geschützt.
- `--data.vowel_clusters` nicht setzen. Sherpa auf Android kennt nur Einzelzeichen, „ei“, „au“ und „eu“ wären dort falsch.
- Pipers Cache hängt nur an Zeile und Text. `schreibe_metadaten` legt deshalb für jeden Stand der Aufnahmen einen eigenen Cache an. Das nicht umgehen.
- `piper_start.py` speichert nur alle 10 Epochen (je Checkpoint rund 850 MB). Epochen müssen ein Vielfaches von 10 sein.
- 2.000 Epochen sind der Richtwert unter 5 Stunden Audio. Die Lernrate richtet sich nach diesem Wert, deshalb vorher festlegen.
- Bei zu wenig Grafikspeicher Batch halbieren. Gemessene Höchstwerte je Batch stehen in `training/batchspeicher.json` und bei `status`. Gemessen wird, solange die Trainingsseite offen ist.
- Vor einem langen Training nach dem Start fragen: Es belegt die Grafikkarte über Stunden.
