import pytest

from oraculum import InterpretationDepth, OracleDomain
from services.oracle_service import OracleService


class FakeLLM:
    def __init__(self, text: str | None = None, error: Exception | None = None):
        self.text = text
        self.error = error

    async def generate(self, prompt: str, metadata: dict = None) -> str:
        if self.error:
            raise self.error
        return self.text


def _service():
    service = OracleService(None)
    service.interpreter.interpret = lambda semantic_data, user_id=None: [
        {"symbol": "El Mago", "meaning": "Poder personal"}
    ]
    service.primary_ai = None
    service.secondary_ai = None
    return service


@pytest.mark.asyncio
async def test_oracle_service_returns_interpretation():
    service = _service()
    service.primary_ai = FakeLLM("Respuesta de prueba")

    result = await service.consult(
        domain=OracleDomain.TAROT,
        query="¿Qué energía rige mi día?",
        depth=InterpretationDepth.BASIC,
        user_id="test_admin",
    )

    assert result is not None
    assert result.narrative == "Respuesta de prueba"
    assert result.domain == OracleDomain.TAROT
    assert result.semantic.symbols


@pytest.mark.asyncio
async def test_oracle_service_uses_secondary_on_primary_failure():
    service = _service()
    service.primary_ai = FakeLLM(error=RuntimeError("fallo primario"))
    service.secondary_ai = FakeLLM("Respuesta secundaria")

    result = await service.consult(
        domain=OracleDomain.ASTROLOGY,
        query="Signo: Aries",
        depth=InterpretationDepth.BASIC,
        user_id="test_admin",
        context={"sign": "Aries", "birth_date": "1990-01-01", "focus": "amor"},
    )

    assert result.narrative == "Respuesta secundaria"


@pytest.mark.asyncio
async def test_oracle_service_falls_back_to_local_sql():
    service = _service()

    result = await service.consult(
        domain=OracleDomain.TAROT,
        query="Consulta sin IA",
        depth=InterpretationDepth.BASIC,
        user_id="test_admin",
    )

    assert "Interpretación de Respaldo" in result.narrative
    assert "El Mago" in result.narrative
