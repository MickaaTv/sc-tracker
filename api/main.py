"""SC Tracker local API — single endpoint for all Star Citizen game data.

Runs on http://127.0.0.1:8765  (started automatically by the UI)

Endpoints
---------
GET  /                    → status + snapshot info
GET  /sync                → DCB sync status
POST /sync                → trigger Game2.dcb sync from Data.p4k
GET  /ships               → ships list (from latest snapshot)
GET  /vehicles            → vehicles list
GET  /components          → ship components
GET  /weapons             → FPS weapons (snapshot)
GET  /weapons/stats       → FPS weapon stats from DCB (cached 10 min)
GET  /suits               → suits & armour
GET  /consumables         → consumables
GET  /commodities         → commodities
GET  /usables             → usable items
GET  /tools               → tools
GET  /backpacks           → backpacks
GET  /methods             → refinery methods (refinery.json)
GET  /ores                → ore pairs / locations (refinery.json)
GET  /components/stats    → per-category component stats from DCB (cached 10 min)
GET  /refinery-stations   → refinery-capable Lagrange stations from DCB (cached 10 min)
GET  /blueprints          → craftable blueprints from DCB (cached 10 min)
POST /blueprints/owned    → toggle owned status for a blueprint {id, owned}
POST /refresh             → full scan: sync DCB + p4k read + saves new snapshot
"""
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from api.cache import cache

_ROOT     = Path(__file__).parent.parent
_DATA_DIR = _ROOT / "src" / "data"
_SNAP_DIR = _ROOT / "data" / "snapshots"

_TTL_SNAP  = 300   # 5 min
_TTL_STATS = 600   # 10 min


# ── Startup: sync Game2.dcb in background ────────────────────────────────────

@asynccontextmanager
async def _lifespan(app: FastAPI):
    from src.fetchers.game_data_sync import sync_game_data
    def _on_done(result):
        if result.get("extracted"):
            cache.clear()
    sync_game_data(on_done=_on_done)
    yield


