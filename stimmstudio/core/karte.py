"""Straßen, Autobahnen und Orte aus der Umgebung, geladen von OpenStreetMap.

Die Adresse geht nur zur Suche an OpenStreetMap und wird nicht gespeichert.
"""

import functools
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request

from .. import pfade
from ..sprache import t
from .projekt import lies_json, schreibe_json

SUCHE = "https://nominatim.openstreetmap.org/search"
KARTEN = ("https://overpass-api.de/api/interpreter",
          "https://overpass.private.coffee/api/interpreter")
KACHEL = "https://tile.openstreetmap.org/{}/{}/{}.png"
KOPF = {"User-Agent": "tts-recording-app/1.0"}
RANG = {"primary": 1, "trunk": 1, "secondary": 1.5, "tertiary": 3}
HOECHSTENS = {"strassen": 150, "orte": 60, "autobahnen": 15, "bundesstrassen": 15,
              "ausfahrten": 50, "kreuze": 15}


def _hole(url: str, daten: dict | None, frist: int) -> bytes:
    koerper = urllib.parse.urlencode(daten).encode() if daten else None
    anfrage = urllib.request.Request(url, koerper, KOPF)
    with urllib.request.urlopen(anfrage, timeout=frist) as antwort:
        return antwort.read()


def _lade(url: str, daten: dict | None = None, frist: int = 30) -> object:
    return json.loads(_hole(url, daten, frist))


@functools.lru_cache(300)
def kachel(zoom: int, x: int, y: int) -> bytes:
    """Ein Kartenbild, je Programmlauf nur einmal geladen."""
    return _hole(KACHEL.format(zoom, x, y), None, 8)


def punkte_je_km(lat: float, zoom: int) -> float:
    return 256 * 2 ** zoom / (40075 * math.cos(math.radians(lat)))


def zoomstufe(lat: float, km: float, hoehe: int) -> int:
    """Größte Stufe, bei der der ganze Umkreis ins Bild passt."""
    return max(1, math.floor(math.log2(hoehe / (2 * km) / punkte_je_km(lat, 0))))


