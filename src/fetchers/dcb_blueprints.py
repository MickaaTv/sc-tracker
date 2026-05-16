"""
Extrait les blueprints craftables depuis Game2.dcb.
Retourne: nom, catégorie, temps de craft, ingrédients, missions/systèmes d'obtention.
"""
from pathlib import Path
from src.fetchers.dcb_utils import load_dcb as _load_dcb


def _clean_name(stem: str) -> str:
    """bp_craft_volt_sniper_energy_01 -> Volt Sniper Energy 01"""
    for prefix in ("bp_craft_", "bp_"):
        if stem.startswith(prefix):
            stem = stem[len(prefix):]
            break
    return " ".join(p.capitalize() if not p.isdigit() else p for p in stem.split("_"))


def _category_from_path(filename: str) -> tuple[str, str]:
    """Returns (category, sub_category) from the file path.
    Path pattern: .../blueprints/crafting/<category>/[<sub>...]/filename.xml
    """
    norm = filename.lower().replace("\\", "/")
    marker = "blueprints/crafting/"
    idx = norm.find(marker)
    if idx < 0:
        return "Other", ""
    after = norm[idx + len(marker):]
    parts = after.split("/")
    # parts[0] = category, parts[1:-1] = sub-categories, parts[-1] = filename
    if not parts:
        return "Other", ""
    CAT_MAP = {
        "fpsgear":     "FPS Gear",
        "vehiclegear": "Vehicle Gear",
        "ships":       "Ships",
        "vehicles":    "Vehicles",
        "missionitems":"Mission Items",
        "components":  "Components",
        "consumables": "Consumables",
        "armor":       "Armor",
    }
    SUB_MAP = {"Smg": "SMG", "Quantumdrive": "Quantum Drive", "Ammo": "Ammo"}
    top = parts[0]
    rest = parts[1:-1]
    cat = CAT_MAP.get(top, top.replace("_", " ").title())
    sub_parts = [SUB_MAP.get(p.replace("_", " ").title(), p.replace("_", " ").title()) for p in rest]
    sub_cat = " / ".join(sub_parts) if sub_parts else ""
    return cat, sub_cat


def _system_from_filename(fn: str) -> str:
    fn = fn.lower()
    if any(k in fn for k in ("pyro", "pyronyx", "bitzeros", "_py_", "nyx")):
        return "Pyro"
    if any(k in fn for k in ("xenothreat", "arccorp", "crusader", "microtech", "hurston", "stanton")):
        return "Stanton"
    return "Both"


def _mission_name_from_filename(fn: str) -> str:
    stem = Path(fn).stem
    # Remove "bp_missionreward_" or "bp_rewards_" prefix
    for pfx in ("bp_missionreward_", "bp_rewards_"):
        if stem.startswith(pfx):
            stem = stem[len(pfx):]
            break
    return stem.replace("_", " ").title()


def _craft_time_seconds(time_ref) -> int:
    if time_ref is None:
        return 0
    try:
        p = time_ref.properties
        return (
            int(p.get("days", 0) or 0) * 86400
            + int(p.get("hours", 0) or 0) * 3600
            + int(p.get("minutes", 0) or 0) * 60
            + int(float(p.get("seconds", 0) or 0))
        )
    except Exception:
        return 0


def _format_time(seconds: int) -> str:
    if seconds <= 0:
        return "—"
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    parts = []
    if d: parts.append(f"{d}d")
    if h: parts.append(f"{h}h")
    if m: parts.append(f"{m}m")
    if s: parts.append(f"{s}s")
    return " ".join(parts) if parts else "—"


def _parse_ingredients(mandatory_cost_ref, resource_map: dict, guid_name_map: dict) -> list[dict]:
    if mandatory_cost_ref is None:
        return []
    ingredients = []
    try:
        mc = mandatory_cost_ref.properties
        for slot_ptr in mc.get("options", []):
            slot = slot_ptr.properties
            slot_name = ""
            try:
                slot_name = slot.get("nameInfo", None)
                if hasattr(slot_name, "properties"):
                    slot_name = slot_name.properties.get("debugName", "") or ""
                else:
                    slot_name = ""
            except Exception:
                slot_name = ""

            for choice_ptr in slot.get("options", []):
                choice = choice_ptr.properties
                qty = 0.0
                try:
                    q_ref = choice.get("quantity")
                    if q_ref is not None and hasattr(q_ref, "properties"):
                        qty = float(q_ref.properties.get("standardCargoUnits", 0) or 0)
                except Exception:
                    pass

                min_quality = int(choice.get("minQuality", 0) or 0)
                material = ""

                # Try resource GUID first
                res_guid = choice.get("resource")
                if res_guid is not None:
                    gid = str(res_guid)
                    mat = resource_map.get(gid, "")
                    if mat.startswith("@"):
                        # Strip localization prefix
                        mat = mat.split("_")[-1].replace("_ore", "").strip()
                        mat = mat.capitalize()
                    material = mat or gid[:8]

                # Fallback: entityClass GUID
                if not material:
                    ec_guid = choice.get("entityClass")
                    if ec_guid is not None:
                        material = guid_name_map.get(str(ec_guid), str(ec_guid)[:8])

                if qty > 0 or material:
                    ingredients.append({
                        "slot":        slot_name.title() if slot_name else "Material",
                        "material":    material,
                        "quantity":    round(qty, 3),
                        "min_quality": min_quality,
                    })
    except Exception:
        pass
    return ingredients


