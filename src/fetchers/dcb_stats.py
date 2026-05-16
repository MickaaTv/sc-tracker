"""
Extract component stats from Game2.dcb (SC 4.x v8).

Reads: powerplants, coolers, shields, quantum drives, thrusters,
       fuel intakes, fuel tanks, weapons (basic).
Returns structured dicts with the relevant float/int stats.
"""
from pathlib import Path
from src.fetchers.dcb_utils import load_dcb as _load_dcb_shared

# Filename prefix patterns → (category, skip_if_in_name)
COMPONENT_PATHS: dict[str, tuple[str, list[str]]] = {
    "*entities/scitem/ships/powerplant/*":      ("powerplant",    ["template"]),
    "*entities/scitem/ships/cooler/*":           ("cooler",        ["template"]),
    "*entities/scitem/ships/shieldgenerator/*":  ("shield",        ["template"]),
    "*entities/scitem/ships/quantumdrive/*":     ("quantumdrive",  ["template"]),
    "*entities/scitem/ships/thrusters/*":        ("thruster",      ["template", "gimbal", "test"]),
    "*entities/scitem/ships/fuel_intakes/*":     ("fuel_intake",   ["template"]),
    "*entities/scitem/ships/fueltanks/*":        ("fuel_tank",     ["template", "refinery"]),
    "*entities/scitem/ships/weapons/mininglaser/*": ("mining_laser", ["template"]),
    "*entities/scitem/ships/radar/*":            ("radar",         ["template"]),
    "*entities/scitem/ships/ping/*":             ("ping",          ["template"]),
}


def _resolve(obj):
    """Follow StrongPointer / ClassReference → StructureInstance."""
    from scdatatools.forge.dftypes import StrongPointer, ClassReference
    if isinstance(obj, (StrongPointer, ClassReference)):
        return obj.reference
    return obj


def _props(obj):
    obj = _resolve(obj)
    if obj is not None and hasattr(obj, "properties"):
        return obj.properties
    return {}


def _find_component(record_ref, comp_typename: str):
    """Find a component by its structure definition name in Components array."""
    components = _props(record_ref).get("Components") or []
    for comp_ref in components:
        comp = _resolve(comp_ref)
        if comp is None:
            continue
        try:
            if comp.structure_definition.name == comp_typename:
                return comp.properties
        except Exception:
            pass
    return None


def _irc_state(record_ref):
    """Return the first ItemResourceComponentParams Online state props, or None."""
    irc = _find_component(record_ref, "ItemResourceComponentParams")
    if not irc:
        return None
    for state_ref in (irc.get("states") or []):
        state = _resolve(state_ref)
        if state is None:
            continue
        sp = state.properties
        name = sp.get("name")
        if isinstance(name, str) and "online" in name.lower():
            return sp
    return None


def _read_resource_amount(amount_ref):
    """
    Given a resourceAmountPerSecond pointer, return the numeric value.
    Handles SPowerSegmentResourceUnit.units and SStandardResourceUnit.standardResourceUnits.
    """
    amt = _resolve(amount_ref)
    if amt is None:
        return None
    ap = amt.properties
    # SPowerSegmentResourceUnit
    v = ap.get("units")
    if v is not None:
        return float(v)
    # SStandardResourceUnit
    v = ap.get("standardResourceUnits")
    if v is not None:
        return float(v)
    return None


def _read_delta_amount(delta_amount_si):
    """
    Given a StructureInstance of ItemResourceDeltaAmount, return (resource_name, amount).
    """
    da = _resolve(delta_amount_si)
    if da is None:
        return None, None
    dap = da.properties
    resource = dap.get("resource")
    if hasattr(resource, "value"):
        resource = resource.value
    amt = _read_resource_amount(dap.get("resourceAmountPerSecond"))
    return resource, amt


def _sig_params(state_props: dict) -> dict:
    """Extract EM/IR nominal signatures from state.signatureParams."""
    sig_ref = state_props.get("signatureParams")
    sig = _resolve(sig_ref)
    if sig is None:
        return {}
    sp = sig.properties
    result = {}
    for key, field in [("em_signature", "EMSignature"), ("ir_signature", "IRSignature")]:
        entry_ref = sp.get(field)
        entry = _resolve(entry_ref)
        if entry is not None:
            ep = entry.properties
            v = ep.get("nominalSignature")
            if v is not None:
                result[key] = float(v)
    return result


# ── Per-type extractors ────────────────────────────────────────────────────────

