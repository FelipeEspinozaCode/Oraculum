import os
import tempfile

# Debe configurarse antes de importar api.main / infrastructure.config.
os.environ.setdefault(
    "ORACULUM_SECRET_KEY",
    "9f3c7a1e5b2d4f608a1c3e5f7b9d2a4c6e8f0a2b4c6d8e0f1a3b5c7d9e0f2a4b",
)
os.environ.setdefault("DEEPSEEK_API_KEY", "")
os.environ.setdefault("OLLAMA_ENABLED", "false")
os.environ.setdefault("RATE_LIMIT_MAX_REQUESTS", "1000")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("ENABLE_DOCS", "true")
os.environ.setdefault("ORACULUM_ADMIN_USERS", "")
os.environ.setdefault(
    "ORACULUM_BUDGET_PATH",
    os.path.join(tempfile.gettempdir(), f"oraculum-test-budget-{os.getpid()}.json"),
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.main import app
from infrastructure.db.database import Base, get_db


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        test_client.close()


@pytest.fixture()
def auth_client(client):
    from api.auth.security import get_current_user

    app.dependency_overrides[get_current_user] = lambda: "test_user"
    try:
        yield client
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def low_rate_limit():
    from services.security.rate_limiter import RateLimiter

    limiter = RateLimiter.instance()
    old = (limiter.max_requests, limiter.window_seconds)
    limiter.max_requests = 2
    limiter.window_seconds = 60
    limiter.users.clear()
    try:
        yield limiter
    finally:
        limiter.max_requests, limiter.window_seconds = old
        limiter.users.clear()
