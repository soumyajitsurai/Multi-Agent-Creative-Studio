import asyncio

from director.loop import step


def test_one_call_updates_state(monkeypatch):
    calls = []

    async def fake_call(name, payload, **_kwargs):
        calls.append((name, payload))
        return {"agent": name, "insights": ["morning rush"]}

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    state = {
        "agent": "strategist",
        "payload": {"run_id": "run-1", "round": 1},
        "round": 1,
    }

    new_state = asyncio.run(step(state))

    assert len(calls) == 1
    assert calls[0] == ("strategist", {"run_id": "run-1", "round": 1})
    assert new_state["reply"] == {"agent": "strategist", "insights": ["morning rush"]}
    assert "reply" not in state
