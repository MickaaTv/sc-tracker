"""
Extract all entities from Game2.dcb via raw text-section scan.

Covers every major entity category: ships, vehicles, ship components,
FPS weapons, attachments, suits, consumables, commodities, tools, backpacks.
"""
from pathlib import Path
from src.fetchers.dcb_utils import find_dcb, load_dcb, is_npc

# Every byte pattern here maps to one category.
# Paths are lowercased ASCII prefixes as they appear in the DCB text section.
CATEGORIES: dict[str, list[bytes]] = {
    "ships": [
        b"entities/spaceships/",
        b"entities/legacyitems/spaceships/",
    ],
    "vehicles": [
        b"entities/groundvehicles/",
    ],
    "ship_components": [
        b"entities/scitem/ships/",
    ],
    "fps_weapons": [
        b"entities/scitem/weapons/",
    ],
    "suits": [
        b"entities/scitem/suit/",
        b"entities/scitem/characters/",
    ],
    "consumables": [
        b"entities/scitem/consumables/",
        b"entities/commodities/food/",
        b"entities/commodities/vice/",
        b"entities/commodities/medical/",
    ],
    "commodities": [
        b"entities/commodities/minerals/",
        b"entities/commodities/metals/",
        b"entities/commodities/gas/",
        b"entities/commodities/alloys/",
        b"entities/commodities/halogens/",
        b"entities/commodities/mixedmining/",
        b"entities/commodities/natural/",
        b"entities/commodities/manmade/",
        b"entities/commodities/consumergoods/",
        b"entities/commodities/waste/",
        b"entities/commodities/salvage/",
    ],
    "raw_ores": [
        b"entities/commodities/minerals/unrefinedminerals/",
        b"entities/commodities/metals/unrefinedmetals/",
    ],
    "usables": [
        b"entities/scitem/usables/",
        b"entities/scitem/carryables/",
    ],
    "tools": [
        b"entities/scitem/tools/",
    ],
    "backpacks": [
        b"entities/scitem/bags/",
    ],
}

SKIP_WORDS = ("template", "test_", "prop/", "placeholder", "debug", "legacy/")


def _name_from_path(filepath: str) -> str:
    stem = Path(filepath).stem
    parts = stem.split("_")
    if not parts:
        return stem
    prefix = parts[0].upper()
    rest = "_".join(p.capitalize() for p in parts[1:])
    return f"{prefix}_{rest}" if rest else prefix


def _type_from_path(filepath: str, category: str) -> str:
    parts = filepath.split("/")
    try:
        if "scitem" in parts:
            idx = parts.index("scitem")
            return parts[idx + 2].capitalize() if len(parts) > idx + 2 else parts[idx + 1].capitalize()
        if "commodities" in parts:
            idx = parts.index("commodities")
            return parts[idx + 1].capitalize() if len(parts) > idx + 1 else "Commodity"
        if "spaceships" in parts:
            return "Spaceship"
        if "groundvehicles" in parts:
            return "Ground"
    except IndexError:
        pass
    return category.replace("_", " ").title()


def read_entities(dcb_path=None) -> dict[str, list[dict]]:
    """
    Returns all entities extracted from the DCB, grouped by category.
    Uses a fast raw text-section scan — no full record deserialization.
    """
    dcb = load_dcb(dcb_path)
    empty = {k: [] for k in CATEGORIES}
    if dcb is None:
        return empty

    raw        = bytes(dcb.raw_data)
    text_start = dcb.text_offset
    text_end   = text_start + dcb.header.text_length

    results: dict[str, list[dict]] = {k: [] for k in CATEGORIES}
    seen: set[str] = set()

    for category, patterns in CATEGORIES.items():
        for pattern in patterns:
            pos = text_start
            while True:
                p = raw.find(pattern, pos, text_end)
                if p < 0:
                    break
                end = raw.find(b"\x00", p, p + 512)
                if end < 0:
                    pos = p + 1
                    continue
                filepath = raw[p:end].decode("ascii", "replace")
                pos = p + 1

                if not filepath.endswith(".xml"):
                    continue
                low = filepath.lower()
                if any(w in low for w in SKIP_WORDS):
                    continue
                stem = Path(filepath).stem
                if len(stem) < 3:
                    continue

                name = _name_from_path(filepath)
                key = f"{category}:{name}"
                if key in seen:
                    continue
                seen.add(key)

                if category in ("ships", "vehicles"):
                    if is_npc(stem):
                        continue

                results[category].append({
                    "name":       name,
                    "class_name": stem,
                    "filename":   filepath,
                    "type":       _type_from_path(filepath, category),
                    "source":     "dcb",
                })

    return results
