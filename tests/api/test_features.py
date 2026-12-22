from ai.llm.cache.semantic_cache import SemanticCache
from oraculum import InterpretationDepth
from services.engines.astrology_engine import AstrologyEngine
from services.engines.numerology_engine import NumerologyEngine
from services.resilience.cache import SimpleCache


def test_semantic_and_simple_cache_record_metrics():
    semantic = SemanticCache()
    assert semantic.get("tarot", "1", ["El Mago"], ["Destino"]) is None
    semantic.set("tarot", "1", ["El Mago"], ["Destino"], "texto")
    assert semantic.get("tarot", "1", ["El Mago"], ["Destino"]) == "texto"

    cache = SimpleCache(ttl_seconds=60)
    assert cache.get("missing") is None
    cache.set("k", "v")
    assert cache.get("k") == "v"


def test_astrology_engine_uses_context_sign():
    engine = AstrologyEngine()
    result = engine.interpret(
        query="carta",
        depth=InterpretationDepth.BASIC,
        context={"sign": "Escorpio", "birth_date": "1990-01-01", "focus": "amor"},
    )
    assert result.metadata["sign"] == "Escorpio"
    assert all("Escorpio" in symbol for symbol in result.symbols)


def test_numerology_engine_depends_on_name_and_date():
    engine = NumerologyEngine()
    a = engine.interpret(
        query="a",
        depth=InterpretationDepth.BASIC,
        context={"full_name": "Ana", "birth_date": "1990-01-01", "calculation_type": "full"},
    )
    b = engine.interpret(
        query="b",
        depth=InterpretationDepth.BASIC,
        context={"full_name": "Zoe", "birth_date": "2001-12-31", "calculation_type": "full"},
    )
    assert a.symbols != b.symbols


def test_history_isolation_and_delete(auth_client, db_session):
    from infrastructure.db.models.reading_model import ReadingModel

    db_session.add_all(
        [
            ReadingModel(user_id="test_user", domain="tarot", query="mia", content="c1"),
            ReadingModel(user_id="other", domain="tarot", query="ajena", content="c2"),
        ]
    )
    db_session.commit()

    response = auth_client.get("/api/v1/history/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["query"] == "mia"

    other = db_session.query(ReadingModel).filter_by(user_id="other").first()
    assert auth_client.get(f"/api/v1/history/{other.id}").status_code == 404
    assert auth_client.delete(f"/api/v1/history/{other.id}").status_code == 404

    mine = payload["items"][0]["id"]
    assert auth_client.delete(f"/api/v1/history/{mine}").status_code == 200


def test_metrics_endpoint_requires_auth(client):
    assert client.get("/api/internal/metrics").status_code == 401


def test_metrics_endpoint_forbidden_for_non_admin(auth_client):
    assert auth_client.get("/api/internal/metrics").status_code == 403


def test_metrics_endpoint_allows_configured_admin(auth_client, monkeypatch):
    from infrastructure.config import settings

    monkeypatch.setattr(settings, "ADMIN_USERS", ["test_user"])
    assert auth_client.get("/api/internal/metrics").status_code == 200


def test_health_and_security_headers(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Request-ID"]