def kacheln(lat: float, lon: float, zoom: int, breite: int, hoehe: int) -> list[tuple]:
    """((zoom, x, y), links, oben) für jedes Kartenbild rund um den Ort in der Mitte."""
    n = 2 ** zoom
    links = (lon + 180) / 360 * n * 256 - breite / 2
    oben = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n * 256 - hoehe / 2
    return [((zoom, x % n, y), x * 256 - links, y * 256 - oben)
            for y in range(max(0, int(oben // 256)), min(n - 1, int((oben + hoehe) // 256)) + 1)
            for x in range(int(links // 256), int((links + breite) // 256) + 1)]


def _abfrage(lat: float, lon: float, km: int) -> str:
    def um(radius: float) -> str:
        return f"(around:{int(radius * 1000)},{lat:.4f},{lon:.4f})"
    return f"""[out:json][timeout:60];
(
  way[highway~"^(motorway|trunk)$"][ref]{um(km)};
  way[highway~"^(primary|secondary)$"][name]{um(km)};
  way[highway=tertiary][name]{um(min(km, 8))};
  node[highway=motorway_junction][name]{um(km)};
  node[place~"^(city|town)$"][name]{um(min(km * 2, 120))};
  node[place~"^(village|suburb)$"][name]{um(min(km / 2, 10))};
);
out tags center;"""


def _entfernung(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Kilometer, genau genug zum Sortieren."""
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371 * math.hypot(x, math.radians(b[0] - a[0]))


def werte_aus(elemente: list[dict], mitte: tuple[float, float]) -> dict[str, list[str]]:
    """Sortiert nach Nähe und Wichtigkeit, jeden Namen nur einmal."""
    funde: dict[str, dict[str, float]] = {art: {} for art in HOECHSTENS}

    def merke(art: str, name: str, wert: float) -> None:
        funde[art][name] = min(wert, funde[art].get(name, math.inf))

    for e in elemente:
        angaben, ort = e.get("tags", {}), e.get("center", e)
        if "lat" not in ort:
            continue
        weit = _entfernung(mitte, (ort["lat"], ort["lon"]))
        name, klasse = angaben.get("name", ""), angaben.get("highway", "")
        if "place" in angaben:
            gross = {"city": 0.3, "town": 0.7, "village": 2}.get(angaben["place"], 4)
            merke("orte", name, (weit + 2) * gross)
        elif klasse == "motorway_junction":
            for teil in filter(None, map(str.strip, name.split(";"))):
                kreuz = re.match(r"(Autobahn)?(kreuz|dreieck)\b", teil, re.IGNORECASE)
                merke("kreuze" if kreuz else "ausfahrten", teil, weit)
        else:
            for nummer in angaben.get("ref", "").split(";"):
                if re.match(r"[A-Z]{1,3}[ -]?\d", nummer.strip()) and klasse in ("motorway", "trunk", "primary"):
                    merke("autobahnen" if klasse == "motorway" else "bundesstrassen",
                          nummer.strip(), weit)
            if name and klasse in RANG:
                merke("strassen", name, (weit + 0.5) * RANG[klasse])
    return {art: sorted(namen, key=namen.get)[:HOECHSTENS[art]] for art, namen in funde.items()}


def _keine_antwort() -> RuntimeError:
    return RuntimeError(t("OpenStreetMap antwortet gerade nicht. Bitte später noch einmal versuchen."))


def finde(adresse: str) -> list[dict]:
    """Passende Stellen, die beste zuerst. Nichts davon wird gespeichert."""
    if not adresse.strip():
        raise ValueError(t("Gib eine Adresse oder einen Ort ein."))
    try:
        treffer = _lade(SUCHE + "?" + urllib.parse.urlencode(
            {"q": adresse.strip(), "format": "jsonv2", "limit": 5, "addressdetails": 1}))
    except OSError as fehler:
        raise _keine_antwort() from fehler
    if not treffer:
        raise ValueError(t("Diese Adresse wurde nicht gefunden."))
    orte = []
    for eintrag in treffer:
        a = eintrag.get("address", {})
        gegend = next((a[k] for k in ("city", "town", "village", "municipality", "county") if k in a),
                      eintrag.get("name", ""))
        orte.append({"name": eintrag.get("display_name", gegend), "gegend": gegend,
                     "lat": float(eintrag["lat"]), "lon": float(eintrag["lon"])})
    return orte


def lade(ort: dict, umkreis: int = 25) -> dict:
    """Holt Straßen und Orte rund um eine Stelle und merkt sie sich nur auf diesem PC."""
    mitte = ort["lat"], ort["lon"]
    try:
        for nummer, server in enumerate(KARTEN, 1):
            try:
                antwort = _lade(server, {"data": _abfrage(*mitte, umkreis)}, 90)
                if antwort["elements"] or not antwort.get("remark"):
                    break
                raise OSError(antwort["remark"])  # Der Server hat selbst abgebrochen.
            except (OSError, ValueError):
                if nummer == len(KARTEN):
                    raise
    except OSError as fehler:
        raise _keine_antwort() from fehler
    daten = {"ziele": ziele(), "gegend": ort["gegend"], "umkreis": umkreis}
    daten |= werte_aus(antwort["elements"], mitte)
    if not daten["strassen"] and not daten["orte"]:
        raise ValueError(t("In diesem Umkreis wurde nichts gefunden. Wähle einen größeren."))
    schreibe_json(pfade.KARTE, daten)
    return daten


def suche(adresse: str, umkreis: int = 25) -> dict:
    return lade(finde(adresse)[0], umkreis)


def _gemerkt() -> dict:
    try:
        return lies_json(pfade.KARTE)
    except (OSError, ValueError):
        return {}


def umgebung() -> dict:
    """Geladene Straßen und Orte, leer, solange keine geladen sind."""
    daten = _gemerkt()
    return daten if "strassen" in daten else {}


def ziele() -> list[str]:
    """Eigene Ziele wie „Arbeit“ oder „Oma“."""
    return _gemerkt().get("ziele", [])


def setze_ziele(namen: list[str]) -> None:
    sauber = list(dict.fromkeys(" ".join(n.split()) for n in namen if n.strip()))
    if sauber != ziele():
        schreibe_json(pfade.KARTE, _gemerkt() | {"ziele": sauber})


def vergiss() -> None:
    """Löscht die Umgebung. Die selbst eingetragenen Ziele bleiben."""
    eigene = ziele()
    pfade.KARTE.unlink(missing_ok=True)
    setze_ziele(eigene)
