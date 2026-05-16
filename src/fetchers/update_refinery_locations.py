"""
Update data/refinery.json with real ore spawn locations from Game2.dcb.
Run directly:  python -m src.fetchers.update_refinery_locations
"""
import json
import re
from pathlib import Path

REFINERY_PATH = Path(__file__).parent.parent / "data" / "refinery.json"


_ALIAS = {"aluminum": "aluminium"}

def _ore_key(raw_field: str) -> str:
    """
    'aluminium_ore' → 'aluminium'
    'quantainium_raw' → 'quantainium'
    'raw_quantainium' → 'quantainium'
    'hadanite' → 'hadanite'
    """
    s = raw_field.lower()
    s = re.sub(r"_(ore|raw)$", "", s)   # strip suffix
    s = re.sub(r"^raw_", "", s)          # strip prefix
    return _ALIAS.get(s, s)


def update_locations(dcb_path=None) -> dict:
    """Update refinery.json locations from DCB. Returns updated data."""
    from src.fetchers.dcb_ore_locations import read_ore_locations

    loc_data = read_ore_locations(dcb_path)

    with open(REFINERY_PATH, encoding="utf-8") as f:
        refinery = json.load(f)

    ore_pairs = refinery.get("ore_pairs", {})
    updated = 0
    not_found = []

    for category in ("ship", "roc", "fps"):
        for ore in ore_pairs.get(category, []):
            key = _ore_key(ore["raw"])
            if key in loc_data:
                ore["locations"] = loc_data[key]
                updated += 1
            else:
                not_found.append(f"{category}/{key}")

    with open(REFINERY_PATH, "w", encoding="utf-8") as f:
        json.dump(refinery, f, ensure_ascii=False, indent=2)

    print(f"Updated {updated} ores with DCB location data.")
    if not_found:
        print(f"No DCB location data for: {', '.join(not_found)}")

    return refinery


if __name__ == "__main__":
    update_locations()