def _extract_powerplant(record_ref) -> dict:
    state = _irc_state(record_ref)
    if not state:
        return {}
    stats = {}
    for delta_ref in (state.get("deltas") or []):
        delta = _resolve(delta_ref)
        if delta is None:
            continue
        try:
            dname = delta.structure_definition.name
        except Exception:
            continue
        dp = delta.properties
        if dname == "ItemResourceDeltaGeneration":
            resource, amt = _read_delta_amount(dp.get("generation"))
            if resource == "Power" and amt is not None:
                stats["power_output"] = amt
        elif dname == "ItemResourceDeltaConsumption":
            resource, amt = _read_delta_amount(dp.get("consumption"))
            if resource == "Coolant" and amt is not None:
                stats["coolant_consumption"] = amt
    stats.update(_sig_params(state))
    return stats


def _extract_cooler(record_ref) -> dict:
    state = _irc_state(record_ref)
    if not state:
        return {}
    stats = {}
    for delta_ref in (state.get("deltas") or []):
        delta = _resolve(delta_ref)
        if delta is None:
            continue
        try:
            dname = delta.structure_definition.name
        except Exception:
            continue
        dp = delta.properties
        if dname == "ItemResourceDeltaConversion":
            gen_da = dp.get("generation")
            resource, amt = _read_delta_amount(gen_da)
            if resource == "Coolant" and amt is not None:
                stats["cooling_rate"] = amt
            cons_da = dp.get("consumption")
            resource2, amt2 = _read_delta_amount(cons_da)
            if resource2 == "Power" and amt2 is not None:
                stats["power_consumption"] = amt2
    stats.update(_sig_params(state))
    return stats


def _extract_shield(record_ref) -> dict:
    shp = _find_component(record_ref, "SCItemShieldGeneratorParams")
    if not shp:
        return {}
    stats = {}
    for key, field in [
        ("max_shield_health", "MaxShieldHealth"),
        ("max_shield_regen", "MaxShieldRegen"),
        ("decay_ratio", "DecayRatio"),
        ("downed_regen_delay", "DownedRegenDelay"),
        ("damaged_regen_delay", "DamagedRegenDelay"),
        ("reserve_pool_initial", "ReservePoolInitialHealthRatio"),
        ("reserve_pool_max", "ReservePoolMaxHealthRatio"),
        ("reserve_pool_regen", "ReservePoolRegenRateRatio"),
        ("reserve_pool_drain", "ReservePoolDrainRateRatio"),
    ]:
        v = shp.get(field)
        if v is not None:
            stats[key] = float(v)
    state = _irc_state(record_ref)
    if state:
        stats.update(_sig_params(state))
    return stats


def _extract_quantumdrive(record_ref) -> dict:
    qdp = _find_component(record_ref, "SCItemQuantumDriveParams")
    if not qdp:
        return {}
    stats = {}
    for key, field in [
        ("jump_range", "jumpRange"),
        ("quantum_fuel_requirement", "quantumFuelRequirement"),
        ("disconnect_range", "disconnectRange"),
    ]:
        v = qdp.get(field)
        if v is not None:
            stats[key] = float(v)
    # params sub-struct (SQuantumDriveParams)
    params = _resolve(qdp.get("params"))
    if params:
        pp = params.properties
        for key, field in [
            ("quantum_speed", "quantumSpeedLinear"),
            ("spool_up_time", "spoolUpTime"),
            ("calibration_rate", "calibrationRate"),
            ("calibration_process_angle", "calibrationProcessAngle"),
        ]:
            v = pp.get(field)
            if v is not None:
                stats[key] = float(v)
    state = _irc_state(record_ref)
    if state:
        stats.update(_sig_params(state))
    return stats


def _extract_thruster(record_ref) -> dict:
    tp = _find_component(record_ref, "SCItemThrusterParams")
    if not tp:
        return {}
    stats = {}
    for key, field in [
        ("thrust_capacity", "thrustCapacity"),
        ("fuel_burn_rate_per_10k_newton", "fuelBurnRatePer10KNewton"),
        ("max_atmospheric_efficiency", "maxSupportedAtmosphericEfficiency"),
        ("min_health_thrust_multiplier", "minHealthThrustMultiplier"),
    ]:
        v = tp.get(field)
        if v is not None:
            stats[key] = float(v)
    te = tp.get("thrusterType")
    if te is not None:
        stats["thruster_type"] = te.value if hasattr(te, "value") else str(te)
    state = _irc_state(record_ref)
    if state:
        stats.update(_sig_params(state))
    return stats


def _extract_fuel_intake(record_ref) -> dict:
    fip = _find_component(record_ref, "SCItemFuelIntakeParams")
    if not fip:
        return {}
    stats = {}
    for key, field in [
        ("fuel_push_rate", "fuelPushRate"),
        ("minimum_rate", "minimumRate"),
    ]:
        v = fip.get(field)
        if v is not None:
            stats[key] = float(v)
    state = _irc_state(record_ref)
    if state:
        stats.update(_sig_params(state))
    return stats


