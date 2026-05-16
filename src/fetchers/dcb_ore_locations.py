"""
Extract ore spawn locations from Game2.dcb.

Reads all 49 providerpresets (Stanton/Pyro/Nyx) and follows the chain:
  providerpreset → harvestableGroups → harvestables → harvestable preset filename
  → ore name extracted from filename → relative probability → normalized %

Returns {ore_key: [{place, system, pct}]}
"""
import re
from collections import defaultdict
from pathlib import Path
from src.fetchers.dcb_utils import load_dcb as _load_dcb

# Human-readable name + system for each providerpreset filename stem
_LOCATION_MAP: dict[str, tuple[str, str]] = {
    "hpp_stanton1":    ("ArcCorp",              "Stanton"),
    "hpp_stanton1a":   ("Wala",                 "Stanton"),
    "hpp_stanton1b":   ("Lyria",                "Stanton"),
    "hpp_stanton1c":   ("ArcCorp",              "Stanton"),
    "hpp_stanton1d":   ("ArcCorp",              "Stanton"),
    "hpp_stanton2a":   ("Cellin",               "Stanton"),
    "hpp_stanton2b":   ("Daymar",               "Stanton"),
    "hpp_stanton2c":   ("Yela",                 "Stanton"),
    "hpp_stanton3a":   ("Aberdeen",             "Stanton"),
    "hpp_stanton3b":   ("Arial",                "Stanton"),
    "hpp_stanton4":    ("MicroTech",            "Stanton"),
    "hpp_stanton4a":   ("Calliope",             "Stanton"),
    "hpp_stanton4b":   ("Clio",                 "Stanton"),
    "hpp_stanton4c":   ("Euterpe",              "Stanton"),
    "hpp_lagrange_a":  ("Lagrange A",           "Stanton"),
    "hpp_lagrange_b":  ("Lagrange B",           "Stanton"),
    "hpp_lagrange_c":  ("Lagrange C",           "Stanton"),
    "hpp_lagrange_d":  ("Lagrange D",           "Stanton"),
    "hpp_lagrange_e":  ("Lagrange E",           "Stanton"),
    "hpp_lagrange_f":  ("Lagrange F",           "Stanton"),
    "hpp_lagrange_g":  ("Lagrange G",           "Stanton"),
    "hpp_lagrange_occupied": ("Lagrange (occupé)", "Stanton"),
    "hpp_aaronhalo":         ("Aaron Halo",     "Stanton"),
    "hpp_stanton2c_belt":    ("Yela Belt",      "Stanton"),
    "hpp_resourcerush_gold":            ("Zone événement",    "Stanton"),
    "hpp_resourcerush_gold_highdensity":("Zone événement HD", "Stanton"),
    "asteroidcluster_medium_yield": ("Cluster moyen",   "Stanton"),
    "asteroidcluster_low_yield":    ("Cluster faible",  "Stanton"),
    "hpp_shipgraveyard_001":     ("Cimetière de vaisseaux", "Stanton"),
    "hpp_spacederelict_general": ("Épave spatiale",         "Stanton"),
    "hpp_pyro1":  ("Pyro I",    "Pyro"),
    "hpp_pyro2":  ("Pyro II",   "Pyro"),
    "hpp_pyro3":  ("Pyro III",  "Pyro"),
    "hpp_pyro4":  ("Pyro IV",   "Pyro"),
    "hpp_pyro5a": ("Pyro V-a",  "Pyro"),
    "hpp_pyro5b": ("Pyro V-b",  "Pyro"),
    "hpp_pyro5c": ("Pyro V-c",  "Pyro"),
    "hpp_pyro5d": ("Pyro V-d",  "Pyro"),
    "hpp_pyro5e": ("Pyro V-e",  "Pyro"),
    "hpp_pyro5f": ("Pyro V-f",  "Pyro"),
    "hpp_pyro6":  ("Pyro VI",   "Pyro"),
    "hpp_pyro_akirocluster":        ("Akiro Cluster",    "Pyro"),
    "hpp_pyro_cool01":              ("Ceinture froide 1","Pyro"),
    "hpp_pyro_cool02":              ("Ceinture froide 2","Pyro"),
    "hpp_pyro_warm01":              ("Ceinture chaude 1","Pyro"),
    "hpp_pyro_warm02":              ("Ceinture chaude 2","Pyro"),
    "hpp_pyro_deepspaceasteroids":  ("Espace profond",   "Pyro"),
    "hpp_nyx_keegerbelt":  ("Keeger's Belt", "Nyx"),
    "hpp_nyx_glaciemring": ("Glaciem Ring",  "Nyx"),
}

# Ore name aliases → canonical key matching refinery.json "raw" field stems
_ORE_ALIAS: dict[str, str] = {
    "aluminium": "aluminium",
    "aluminum":  "aluminium",
    "ice":       "ice",
    "silicon":   "silicon",
    "iron":      "iron",
    "copper":    "copper",
    "tin":       "tin",
    "corundum":  "corundum",
    "quartz":    "quartz",
    "gold":      "gold",
    "hephaestanite": "hephaestanite",
    "tungsten":  "tungsten",
    "titanium":  "titanium",
    "agricium":  "agricium",
    "laranite":  "laranite",
    "aslarite":  "aslarite",
    "torite":    "torite",
    "beryl":     "beryl",
    "taranite":  "taranite",
    "bexalite":  "bexalite",
    "borase":    "borase",
    "riccite":   "riccite",
    "ouratite":  "ouratite",
    "lindinium": "lindinium",
    "savrilium": "savrilium",
    "sileron":   "stileron",
    "stileron":  "stileron",
    "quantainium": "quantainium",
    # FPS ores
    "aphorite":  "aphorite",
    "carinite":  "carinite",
    "hadanite":  "hadanite",
    "jaclium":   "jaclium",
    "janalite":  "janalite",
    "saldynium": "saldynium",
    "sadaryx":   "sadaryx",
    "dolivine":  "dolivine",
    "flowstone": "flowstone",
    "feynmaline":"feynmaline",
    "glacosite": "glacosite",
    "beradom":   "beradom",
    "diamond":   "diamond",
    "vlklimpet": "vlklimpet",
    "carinitepure": "carinite",
}

