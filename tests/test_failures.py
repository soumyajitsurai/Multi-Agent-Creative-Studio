import json

from fastapi.testclient import TestClient

from app.main import app

BRIEF = {"product": "beans", "voice": "warm", "launch_date": "2026-12-20"}


def _verdict(name, redo, feedback):
    return {
        "agent": "critic",
        "cost": 0.03,
        "verdict": {
            "verdict": name,
            "redo": redo,
            "scores": {"on_brief": 4, "brand_voice": 4, "image_match": 4},
            "feedback": feedback,
        },
    }


def _ok(name, **extra):
    reply = {"agent": name, "cost": 0.01}
    reply.update(extra)
    return reply


def _run(monkeypatch, tmp_path, handler):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("app.runs.RUNS", tmp_path)

    async def pause(_seconds):
        return None

    monkeypatch.setattr("director.loop._pause", pause)
    monkeypatch.setattr("director.loop.call_agent", handler)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json=BRIEF)
    assert created.status_code == 200
    run = created.json()
    while run["stage"] != "done":
        if run["stage"] == "review":
            verdict = (run.get("verdict") or {}).get("verdict")
            if verdict == "APPROVED" and run.get("outcome") not in {"IMAGES_MISSING", "MAX_REVISIONS_REACHED"}:
                approved = client.post(f"/api/runs/{run['id']}/approve")
                assert approved.status_code == 200
                run = approved.json()
                continue
            break
        run = client.post(f"/api/runs/{run['id']}/next").json()
    return json.loads((tmp_path / f"{run['id']}.json").read_text())


def _kept(saved):
    assert isinstance(saved["cost"], (int, float))
    assert saved["cost"] == sum(step["cost"] for step in saved["steps"])
    assert saved["steps"]
    for step in saved["steps"]:
        assert isinstance(step["reply"], dict)
        assert isinstance(step["seconds"], (int, float))
        assert isinstance(step["cost"], (int, float))
        assert "verdict" in step


def test_strategist_timeout_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        raise TimeoutError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "AGENT_TIMEOUT"
    assert saved["steps"][-1]["agent"] == "strategist"
    _kept(saved)


def test_copywriter_error_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            raise RuntimeError("down")
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "AGENT_ERROR"
    assert saved["steps"][-1]["agent"] == "copywriter"
    assert saved["steps"][-1]["reply"] == {"error": "agent error"}
    _kept(saved)


def test_copywriter_bad_reply_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            return _ok("copywriter", captions="not a list")
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "BAD_REPLY"
    assert saved["steps"][-1]["agent"] == "copywriter"
    assert saved["steps"][-1]["reply"]["captions"] == "not a list"
    _kept(saved)


def test_critic_format_error_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            return _ok("copywriter", captions=["Morning beans."])
        if name == "critic":
            return {"agent": "critic", "cost": 0.03, "verdict": {"verdict": "APPROVED"}}
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "CRITIC_FORMAT_ERROR"
    assert saved["verdict"] is None
    assert [step["agent"] for step in saved["steps"]].count("critic") == 2
    _kept(saved)


def test_designer_images_missing_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            return _ok("copywriter", captions=["Morning beans."])
        if name == "designer":
            return _ok("designer", images=[], error="refused")
        if name == "critic":
            return _verdict("APPROVED", "none", "On brief.")
        if name == "pm":
            return _ok("pm", timeline=[{"task": "Publish", "owner": "brand", "due": "2026-12-20"}])
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "IMAGES_MISSING"
    assert saved["stage"] == "review"
    assert saved["timeline"] == []
    assert "pm" not in [step["agent"] for step in saved["steps"]]
    assert "designer" in [step["agent"] for step in saved["steps"]]
    _kept(saved)


def test_pm_notion_sync_failed_is_saved(monkeypatch, tmp_path):
    async def handler(name, payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            return _ok("copywriter", captions=["Morning beans."])
        if name == "designer":
            return _ok("designer", images=[{"url": "https://example.com/a.png", "prompt": "beans"}])
        if name == "critic":
            return _verdict("APPROVED", "none", "On brief.")
        if name == "pm":
            return _ok(
                "pm",
                timeline=[{"task": "Publish", "owner": "brand", "due": payload["launch_date"]}],
                notion_error="Notion returned 500",
            )
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "NOTION_SYNC_FAILED"
    assert saved["timeline"][0]["due"] == "2026-12-20"
    assert saved["steps"][-1]["agent"] == "pm"
    assert saved["steps"][-1]["reply"]["notion_error"] == "Notion returned 500"
    _kept(saved)


def test_max_revisions_is_saved(monkeypatch, tmp_path):
    async def handler(name, _payload, **_kwargs):
        if name == "strategist":
            return _ok("strategist", insights=["morning rush"], tone="warm")
        if name == "copywriter":
            return _ok("copywriter", captions=["Morning beans."])
        if name == "critic":
            return _verdict("NEEDS_REVISION", "copy", "Try again.")
        if name == "pm":
            return _ok("pm", timeline=[{"task": "Publish", "owner": "brand", "due": "2026-12-20"}])
        raise AssertionError(name)

    saved = _run(monkeypatch, tmp_path, handler)

    assert saved["outcome"] == "MAX_REVISIONS_REACHED"
    assert saved["stage"] == "review"
    assert saved["verdict"]["verdict"] == "NEEDS_REVISION"
    assert saved["steps"][-1]["agent"] == "critic"
    assert "pm" not in [step["agent"] for step in saved["steps"]]
    _kept(saved)
