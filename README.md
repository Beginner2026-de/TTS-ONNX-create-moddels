# Stimmstudio

Eigene Stimmen aufnehmen, mit Piper trainieren und auf dem Android-Handy
als Systemstimme nutzen, zuerst für die Navigation mit HERE WeGo.

**Der Weg:** Aufnahmen → Piper-Training → ONNX → Sherpa-Format → TTS-App auf Android → HERE WeGo

HERE WeGo lädt selbst kein ONNX-Modell. Die App nutzt die Sprachausgabe von
Android. Deshalb braucht das Handy eine TTS-App, die das eigene Modell lädt.

## Starten

```sh
./start.sh
```

Beim ersten Start entsteht die `.venv`. Voraussetzungen: Linux, NVIDIA-Grafikkarte,
`uv`, `git`, `gcc` und `ffmpeg`. Alles Weitere lädst du in der Oberfläche unter „Einstellungen“.

## Sprachen

| | Auswahl | Wo einstellen |
|---|---|---|
| **Oberfläche** | Deutsch, English, Español, Français, Italiano, Português (Brasil) | unten links im Fenster |
| **Gesprochene Sprache** | Deutsch, Englisch (USA, Großbritannien), Spanisch, Französisch, Italienisch, Portugiesisch (Brasilien) | beim Anlegen des Sprechstils |

Beide sind unabhängig voneinander. Beim ersten Start gilt die Sprache des Systems. Zu jeder
gesprochenen Sprache gibt es passende Grundmodelle, Vorlesetexte und einen Testsatz. Die
Spracherkennung stellt sich selbst darauf ein. Die Übersetzungen hat noch kein Muttersprachler geprüft.

## Checkliste

Links im Programm stehen die sieben Arbeitsschritte. Was man selten braucht, liegt unten links unter „Einstellungen“.

### Vorab: Handy testen

Vor dem Aufnehmen mit einer fertigen Stimme prüfen, ob die ganze Kette läuft.