def read_blueprints(dcb_path=None) -> list[dict]:
    """
    Retourne la liste de tous les blueprints craftables avec leur contexte d'obtention.
    """
    dcb = _load_dcb(dcb_path)
    if dcb is None:
        return []

    # ── 1. Resource type map: GUID -> display name ─────────────────────────────
    resource_map: dict[str, str] = {}
    for rec in dcb.records:
        if "resourcetypedatabase" in str(rec.filename).lower():
            p = rec.properties
            name = str(p.get("displayName", "") or p.get("description", "") or "")
            if name:
                resource_map[str(rec.id)] = name

    # ── 2. Entity class GUID -> short name (for entityClass ingredients) ───────
    guid_name_map: dict[str, str] = {}
    for rec in dcb.records:
        stem = Path(rec.filename).stem
        guid_name_map[str(rec.id)] = _clean_name(stem)

    # ── 3. Blueprint GUID -> record map ────────────────────────────────────────
    bp_guid_map: dict[str, object] = {}
    for rec in dcb.records:
        fn = str(rec.filename).lower()
        if "crafting/blueprints/crafting" in fn and "dismantle" not in fn:
            bp_guid_map[str(rec.id)] = rec

    # ── 4. Parse blueprint reward files: mission -> [blueprint GUIDs] ──────────
    mission_map: dict[str, dict] = {}  # bp_guid -> {missions, systems}
    for rec in dcb.records:
        fn = str(rec.filename).lower()
        if "blueprintrewards" not in fn:
            continue
        mission_name = _mission_name_from_filename(rec.filename)
        system = _system_from_filename(rec.filename)
        try:
            rewards = rec.properties.get("blueprintRewards", [])
            for reward in rewards:
                bp_guid = str(reward.properties.get("blueprintRecord", ""))
                if bp_guid not in mission_map:
                    mission_map[bp_guid] = {"missions": [], "systems": set()}
                if mission_name not in mission_map[bp_guid]["missions"]:
                    mission_map[bp_guid]["missions"].append(mission_name)
                mission_map[bp_guid]["systems"].add(system)
        except Exception:
            pass

    # ── 5. Parse all blueprints ────────────────────────────────────────────────
    blueprints: list[dict] = []
    seen_ids: set[str] = set()

    for rec in dcb.records:
        fn = str(rec.filename).lower()
        if "crafting/blueprints/crafting" not in fn or "dismantle" in fn:
            continue

        bp_id = Path(rec.filename).stem
        if bp_id in seen_ids:
            continue
        seen_ids.add(bp_id)

        try:
            bp_props = rec.properties.blueprint.properties
        except Exception:
            continue

        tiers = bp_props.get("tiers", [])
        if not tiers:
            continue

        try:
            tier_props = tiers[0].properties
            recipe_ref = tier_props.get("recipe")
            if recipe_ref is None:
                continue
            recipe = recipe_ref.properties
            costs_ref = recipe.get("costs")
            if costs_ref is None:
                continue
            costs = costs_ref.properties

            craft_secs = _craft_time_seconds(costs.get("craftTime"))
            ingredients = _parse_ingredients(costs.get("mandatoryCost"), resource_map, guid_name_map)
        except Exception:
            continue

        cat, sub_cat = _category_from_path(rec.filename)
        ctx = mission_map.get(str(rec.id), {})
        missions = ctx.get("missions", [])
        systems = sorted(ctx.get("systems", set()))

        blueprints.append({
            "id":           bp_id,
            "name":         _clean_name(bp_id),
            "category":     cat,
            "sub_category": sub_cat,
            "craft_time_s": craft_secs,
            "craft_time":   _format_time(craft_secs),
            "ingredients":  ingredients,
            "missions":     missions,
            "systems":      systems,
        })

    blueprints.sort(key=lambda b: (b["category"], b["sub_category"], b["name"]))
    return blueprints
