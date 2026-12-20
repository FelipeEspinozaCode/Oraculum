import random

from oraculum import InterpretationDepth, OracleDomain
from services.engines.base import BaseEngine
from services.engines.registry import register_engine
from services.results.semantic import SemanticResult
from services.utils.matcher import normalize_text


@register_engine(OracleDomain.ASTROLOGY)
class AstrologyEngine(BaseEngine):
    """
    Motor especializado en configuraciones planetarias y zodiacales.
    """

    PLANETS = ["Sol", "Luna", "Mercurio", "Venus", "Marte", "Jupiter", "Saturno"]
    SIGNS = [
        "Aries", "Tauro", "Geminis", "Cancer", "Leo", "Virgo",
        "Libra", "Escorpio", "Sagitario", "Capricornio", "Acuario", "Piscis",
    ]

    def _normalize_sign(self, sign: str | None) -> str | None:
        if not sign:
            return None
        wanted = normalize_text(sign)
        for candidate in self.SIGNS:
            if normalize_text(candidate) == wanted:
                return candidate
        return None

    def interpret(
        self,
        query: str = None,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: dict | None = None,
    ) -> SemanticResult:
        ctx = context or {}
        actual_depth = depth.value if hasattr(depth, "value") else int(depth)
        num_points = {1: 2, 2: 4, 3: 6}.get(actual_depth, 2)

        sign = self._normalize_sign(ctx.get("sign")) or random.choice(self.SIGNS)
        focus = str(ctx.get("focus") or "general")[:100]
        birth_date = ctx.get("birth_date")

        selected_planets = random.sample(self.PLANETS, k=min(num_points, len(self.PLANETS)))
        aspectos = [f"{p} en {sign}" for p in selected_planets]

        return SemanticResult(
            domain=OracleDomain.ASTROLOGY,
            query=query or f"Signo: {sign}, Foco: {focus}",
            depth=depth,
            symbols=aspectos,
            themes=["Dinamicas Celestes", "Energia Estelar", f"Foco: {focus}"],
            interpretation=f"Configuracion astral para {sign}: {', '.join(aspectos)}",
            confidence=1.0,
            metadata={
                "zodiac": "Tropical",
                "house_system": "Placidus",
                "sign": sign,
                "focus": focus,
                "birth_date": birth_date,
            },
        )
