from fastapi.testclient import TestClient

from app.main import app


def test_progress_steps_use_a_fake_client(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    calls = []

    async def fake_call(name, payload, **_kwargs):
        calls.append(name)
        if name == "strategist":
            return {"agent": "strategist", "insights": ["morning rush"], "tone": "warm"}
        if name == "copywriter":
            return {"agent": "copywriter", "captions": ["Morning beans."]}
        if name == "designer":
            return {"agent": "designer", "images": [{"url": "https://example.com/a.png", "prompt": "beans"}]}
        if name == "critic":
            return {
                "agent": "critic",
                "verdict": {
                    "verdict": "APPROVED",
                    "redo": "none",
                    "scores": {"on_brief": 5, "brand_voice": 5, "image_match": 5},
                    "feedback": "On brief.",
                },
            }
        if name == "pm":
            return {"agent": "pm", "timeline": [{"task": "Publish", "owner": "brand", "due": payload["launch_date"]}]}
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post(
        "/api/runs",
        json={"product": "beans", "voice": "warm", "launch_date": "2026-12-20"},
    )
    assert created.status_code == 200
    run = created.json()
    assert run["steps"] == []
    while run["stage"] != "done" and run["run_status"] != "cancelled":
        if run["stage"] == "review":
            approved = client.post(f"/api/runs/{run['id']}/approve")
            assert approved.status_code == 200
            run = approved.json()
            continue
        run = client.post(f"/api/runs/{run['id']}/next").json()
    assert run["outcome"] == "APPROVED"
    assert [step["agent"] for step in run["steps"]] == [
        "strategist",
        "copywriter",
        "critic",
        "designer",
        "critic",
        "pm",
    ]
    assert run["feedback"] == "On brief."
    assert "openai" not in " ".join(calls)