# Regex patterns for different naming conventions used in harvestablepresets:
#   mining_[asteroid][tier]_<ore>   e.g. mining_asteroidcommon_ice
#   mining_[tier]_<ore>             e.g. mining_legendary_quantainium
#   fpsmining_<ore>                 e.g. fpsmining_aphorite
#   groundvehiclemining_<ore>       e.g. groundvehiclemining_beradom
_MINING_RE = re.compile(
    r"mining_(?:asteroid)?(?:common|uncommon|rare|epic|legendary|fps|groundvehicle|surface)?_?(.+)$",
    re.IGNORECASE,
)
_FPS_RE = re.compile(r"fpsmining_(.+)$", re.IGNORECASE)
_ROC_RE = re.compile(r"groundvehiclemining_(.+)$", re.IGNORECASE)

_SKIP_STEMS = {"template", "default", "asteroidlegendary", "asteroidepic",
               "asteroidstype", "asteroiditype", "igneous", "asteroid",
               "goldonly"}  # event-only preset, not a real ore type

# Mining group names that contain actual mining content (not salvage/debris)
_MINING_GROUPS = {
    "spaceship_mineables", "shipminable", "ship_minable",
    "groundvehicle_mineables", "groundminable", "ground_minable",
    "fps_mineables", "fpsminable", "fps_minable",
    "minable", "mining",
}


def _resolve(dcb, obj):
    """Resolve StrongPointer, ClassReference, or GUID."""
    from scdatatools.forge.dftypes import StrongPointer, ClassReference
    if isinstance(obj, (StrongPointer, ClassReference)):
        return obj.reference
    try:
        return dcb.records_by_guid[obj.value]
    except Exception:
        pass
    return None


def _ore_key_from_stem(stem: str) -> str | None:
    """Extract canonical ore key from harvestablepreset filename stem."""
    s = stem.lower()
    raw = None

    for pattern in (_FPS_RE, _ROC_RE, _MINING_RE):
        m = pattern.match(s)
        if m:
            raw = m.group(1).strip("_")
            break

    if not raw or raw in _SKIP_STEMS or len(raw) < 2:
        return None
    return _ORE_ALIAS.get(raw, raw)


def read_ore_locations(dcb_path=None) -> dict[str, list[dict]]:
    """
    Returns {ore_key: [{place, system, pct}]} for all ores found in
    providerpresets. pct = % of that ore in the location's mining pool.
    """
    dcb = _load_dcb(dcb_path)
    if dcb is None:
        return {}

    # ore_key → {(place, system) → total_relative_prob}
    ore_locs: dict[str, dict[tuple[str, str], float]] = defaultdict(lambda: defaultdict(float))
    # (place, system) → total mining prob (for normalization)
    loc_totals: dict[tuple[str, str], float] = defaultdict(float)

    providerpresets = list(dcb.search_filename("*providerpresets/system*", mode="fnmatch"))

    for pp_rec in providerpresets:
        stem = Path(pp_rec.filename).stem
        loc_info = _LOCATION_MAP.get(stem)
        if not loc_info:
            continue
        place, system = loc_info

        groups = pp_rec.properties.get("harvestableGroups") or []
        for group_ref in groups:
            group = _resolve(dcb, group_ref)
            if group is None:
                continue
            gp = group.properties
            group_name = gp.get("groupName", "")

            # Only process mining groups (skip Salvage_*, Harvestables plants, etc.)
            gn_lower = group_name.lower()
            if not any(kw in gn_lower for kw in ("minable", "mining", "fps_mineable", "groundvehicle_mineable", "spaceship_mineable")):
                continue

            harvestables = gp.get("harvestables") or []
            for h_ref in harvestables:
                h = _resolve(dcb, h_ref)
                if h is None:
                    continue
                hp = h.properties
                rel_prob = float(hp.get("relativeProbability") or 0.0)
                if rel_prob <= 0:
                    continue

                # Resolve the harvestable preset
                harvestable_ref = hp.get("harvestable")
                if harvestable_ref is None:
                    continue
                preset_rec = _resolve(dcb, harvestable_ref)
                if preset_rec is None or not hasattr(preset_rec, "filename"):
                    continue

                ore_key = _ore_key_from_stem(Path(preset_rec.filename).stem)
                if not ore_key:
                    continue

                loc_key = (place, system)
                ore_locs[ore_key][loc_key] += rel_prob
                loc_totals[loc_key] += rel_prob

    # Build result: normalize pct within each location's mining pool
    result: dict[str, list[dict]] = {}
    for ore_key, locs in sorted(ore_locs.items()):
        entries = []
        for (place, system), prob in sorted(locs.items(), key=lambda x: -x[1]):
            total = loc_totals[(place, system)]
            pct = round(prob / total * 100) if total > 0 else 0
            entries.append({"place": place, "system": system, "pct": pct})
        result[ore_key] = entries

    return result
