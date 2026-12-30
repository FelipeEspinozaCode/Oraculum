"""
SimpleCache
===========

Cache en memoria para resultados simbólicos.
Evita llamadas repetidas a engines costosos (ej: remotos).
"""

import time
from collections import OrderedDict
from threading import RLock
from typing import Any

from ai.llm.observability.metrics import MetricsCollector


class SimpleCache:
    def __init__(self, ttl_seconds: int = 300, max_entries: int = 1024):
        self.ttl = ttl_seconds
        self.max_entries = max(0, int(max_entries))
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = RLock()
        self.metrics = MetricsCollector.instance()

    def _is_valid(self, timestamp: float) -> bool:
        return (time.time() - timestamp) < self.ttl

    def _purge_expired_locked(self) -> None:
        expired = [
            key
            for key, (timestamp, _) in self._store.items()
            if not self._is_valid(timestamp)
        ]
        for key in expired:
            del self._store[key]

    def get(self, key: str):
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.metrics.inc_cache_miss()
                return None

            timestamp, value = entry
            if not self._is_valid(timestamp):
                del self._store[key]
                self.metrics.inc_cache_miss()
                return None

            self._store.move_to_end(key)
            self.metrics.inc_cache_hit()
            return value

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if self.max_entries <= 0:
                return
            self._purge_expired_locked()
            if key in self._store:
                del self._store[key]
            self._store[key] = (time.time(), value)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired_locked()
            return len(self._store)
