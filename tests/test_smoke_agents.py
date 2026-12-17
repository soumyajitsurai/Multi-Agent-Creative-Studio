import json
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.main import app
from app.smoke import AGENTS
from common.public_url import public_base

TOKEN = "test-token"


def test_agent_cards_are_open(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    client = TestClient(app)
    for slug, name in AGENTS:
        response = client.get(f"/a2a/{slug}/.well-known/agent-card.json")
        assert response.status_code == 200
        body = response.json()
        assert body["name"] == name
        interface = body["supportedInterfaces"][0]
        assert interface["url"] == f"{public_base()}/a2a/{slug}/rpc"
        assert interface["protocolBinding"] == "JSONRPC"
        assert interface["protocolVersion"] == "1.0"


def test_agent_post_without_token_is_401(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    client = TestClient(app)
    for slug, _name in AGENTS:
        response = client.post(f"/a2a/{slug}/")
        assert response.status_code == 401


def test_agent_post_names_itself(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    client = TestClient(app)
    for slug, _name in AGENTS:
        if slug in {"copywriter", "critic", "pm", "designer", "strategist"}:
            continue
        response = client.post(
            f"/a2a/{slug}/",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        assert response.status_code == 200
        assert response.json() == {"agent": slug, "ok": True}


def test_agents_yaml_points_at_localhost():
    addresses = yaml.safe_load(Path("config/agents.yaml").read_text())
    assert set(addresses) == {slug for slug, _name in AGENTS}
    for slug, _name in AGENTS:
        assert addresses[slug] == f"http://localhost:8000/a2a/{slug}"


def test_vercel_allows_300_seconds():
    config = json.loads(Path("vercel.json").read_text())
    assert config["functions"]["app/main.py"]["maxDuration"] == 300