app = FastAPI(title="SC Tracker API", version="1.0.0", docs_url="/docs", redoc_url=None, lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_refinery() -> dict:
    with open(_DATA_DIR / "refinery.json", encoding="utf-8") as f:
        return json.load(f)


def _latest_snapshot() -> dict:
    cached = cache.get("_snapshot", ttl=_TTL_SNAP)
    if cached is not None:
        return cached
    if not _SNAP_DIR.exists():
        return {}
    dirs = sorted(_SNAP_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    if not dirs:
        return {}
    data: dict = {}
    for fp in dirs[0].glob("*.json"):
        with open(fp, encoding="utf-8") as f:
            content = json.load(f)
            if isinstance(content, list):
                data[fp.stem] = content
    cache.set("_snapshot", data)
    return data


def _snap(key: str) -> list:
    return _latest_snapshot().get(key, [])


def _latest_snap_name() -> str | None:
    if not _SNAP_DIR.exists():
        return None
    dirs = sorted(_SNAP_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
    return dirs[0].name if dirs else None


# ── Status ────────────────────────────────────────────────────────────────────

@app.get("/")
def status():
    snap     = _latest_snap_name()
    snap_data = _latest_snapshot()
    counts   = {k: len(v) for k, v in snap_data.items()}
    bp_cached = cache.get("_blueprints", ttl=_TTL_STATS)
    if bp_cached is not None:
        counts["blueprints"] = len(bp_cached)
    return {"status": "ok", "snapshot": snap, "counts": counts}


# ── DCB sync ──────────────────────────────────────────────────────────────────

@app.get("/sync")
def get_sync():
    """Return current Game2.dcb sync status."""
    from src.fetchers.game_data_sync import get_sync_status, get_p4k_info
    return {"sync": get_sync_status(), "p4k": get_p4k_info()}


@app.post("/sync")
def trigger_sync(force: bool = Query(default=False)):
    """Trigger a background sync of Game2.dcb from Data.p4k."""
    from src.fetchers.game_data_sync import sync_game_data, get_p4k_info
    def _on_done(result):
        if result.get("extracted"):
            cache.clear()
    sync_game_data(force=force, on_done=_on_done)
    return {"status": "started", "p4k": get_p4k_info()}


# ── Snapshot data ─────────────────────────────────────────────────────────────

@app.get("/ships")
def get_ships():
    return _snap("ships")


@app.get("/vehicles")
def get_vehicles():
    return _snap("vehicles")


@app.get("/components")
def get_components():
    return _snap("ship_components")


@app.get("/weapons")
def get_weapons():
    return _snap("fps_weapons")


@app.get("/suits")
def get_suits():
    return _snap("suits")


@app.get("/consumables")
def get_consumables():
    return _snap("consumables")


@app.get("/commodities")
def get_commodities():
    return _snap("commodities")


@app.get("/usables")
def get_usables():
    return _snap("usables")


@app.get("/tools")
def get_tools():
    return _snap("tools")


@app.get("/backpacks")
def get_backpacks():
    return _snap("backpacks")


# ── Static data ───────────────────────────────────────────────────────────────

@app.get("/methods")
def get_methods():
    return _load_refinery()["methods"]


@app.get("/ores")
def get_ores():
    return _load_refinery()["ore_pairs"]


# ── Components by type ───────────────────────────────────────────────────────

import re as _re

def _parse_size(class_name: str) -> int:
    m = _re.search(r'[_\-][Ss](\d+)', class_name)
    return int(m.group(1)) if m else 0


@app.get("/components/by-type")
def get_components_by_type():
    """Components grouped by ItemPort type, with size extracted from class_name."""
    comps = _snap("ship_components")
    result: dict[str, list] = {}
    for c in comps:
        t = c.get("type") or "Unknown"
        result.setdefault(t, []).append({
            "name":       c.get("name") or c.get("class_name") or "?",
            "class_name": c.get("class_name") or "",
            "size":       _parse_size(c.get("class_name") or ""),
        })
    return result


# ── Component stats (live DCB read) ──────────────────────────────────────────

@app.get("/components/stats")
def get_component_stats(
    category: str = Query(default=None, description="powerplant | cooler | shield | quantumdrive | thruster | fuel_intake | fuel_tank"),
    size: int = Query(default=None, description="Filter by size number"),
):
    """Per-component stats extracted directly from Game2.dcb. Slow first call; cached 10 min."""
    cached = cache.get("_component_stats", ttl=_TTL_STATS)
    if cached is None:
        from src.fetchers.dcb_stats import read_component_stats
        cached = read_component_stats()
        cache.set("_component_stats", cached)

    result: dict = {category: cached.get(category, [])} if category else dict(cached)

    if size is not None:
        result = {cat: [e for e in items if e.get("size") == size]
                  for cat, items in result.items()}

    return result


# ── Weapon stats (live DCB read) ─────────────────────────────────────────────

@app.get("/weapons/stats")
def get_weapon_stats(
    weapon_type: str = Query(default=None, alias="type", description="Rifle | Pistol | Shotgun | SMG | Sniper | LMG"),
):
    """FPS weapon stats extracted from Game2.dcb. Slow first call; cached 10 min."""
    cached = cache.get("_weapon_stats", ttl=_TTL_STATS)
    if cached is None:
        from src.fetchers.dcb_stats_fps import read_weapon_stats
        cached = read_weapon_stats()
        cache.set("_weapon_stats", cached)

    if weapon_type:
        return [w for w in cached if w.get("display_type", "").lower() == weapon_type.lower()]
    return cached


# ── Refinery stations (live DCB read) ───────────────────────────────────────

@app.get("/refinery-stations")
def get_refinery_stations():
    """Refinery-capable rest-stop stations extracted from Game2.dcb. Cached 10 min."""
    cached = cache.get("_refinery_stations", ttl=_TTL_STATS)
    if cached is None:
        from src.fetchers.dcb_stations import read_refinery_stations
        cached = read_refinery_stations()
        cache.set("_refinery_stations", cached)
    return cached


# ── Blueprints ───────────────────────────────────────────────────────────────

_OWNED_FILE = _ROOT / "data" / "blueprints_owned.json"

def _load_owned() -> dict[str, bool]:
    if _OWNED_FILE.exists():
        try:
            with open(_OWNED_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def _save_owned(owned: dict[str, bool]) -> None:
    with open(_OWNED_FILE, "w", encoding="utf-8") as f:
        json.dump(owned, f, ensure_ascii=False)


@app.get("/blueprints")
def get_blueprints():
    """Craftable blueprints from DCB. Cached 10 min."""
    cached = cache.get("_blueprints", ttl=_TTL_STATS)
    if cached is None:
        from src.fetchers.dcb_blueprints import read_blueprints
        cached = read_blueprints()
        cache.set("_blueprints", cached)
    owned = _load_owned()
    return [dict(b, owned=owned.get(b["id"], False)) for b in cached]


@app.post("/blueprints/owned")
def toggle_blueprint_owned(payload: dict):
    """Set owned status for a blueprint. Body: {id: str, owned: bool}"""
    bp_id     = payload.get("id", "")
    owned_val = bool(payload.get("owned", False))
    if not bp_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="id required")
    owned = _load_owned()
    if owned_val:
        owned[bp_id] = True
    else:
        owned.pop(bp_id, None)
    _save_owned(owned)
    return {"id": bp_id, "owned": owned_val}


# ── Ship image proxy (bypasses CORS for Electron renderer) ───────────────────

@app.get("/ship-image")
def get_ship_image(
    class_name: str = Query(...),
    display_name: str = Query(default=""),
):
    """Return the fleetyards image URL for a ship. Proxied to avoid CORS in Electron."""
    import re as _re
    import urllib.request as _req
    import urllib.parse as _up
    import json as _json

    def _slug(s: str) -> str:
        return _re.sub(r"-+", "-", s.strip().lower().replace("_", "-").replace(" ", "-"))

    slugs: list[str] = []
    slugs.append(_slug(class_name))
    if display_name:
        dn = _slug(display_name)
        if dn != slugs[0]:
            slugs.append(dn)

    for slug in slugs:
        url = f"https://api.fleetyards.net/v1/models/{_up.quote(slug)}/images?perPage=1&background=true"
        try:
            with _req.urlopen(url, timeout=8) as resp:
                data = _json.loads(resp.read())
                items = data.get("items", [])
                if items:
                    return {"image": items[0].get("mediumUrl"), "slug": slug}
        except Exception:
            continue

    return {"image": None}


# ── Refresh ───────────────────────────────────────────────────────────────────

@app.post("/refresh")
def refresh_all(version: str = Query(default=None)):
    """Full scan: sync Game2.dcb from Data.p4k, read p4k + DCB, save snapshot."""
    from datetime import datetime
    from src.fetchers.p4k_reader  import read_vehicles_from_p4k, get_p4k_version
    from src.fetchers.dcb_reader  import read_entities
    from src.storage.snapshot     import save_snapshot
    from src.fetchers.game_data_sync import sync_game_data_blocking
    from src.fetchers.dcb_utils   import NPC_EXCLUDE_EXACT as _NPC_EXACT, NPC_EXCLUDE_PATTERNS as _NPC_PAT

    version = version or datetime.now().strftime("%Y-%m-%d")

    # Sync Game2.dcb first so all subsequent reads use the latest version
    sync_result = sync_game_data_blocking(force=True)

    p4k_data = read_vehicles_from_p4k()
    data: dict = {
        "ships":    p4k_data.get("ships", []),
        "vehicles": p4k_data.get("vehicles", []),
    }

    local = read_entities()
    for cat, items in local.items():
        if cat in ("ships", "vehicles"):
            existing = {it.get("class_name", "").lower() for it in data[cat]}
            data[cat].extend(
                it for it in items
                if it.get("class_name", "").lower() not in existing
            )
        else:
            data[cat] = items
    for cat in local:
        data.setdefault(cat, [])

    for cat in ("ships", "vehicles"):
        data[cat] = [
            it for it in data[cat]
            if it.get("class_name", "").lower() not in _NPC_EXACT
            and not any(pat in it.get("class_name", "").lower() for pat in _NPC_PAT)
        ]

    save_snapshot(data, version)

    ore_locations_updated = False
    try:
        from src.fetchers.update_refinery_locations import update_locations
        update_locations()
        ore_locations_updated = True
    except Exception:
        pass

    counts = {k: len(v) for k, v in data.items()}
    bp_cached = cache.get("_blueprints", ttl=_TTL_STATS)
    if bp_cached is not None:
        counts["blueprints"] = len(bp_cached)

    cache.clear()

    return {
        "status":                "ok",
        "version":               version,
        "p4k_version":           get_p4k_version(),
        "dcb_sync":              sync_result,
        "counts":                counts,
        "ore_locations_updated": ore_locations_updated,
    }
