"""
Shared utilities for all DCB and P4K fetchers.
Single source of truth for: DCB loading, P4K discovery, NPC filters.
"""
import io
import sys
from pathlib import Path

# ── File discovery ─────────────────────────────────────────────────────────────

_DCB_CANDIDATES = [
    Path(__file__).parent.parent.parent / "data" / "Game2.dcb",
    Path(__file__).parent.parent.parent.parent / "data" / "Game2.dcb",
]

P4K_CANDIDATES = [
    Path(r"E:\StarCitizen\PTU\Data.p4k"),
    Path(r"E:\StarCitizen\LIVE\Data.p4k"),
    Path(r"D:\StarCitizen\PTU\Data.p4k"),
    Path(r"D:\StarCitizen\LIVE\Data.p4k"),
    Path(r"C:\Program Files\Roberts Space Industries\StarCitizen\LIVE\Data.p4k"),
    Path(r"C:\Program Files\Roberts Space Industries\StarCitizen\PTU\Data.p4k"),
]


def find_dcb() -> Path | None:
    """Find the project-local Game2.dcb (copied from SC install)."""
    for p in _DCB_CANDIDATES:
        if p.exists():
            return p
    return None


def find_p4k() -> Path | None:
    for p in P4K_CANDIDATES:
        if p.exists():
            return p
    return None


def find_dcb_source() -> Path | None:
    """Find Game2.dcb in the SC installation (sits next to Data.p4k)."""
    p4k = find_p4k()
    if p4k:
        candidate = p4k.parent / "Game2.dcb"
        if candidate.exists():
            return candidate
    return None


def load_dcb(path: Path | None = None):
    """
    Load Game2.dcb. If path is None or missing, searches candidate locations.
    Returns the DataCoreBinary object, or None if not found.
    """
    target = Path(path) if (path and Path(path).exists()) else find_dcb()
    if not target:
        return None
    old = sys.stderr
    sys.stderr = io.StringIO()
    try:
        from scdatatools.forge import DataCoreBinary
        return DataCoreBinary(str(target))
    finally:
        sys.stderr = old


# ── NPC / non-player exclusion filters ────────────────────────────────────────
# Applied to class_name (lowercased) to remove AI variants, dev assets,
# broken entries, and non-ship items that end up in ship entity paths.

NPC_EXCLUDE_EXACT: frozenset[str] = frozenset({
    "aegs_avenger_dead",
    "low_poly_ship",
    "mite_simpod",
    "drak_command_module",
    "rsi_aurora_mk2",
    "vehicleitemdebris",
    "ammobox_rocket",
})

NPC_EXCLUDE_PATTERNS: tuple[str, ...] = (
    # Dev / decor placeholders
    "ea_destruct", "probe_", "low_poly", "simpod", "_dead", "_wreck",
    "command_module", "aimodule_",
    # AI / NPC ship variants
    "_ai", "_unmanned", "_npc", "_crewless",
    "_pu_sec", "_pu_civ", "_pu_crim", "_pu_xt", "_pu_hijacked",
    "_advocacy", "_ninetails", "_pirate", "_ea_pir", "_ea_outlaw", "_ea_uee",
    "orbital_sentry", "santokyai", "eaobjectivedestructable",
    # Broken / dev-only variants
    "_derelict", "nointerior", "_teach", "_lootable",
    # Non-ship items present in ship entity paths
    "ambx_", "storall_", "glsn_", "_missilemodule_", "_tier_", "_gs_",
)


def is_npc(class_name: str) -> bool:
    """Return True if this class_name should be filtered out as NPC/dev asset."""
    cn = class_name.lower()
    return cn in NPC_EXCLUDE_EXACT or any(p in cn for p in NPC_EXCLUDE_PATTERNS)
