def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_register_login_and_me(client):
    response = client.post(
        "/api/auth/register",
        json={"username": "Alice_1", "password": "secret123"},
    )
    assert response.status_code == 201

    response = client.post(
        "/api/auth/login",
        data={"username": "alice_1", "password": "secret123"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token"]
    assert payload["expires_in"] > 0

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["username"] == "alice_1"


def test_register_validation(client):
    response = client.post(
        "/api/auth/register",
        json={"username": "ab", "password": "short"},
    )
    assert response.status_code == 422


def test_invalid_depth_returns_422(auth_client):
    cases = [
        (
            "/api/v1/tarot/analysis",
            {"query": "hola", "depth": 99},
        ),
        (
            "/api/v1/astrology/analysis",
            {"birth_date": "1990-01-01", "sign": "Aries", "depth": 99},
        ),
        (
            "/api/v1/numerology/analysis",
            {"full_name": "Test", "birth_date": "1990-01-01", "depth": 99},
        ),
    ]
    for path, body in cases:
        response = auth_client.post(path, json=body)
        assert response.status_code == 422, (path, response.text)


def test_history_empty(auth_client):
    response = auth_client.get("/api/v1/history/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 0
    assert payload["items"] == []


def test_rate_limit_returns_429(auth_client, low_rate_limit):
    codes = [auth_client.get("/api/v1/history/").status_code for _ in range(3)]
    assert codes == [200, 200, 429]

    response = auth_client.get("/api/v1/history/")
    assert response.status_code == 429
    assert "Retry-After" in response.headers
