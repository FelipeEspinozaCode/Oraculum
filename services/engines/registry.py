from __future__ import annotations

from typing import Callable, Dict

from oraculum import OracleDomain, UnsupportedOracleDomainError
from services.engines.base import BaseEngine

EngineFactory = Callable[[], BaseEngine]


class EngineRegistry:
    """Registro central de motores oraculares."""

    _engines: Dict[OracleDomain, EngineFactory] = {}

    @classmethod
    def register(cls, domain: OracleDomain, engine_cls: Callable[[], BaseEngine]) -> None:
        cls._engines[domain] = engine_cls

    @classmethod
    def register_instance(cls, domain: OracleDomain, engine: BaseEngine) -> None:
        """Registra una instancia concreta (útil para motores remotos)."""
        cls._engines[domain] = lambda: engine

    @classmethod
    def reset(cls) -> None:
        """Limpia el registro. Útil para tests."""
        cls._engines.clear()

    def get_engine(self, domain: OracleDomain) -> BaseEngine:
        """Busca e instancia el motor solicitado. (Sincronizado con OracleService)"""
        if domain not in self._engines:
            raise UnsupportedOracleDomainError(domain)
        return self._engines[domain]()


def register_engine(domain: OracleDomain):
    """Decorador para registro automático de motores."""

    def decorator(cls):
        EngineRegistry.register(domain, cls)
        return cls

    return decorator
