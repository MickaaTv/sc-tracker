"""Simple TTL-aware in-memory cache for the SC Tracker API."""
import time
from typing import Any


class _Cache:
    def __init__(self):
        self._data: dict[str, tuple[Any, float]] = {}

    def get(self, key: str, ttl: float = 0) -> Any | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        val, ts = entry
        if ttl > 0 and time.time() - ts > ttl:
            return None
        return val

    def set(self, key: str, val: Any) -> None:
        self._data[key] = (val, time.time())

    def clear(self, key: str = None) -> None:
        if key:
            self._data.pop(key, None)
        else:
            self._data.clear()


cache = _Cache()
