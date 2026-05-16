"""
Extract all stations with refinery service from Game2.dcb.

Detection strategy:
  - Primary: StarMapObject amenity GUID for "Refinery" across ALL starmap paths
    (broadened from *starmap/pu* to *starmap/* to cover Nyx and any future systems)
  - Fallback: hardcoded list for stations confirmed in-game but missing the DCB
    amenity entry (currently only Levski — verify and remove when CIG fixes the data)
"""
import re
from pathlib import Path
from src.fetchers.dcb_utils import load_dcb as _load_dcb

REFINERY_AMENITY_GUID = "7618a59c-75f4-4f63-9c51-d39c3cc58a75"

# Display names for stations that follow the code pattern
_STATION_NAMES: dict[str, str] = {
    # Stanton — ArcCorp
    "ARC-L1": "Wide Forest Station",
    "ARC-L2": "Lively Pathway Station",
    "ARC-L4": "Faint Glen Station",
    # Stanton — Crusader
    "CRU-L1": "Ambitious Dream Station",
    # Stanton — Hurston
    "HUR-L1": "Good Deal Station",
    "HUR-L2": "Faithful Dream Station",
    # Stanton — MicroTech
    "MIC-L1": "Shallow Frontier Station",
    "MIC-L2": "Long Forest Station",
    "MIC-L5": "Modern Icebox Station",
    # Pyro — named stations
    "P2-L4":  "Checkmate",
    "P6-LEO": "Ruin Station",
}

_STANTON_PLANETS = {
    "arc": ("ArcCorp",   "ARC"),
    "cru": ("Crusader",  "CRU"),
    "hur": ("Hurston",   "HUR"),
    "mic": ("MicroTech", "MIC"),
}

_PYRO_PLANETS = {
    "p1": "Pyro I",
    "p2": "Pyro II",
    "p3": "Pyro III",
    "p4": "Pyro IV",
    "p5": "Pyro V",
    "p6": "Pyro VI",
}

# Named stations that don't follow the Lagrange/LEO/JP pattern.
# These are resolved when the DCB amenity GUID scan finds a matching filename.
_NAMED_STATIONS: dict[str, dict] = {
    "levski": {"code": "LEVSKI",   "name": "Levski",   "planet": "Delamar", "system": "Nyx",     "lagrange": "GROUND"},
}

# Stations confirmed to have an in-game refinery but with NO amenity GUID in the DCB.
# Verify each entry against the live game before adding here.
_MISSING_AMENITY_STATIONS: list[dict] = [
    {"code": "LEVSKI", "name": "Levski", "planet": "Delamar", "system": "Nyx", "lagrange": "GROUND"},
]


def _parse_station(filename: str) -> dict | None:
    """Map a DCB record filename to station metadata. Returns None if unrecognised."""
    stem = Path(filename).stem.lower()
    if not stem.startswith("rr_"):
        return None
    if "_clinic" in stem or "_doctor" in stem:
        return None

    code_raw = stem[3:]  # strip leading "rr_"

    # Jump-point connectors: never real service stations, skip even if DCB gives them a refinery amenity
    if code_raw.startswith("jp_"):
        return None

    # Pyro low-orbit: rr_p2_leo, rr_p3_leo, rr_p6_leo
    m = re.match(r"^(p\d)_leo$", code_raw)
    if m:
        pk   = m.group(1)
        code = f"{pk.upper()}-LEO"
        return {"code": code, "name": _STATION_NAMES.get(code, ""),
                "planet": _PYRO_PLANETS.get(pk, f"Pyro {pk[1]}"),
                "system": "Pyro", "lagrange": "LEO"}

    # Pyro Lagrange: rr_p1_l2, rr_p2_l4, …
    m = re.match(r"^(p\d)_(l\d)$", code_raw)
    if m:
        pk, lag = m.group(1), m.group(2).upper()
        code    = f"{pk.upper()}-{lag}"
        return {"code": code, "name": _STATION_NAMES.get(code, ""),
                "planet": _PYRO_PLANETS.get(pk, f"Pyro {pk[1]}"),
                "system": "Pyro", "lagrange": lag}

    # Stanton Lagrange: rr_arc_l1, rr_cru_l4, rr_hur_l3, rr_mic_l5, …
    m = re.match(r"^(arc|cru|hur|mic)_(l\d)$", code_raw)
    if m:
        pk, lag               = m.group(1), m.group(2).upper()
        planet_name, prefix   = _STANTON_PLANETS[pk]
        code                  = f"{prefix}-{lag}"
        return {"code": code, "name": _STATION_NAMES.get(code, ""),
                "planet": planet_name, "system": "Stanton", "lagrange": lag}

    # Named stations (Levski, etc.)
    named = _NAMED_STATIONS.get(code_raw)
    if named:
        return named

    return None


def read_refinery_stations(dcb_path=None) -> list[dict]:
    """
    Return a sorted list of stations with refinery service:
      {code, name, planet, system, lagrange}
    """
    dcb = _load_dcb(dcb_path)
    if dcb is None:
        return []

    seen: set[str]     = set()
    stations: list[dict] = []

    # Primary signal: StarMapObject amenity GUID across ALL starmap paths
    for rec in dcb.search_filename("*starmap/*", mode="fnmatch"):
        if rec.type != "StarMapObject":
            continue
        try:
            props = rec.properties
            if props.get("hideInStarmap"):
                continue
            amenities = props.get("amenities", [])
            ids = {str(a).replace("reference:", "").strip() for a in amenities}
            if REFINERY_AMENITY_GUID not in ids:
                continue
            parsed = _parse_station(rec.filename)
            if parsed and parsed["code"] not in seen:
                seen.add(parsed["code"])
                stations.append(parsed)
        except Exception:
            continue

    # Fallback: stations confirmed in-game but missing the DCB amenity entry
    for s in _MISSING_AMENITY_STATIONS:
        if s["code"] not in seen:
            seen.add(s["code"])
            stations.append(s)

    _SYSTEM_ORDER = {"Stanton": 0, "Pyro": 1, "Nyx": 2}
    _PLANET_ORDER = {"Jump Points": 99}

    def _sort_key(s: dict):
        return (
            _SYSTEM_ORDER.get(s["system"], 9),
            _PLANET_ORDER.get(s["planet"], 0),
            s["planet"],
            s["lagrange"],
            s["code"],
        )

    stations.sort(key=_sort_key)
    return stations
