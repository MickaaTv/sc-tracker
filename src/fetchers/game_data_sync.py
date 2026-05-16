"""
Keeps data/Game2.dcb current by extracting it from Data.p4k whenever
the SC build version changes (checked via build_manifest.id).

Uses scdatatools P4KFile for extraction — same mechanism as p4k_reader.py.
"""
import io
import json
import sys
import threading
from pathlib import Path

_ROOT         = Path(__file__).parent.parent.parent
_DATA_DIR     = _ROOT / "data"
_VERSION_FILE = _DATA_DIR / ".dcb_version"

_lock   = threading.Lock()
_status: dict = {"state": "idle", "message": "Not started"}


def get_sync_status() -> dict:
    return dict(_status)


def get_p4k_info() -> dict | None:
    """Return version info parsed from build_manifest.id next to Data.p4k."""
    from src.fetchers.dcb_utils import find_p4k
    p4k = find_p4k()
    if not p4k:
        return None
    manifest = p4k.parent / "build_manifest.id"
    if not manifest.exists():
        return None
    try:
        d = json.loads(manifest.read_text(encoding="utf-8")).get("Data", {})
        return {
            "build_id": d.get("BuildId", ""),
            "version":  d.get("Version", ""),
            "branch":   d.get("Branch", ""),
            "p4k_path": str(p4k),
        }
    except Exception:
        return None


def _cached_build_id() -> str:
    try:
        return _VERSION_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _do_sync(force: bool) -> dict:
    global _status

    info = get_p4k_info()
    if not info:
        return {"state": "error", "message": "Data.p4k not found — check SC installation path in dcb_utils.py"}

    build_id = info["build_id"]
    dcb_dest = _DATA_DIR / "Game2.dcb"

    if not force and _cached_build_id() == build_id and dcb_dest.exists():
        return {"state": "ok", "message": f"Up to date — {info['version']}", "extracted": False}

    _status = {"state": "running", "message": f"Extracting Game2.dcb ({info['version']})…"}

    _DATA_DIR.mkdir(parents=True, exist_ok=True)

    old_err = sys.stderr
    sys.stderr = io.StringIO()
    try:
        from scdatatools.p4k import P4KFile
        p4k = P4KFile(info["p4k_path"])
        names = p4k.namelist()
        dcb_entries = [n for n in names if n.lower().endswith("game2.dcb")]
        if not dcb_entries:
            return {"state": "error", "message": "Game2.dcb entry not found inside Data.p4k"}
        raw = p4k.read(dcb_entries[0])
        p4k.close()
    except Exception as exc:
        return {"state": "error", "message": f"Failed to read Data.p4k: {exc}"}
    finally:
        sys.stderr = old_err

    dcb_dest.write_bytes(raw)
    _VERSION_FILE.write_text(build_id, encoding="utf-8")
    return {
        "state":     "ok",
        "message":   f"Game2.dcb updated — {info['version']}",
        "extracted": True,
        "version":   info["version"],
        "build_id":  build_id,
    }


def sync_game_data(force: bool = False, on_done=None) -> None:
    """
    Start a background sync of Game2.dcb.  Returns immediately.
    Only one sync runs at a time — concurrent calls are silently ignored.
    on_done(result) is called when the sync finishes.
    """
    global _status
    if not _lock.acquire(blocking=False):
        return

    _status = {"state": "running", "message": "Starting…"}

    def _run():
        global _status
        try:
            result = _do_sync(force)
            _status = result
            if on_done:
                on_done(result)
        finally:
            _lock.release()

    threading.Thread(target=_run, daemon=True).start()


def sync_game_data_blocking(force: bool = False) -> dict:
    """
    Sync Game2.dcb synchronously.  Blocks the caller until done (max 5 min).
    Returns a result dict with keys: state, message, extracted, version.
    """
    global _status
    if not _lock.acquire(timeout=300):
        return {"state": "error", "message": "Sync lock timeout — another sync may be stuck"}
    try:
        _status = {"state": "running", "message": "Starting…"}
        result = _do_sync(force)
        _status = result
        return result
    finally:
        _lock.release()
