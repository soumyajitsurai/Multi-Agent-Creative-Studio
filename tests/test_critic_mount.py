from fastapi.testclient import TestClient

from app.main import app
from common.public_url import public_base

TOKEN = "test-token"
CARD = "/a2a/critic/.well-known/agent-card.json"


def test_critic_card_is_open(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    response = TestClient(app).get(CARD)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Critic"
    interface = body["supportedInterfaces"][0]
    assert interface["url"] == f"{public_base()}/a2a/critic/rpc"
    assert interface["protocolBinding"] == "JSONRPC"
    assert interface["protocolVersion"] == "1.0"


def test_critic_post_without_token_is_401(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    response = TestClient(app).post("/a2a/critic/")
    assert response.status_code == 401


def test_critic_post_with_token(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    monkeypatch.setenv("TEXT_MODEL", "gpt-4o-mini")

    class FakeChat:
        def invoke(self, _text):
            return type(
                "Reply",
                (),
                {
                    "content": '{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 5, "brand_voice": 4, "image_match": 4}, "feedback": "On brief."}'
                },
            )()

    monkeypatch.setattr(
        "agents.critic.graph.ChatOpenAI",
        lambda *, model: FakeChat(),
    )
    response = TestClient(app).post(
        "/a2a/critic/",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "run_id": "run-1",
            "round": 1,
            "brief": {"product": "beans"},
            "captions": ["Morning beans."],
        },
    )
    assert response.status_code == 200
    assert response.json()["agent"] == "critic"
    assert response.json()["verdict"]["verdict"] == "APPROVED"
