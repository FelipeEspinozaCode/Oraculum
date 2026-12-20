import re

from oraculum import InterpretationDepth, OracleDomain
from services.engines.base import BaseEngine
from services.engines.registry import register_engine
from services.results.semantic import SemanticResult


@register_engine(OracleDomain.NUMEROLOGY)
class NumerologyEngine(BaseEngine):
    GEMATRIA_MAP = {
        'a': 1, 'j': 1, 's': 1, 'b': 2, 'k': 2, 't': 2, 'c': 3, 'l': 3, 'u': 3,
        'd': 4, 'm': 4, 'v': 4, 'e': 5, 'n': 5, 'w': 5, 'f': 6, 'o': 6, 'x': 6,
        'g': 7, 'p': 7, 'y': 7, 'h': 8, 'q': 8, 'z': 8, 'i': 9, 'r': 9,
    }
    VOWELS = set("aeiou")

    def _reduce(self, n: int) -> int:
        while n > 9 and n not in [11, 22, 33]:
            n = sum(int(digit) for digit in str(n))
        return n

    def _calculate_number(self, text: str) -> int:
        clean_text = re.sub(r'[^a-z]', '', (text or "").lower())
        total = sum(self.GEMATRIA_MAP.get(char, 0) for char in clean_text)
        return self._reduce(total)

    def _calculate_vowels(self, text: str) -> int:
        clean_text = re.sub(r'[^a-z]', '', (text or "").lower())
        total = sum(self.GEMATRIA_MAP.get(char, 0) for char in clean_text if char in self.VOWELS)
        return self._reduce(total)

    def _life_path(self, birth_date: str | None) -> int | None:
        if not birth_date:
            return None
        digits = re.findall(r'\d', str(birth_date))
        if not digits:
            return None
        return self._reduce(sum(int(d) for d in digits))

    def interpret(
        self,
        query: str = None,
        depth: InterpretationDepth = InterpretationDepth.BASIC,
        context: dict | None = None,
    ) -> SemanticResult:
        ctx = context or {}
        full_name = str(ctx.get("full_name") or query or "")
        birth_date = str(ctx.get("birth_date") or "")
        calculation_type = str(ctx.get("calculation_type") or "life_path")

        name_number = self._calculate_number(full_name)
        soul_urge = self._calculate_vowels(full_name)
        life_path = self._life_path(birth_date)

        if calculation_type == "life_path":
            chosen = life_path if life_path is not None else name_number
            symbols = [str(chosen)]
        elif calculation_type == "expression":
            symbols = [str(name_number)]
        elif calculation_type == "soul_urge":
            symbols = [str(soul_urge)]
        else:
            candidates = [name_number, life_path, soul_urge]
            symbols = sorted({str(n) for n in candidates if n is not None}, key=int)

        symbols = sorted(set(symbols), key=int)

        return SemanticResult(
            domain=OracleDomain.NUMEROLOGY,
            query=query or full_name or "Análisis numerológico",
            depth=depth,
            symbols=symbols,
            themes=["Destino", "Vibracion"],
            interpretation=f"Analisis numerologico ({calculation_type}): {', '.join(symbols)}",
            confidence=1.0,
            metadata={
                "calculation_type": calculation_type,
                "name_number": name_number,
                "soul_urge": soul_urge,
                "life_path": life_path,
                "full_name": full_name or None,
                "birth_date": birth_date or None,
            },
        )
