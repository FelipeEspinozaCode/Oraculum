from collections import defaultdict
from threading import Lock

import psutil


class MetricsCollector:
    """
    Registro central de métricas unificado (IA + Sistema).
    Implementado como Singleton por proceso.
    """

    _instance = None
    _lock = Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(MetricsCollector, cls).__new__(cls)
                cls._instance._initialize()
            return cls._instance

    def _initialize(self):
        if not hasattr(self, "initialized"):
            self.provider_calls = defaultdict(int)
            self.tokens_used = 0
            self.cache_hits = 0
            self.cache_misses = 0
            self.fallback_activations = 0
            self.error_count = 0
            self.active_requests = 0
            self.initialized = True

    @classmethod
    def instance(cls):
        return cls()

    # --- Sistema ---
    def increment_request(self):
        with self._lock:
            self.active_requests += 1

    def decrement_request(self):
        with self._lock:
            self.active_requests = max(0, self.active_requests - 1)

    def record_error(self):
        with self._lock:
            self.error_count += 1

    # --- IA ---
    def inc_provider(self, provider: str):
        with self._lock:
            self.provider_calls[provider] += 1

    def inc_cache_hit(self):
        with self._lock:
            self.cache_hits += 1

    def inc_cache_miss(self):
        with self._lock:
            self.cache_misses += 1

    def inc_fallback(self):
        with self._lock:
            self.fallback_activations += 1

    def record_tokens(self, tokens: int):
        with self._lock:
            self.tokens_used += max(0, int(tokens or 0))

    def reset(self):
        with self._lock:
            self.provider_calls = defaultdict(int)
            self.tokens_used = 0
            self.cache_hits = 0
            self.cache_misses = 0
            self.fallback_activations = 0
            self.error_count = 0
            self.active_requests = 0

    def get_snapshot(self):
        """Devuelve un diccionario con el estado actual del sistema e IA."""
        with self._lock:
            total_cache = self.cache_hits + self.cache_misses
            return {
                "cpu_usage": psutil.cpu_percent(),
                "ram_usage": psutil.virtual_memory().percent,
                "active_requests": self.active_requests,
                "error_count": self.error_count,
                "tokens_used": self.tokens_used,
                "provider_calls": dict(self.provider_calls),
                "fallback_activations": self.fallback_activations,
                "cache_hits": self.cache_hits,
                "cache_misses": self.cache_misses,
                "cache_efficiency": (
                    (self.cache_hits / total_cache) * 100 if total_cache else 0.0
                ),
            }
