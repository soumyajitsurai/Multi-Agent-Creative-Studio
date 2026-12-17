from fastapi.testclient import TestClient

from app.main import app

TOKEN = "test-token"
BODY = {
    "run_id": "run-1",
    "brief": {"product": "beans", "launch_date": "2026-12-20"},
    "captions": ["Morning beans."],
    "images": [{"url": "https://example.com/a.png", "prompt": "beans"}],
    "launch_date": "2026-12-20",
}


class FakeClient:
    def __init__(self, url, *, auth, result):
        self.url = url
        self.auth = auth
        self.result = result
        self.calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return self.result


def _post(monkeypatch, result):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    holder = {}

    def fake_client(url, *, auth):
        client = FakeClient(url, auth=auth, result=result)
        holder["client"] = client
        return client

    monkeypatch.setattr("agents.pm.graph.Client", fake_client)
    response = TestClient(app).post(
        "/a2a/pm/",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=BODY,
    )
    return response, holder["client"]


def test_timeline_stays_on_or_before_launch_date(monkeypatch):
    response, client = _post(monkeypatch, {"page_url": "https://www.notion.so/campaign"})

    assert response.status_code == 200
    body = response.json()
    dues = [item["due"] for item in body["timeline"]]
    tasks = [item["task"] for item in body["timeline"]]
    assert dues == sorted(dues)
    assert dues[0] == "2026-12-13"
    assert dues[-1] == "2026-12-20"
    assert tasks[0] == "Prepare the images"
    assert tasks[-1] == "Publish the campaign"
    assert body["notion_page_url"] == "https://www.notion.so/campaign"
    assert client.auth == TOKEN
    assert client.url.endswith("/mcp/")
    assert client.calls[0][0] == "create_campaign_page"
    assert client.calls[0][1]["timeline"] == body["timeline"]
    assert client.calls[0][1]["title"].startswith("beans — ")


def test_notion_failure_still_returns_the_timeline(monkeypatch):
    response, _client = _post(monkeypatch, {"error": "Notion returned 401"})

    assert response.status_code == 200
    body = response.json()
    dues = [item["due"] for item in body["timeline"]]
    assert dues == sorted(dues)
    assert all(due <= "2026-12-20" for due in dues)
    assert body["notion_error"] == "Notion returned 401"
    assert "notion_page_url" not in body
