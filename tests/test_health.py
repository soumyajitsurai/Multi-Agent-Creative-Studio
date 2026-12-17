from fastapi.testclient import TestClient

from app.main import app


def test_health(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.request.headers.get("authorization") is None


def test_homepage_ignores_the_frozen_deploy_date(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    response = TestClient(app).get(
        "/",
        headers={"If-Modified-Since": "Sat, 20 Oct 2018 01:46:40 GMT"},
    )
    assert response.status_code == 200
    assert 'rel="stylesheet"' in response.text
    assert "last-modified" not in response.headers
