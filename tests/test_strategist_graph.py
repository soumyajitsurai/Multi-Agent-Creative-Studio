import httpx
from fastapi.testclient import TestClient

from app.main import app

TOKEN = "test-token"
SEARCH_KEY = "search-key"


class FakeTavily:
    def __init__(self, status: int, results: list | None = None):
        self.status = status
        self.results = results or []
        self.calls = []
        self.headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def post(self, path, json=None):
        self.calls.append((path, json))
        if self.status >= 400:
            return httpx.Response(self.status, json={"error": "down"})
        return httpx.Response(self.status, json={"results": self.results})


def _install(monkeypatch, fake: FakeTavily):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    monkeypatch.setenv("SEARCH_API_KEY", SEARCH_KEY)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def client(*_args, **kwargs):
        fake.headers = kwargs.get("headers") or {}
        return fake

    monkeypatch.setattr("agents.strategist.graph.httpx.Client", client)


def _post():
    return TestClient(app).post(
        "/a2a/strategist/",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "run_id": "run-1",
            "brief": {
                "brand_name": "Harbor Coffee",
                "product": "Morning beans",
                "audience": "People who want a slower morning",
                "voice": "Warm",
            },
        },
    )


def test_strategist_returns_sourced_insights(monkeypatch):
    fake = FakeTavily(
        200,
        [
            {"title": "Slower mornings", "url": "https://example.com/slow"},
            {"title": "Home brewing", "url": "https://example.com/brew"},
            {"title": "Quiet kitchens", "url": "https://example.com/quiet"},
            {"title": "No source", "url": ""},
        ],
    )
    _install(monkeypatch, fake)

    response = _post()

    assert response.status_code == 200
    body = response.json()
    assert body["tone"] == "Warm"
    assert body.get("status") != "SEARCH_UNAVAILABLE"
    assert body["insights"] == [
        {"text": "Slower mornings", "url": "https://example.com/slow"},
        {"text": "Home brewing", "url": "https://example.com/brew"},
        {"text": "Quiet kitchens", "url": "https://example.com/quiet"},
    ]
    assert body["sources"] == [
        "https://example.com/slow",
        "https://example.com/brew",
        "https://example.com/quiet",
    ]
    assert fake.calls[0][0] == "/search"
    assert "Morning beans" in fake.calls[0][1]["query"]
    assert fake.headers["Authorization"] == f"Bearer {SEARCH_KEY}"
    assert SEARCH_KEY not in response.text


def test_strategist_http_500_is_search_unavailable(monkeypatch):
    fake = FakeTavily(500)
    _install(monkeypatch, fake)

    response = _post()

    assert response.status_code == 200
    assert response.json() == {
        "agent": "strategist",
        "status": "SEARCH_UNAVAILABLE",
        "insights": [],
        "sources": [],
        "tone": "",
        "cost": 0,
    }
    assert SEARCH_KEY not in response.text
