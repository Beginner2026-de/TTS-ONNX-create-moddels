"""Hilfe zu jedem Schritt: was die Knöpfe und Einstellungen bedeuten."""

from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QWidget

from ..sprache import t
from .bausteine import knopf, reihe

# Kurzname der Seite: (Beschriftung wie auf der Seite, Erklärung)
HILFE: dict[str, list[tuple[str, str]]] = {
    "Einrichten": [
        ("Grafikkarte",
         "Das Training rechnet auf einer NVIDIA-Grafikkarte mit mindestens 8 GB Speicher. Ohne "
         "sie kannst du aufnehmen, aber nicht trainieren."),
        ("Speicherplatz",
         "Ein Training legt mehrere Speicherstände an. Halte mindestens 40 GB frei."),
        ("Trainingspaket installieren",
         "Lädt Piper und PyTorch. Das sind die Programme, die deine Stimme lernen. Nur einmal "
         "nötig."),
        ("Installation reparieren",
         "Steht dort, sobald alles installiert ist. Nur drücken, wenn das Training nicht mehr "
         "startet. Deine Aufnahmen bleiben erhalten."),
    ],
    "Grundmodelle": [
        ("Grundmodell",
         "Eine fertige Stimme, die schon sprechen kann. Das Training formt sie zu deiner um. Das "
         "geht viel schneller, als bei null anzufangen."),
        ("Gesprochene Sprache",
         "Zeigt nur Modelle in dieser Sprache. Nimm die Sprache, die du aufnimmst."),
        ("Stimme anhören",
         "Spielt einen Satz mit dieser Stimme ab. Wähle eine, die deiner Stimmlage ähnelt."),
        ("Herunterladen",
         "Speichert das Modell auf deinem PC. Eins genügt."),
        ("Lizenz",
         "Regelt, was du mit dem Ergebnis darfst. Wichtig wird das erst, wenn du deine Stimme "
         "weitergibst."),
    ],
    "Spracherkennung": [
        ("Spracherkennung",
         "Hört deine Aufnahme ab und vergleicht sie mit dem Text. So fallen Versprecher auf. Für "
         "das Training ist sie nicht nötig."),
        ("Benutztes Modell",
         "Hast du mehrere geladen, wählst du hier, welches zuhört."),
        ("Herunterladen",
         "Größere Modelle verstehen meist genauer, brauchen aber mehr Platz und Zeit. Eins "
         "genügt."),
    ],
    "Speicher": [
        ("Spracherkennung und Grundmodelle",
         "Aus dem Internet geladen. Gelöschte kannst du jederzeit neu herunterladen."),
        ("Erzeugte Modelle",
         "Die fertigen Stimmen zum Anhören, dieselben wie im Schritt „Modelle“. Jede belegt rund "
         "63 MB."),
        ("Speicherstände aus dem Training",
         "Auch Checkpoints genannt. Damit lernt deine Stimme später weiter. Jeder belegt rund "
         "850 MB. Behalte bei deinem neuesten Training den letzten Stand, die übrigen kannst du "
         "meist löschen."),
        ("Ausgewählte löschen …",
         "Legt alles Angehakte nach Rückfrage in den Papierkorb. Der Platz wird erst frei, wenn "
         "du den Papierkorb leerst. Aufnahmen lassen sich hier nicht löschen."),
        ("Ordner öffnen",
         "Zeigt den Ordner des angeklickten Eintrags."),
    ],
    "Stimme": [
        ("Person",
         "Die Person, deren Stimme gelernt wird. Jede Person bekommt einen eigenen Ordner auf "
         "deinem PC."),
        ("Zustimmung",
         "Der Haken ist Pflicht. Eine fremde Stimme darfst du nur nachbilden, wenn die Person es "
         "erlaubt hat."),
        ("Anlegen",
         "Erstellt den Ordner mit dem eingetippten Namen. Ein Sprechstil kommt immer zur "
         "ausgewählten Person."),
        ("Sprechstil",
         "Die Art, wie du sprichst, zum Beispiel ruhig oder fröhlich. Jeder Stil hat eigene "
         "Aufnahmen und wird ein eigenes Modell. Für den Anfang reicht einer."),
        ("Gesprochene Sprache",
         "Bestimmt die Vorlesetexte, die Aussprache und die passenden Grundmodelle. Wähle sie "
         "vor dem Anlegen."),
        ("Umbenennen …",
         "Ändert den Namen der angeklickten Person oder des Sprechstils. Aufnahmen, Modelle und "
         "ein laufendes Training bleiben unberührt. Der Ordner auf der Festplatte behält seinen "
         "alten Namen."),
        ("Löschen …",
         "Legt die angeklickte Person oder den Sprechstil nach Rückfrage in den Papierkorb, mit "
         "allen Aufnahmen und Modellen. Endgültig weg ist es erst, wenn du den Papierkorb leerst."),
        ("Löschen rückgängig",
         "Erscheint nach dem Löschen und holt alles zurück. Nach einem Neustart des Programms "
         "geht das nur noch direkt im Papierkorb."),
    ],
    "Mikrofon": [
        ("Aufnehmen mit",
         "Das Mikrofon für alle Aufnahmen. Bleib bei einem, sonst klingen die Aufnahmen "
         "unterschiedlich."),
        ("Abspielen über",
         "Lautsprecher oder Kopfhörer zum Anhören. Kopfhörer zeigen Rauschen deutlicher."),
        ("Testaufnahme starten",
         "Nimm einen Satz auf. Danach steht dort, ob Lautstärke und Rauschen passen. Sie wird "
         "nicht fürs Training benutzt."),
        ("Aufnahmetaste",
         "Mit dieser Taste startest und stoppst du die Aufnahme. Zum Ändern anklicken und die "
         "neue Taste drücken."),
    ],
    "Texte": [
        ("Kategorie",
         "Links wählst du, welche Art von Sätzen du siehst. Gemischte Kategorien lassen die "
         "Stimme natürlicher klingen."),
        ("Jede Länge",
         "Kurze Sätze haben bis 6 Wörter, mittlere 7 bis 11, lange ab 12. Eine Mischung ist am "
         "besten."),
        ("Vorschläge ansehen …",
         "Zeigt so viele neue Sätze, wie links eingestellt sind, und daneben, was du schon hast. "
         "Erst wenn du bestätigst, kommen sie dazu."),
        ("Farben im Textfeld",
         "Grün hast du schon aufgenommen, Weiß fehlt noch. Blau hinterlegt ist, was du gerade "
         "hinzugefügt hast."),
        ("Meine Umgebung …",
         "Lädt Straßen und Orte aus deiner Gegend und macht daraus Navigationssätze. Dort trägst "
         "du auch eigene Ziele ein."),
        ("Laute prüfen",
         "Zählt, ob jeder Laut deiner Sprache oft genug vorkommt, und schlägt passende Sätze "
         "vor. Seltene Laute klingen später sonst unsauber."),
        ("Aufräumen …",
         "Entfernt nach Rückfrage doppelte Sätze und leere Ordner. Aufnahmen werden nie "
         "gelöscht."),
    ],
    "Aufnahme": [
        ("Satzauswahl",
         "Oben steht der nächste offene Satz. In der Liste findest du auch alle fertigen "
         "Aufnahmen."),
        ("Aufnehmen",
         "Startet und stoppt die Aufnahme. Lies genau den Text vor, denn das Training lernt aus "
         "Text und Ton zusammen."),
        ("Nach einer guten Aufnahme gleich zum nächsten Satz",
         "Mit Haken geht es von selbst weiter, sobald die Aufnahme geprüft und in Ordnung ist. "
         "Bei einem Fehler bleibt der Satz stehen."),
        ("Mikrofon …",
         "Öffnet die Einstellungen für Mikrofon und Lautsprecher. „Fertig“ bringt dich hierher "
         "zurück."),
        ("Auswahl behalten",
         "Markiere mit der Maus einen Bereich in der Welle. Alles außerhalb wird abgeschnitten."),
        ("Rauschen senken",
         "Macht gleichmäßiges Rauschen leiser. Ein ruhiger Raum ist besser als nachträgliches "
         "Filtern."),
        ("Lautstärke anpassen",
         "Bringt eine zu leise oder zu laute Aufnahme auf die passende Lautstärke."),
        ("Original zurückholen",
         "Macht alle Bearbeitungen rückgängig. Die erste Fassung bleibt immer gespeichert."),
        ("Löschen",
         "Legt diese Aufnahme mit ihrem Text in den Papierkorb. Von dort kannst du sie "
         "zurückholen, bis du ihn leerst."),
    ],
    "Prüfen": [
        ("Farben der Leiste",
         "Jedes Feld ist eine Aufnahme. Grün: gerade geprüft. Blau: schon früher geprüft und "
         "übersprungen. Orange: bitte anhören. Grau: noch nicht geprüft. Lila: geplanter Satz, den "
         "du noch sprechen musst. Halte die Maus auf ein Feld, dann siehst du den Satz."),
        ("Neu prüfen",
         "Prüft Länge, Lautstärke und Rauschen. Unveränderte Aufnahmen werden übersprungen."),
        ("Vorlesefehler suchen",
         "Die Spracherkennung hört neue Aufnahmen ab und meldet, wo Text und Gesprochenes nicht "
         "passen. Sie kann sich irren, hör selbst nach."),
        ("Rauschen prüfen …",
         "Zeigt in einer Tabelle, wie stark jede Aufnahme rauscht. Du hörst sie mit und ohne "
         "Filter und kannst alle filtern, bei denen es sich lohnt. Jeder Filter lässt sich dort "
         "zurücknehmen."),
        ("Aufnahmen sichern …",
         "Speichert alle Aufnahmen und Texte als ZIP-Datei. Am besten auf ein anderes Laufwerk, "
         "denn neu einsprechen dauert lange."),
    ],
    "Training": [
        ("Erster Versuch",
         "Stell 10 Epochen ein, lass Batch auf 16 und starte. So siehst du schnell, ob alles "
         "läuft. Die Stimme klingt danach noch kaum nach dir. Danach stellst du 2000 ein und "
         "startest neu."),
        ("Grundmodell",
         "Die fertige Stimme, von der das Training startet. Nimm eine mit ähnlicher Stimmlage."),
        ("Mein Modell weiter trainieren",
         "Steht in derselben Liste, sobald du einmal trainiert hast. Die Stimme lernt dann von "
         "ihrem letzten Stand weiter, auch mit neuen Aufnahmen. Die Epochen zählen dabei wieder "
         "ab null und kommen dazu."),
        ("Epochen:",
         "Eine Epoche heißt: Das Programm hat alle deine Aufnahmen einmal durchgelernt. Es ist "
         "wie beim Vokabellernen, erst viele Wiederholungen bringen es. 2000 ist ein guter "
         "Richtwert. Mehr dauert länger und klingt nicht immer besser."),
        ("Batch",
         "So viele Aufnahmen lernt das Programm gleichzeitig. Bei 250 Aufnahmen und Batch 16 "
         "sind das etwa 15 Schritte je Epoche. Lass 16 stehen. Bricht das Training wegen zu "
         "wenig Grafikspeicher ab, nimm 8, dann 4."),
        ("Training starten",
         "Beginnt ein Training mit dem gewählten Modell. Es kann viele Stunden dauern und belegt "
         "die Grafikkarte. Das Fenster darfst du schließen."),
        ("Anhalten",
         "Stoppt das Training. Gespeichert wird alle 10 Epochen, der Rest seit dem letzten "
         "Speichern geht verloren."),
        ("Fortsetzen",
         "Macht ein angehaltenes Training weiter. Es gilt die Epochenzahl vom ersten Start."),
        ("Grafikspeicher in GB",
         "Der Speicher der Grafikkarte. Ist er voll, bricht das Training ab. Ein größerer Batch "
         "braucht mehr davon. Auch der Desktop und der Browser belegen einen Teil."),
        ("Auslastung der Grafikkarte in %",
         "Wie stark die Karte rechnet. Beim Training ist ein hoher Wert gut. Kurze Einbrüche sind "
         "normal, zum Beispiel beim Speichern."),
        ("Speicher je Batch-Größe",
         "Jede Batch-Größe, mit der du trainierst, bekommt einen Balken, sobald diese Seite dabei "
         "offen ist. Der dunkle Rest zeigt, wie viel die Karte insgesamt hat."),
    ],
    "Modelle": [
        ("Name des Modells",
         "Die Epoche sagt, wie lange die Stimme schon gelernt hatte. Dahinter steht, wann dieses "
         "Training begonnen hat. Genau so heißt das Modell auch im Schritt „Handy“."),
        ("Ausgewählte nacheinander anhören",
         "Spricht deinen Text mit jedem angehakten Modell. Achte auf Aussprache, Betonung und "
         "Rauschen."),
        ("Fürs Handy nehmen",
         "Bereitet genau dieses Modell für dein Handy vor. Nimm das, was dir am besten gefällt, "
         "nicht automatisch das letzte."),
        ("Neuesten Stand holen",
         "Das Training legt nur ab und zu ein Modell zum Anhören ab. Damit bekommst du den "
         "letzten Speicherstand sofort, zum Beispiel nach dem Anhalten."),
        ("Ausgewählte löschen …",
         "Legt die angehakten Modelle in den Papierkorb. Vorher siehst du noch einmal, welche das "
         "sind. Das Modell fürs Handy ist eine eigene Kopie und bleibt erhalten, auch wenn du "
         "seinen Eintrag löschst."),
        ("Anderes ONNX laden …",
         "Öffnet eine Piper-Stimme von deinem PC zum Mitvergleichen. ONNX ist das Dateiformat "
         "der fertigen Stimme."),
    ],
    "Handy": [
        ("Wie am Handy anhören",
         "Spielt deinen Text so ab, wie die Android-App ihn spricht. Achte auf „ei“, „au“ und "
         "„eu“. Klingt das gut, passt es auch am Handy."),
        ("Datei mit .onnx",
         "Deine fertige Stimme. Im Namen stehen Person, Sprechstil, Epoche und Beginn des "
         "Trainings. So erkennst du sie am Handy wieder."),
        ("tokens.txt",
         "Die Liste der Laute, die zur Stimme gehört. Ohne sie lässt sich die Stimme am Handy "
         "nicht laden. Den Namen nicht ändern."),
        ("Ordner öffnen",
         "Zeigt beide Dateien auf deinem PC, damit du sie aufs Handy kopieren kannst."),
        ("VoxSherpa-Seite öffnen",
         "Öffnet die Internetseite der App, die deine Stimme am Handy spricht."),
    ],
}


class Hilfefenster(QDialog):
    """Bleibt neben dem Programm offen, damit man beim Lesen einstellen kann."""

    def __init__(self, eltern: QWidget) -> None:
        super().__init__(eltern)
        self.setObjectName("inhalt")
        self.resize(560, 640)
        self.inhalt = QTextBrowser()
        aufbau = QVBoxLayout(self)
        aufbau.setContentsMargins(20, 20, 20, 20)
        aufbau.addWidget(self.inhalt)
        aufbau.addLayout(reihe(None, knopf(t("Schließen"), self.close)))

    def zeige(self, kurz: str) -> None:
        self.setWindowTitle(t("Hilfe: {seite}", seite=t(kurz)))
        self.inhalt.setHtml(f"<h2>{t(kurz)}</h2>" + "".join(
            f'<p style="margin-bottom:14px"><b style="color:#8fbaff">{t(name).rstrip(" :…")}</b><br>'
            f"{t(erklaerung)}</p>" for name, erklaerung in HILFE[kurz]))
