import pytest

from oraculum import OracleDomain, UnsupportedOracleDomainError
from services.engines.base import BaseEngine
from services.engines.registry import EngineRegistry


@pytest.fixture(autouse=True)
def restore_registry():
    snapshot = dict(EngineRegistry._engines)
    yield
    EngineRegistry._engines = snapshot


class DummyEngine(BaseEngine):
    def interpret(self, query, depth=None, context=None):
        return "dummy"


def test_registry_resolves_correct_engine():
    registry = EngineRegistry()
    registry.register(OracleDomain.RUNES, DummyEngine)

    engine = registry.get_engine(OracleDomain.RUNES)
    assert isinstance(engine, DummyEngine)


def test_registry_raises_error_for_unregistered_domain():
    registry = EngineRegistry()
    with pytest.raises(UnsupportedOracleDomainError):
        registry.get_engine("invalid_domain")
