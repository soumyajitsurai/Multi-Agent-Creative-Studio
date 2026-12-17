import json

from fastapi.testclient import TestClient

from app.main import app


def test_create_next_and_cancel(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    calls = []

    async def fake_call(name, _payload, **_kwargs):
        calls.append(name)
        if name == "strategist":
            return {"agent": "strategist", "insights": ["morning rush"], "tone": "warm"}
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    signed_in = client.post("/api/passcode", json={"passcode": "studio-pass"})
    assert signed_in.status_code == 200
    created = client.post("/api/runs", json={"product": "beans", "voice": "warm"})

    assert created.status_code == 200
    assert created.request.headers.get("authorization") is None
    run_id = created.json()["id"]
    assert calls == []
    assert json.loads((tmp_path / f"{run_id}.json").read_text())["brief"]["product"] == "beans"

    listed = client.get("/api/runs")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [run_id]

    fetched = client.get(f"/api/runs/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["run_status"] == "active"

    stepped = client.post(f"/api/runs/{run_id}/next")
    assert stepped.status_code == 200
    assert calls == ["strategist"]
    assert stepped.json()["insights"] == ["morning rush"]
    saved = json.loads((tmp_path / f"{run_id}.json").read_text())
    assert saved["insights"] == ["morning rush"]

    cancelled = client.post(f"/api/runs/{run_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["run_status"] == "cancelled"

    again = client.post(f"/api/runs/{run_id}/next")
    assert again.status_code == 200
    assert calls == ["strategist"]
    assert again.json()["run_status"] == "cancelled"


def test_cancel_during_a_step_is_kept(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)

    calls = []

    async def fake_call(name, payload, **_kwargs):
        calls.append(name)
        path = tmp_path / f"{payload['run_id']}.json"
        saved = json.loads(path.read_text())
        saved["run_status"] = "cancelled"
        path.write_text(json.dumps(saved))
        if name == "strategist":
            return {"agent": name, "insights": ["morning rush"], "tone": "warm"}
        return {"agent": name, "captions": ["Morning beans."]}

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans", "voice": "warm"})
    run_id = created.json()["id"]
    stepped = client.post(f"/api/runs/{run_id}/next")
    assert stepped.status_code == 200
    assert stepped.json()["run_status"] == "cancelled"
    assert stepped.json()["insights"] == ["morning rush"]
    assert stepped.json()["outcome"] is None

    again = client.post(f"/api/runs/{run_id}/next")
    assert again.status_code == 200
    assert again.json()["run_status"] == "cancelled"
    assert again.json()["outcome"] is None
    assert calls == ["strategist"]


def test_critic_approval_waits_for_a_person_before_pm(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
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
                    "feedback": "Ready for review.",
                },
            }
        if name == "pm":
            return {"agent": "pm", "timeline": [{"task": "Publish", "owner": "brand", "due": payload.get("launch_date", "")}]}
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans", "voice": "warm", "launch_date": "2026-12-20", "skip_images": False})
    run = created.json()
    while run["stage"] not in {"review", "done"}:
        run = client.post(f"/api/runs/{run['id']}/next").json()

    assert run["stage"] == "review"
    assert run["verdict"]["verdict"] == "APPROVED"
    assert run["verdict"]["feedback"] == "Ready for review."
    assert "pm" not in calls

    held = client.post(f"/api/runs/{run['id']}/next")
    assert held.status_code == 200
    assert held.json()["stage"] == "review"
    assert "pm" not in calls

    approved = client.post(f"/api/runs/{run['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["stage"] == "pm"
    assert approved.json()["human_approved"] is True

    finished = approved.json()
    while finished["stage"] != "done":
        finished = client.post(f"/api/runs/{run['id']}/next").json()
    assert finished["outcome"] == "APPROVED"
    assert calls[-1] == "pm"


def test_banned_word_blocks_approve(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    calls = []

    async def fake_call(name, _payload, **_kwargs):
        calls.append(name)
        if name == "strategist":
            return {"agent": "strategist", "insights": ["morning rush"], "tone": "warm"}
        if name == "copywriter":
            return {"agent": "copywriter", "captions": ["A cheap cup."]}
        if name == "designer":
            return {"agent": "designer", "images": [{"url": "https://example.com/a.png", "prompt": "beans"}]}
        if name == "critic":
            return {
                "agent": "critic",
                "verdict": {
                    "verdict": "APPROVED",
                    "redo": "none",
                    "scores": {"on_brief": 5, "brand_voice": 5, "image_match": 5},
                    "feedback": "Ready for review.",
                },
            }
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post(
        "/api/runs",
        json={"product": "beans", "voice": "warm", "banned_words": ["cheap"], "launch_date": "2026-12-20"},
    )
    run = created.json()
    while run["stage"] not in {"review", "done"}:
        run = client.post(f"/api/runs/{run['id']}/next").json()

    assert run["stage"] == "review"
    assert run["verdict"]["verdict"] == "APPROVED"
    assert run["blocked_word"] == "cheap"
    refused = client.post(f"/api/runs/{run['id']}/approve")
    assert refused.status_code == 409
    assert run["stage"] == "review"
    assert "pm" not in calls


def _reach_review(client: TestClient) -> dict:
    created = client.post(
        "/api/runs",
        json={"product": "beans", "voice": "warm", "image_count": 3, "launch_date": "2026-12-20"},
    )
    run = created.json()
    while run["stage"] not in {"review", "done"}:
        run = client.post(f"/api/runs/{run["id"]}/next").json()
    return run


def test_create_stores_one_image(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans", "image_count": 3})
    assert created.status_code == 200
    assert created.json()["brief"]["image_count"] == 1


def test_send_back_returns_to_the_copywriter(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    calls = []

    async def fake_call(name, _payload, **_kwargs):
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
                    "feedback": "Ready for review.",
                },
            }
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    run = _reach_review(client)
    before = len(calls)
    sent = client.post(f"/api/runs/{run['id']}/send-back", json={"target": "copy", "note": " Make it quieter. "})
    assert sent.status_code == 200
    body = sent.json()
    assert body["stage"] == "lane"
    assert body["lane"] == "copy"
    assert body["round"] == run["round"] + 1
    assert body["feedback"] == "Make it quieter."
    assert body["human_approved"] is False
    assert body["verdict"] is None
    assert len(calls) == before

    stepped = client.post(f"/api/runs/{run['id']}/next")
    assert stepped.status_code == 200
    assert calls[-1] == "copywriter"


def test_send_back_refuses_a_sixth_round(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans"})
    run_id = created.json()["id"]
    saved = json.loads((tmp_path / f"{run_id}.json").read_text())
    saved["stage"] = "review"
    saved["round"] = 5
    (tmp_path / f"{run_id}.json").write_text(json.dumps(saved))
    refused = client.post(f"/api/runs/{run_id}/send-back", json={"target": "image", "note": "One more image."})
    assert refused.status_code == 409


def test_vercel_runs_stay_on_the_instance_disk(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans", "image_count": 2})
    assert created.status_code == 200
    run_id = created.json()["id"]
    assert created.json()["brief"]["image_count"] == 1
    assert (tmp_path / f"{run_id}.json").is_file()
    assert "blob.vercel-storage.com" not in created.text
    listed = client.get("/api/runs")
    assert [item["id"] for item in listed.json()] == [run_id]
    missing = client.get("/api/runs/missing-run")
    assert missing.status_code == 404


def test_private_image_is_served_through_the_studio(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)

    async def read(pathname: str) -> bytes:
        assert pathname == "campaigns/beans/1-1.png"
        return b"\x89PNG\r\nprivate"

    monkeypatch.setattr("app.runs._read_image", read)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    created = client.post("/api/runs", json={"product": "beans"})
    run_id = created.json()["id"]
    saved = json.loads((tmp_path / f"{run_id}.json").read_text())
    saved["stage"] = "done"
    saved["outcome"] = "APPROVED"
    saved["images"] = [{"pathname": "campaigns/beans/1-1.png", "prompt": "beans"}]
    (tmp_path / f"{run_id}.json").write_text(json.dumps(saved))

    fetched = client.get(f"/api/runs/{run_id}")
    assert fetched.status_code == 200
    image = fetched.json()["images"][0]
    assert image["url"] == f"/api/runs/{run_id}/images/0"
    assert "pathname" not in image
    assert "blob.vercel-storage.com" not in fetched.text
    picture = client.get(image["url"])
    assert picture.status_code == 200
    assert picture.content == b"\x89PNG\r\nprivate"
    stranger = TestClient(app)
    assert stranger.get(image["url"]).status_code == 401


class MemoryRuns:
    def __init__(self):
        self.rows = {}
        self.costs = {}
        self.tick = 0
        self._result = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def execute(self, sql, params=None):
        text = " ".join(sql.split())
        if text.startswith("CREATE"):
            self._result = []
            return self
        if "campaign_cost" in text and text.startswith("INSERT"):
            run_id, cost = params
            self.costs[run_id] = cost
            self._result = []
            return self
        if text.startswith("INSERT"):
            run_id, payload = params
            self.tick += 1
            self.rows[run_id] = (self.tick, json.loads(payload))
            self._result = []
            return self
        if "WHERE" in text:
            row = self.rows.get(params[0])
            self._result = [] if row is None else [(row[1],)]
            return self
        ordered = sorted(self.rows.values(), key=lambda item: item[0], reverse=True)
        self._result = [(item[1],) for item in ordered]
        return self

    async def fetchone(self):
        return self._result[0] if self._result else None

    async def fetchall(self):
        return list(self._result)


def test_database_keeps_the_campaign_off_the_disk(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENT_TOKEN", "test-token")
    monkeypatch.setenv("APP_PASSCODE", "studio-pass")
    monkeypatch.setenv("DATABASE_URL", "postgresql://example")
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr("app.runs.RUNS", tmp_path)
    monkeypatch.setattr("app.runs._schema_ready", False)
    memory = MemoryRuns()

    async def connect():
        return memory

    monkeypatch.setattr("app.runs._connect", connect)
    client = TestClient(app)
    assert client.post("/api/passcode", json={"passcode": "studio-pass"}).status_code == 200
    first = client.post("/api/runs", json={"product": "beans", "brand": "Harbor"})
    second = client.post("/api/runs", json={"product": "tea", "brand": "Northwind"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert list(tmp_path.glob("*.json")) == []
    older = first.json()["id"]
    newer = second.json()["id"]
    assert client.get(f"/api/runs/{older}").json()["brief"]["brand"] == "Harbor"
    cancelled = client.post(f"/api/runs/{older}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["run_status"] == "cancelled"
    listed = client.get("/api/runs")
    assert [item["id"] for item in listed.json()] == [older, newer]
    assert memory.costs[older] == 0
    assert memory.costs[newer] == 0
    assert client.get("/api/runs/missing-run").status_code == 404
