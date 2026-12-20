# services/remote/base_remote_engine.py

"""
BaseRemoteEngine
================
Clase base para engines que viven fuera del sistema (microservicios IA).
No conoce FastAPI ni OracleService.
Solo trabaja con SemanticResult.
"""

from typing import Any, Optional

from oraculum import InterpretationDepth, OracleDomain
from services.engines.base import BaseEngine
from services.results.semantic import SemanticResult


class BaseRemoteEngine(BaseEngine):
    """Interfaz base para cualquier engine remoto."""

    domain: OracleDomain

    def interpret(
        self,
        query: str,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: Optional[dict[str, Any]] = None,
    ) -> SemanticResult:
        raise NotImplementedError("Remote engine must implement interpret()")