def _extract_fuel_tank(record_ref) -> dict:
    # Fuel tank capacity comes from ItemResourceDeltaStorage in the resource network
    state = _irc_state(record_ref)
    if not state:
        return {}
    stats = {}
    for delta_ref in (state.get("deltas") or []):
        delta = _resolve(delta_ref)
        if delta is None:
            continue
        try:
            dname = delta.structure_definition.name
        except Exception:
            continue
        if dname == "ItemResourceDeltaStorage":
            dp = delta.properties
            # Try to read the generation amount as capacity
            gen_da = dp.get("generation")
            resource, amt = _read_delta_amount(gen_da)
            if amt is not None:
                stats["capacity"] = amt
                if resource:
                    stats["fuel_type"] = str(resource)
            break
    state_props = state
    stats.update(_sig_params(state_props))
    return stats


def _extract_mining_laser(record_ref) -> dict:
    mlp = _find_component(record_ref, "SCItemMiningLaserParams")
    if not mlp:
        return {}
    stats = {}
    for key, field in [
        ("mining_range",        "miningRange"),
        ("mining_laser_power",  "miningLaserPower"),
        ("catastrophic_charge_rate", "catastrophicChargeRate"),
        ("overcharge_rate",     "overchargeRate"),
    ]:
        v = mlp.get(field)
        if v is not None:
            try:
                stats[key] = float(v)
            except (ValueError, TypeError):
                pass
    state = _irc_state(record_ref)
    if state:
        stats.update(_sig_params(state))
    return stats


def _extract_radar(record_ref) -> dict:
    rp = _find_component(record_ref, "SCItemRadarComponentParams")
    if not rp:
        return {}
    stats = {}
    for key, field in [
        ("detection_radius",    "detectionRadius"),
        ("scan_speed",          "scanSpeed"),
        ("radar_cross_section", "crossSection"),
    ]:
        v = rp.get(field)
        if v is not None:
            try:
                stats[key] = float(v)
            except (ValueError, TypeError):
                pass
    return stats


def _extract_ping(record_ref) -> dict:
    pp = _find_component(record_ref, "SCItemPingComponentParams")
    if not pp:
        return {}
    stats = {}
    for key, field in [
        ("ping_radius",  "pingRadius"),
        ("ping_speed",   "pingSpeed"),
        ("charge_time",  "chargeTime"),
        ("cooldown",     "cooldownTime"),
    ]:
        v = pp.get(field)
        if v is not None:
            try:
                stats[key] = float(v)
            except (ValueError, TypeError):
                pass
    return stats


_EXTRACTORS = {
    "powerplant":   _extract_powerplant,
    "cooler":       _extract_cooler,
    "shield":       _extract_shield,
    "quantumdrive": _extract_quantumdrive,
    "thruster":     _extract_thruster,
    "fuel_intake":  _extract_fuel_intake,
    "fuel_tank":    _extract_fuel_tank,
    "mining_laser": _extract_mining_laser,
    "radar":        _extract_radar,
    "ping":         _extract_ping,
}

# ── Public API ─────────────────────────────────────────────────────────────────

import re as _re

def _size_from_class(class_name: str) -> int:
    m = _re.search(r'[_\-][Ss](\d+)', class_name)
    return int(m.group(1)) if m else 0


def _mfr_from_class(class_name: str) -> str:
    parts = class_name.split("_")
    return parts[1].upper() if len(parts) >= 2 else ""


def read_component_stats(dcb_path=None) -> dict[str, list[dict]]:
    """
    Extract stats for all ship component types from the DCB.
    Returns a dict keyed by category with lists of stat dicts.
    Each dict has: class_name, size, manufacturer, filename, stats {…}.
    """
    dcb = _load_dcb_shared(dcb_path)
    empty: dict[str, list[dict]] = {k: [] for k in _EXTRACTORS}
    if dcb is None:
        return empty

    results: dict[str, list[dict]] = {k: [] for k in _EXTRACTORS}

    for pattern, (category, skip_words) in COMPONENT_PATHS.items():
        extractor = _EXTRACTORS.get(category)
        if not extractor:
            continue
        for r in dcb.search_filename(pattern, mode="fnmatch"):
            fn = r.filename.lower()
            if any(sw in fn for sw in skip_words):
                continue
            class_name = Path(r.filename).stem
            try:
                stats = extractor(r)
            except Exception:
                stats = {}
            results[category].append({
                "class_name":   class_name,
                "size":         _size_from_class(class_name),
                "manufacturer": _mfr_from_class(class_name),
                "filename":     r.filename,
                "stats":        stats,
            })

    for cat in results:
        results[cat].sort(key=lambda x: x["class_name"])

    return results
