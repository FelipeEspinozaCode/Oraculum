import asyncio
import os
import sys
from pathlib import Path

# Configurar entorno ANTES de importar settings/oracle_service.
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["OLLAMA_ENABLED"] = "false"
os.environ.setdefault("ORACULUM_SECRET_KEY", "fallback-test-key-" + "x" * 40)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from oraculum import InterpretationDepth, OracleDomain  # noqa: E402
from services.oracle_service import OracleService  # noqa: E402


async def test_triple_redundancy():
    service = OracleService()

    print("\n--- LANZANDO CONSULTA (SIMULANDO FALLO DE IA) ---")
    query = "Cual es mi destino hoy?"

    res_num = await service.consult(
        OracleDomain.NUMEROLOGY,
        query,
        InterpretationDepth.BASIC,
        context={"full_name": "Ana Perez", "birth_date": "1990-01-01"},
    )
    print(f"\n[DOMINIO: {str(res_num.domain).upper()}]")
    print(f"NARRATIVA: {res_num.narrative}")

    res_astro = await service.consult(
        OracleDomain.ASTROLOGY,
        query,
        InterpretationDepth.BASIC,
        context={"sign": "Aries", "birth_date": "1990-01-01", "focus": "destino"},
    )
    print(f"\n[DOMINIO: {str(res_astro.domain).upper()}]")
    print(f"NARRATIVA: {res_astro.narrative}")


if __name__ == "__main__":
    asyncio.run(test_triple_redundancy())
