from fastapi.testclient import TestClient

from app.main import app


def test_mcp_post_without_token_is_401(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    response = TestClient(app).post("/mcp")
    assert response.status_code == 401
    assert response.request.headers.get("authorization") is None
