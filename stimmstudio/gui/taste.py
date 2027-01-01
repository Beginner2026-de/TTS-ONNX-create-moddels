"""Frei wählbare Taste zum Starten und Stoppen der Aufnahme."""

from collections.abc import Callable

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QPushButton, QWidget

from ..core import einstellungen
from ..sprache import t

STANDARD = "Space"
NUR_ZUSATZ = {Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_AltGr,
              Qt.Key.Key_Meta, Qt.Key.Key_CapsLock, Qt.Key.Key_NumLock, Qt.Key.Key_unknown}


class Aufnahmetaste(QPushButton):
    """Zeigt die Taste und merkt sich nach einem Klick die nächste gedrückte."""

    def __init__(self, seite: QWidget, aktion: Callable[[], None]) -> None:
        super().__init__()
        self._wartet = False
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setToolTip(t("Anklicken und die gewünschte Taste drücken. Esc bricht ab."))
        # Gilt im ganzen Fenster, aber nur solange die Seite sichtbar ist.
        self._kuerzel = QShortcut(seite)
        self._kuerzel.setAutoRepeat(False)  # Gedrückt halten soll nicht gleich wieder stoppen.
        self._kuerzel.activated.connect(aktion)
        self.clicked.connect(self._warte)
        self.lade()

    @property
    def name(self) -> str:
        folge = self._kuerzel.key()
        if folge == QKeySequence(STANDARD):
            return t("Leertaste")
        return folge.toString(QKeySequence.SequenceFormat.NativeText)

    def lade(self) -> None:
        self._wartet = False
        folge = QKeySequence(str(einstellungen.lies("aufnahmetaste", STANDARD)))
        self._kuerzel.setKey(folge if folge.toString() else QKeySequence(STANDARD))
        self.setText(t("Taste: {taste}", taste=self.name))

    def _warte(self) -> None:
        self._wartet = True
        self.setText(t("Taste drücken …"))

    def event(self, ereignis: QEvent) -> bool:
        if self._wartet and ereignis.type() == QEvent.Type.ShortcutOverride:
            ereignis.accept()  # Sonst startet die bisherige Taste eine Aufnahme.
            return True
        if self._wartet and ereignis.type() == QEvent.Type.KeyPress:  # auch Tab
            self._gedrueckt(ereignis)
            return True
        return super().event(ereignis)

    def _gedrueckt(self, ereignis) -> None:
        if ereignis.key() in NUR_ZUSATZ or not ereignis.key():
            return
        if ereignis.key() != Qt.Key.Key_Escape:
            zusatz = ereignis.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
            folge = QKeySequence(zusatz.value | ereignis.key())
            einstellungen.setze("aufnahmetaste", folge.toString())
        self.lade()

    def focusOutEvent(self, ereignis) -> None:
        if self._wartet:
            self.lade()
        super().focusOutEvent(ereignis)
