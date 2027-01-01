"""Zeigt fehlende, überflüssige und fehlerhafte Übersetzungen der Oberfläche."""

import ast
import json
import re
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
PAKET = WURZEL / "stimmstudio"
sys.path.insert(0, str(WURZEL))


def schluessel() -> list[str]:
    """Alle deutschen Texte, die angezeigt werden."""
    from stimmstudio.core import erkennung, grundmodelle, markierung, texte
    from stimmstudio.gui.seiten import SEITEN
    from stimmstudio.gui.hilfe import HILFE
    from stimmstudio.gui.leiste import NAMEN
    from stimmstudio.gui.rauschen import URTEILE
    from stimmstudio.gui.seiten.texte import KEINE

    gefunden = [*texte.THEMEN.values(), *(name for name, *_ in texte.LAENGEN.values()), KEINE, *NAMEN,
                *markierung.HINWEISE.values(), *(name for name, _ in URTEILE.values())]
    gefunden += [m.beschreibung for m in [*grundmodelle.katalog(), *erkennung.katalog()]]
    gefunden += [x for zeilen in HILFE.values() for zeile in zeilen for x in zeile]
    for seite in SEITEN:
        gefunden += [seite.titel, seite.kurz, seite.hinweis, getattr(seite, "anleitung", "")]
    for datei in sorted(PAKET.rglob("*.py")):
        for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
            if (isinstance(knoten, ast.Call) and getattr(knoten.func, "id", "") == "t"
                    and isinstance(knoten.args[0], ast.Constant)):
                gefunden.append(knoten.args[0].value)
    return list(dict.fromkeys(g for g in gefunden if g))


def platzhalter(text: str) -> list[str]:
    return sorted(re.findall(r"{[^}]+}", text))


def fehler(datei: Path) -> list[str]:
    texte, soll = json.loads(datei.read_text(encoding="utf-8")), schluessel()
    return (
        [f"fehlt: {s}" for s in soll if not texte.get(s)]
        + [f"überflüssig: {s}" for s in texte if s not in soll]
        + [f"Platzhalter: {s}" for s in soll
           if s in texte and platzhalter(s) != platzhalter(texte[s])]
    )


if __name__ == "__main__":
    funde = {d.name: fehler(d) for d in sorted((PAKET / "sprachen").glob("*.json"))}
    for name, zeilen in funde.items():
        print(f"{name}: {len(zeilen)} Probleme", *zeilen, sep="\n  ")
    sys.exit(any(funde.values()))
