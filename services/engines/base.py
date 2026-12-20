from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from oraculum import InterpretationDepth
from services.results.semantic import SemanticResult


class BaseEngine(ABC):
    """
    Interfaz base de motores oraculares.
    """

    domain: str

    @abstractmethod
    def interpret(
        self,
        query: str,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: Optional[dict[str, Any]] = None,
    ) -> SemanticResult:
        raise NotImplementedError
