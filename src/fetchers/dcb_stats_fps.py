"""
Extract FPS weapon stats from Game2.dcb.

For each base weapon variant extracts:
  display_type   — Rifle / Pistol / Shotgun / SMG / Sniper / LMG / etc.
  fire_rate      — rounds per minute (highest across fire modes)
  fire_modes     — list of mode names (Rapid / Single / Burst)
  pellet_count   — pellets per shot (>1 = shotgun spread)
  ammo_count     — magazine capacity (from linked *_mag record)
  max_restocks   — max spare magazines
  manufacturer   — 4-letter prefix from class_name (BEHR, VOLT, KSAR …)
  ammo_type      — Ballistic / Energy / Laser / etc.  (from filename)
"""
import re
from pathlib import Path
from src.fetchers.dcb_utils import load_dcb as _load_dcb_shared

# Suffixes that indicate a non-base variant — skip these
_SKIP_SUFFIXES = (
    "_prop", "_tint", "_skin", "_mat", "_black", "_white", "_grey", "_gray",
    "_red", "_blue", "_green", "_gold", "_orange", "_tan", "_camo",
    "_luminalia", "_xenothreat", "_collector", "_reward", "_store",
    "_iae", "_concierge", "_invictus", "_subscriber", "_kickstarter",
    "_bco", "_imp", "_cen", "_shin", "_npc", "_ai_", "_invis",
    "_firerats", "_horizon", "_dark", "_light_", "_pale", "_worn",
    "_dirtied", "_scuffed", "_battle", "_ghost", "_pirate",
    "_adult", "_juvenile", "_juvi", "_old", "_young",
)
_SKIP_WORDS = ("template", "test_", "debug_", "proxy_", "placeholder",
               "spewgun", "binoculars", "medgun", "multitool", "yormandi")

# display_types that are not real weapons (after stripping @ prefix)
_NON_WEAPON_TYPES = {"gadget", "tool", "medical", "scanner", "utility"}


_load_dcb = _load_dcb_shared


def _resolve(obj):
    from scdatatools.forge.dftypes import StrongPointer, ClassReference
    if isinstance(obj, (StrongPointer, ClassReference)):
        return obj.reference
    return obj


def _props(obj):
    obj = _resolve(obj)
    return obj.properties if (obj is not None and hasattr(obj, "properties")) else {}


def _manufacturer(class_name: str) -> str:
    parts = class_name.split("_")
    return parts[0].upper() if parts else ""


def _ammo_type(filename: str) -> str:
    fn = filename.lower()
    if "energy" in fn:   return "Energy"
    if "ballistic" in fn: return "Ballistic"
    if "laser" in fn:    return "Laser"
    if "explosive" in fn: return "Explosive"
    if "multi" in fn:    return "Multi"
    return "Unknown"


def _is_base_variant(class_name: str) -> bool:
    """True only for the base weapon — not a skin/colour/prop variant."""
    cn = class_name.lower()
    for s in _SKIP_SUFFIXES:
        if cn.endswith(s) or (s.strip("_") in cn.split("_")):
            # More precise: check if the suffix appears after the core name
            if s in cn:
                # Allow: behr_rifle_ballistic_01  (no suffix after _01)
                # Skip:  behr_rifle_ballistic_01_tint01
                return False
    # Allow _01, _02 numbering but skip _01_tint01 etc.
    return True


