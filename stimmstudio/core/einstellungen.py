"""Kleine Vorlieben wie Mikrofon, Lautsprecher und geladene Modelle."""

from .. import pfade
from .projekt import lies_json, schreibe_json


def alle() -> dict:
    try:
        return lies_json(pfade.EINSTELLUNGEN)
    except (OSError, ValueError):
        return {}


def lies(name: str, vorgabe=None):
    return alle().get(name, vorgabe)


def setze(name: str, wert) -> None:
    schreibe_json(pfade.EINSTELLUNGEN, alle() | {name: wert})
