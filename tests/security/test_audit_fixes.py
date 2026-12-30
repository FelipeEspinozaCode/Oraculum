import asyncio
import io
import logging
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from ai.llm.budget import BudgetManager
from ai.llm.management.cost_control import CostController
from ai.llm.providers.ollama_client import OllamaClient
from api.auth.security import create_access_token
from infrastructure.config import settings
from oraculum import InterpretationDepth, OracleDomain
from services.oracle_service import OracleService
from services.persistence.db_reading_repository import DBReadingRepository
from services.remote.http_remote_engine import HTTPRemoteEngine
from services.resilience.cache import SimpleCache
from services.results.semantic import SemanticResult
from services.security.rate_limiter import RateLimiter


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


def test_public_registration_cannot_claim_admin_username(client, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_USERS", ["ops_admin"])

    response = client.post(
        "/api/auth/register",
        json={"username": "Ops_Admin", "password": "secret123"},
    )
    assert response.status_code == 409

    login = client.post(
        "/api/auth/login",
        data={"username": "ops_admin", "password": "secret123"},
    )
    assert login.status_code == 401

    normal = client.post(
        "/api/auth/register",
        json={"username": "normal_user", "password": "secret123"},
    )
    assert normal.status_code == 201


def test_body_limit_rejects_oversized_auth_json_and_form(client):
    limit = settings.MAX_REQUEST_BODY_BYTES
    oversized_json = b'{"username":"alice","password":"secret123","x":"' + b"a" * limit + b'"}'
    response = client.post(
        "/api/auth/register",
        content=oversized_json,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413

    oversized_form = b"username=alice&password=" + b"a" * limit
    response = client.post(
        "/api/auth/login",
        content=oversized_form,
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 413


def test_body_limit_applies_to_analysis_before_auth_and_supports_chunked(client):
    limit = settings.MAX_REQUEST_BODY_BYTES
    oversized = b'{"query":"' + b"a" * limit + b'"}'
    response = client.post(
        "/api/v1/tarot/analysis",
        content=oversized,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413

    small = client.post(
        "/api/v1/tarot/analysis",
        json={"query": "hola", "depth": 1},
    )
    assert small.status_code == 401

    def chunks():
        yield b'{"query":"'
        for _ in range(3):
            yield b"a" * (limit // 2)
        yield b'"}'

    response = client.post(
        "/api/v1/tarot/analysis",
        content=chunks(),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413


def test_rate_limit_is_per_user_and_ignores_untrusted_forwarded_for(
    auth_client, low_rate_limit
):
    alice = create_access_token({"sub": "alice"})
    bob = create_access_token({"sub": "bob"})
    alice_headers = {"Authorization": f"Bearer {alice}"}

    assert auth_client.get("/api/v1/history/", headers=alice_headers).status_code == 200
    assert auth_client.get("/api/v1/history/", headers=alice_headers).status_code == 200
    assert auth_client.get("/api/v1/history/", headers=alice_headers).status_code == 429
    assert auth_client.get(
        "/api/v1/history/", headers={"Authorization": f"Bearer {bob}"}
    ).status_code == 200

    low_rate_limit.users.clear()
    codes = [
        auth_client.get(
            "/api/v1/history/", headers={"X-Forwarded-For": f"203.0.113.{i}"}
        ).status_code
        for i in range(1, 4)
    ]
    assert codes == [200, 200, 429]


def test_rate_limiter_shared_storage_across_instances(tmp_path):
    path = tmp_path / "rate_limit.json"
    first = RateLimiter(max_requests=2, window_seconds=60, storage_path=str(path))
    second = RateLimiter(max_requests=2, window_seconds=60, storage_path=str(path))

    assert first.check("ip:198.51.100.1") is True
    assert second.check("ip:198.51.100.1") is True
    assert first.check("ip:198.51.100.1") is False
    assert second.check("ip:198.51.100.2") is True


def test_simple_cache_has_lru_bound_and_purges_expired_entries():
    cache = SimpleCache(ttl_seconds=60, max_entries=2)
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1
    cache.set("c", 3)
    assert len(cache) == 2
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3

    expiring = SimpleCache(ttl_seconds=0.01, max_entries=2)
    expiring.set("x", 1)
    time.sleep(0.02)
    assert len(expiring) == 0
    assert expiring.get("x") is None
    expiring.set("y", 1)
    expiring.set("z", 2)
    time.sleep(0.02)
    expiring.set("w", 3)
    assert len(expiring) == 1


def test_http_remote_engine_cache_isolates_principal_context_and_endpoint(monkeypatch):
    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append((url, json))
        return _FakeResponse(
            {
                "symbols": [str(len(calls))],
                "themes": ["tema"],
                "interpretation": "remota",
                "metadata": {"seq": len(calls)},
            }
        )

    monkeypatch.setattr("services.remote.http_remote_engine.requests.post", fake_post)
    HTTPRemoteEngine.invalidate_cache()
    engine = HTTPRemoteEngine(OracleDomain.TAROT, "http://remote-a/")
    depth = InterpretationDepth.BASIC

    first = engine.interpret("hola", depth=depth, context={"user_id": "alice"})
    cached = engine.interpret("hola", depth=depth, context={"user_id": "alice"})
    assert len(calls) == 1
    assert cached is first

    second = engine.interpret("hola", depth=depth, context={"user_id": "bob"})
    assert len(calls) == 2
    assert second.metadata["seq"] == 2

    other_engine = HTTPRemoteEngine(OracleDomain.TAROT, "http://remote-b/")
    third = other_engine.interpret("hola", depth=depth, context={"user_id": "alice"})
    assert len(calls) == 3
    assert third.metadata["seq"] == 3

    engine.interpret(
        "hola", depth=depth, context={"user_id": "alice", "extra": "x"}
    )
    assert len(calls) == 4

    engine.interpret(" x ", depth=depth, context={"user_id": "alice", "query": " x "})
    engine.interpret("x", depth=depth, context={"user_id": "alice", "query": "x"})
    assert len(calls) == 6


def test_deleting_reading_invalidates_remote_cache(monkeypatch, db_session):
    from infrastructure.db.models.reading_model import ReadingModel

    calls = []

    def fake_post(url, json=None, timeout=None):
        calls.append(url)
        return _FakeResponse(
            {
                "symbols": ["El Mago"],
                "themes": [],
                "interpretation": "remota",
                "metadata": {},
            }
        )

    monkeypatch.setattr("services.remote.http_remote_engine.requests.post", fake_post)
    HTTPRemoteEngine.invalidate_cache()
    engine = HTTPRemoteEngine(OracleDomain.TAROT, "http://remote/")
    context = {"user_id": "alice"}
    engine.interpret("consulta", depth=InterpretationDepth.BASIC, context=context)
    engine.interpret("consulta", depth=InterpretationDepth.BASIC, context=context)
    assert len(calls) == 1

    reading = ReadingModel(
        user_id="alice", domain="tarot", query="consulta", content="contenido"
    )
    db_session.add(reading)
    db_session.commit()
    db_session.refresh(reading)

    repository = DBReadingRepository(db_session)
    assert repository.delete(reading.id, user_id="alice") is True
    assert len(HTTPRemoteEngine._cache) == 0
    engine.interpret("consulta", depth=InterpretationDepth.BASIC, context=context)
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_oracle_service_passes_principal_to_engine():
    service = OracleService(None)
    captured = {}

    class DummyEngine:
        def interpret(self, query=None, depth=None, context=None):
            captured["context"] = context
            return SemanticResult(
                domain=OracleDomain.TAROT,
                query=query or "",
                depth=depth or InterpretationDepth.BASIC,
                symbols=["El Mago"],
                themes=[],
                interpretation="ok",
            )

    service.registry.get_engine = lambda domain: DummyEngine()
    service.interpreter.interpret = lambda semantic_data, user_id=None: []
    service.primary_ai = None
    service.secondary_ai = None

    await service.consult(
        OracleDomain.TAROT,
        "hola",
        InterpretationDepth.BASIC,
        user_id="alice",
        context={"query": "hola"},
    )
    assert captured["context"]["user_id"] == "alice"


def test_budget_reservations_are_atomic_across_threads_and_managers(tmp_path):
    path = tmp_path / "budget.json"
    managers = [BudgetManager(path) for _ in range(2)]
    barrier = threading.Barrier(8)

    def attempt(index: int) -> bool:
        barrier.wait()
        return managers[index % 2].reserve(f"r{index}", 0.6, 1.0)

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(attempt, range(8)))

    assert sum(1 for admitted in results if admitted) == 1
    winner = results.index(True)
    winner_manager = managers[winner % 2]
    assert winner_manager.get_total_spent() == 0.0

    winner_manager.settle(f"r{winner}", 0.5)
    assert winner_manager.get_total_spent() == 0.5
    assert managers[0].reserve("fits", 0.4, 1.0) is True
    assert managers[1].reserve("does-not-fit", 0.6, 1.0) is False
    assert managers[0].release("fits") is True
    assert managers[1].reserve("after-release", 0.5, 1.0) is True


def test_cost_controller_check_request_reserves_and_update_usage_settles(tmp_path):
    controller = CostController(
        provider="deepseek",
        storage_path=str(tmp_path / "budget.json"),
        daily_limit=1.0,
        cost_per_1k=1000.0,
    )
    assert controller.check_request(1) is True
    assert controller.check_request(1) is False
    controller.update_usage(0)
    assert controller.check_request(1) is True
    controller.update_usage(1)
    assert controller.budget_manager.get_total_spent() == pytest.approx(1.0)
    assert controller.check_request(0) is True


@pytest.mark.asyncio
async def test_ollama_client_settles_reservation_and_accounts_cost(monkeypatch, tmp_path):
    from ai.llm.providers import ollama_client as ollama_module

    controller = CostController(
        provider="ollama",
        storage_path=str(tmp_path / "budget.json"),
        daily_limit=10.0,
        cost_per_1k=1000.0,
    )
    reservation_id = controller.reserve(2)
    assert reservation_id is not None

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return _FakeResponse(
                {
                    "response": "hola",
                    "prompt_eval_count": 1,
                    "eval_count": 1,
                }
            )

    monkeypatch.setattr(ollama_module.httpx, "AsyncClient", FakeAsyncClient)
    client = OllamaClient(model="modelo", base_url="http://ollama.local")
    text = await client.generate(
        "prompt",
        metadata={
            "max_tokens": 10,
            "cost_controller": controller,
            "reservation_id": reservation_id,
        },
    )
    assert text == "hola"
    assert controller.budget_manager.get_total_spent() == pytest.approx(2.0)
    assert controller.budget_manager._read()["reservations"] == {}


class _BillingFakeLLM:
    def __init__(self, tokens: int, text: str | None = None, error: Exception | None = None):
        self.tokens = tokens
        self.text = text
        self.error = error
        self.calls = 0

    async def generate(self, prompt: str, metadata: dict | None = None) -> str | None:
        self.calls += 1
        if self.error:
            raise self.error
        metadata = metadata or {}
        controller = metadata.get("cost_controller")
        reservation_id = metadata.get("reservation_id")
        if controller is not None and reservation_id:
            await asyncio.to_thread(controller.settle, reservation_id, self.tokens)
        return self.text


@pytest.mark.asyncio
async def test_oracle_service_accounts_ollama_primary_and_enforces_budget(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("ORACULUM_BUDGET_PATH", str(tmp_path / "budget.json"))
    service = OracleService(None)
    controller = service.cost_controllers["ollama"]
    controller.daily_limit = 1.5
    controller.cost_per_token = 0.001
    controller.estimate_tokens = lambda prompt, max_tokens: 1000
    service._primary_provider = "ollama"
    fake = _BillingFakeLLM(tokens=1000, text="respuesta ollama")
    service.primary_ai = fake
    service.secondary_ai = None
    service.interpreter.interpret = lambda semantic_data, user_id=None: [
        {"symbol": "El Mago", "meaning": "Poder"}
    ]

    first = await service.consult(
        OracleDomain.TAROT,
        "consulta",
        InterpretationDepth.BASIC,
        user_id="u1",
    )
    assert first.narrative == "respuesta ollama"
    assert fake.calls == 1
    assert controller.budget_manager.get_total_spent() == pytest.approx(1.0)

    second = await service.consult(
        OracleDomain.TAROT,
        "consulta",
        InterpretationDepth.BASIC,
        user_id="u1",
    )
    assert fake.calls == 1
    assert "Interpretación de Respaldo" in second.narrative


@pytest.mark.asyncio
async def test_oracle_service_accounts_secondary_ollama_fallback_under_budget(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("ORACULUM_BUDGET_PATH", str(tmp_path / "budget.json"))
    service = OracleService(None)
    primary_controller = service.cost_controllers["deepseek"]
    secondary_controller = service.cost_controllers["ollama"]
    for controller in (primary_controller, secondary_controller):
        controller.daily_limit = 1.5
        controller.cost_per_token = 0.001
        controller.estimate_tokens = lambda prompt, max_tokens: 1000
    service._primary_provider = "deepseek"
    service.primary_ai = _BillingFakeLLM(tokens=1000, error=RuntimeError("fallo"))
    secondary = _BillingFakeLLM(tokens=1000, text="respuesta secundaria")
    service.secondary_ai = secondary
    service.interpreter.interpret = lambda semantic_data, user_id=None: [
        {"symbol": "El Mago", "meaning": "Poder"}
    ]

    first = await service.consult(
        OracleDomain.TAROT,
        "consulta",
        InterpretationDepth.BASIC,
        user_id="u1",
    )
    assert first.narrative == "respuesta secundaria"
    assert secondary.calls == 1
    assert secondary_controller.budget_manager.get_total_spent() == pytest.approx(1.0)

    second = await service.consult(
        OracleDomain.TAROT,
        "consulta",
        InterpretationDepth.BASIC,
        user_id="u1",
    )
    assert secondary.calls == 1
    assert "Interpretación de Respaldo" in second.narrative


@pytest.mark.asyncio
async def test_oracle_service_offloads_blocking_engine_from_event_loop():
    service = OracleService(None)

    class SlowEngine:
        def interpret(self, query=None, depth=None, context=None):
            time.sleep(0.25)
            return SemanticResult(
                domain=OracleDomain.TAROT,
                query=query or "",
                depth=depth or InterpretationDepth.BASIC,
                symbols=["El Mago"],
                themes=[],
                interpretation="ok",
            )

    service.registry.get_engine = lambda domain: SlowEngine()
    service.interpreter.interpret = lambda semantic_data, user_id=None: []
    service.primary_ai = None
    service.secondary_ai = None

    ticks = 0
    stop = False

    async def heartbeat():
        nonlocal ticks
        while not stop:
            ticks += 1
            await asyncio.sleep(0.02)

    task = asyncio.create_task(heartbeat())
    try:
        result = await service.consult(
            OracleDomain.TAROT,
            "consulta",
            InterpretationDepth.BASIC,
            user_id="u1",
        )
    finally:
        stop = True
        await task
    assert result.narrative
    assert ticks >= 3


def test_uvicorn_access_log_redacts_query_string():
    from infrastructure.logging import install_access_log_redaction

    install_access_log_redaction()
    access_logger = logging.getLogger("uvicorn.access")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(message)s"))
    previous_level = access_logger.level
    access_logger.setLevel(logging.INFO)
    access_logger.addHandler(handler)
    try:
        access_logger.info(
            '%s - "%s %s HTTP/%s" %d',
            "127.0.0.1:5000",
            "GET",
            "/api/v1/history/?keyword=secreto&date_from=2000-01-01&domain=tarot",
            "1.1",
            200,
        )
    finally:
        access_logger.removeHandler(handler)
        access_logger.setLevel(previous_level)

    output = stream.getvalue()
    assert "secreto" not in output
    assert "/api/v1/history/?<redacted>" in output


def _run_git(repo: Path, *args: str) -> None:
    env = {
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }
    import os

    merged_env = os.environ.copy()
    merged_env.update(env)
    subprocess.run(
        ["git", *args],
        cwd=repo,
        env=merged_env,
        check=True,
        capture_output=True,
    )


def test_secret_scan_detects_retained_history_secret_by_default(tmp_path, monkeypatch):
    from scripts import check_secrets

    repo = tmp_path / "repo"
    repo.mkdir()
    _run_git(repo, "init")
    _run_git(repo, "config", "user.name", "test")
    _run_git(repo, "config", "user.email", "test@example.invalid")

    secret_file = repo / "app.py"
    secret_file.write_text(
        "KEY = 'sk-" + "a" * 24 + "'\n",
        encoding="utf-8",
    )
    _run_git(repo, "add", ".")
    _run_git(repo, "commit", "-m", "add secret")
    secret_file.unlink()
    _run_git(repo, "add", "-A")
    _run_git(repo, "commit", "-m", "remove secret")

    monkeypatch.setenv("ORACULUM_SECRET_SCAN_ROOT", str(repo))
    assert check_secrets.main(["--no-history"]) == 0
    assert check_secrets.main([]) == 1
    assert check_secrets.main(["--history"]) == 1


def test_sqlite_sidecars_are_ignored_for_git_and_docker():
    root = Path(__file__).resolve().parents[2]
    gitignore = (root / ".gitignore").read_text(encoding="utf-8")
    dockerignore = (root / ".dockerignore").read_text(encoding="utf-8")
    for suffix in ("-wal", "-shm", "-journal"):
        assert f"*{suffix}" in gitignore
        assert f"*{suffix}" in dockerignore
    for name in (
        "oraculum.db-wal",
        "oraculum.db-shm",
        "oraculum.db-journal",
        "oraculum.sqlite3-wal",
    ):
        result = subprocess.run(
            ["git", "check-ignore", "-q", name],
            cwd=root,
            capture_output=True,
        )
        assert result.returncode == 0, name