def _extract_weapon(record, magazines: dict[str, dict]) -> dict | None:
    """Extract stats from one weapon record. Returns None if not a base weapon."""
    class_name = Path(record.filename).stem
    fn_low = class_name.lower()

    if any(w in fn_low for w in _SKIP_WORDS):
        return None

    # Only keep base variants (no colour/skin suffixes)
    # Heuristic: base variant has at most one trailing number group like _01
    # Variants have additional segments after the number
    parts = fn_low.split("_")
    # Find index of last pure-digit part
    last_num_idx = -1
    for i, p in enumerate(parts):
        if p.isdigit():
            last_num_idx = i
    if last_num_idx >= 0 and last_num_idx < len(parts) - 1:
        # There are non-digit parts after the number → variant
        extra = "_".join(parts[last_num_idx + 1:])
        # Allow known attachment words as part of base name
        allowed_after = {"mag", "battery", "cell", "canister"}
        if extra not in allowed_after:
            return None

    p = record.properties
    comps = p.get("Components") or []

    stats: dict = {}
    display_type = ""
    display_name = ""

    for comp_ref in comps:
        comp = _resolve(comp_ref)
        if comp is None:
            continue
        try:
            cname = comp.structure_definition.name
        except Exception:
            continue
        cp = comp.properties

        if cname == "SCItemWeaponComponentParams":
            fire_actions = cp.get("fireActions") or []
            modes = []
            max_rate = 0
            for fa in fire_actions:
                fa_ref = _resolve(fa)
                if fa_ref is None:
                    continue
                fa_p = fa_ref.properties
                mode_name = fa_p.get("name", "")
                if isinstance(mode_name, str) and mode_name:
                    modes.append(mode_name)
                fr = fa_p.get("fireRate")
                if fr is not None:
                    try:
                        if float(fr) > max_rate:
                            max_rate = float(fr)
                    except Exception:
                        pass
                # pellet count from launchParams
                launcher = _resolve(fa_p.get("launchParams"))
                if launcher:
                    pc = launcher.properties.get("pelletCount")
                    if pc is not None:
                        try:
                            stats["pellet_count"] = int(pc)
                        except Exception:
                            pass

            if max_rate > 0:
                stats["fire_rate"] = int(max_rate)
            if modes:
                stats["fire_modes"] = modes

        elif cname == "SCItemPurchasableParams":
            dt = cp.get("displayType")
            if isinstance(dt, str):
                # Strip any @item_displayType_ or @item_Type or bare @ prefixes
                clean = re.sub(r"^@item_(?:displayType_|Type)", "", dt).strip()
                if clean.startswith("@"):
                    clean = ""
                display_type = clean
            dn = cp.get("displayName")
            if isinstance(dn, str):
                display_name = (dn.replace("@item_Name", "")
                                  .replace("@item_name", "")
                                  .replace("@", "").strip())

    # No weapon component found — not a weapon
    if "fire_rate" not in stats and "fire_modes" not in stats:
        return None

    # Skip explicit non-weapon types (gadgets, tools, etc.)
    if display_type.lower() in _NON_WEAPON_TYPES:
        return None

    # Infer display_type from class_name when DCB data is missing
    if not display_type:
        cn = fn_low
        if "sniper" in cn:    display_type = "Sniper"
        elif "rifle" in cn:   display_type = "Rifle"
        elif "pistol" in cn:  display_type = "Pistol"
        elif "shotgun" in cn: display_type = "Shotgun"
        elif "smg" in cn:     display_type = "SMG"
        elif "lmg" in cn:     display_type = "LMG"
        elif "launcher" in cn or "grenade" in cn: display_type = "Shouldered"

    # Discard display_name localization placeholders
    if display_name.upper() in ("LOC_PLACEHOLDER", "PLACEHOLDER", ""):
        display_name = ""

    # Look up magazine by trying class_name + _mag
    mag_key = class_name + "_mag"
    mag = magazines.get(mag_key) or magazines.get(class_name + "_battery") or {}
    if mag:
        stats["ammo_count"] = mag.get("max_ammo", 0)
        stats["max_restocks"] = mag.get("max_restocks", 0)

    return {
        "class_name":   class_name,
        "display_name": display_name or class_name,
        "display_type": display_type,
        "manufacturer": _manufacturer(class_name),
        "ammo_type":    _ammo_type(record.filename),
        "stats":        stats,
    }


def _build_magazine_index(dcb) -> dict[str, dict]:
    """Build {class_name: {max_ammo, max_restocks}} for all magazine records."""
    index: dict[str, dict] = {}
    mags = dcb.search_filename("*weapons/magazines/*", mode="fnmatch")
    for r in mags:
        class_name = Path(r.filename).stem
        for comp_ref in (r.properties.get("Components") or []):
            comp = _resolve(comp_ref)
            if comp is None:
                continue
            try:
                if comp.structure_definition.name == "SAmmoContainerComponentParams":
                    cp = comp.properties
                    index[class_name] = {
                        "max_ammo":     int(cp.get("maxAmmoCount") or 0),
                        "max_restocks": int(cp.get("maxRestockCount") or 0),
                    }
                    break
            except Exception:
                pass
    return index


def read_weapon_stats(dcb_path=None) -> list[dict]:
    """
    Extract stats for all base FPS weapon variants from the DCB.
    Returns a list of weapon stat dicts sorted by class_name.
    """
    dcb = _load_dcb(dcb_path)
    if dcb is None:
        return []
    magazines = _build_magazine_index(dcb)

    results = []
    records = dcb.search_filename("*weapons/fps_weapons/*", mode="fnmatch")
    for r in records:
        try:
            entry = _extract_weapon(r, magazines)
            if entry:
                results.append(entry)
        except Exception:
            pass

    results.sort(key=lambda x: x["class_name"])
    return results
