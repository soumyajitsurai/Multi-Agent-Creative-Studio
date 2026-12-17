import asyncio

import httpx
import pytest
from a2a.client.errors import A2AClientError

from app.main import app
from director.client import call_agent

PAYLOAD = {
    "run_id": "run-1",
    "round": 1,
    "brief": {"product": "beans", "banned_words": ["cheap"]},
    "captions": ["Morning beans."],
}


class FakeChat:
    def invoke(self, _text):
        return type(
            "Reply",
            (),
            {
                "content": '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 2, "brand_voice": 3, "image_match": 3}, "feedback": "Caption uses the banned word cheap."}'
            },
        )()


def test_critic_json_comes_back_only_with_the_token(monkeypatch):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("TEXT_MODEL", "gpt-4o-mini")
    monkeypatch.setattr("agents.critic.graph.ChatOpenAI", lambda *, model: FakeChat())
    transport = httpx.ASGITransport(app=app)

    with pytest.raises(A2AClientError):
        asyncio.run(call_agent("critic", PAYLOAD, transport=transport, token=""))

    reply = asyncio.run(call_agent("critic", PAYLOAD, transport=transport))
    assert reply["agent"] == "critic"
    assert reply["verdict"]["verdict"] == "NEEDS_REVISION"
