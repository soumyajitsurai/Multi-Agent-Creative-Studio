from fastapi.testclient import TestClient

from app.main import app

CODE = "studio-pass"


def test_wrong_passcode_is_refused(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", CODE)
    response = TestClient(app).post("/api/passcode", json={"passcode": "nope"})
    assert response.status_code == 401
    assert "set-cookie" not in response.headers
    assert CODE not in response.text


def test_right_passcode_sets_httponly_cookie(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", CODE)
    client = TestClient(app)
    response = client.post("/api/passcode", json={"passcode": CODE})
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "httponly" in response.headers["set-cookie"].lower()
    opened = client.get("/api/runs")
    assert opened.status_code == 200


def test_run_without_cookie_is_401(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", CODE)
    client = TestClient(app)
    response = client.post("/api/runs", json={"product": "beans"})
    assert response.status_code == 401
    assert response.request.headers.get("cookie") is None
    health = client.get("/health")
    assert health.status_code == 200
    card = client.get("/a2a/critic/.well-known/agent-card.json")
    assert card.status_code == 200
    assert card.request.headers.get("authorization") is None
