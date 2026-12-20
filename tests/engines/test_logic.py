from oraculum import InterpretationDepth
from services.engines.numerology_engine import NumerologyEngine


def test_gematria_calculation():
    engine = NumerologyEngine()
    res = engine.interpret("Juan", InterpretationDepth.BASIC)
    assert "1" in res.symbols

def test_master_number_retention():
    engine = NumerologyEngine()
    res = engine.interpret("ki", InterpretationDepth.BASIC)
    assert "11" in res.symbols
