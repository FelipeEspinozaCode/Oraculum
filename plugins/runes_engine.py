import random

from oraculum import InterpretationDepth, OracleDomain
from services.engines.base import BaseEngine
from services.engines.decorators import register_engine
from services.results.semantic import SemanticResult

RUNES = [
    ("Fehu", "Abundancia, prosperidad y nuevos recursos."),
    ("Uruz", "Fuerza, salud y superación de obstáculos."),
    ("Thurisaz", "Protección, defensa y ruptura de bloqueos."),
    ("Ansuz", "Comunicación, sabiduría y mensajes."),
    ("Raidho", "Viaje, dirección y ritmo correcto."),
    ("Kenaz", "Creatividad, conocimiento y claridad."),
    ("Gebo", "Regalo, alianza y equilibrio."),
    ("Wunjo", "Alegría, armonía y logro."),
    ("Hagalaz", "Transformación, crisis y liberación."),
    ("Nauthiz", "Necesidad, paciencia y aprendizaje."),
    ("Isa", "Pausa, introspección y concentración."),
    ("Jera", "Ciclos, cosecha y tiempo oportuno."),
    ("Eihwaz", "Resistencia, protección y cambio profundo."),
    ("Perthro", "Misterio, destino y potencial oculto."),
    ("Algiz", "Protección espiritual e intuición."),
    ("Sowilo", "Éxito, energía vital y guía."),
    ("Tiwaz", "Justicia, valentía y victoria."),
    ("Berkano", "Renacimiento, fertilidad y cuidado."),
    ("Ehwaz", "Progreso, confianza y movimiento."),
    ("Mannaz", "Comunidad, identidad y apoyo mutuo."),
    ("Laguz", "Intuición, flujo y emociones."),
    ("Ingwaz", "Gestación, potencial y cierre."),
    ("Dagaz", "Despertar, avance y equilibrio."),
    ("Othala", "Herencia, hogar y pertenencia."),
]


@register_engine(OracleDomain.RUNES)
class RunesEngine(BaseEngine):
    def interpret(
        self,
        query: str = None,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: dict | None = None,
    ) -> SemanticResult:
        actual_depth = depth.value if hasattr(depth, "value") else int(depth)
        count = {1: 1, 2: 2, 3: 3}.get(actual_depth, 1)
        drawn = random.sample(RUNES, k=min(count, len(RUNES)))
        symbols = [f"{name}: {meaning}" for name, meaning in drawn]

        return SemanticResult(
            domain=OracleDomain.RUNES,
            query=query or "Tirada de runas",
            depth=depth,
            symbols=symbols,
            themes=["Destino", "Sabiduría nórdica"],
            interpretation=f"Runas reveladas: {', '.join(name for name, _ in drawn)}",
        )