- [ ] [VoxSherpa TTS](https://github.com/CodeBySonu95/VoxSherpa-TTS) auf dem Handy installieren
  (Android 11 oder neuer; Alternative: [SherpaTTS](https://github.com/woheller69/ttsengine))
- [ ] Dort eine fertige Piper-Stimme in deiner Sprache laden, auf Deutsch zum Beispiel Thorsten
- [ ] VoxSherpa in den Android-Einstellungen als bevorzugte Sprachausgabe wählen
- [ ] In HERE WeGo eine kurze Route starten: Kommt die Ansage rechtzeitig?

### Einstellungen: Einrichten

- [ ] Alle fünf Prüfungen sind grün
- [ ] Trainingspaket ist installiert

### Einstellungen: Grundmodelle

- [ ] Deine Sprache gewählt und mit „Stimme anhören“ verglichen
- [ ] Ein Modell mit ähnlicher Stimmlage ist geladen, auf Deutsch Thorsten (tiefer) oder Kerstin (höher)
- [ ] Lizenz angesehen, falls du die Stimme weitergeben willst

### Einstellungen: Spracherkennung (freiwillig)

- [ ] Ein Modell geladen, empfohlen ist Whisper small (375 MB)
- [ ] Das gewünschte Modell ist ausgewählt

### Einstellungen: Mikrofon

- [ ] Ruhiger Raum, Mikrofon und Lautsprecher gewählt
- [ ] Aufnahmetaste geprüft: Leertaste, oder über „Taste: …“ eine eigene gewählt
- [ ] Testaufnahme wird als gut bewertet und klingt beim Anhören sauber

### Einstellungen: Speicher

- [ ] Ab und zu nachgesehen, was Platz belegt, und alte Speicherstände gelöscht

### 1. Stimme

- [ ] Person angelegt, Einverständnis liegt vor
- [ ] Sprechstil angelegt, zum Beispiel `Navigation`, mit der richtigen gesprochenen Sprache

### 2. Texte

- [ ] Über „Vorschläge ansehen …“ neue Sätze ausgesucht: links steht, was schon da ist, rechts, was dazukommt
- [ ] Etwa 60 Minuten geplant, Navigation und allgemeine Sätze gemischt
- [ ] Über „Meine Umgebung …“ echte Straßen, Autobahnen und Orte geholt und auf der Karte geprüft, ob die Stelle stimmt
- [ ] Wichtige eigene Ziele von Hand ergänzt
- [ ] Zahlen und Abkürzungen ausgeschrieben

### 3. Aufnahme

- [ ] Ein Satz pro Aufnahme, gleichmäßig gesprochen
- [ ] „Nach einer guten Aufnahme gleich zum nächsten Satz“ eingeschaltet: Mit geladener
  Spracherkennung geht es erst weiter, wenn auch der Text stimmt
- [ ] Mehrere kurze Sitzungen statt einer langen

### 4. Prüfen

- [ ] Alle Aufnahmen sind gut, Problemfälle neu aufgenommen oder gelöscht
- [ ] Orange markierte Stellen angehört (Doppelklick öffnet die Aufnahme)
- [ ] „Vorlesefehler suchen“ ausgeführt (läuft nur auf dem PC)
- [ ] „Rauschen prüfen …“ geöffnet, mit und ohne Filter verglichen
- [ ] „Aufnahmen sichern“ auf ein anderes Laufwerk (`stimmen/` liegt nicht auf GitHub)

### 5. Training

- [ ] Kurzer Probelauf mit 10 Epochen läuft durch
- [ ] Danach „Mein Modell weiter trainieren“ oder wieder ein Grundmodell gewählt
- [ ] Verlauf von Grafikspeicher und Auslastung angesehen: Reicht der Speicher auch für einen größeren Batch?
- [ ] Volles Training mit 2.000 Epochen abgeschlossen

### 6. Modelle

- [ ] Modelle mit eigenem Text verglichen, auch schon während des Trainings
- [ ] Nach dem Anhalten: „Neuesten Stand holen“, falls er noch nicht in der Liste steht
- [ ] Bestes Modell mit „Fürs Handy nehmen“ gewählt
- [ ] Überflüssige Modelle mit „Ausgewählte löschen …“ in den Papierkorb gelegt

### 7. Handy

- [ ] „Wie am Handy anhören“ klingt gut, auch bei „weiter“, „Ausfahrt“ und „Kreuzung“
- [ ] Modell in VoxSherpa importiert (Anleitung unten)
- [ ] Echte Route mit HERE WeGo getestet, als Beifahrer oder zu Fuß

## Modell in VoxSherpa TTS laden

VoxSherpa kann eigene Piper-Modelle laden und sie ganz Android als Stimme anbieten, also auch
HERE WeGo. Nimm dafür die beiden Dateien aus `export/android/`. Die Dateien aus
`export/piper/` funktionieren dort nicht, weil `tokens.txt` fehlt.

1. Der Dateiname nennt Person, Stil, Epoche und Trainingsbeginn, zum Beispiel
   `anna-ruhig_epoche-1300_2027-01-01_22-01.onnx`. So ist er eindeutig, denn VoxSherpa lehnt ein
   zweites Modell mit gleichem Namen ab. Auch `tokens.txt` behält ihren Namen.
2. Beide Dateien aufs Handy kopieren.
3. In VoxSherpa: **Models** → **+** → **Import Local Model**, beide Dateien wählen.
4. Die Sprache der Stimme wählen, für Deutsch **German**. Sonst ordnet Android sie falsch zu.
   Dann das Geschlecht wählen und **Import to Library** antippen.
5. Das Modell in der Liste aktivieren und einen Satz testen.
6. In den Android-Einstellungen unter „Sprachausgabe“ VoxSherpa als bevorzugte Engine wählen.
7. In HERE WeGo eine kurze Route testen.

Geprüft am Quellcode von Version 4.1, noch nicht auf einem Handy getestet.

## Ordner

```text
stimmen/                     nur lokal, nie auf GitHub
└── <person>/
    └── <sprechstil>/        zum Beispiel ruhig, froehlich, navigation
        ├── textplan.txt         alle geplanten Sätze, gemischt
        ├── kategorien.json      Kategorie jedes Satzes
        ├── trainingsdaten/
        │   ├── 0001/        original.wav, audio.wav, text.txt,
        │   │                pruefung.json (Tonprüfung), verstanden.json (Spracherkennung),
        │   │                ohne_filter.wav (nur nach „Rauschen senken“)
        │   └── 0002/
        ├── training/        Checkpoints, Protokoll, batchspeicher.json (Speicher je Batch-Größe)
        └── export/
            ├── staende/     Zwischenstände aus dem Training als ONNX
            ├── piper/       das fürs Handy gewählte Modell als .onnx und .onnx.json für den PC
            ├── android/     dasselbe für das Handy, mit tokens.txt
            └── handy.json   aus welchem Training und welcher Epoche es stammt

grundmodelle/                Kataloge, geladene Checkpoints, fertige Stimmen und Spracherkennung
prompts/<sprache>/           Vorlesetexte und Bausteine für Navigationssätze
stimmstudio/sprachen/        Übersetzungen der Oberfläche
stimmstudio/core/            Logik und Kommandozeile
stimmstudio/gui/             Oberfläche
tools/                       Piper-Quellcode
.claude/skills/              Anleitungen je Arbeitsschritt für Claude Code
```

Aus jedem Sprechstil entsteht ein eigenes Modell.

## Gut zu wissen

- **Auswahl:** Person, Sprechstil und letzter Schritt sind beim nächsten Start wieder da.
- **Umbenennen und löschen:** Beides geht auf der Seite „Stimme“, auch mit F2 und Entf. Umbenennen ändert nur den
  angezeigten Namen, der Ordner behält seinen alten. Gelöschtes liegt im Papierkorb, bis du ihn leerst.
  Das gilt auch für einzelne Aufnahmen auf der Seite „Aufnahme“.
- **Hilfe:** Der Knopf oben rechts (oder F1) erklärt auf jeder Seite alle Einstellungen, zum Beispiel Epochen und Batch.
- **Speicherplatz:** Ein Checkpoint belegt rund 850 MB. Je Trainingslauf bleiben bis zu 6 liegen, also etwa 5 GB.
  Dazu kommen etwa 20 Zwischenstände mit je rund 63 MB. Unter „Einstellungen“, „Speicher“ siehst du alles als Ordnerbaum und
  kannst aufräumen. Gelöschtes kommt in den Papierkorb. Der Platz wird erst frei, wenn du ihn leerst.
- **Meine Umgebung:** Ort oder Postleitzahl reicht. Suche und Kartenbild kommen von OpenStreetMap,
  deine Eingabe geht nur dorthin und wird nicht gespeichert. Die gefundenen Namen liegen in `meine_orte.json`, nur auf dem PC und nie auf GitHub.
- **Text und Aufnahme:** Beide müssen übereinstimmen. Das Training lernt daraus, wie du jeden Laut sprichst.
- **Lizenzen:** Bei jedem Grundmodell steht die Lizenz im Programm. Bei CC BY muss der Name genannt
  werden, bei CC BY-SA gilt dieselbe Lizenz auch für Abwandlungen. Wichtig nur beim Weitergeben.
- **Ruhezustand:** Während des Trainings sperrt das Programm ihn selbst.
- **Dauer:** Mit einer Stunde Aufnahmen und der RTX 2080 Ti grob 20 Stunden (aus einem
  kurzen Probelauf hochgerechnet).
- **Leiste beim Prüfen:** Blau ist schon früher geprüft und wird übersprungen, Grün gerade geprüft, Orange
  auffällig, Grau noch nicht geprüft, Lila noch zu sprechen. Die Maus auf einem Feld zeigt den Satz.
- **Rauschen:** Empfohlen wird der Filter, wenn das Rauschen weniger als 40 dB unter der Stimme liegt und
  er mindestens 2 dB bringt. Schaltet das Headset in Pausen stumm, ist Rauschen unter der Stimme nicht messbar.
- **Verstanden:** Unter dem Satz steht, was die Spracherkennung gehört hat. Sie kann sich auch irren.
- **Markierte Wörter:** Abgeschnittene und übersteuerte Stellen werden gemessen. Wo ein
  verlesenes Wort in der Welle liegt, ist nur geschätzt.
- **Doppellaute:** Die Piper-Option `vowel_clusters` ist absichtlich aus. Sherpa auf
  Android kennt nur Einzelzeichen, „ei“, „au“ und „eu“ wären dort sonst falsch.
- **SherpaTTS:** Laut Entwickler läuft die App ab 2026/2027 nicht mehr auf zertifizierten
  Android-Geräten. Als Ersatz kommt [HayaiTTS](https://github.com/HayaiApp/HayaiTTS)
  infrage. Dort wird das Modell als `.tar.bz2`-Paket importiert.
- **Ohne Oberfläche:** `.venv/bin/python -m stimmstudio.core.cli --help`
- **Tests:** `.venv/bin/python -m pytest`

## Quellen

- Karten- und Ortsdaten: © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright), ODbL
- [Piper-Trainingsanleitung](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/TRAINING.md)
- [Piper-Checkpoints](https://huggingface.co/datasets/rhasspy/piper-checkpoints) und [fertige Piper-Stimmen](https://huggingface.co/rhasspy/piper-voices)
- [Piper-Modelle für Sherpa umwandeln](https://k2-fsa.github.io/sherpa/onnx/tts/piper.html)
- [VoxSherpa TTS: eigene Modelle importieren](https://github.com/CodeBySonu95/VoxSherpa-TTS#model-import-technical-users)
- [Sprachausgabe in HERE WeGo](https://here.freshdesk.com/en/support/solutions/articles/24000067171-what-are-my-options-for-voice-guidance-and-what-are-the-supported-languages-)
- Allgemeine Vorlesetexte: [Piper Recording Studio](https://github.com/rhasspy/piper-recording-studio), MIT-Lizenz
