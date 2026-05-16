import json
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent.parent.parent
DATA_DIR = ROOT / "data" / "snapshots"


def save_snapshot(data: dict, version: str = None) -> Path:
    if not version:
        version = datetime.now().strftime("%Y-%m-%d_%H%M")

    snap_dir = DATA_DIR / version
    snap_dir.mkdir(parents=True, exist_ok=True)

    for key, content in data.items():
        with open(snap_dir / f"{key}.json", "w", encoding="utf-8") as f:
            json.dump(content, f, indent=2, ensure_ascii=False)

    return snap_dir


def load_snapshot(version: str) -> dict:
    snap_dir = DATA_DIR / version
    if not snap_dir.exists():
        raise FileNotFoundError(f"Snapshot introuvable : {version}")
    results = {}
    for fp in snap_dir.glob("*.json"):
        with open(fp, encoding="utf-8") as f:
            results[fp.stem] = json.load(f)
    return results


def list_snapshots() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted([d.name for d in DATA_DIR.iterdir() if d.is_dir()], reverse=True)
