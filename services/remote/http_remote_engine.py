import hashlib
from typing import Any, Optional

import requests

from oraculum import InterpretationDepth, OracleDomain
from services.remote.base_remote_engine import BaseRemoteEngine
from services.resilience.cache import SimpleCache
from services.resilience.circuit_breaker import CircuitBreaker
from services.results.semantic import SemanticResult


class HTTPRemoteEngine(BaseRemoteEngine):

    _cache = SimpleCache(ttl_seconds=300)
    _circuit_breaker = CircuitBreaker()

    def __init__(self, domain: OracleDomain, endpoint_url: str, timeout: int = 5):
        self.domain = domain
        self.endpoint_url = endpoint_url
        self.timeout = timeout

    def _cache_key(self, query: str, depth: InterpretationDepth) -> str:
        query_hash = hashlib.sha256((query or "").encode("utf-8")).hexdigest()[:16]
        return f"{self.domain.value}:{depth.value}:{query_hash}"

    def interpret(
        self,
        query: str = None,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: Optional[dict[str, Any]] = None,
    ) -> SemanticResult:
        query = query or ""
        key = self._cache_key(query, depth)

        # 1) Cache
        cached = self._cache.get(key)
        if cached:
            return cached

        # 2) Circuit breaker
        if not self._circuit_breaker.can_execute():
            raise RuntimeError("Servicio remoto temporalmente deshabilitado por fallos")

        try:
            payload = {
                "domain": self.domain.value,
                "query": query,
                "depth": depth.value,
                "context": context or {},
            }
            response = requests.post(
                self.endpoint_url, json=payload, timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

            result = SemanticResult(
                domain=self.domain,
                query=query or "Consulta remota",
                depth=depth,
                symbols=data.get("symbols", []),
                themes=data.get("themes", []),
                interpretation=data.get("interpretation", "Interpretación remota"),
                metadata=data.get("metadata", {"source": "remote"}),
            )

            self._cache.set(key, result)
            self._circuit_breaker.record_success()
            return result

        except Exception:
            self._circuit_breaker.record_failure()
            raise
