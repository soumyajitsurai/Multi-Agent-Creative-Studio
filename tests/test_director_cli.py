import json

import pytest

from director.__main__ import main


def test_help_runs():
    with pytest.raises(SystemExit) as caught:
        main(["--help"])
    assert caught.value.code == 0


def test_fake_client_prints_an_outcome(monkeypatch, tmp_path, capsys):
    async def fake_call(name, payload, **_kwargs):
        if name == "strategist":
            return {"agent": "strategist", "insights": ["morning rush"], "tone": "warm"}
        if name == "copywriter":
            return {"agent": "copywriter", "captions": ["Morning beans."]}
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
            return {
                "agent": "pm",
                "timeline": [{"task": "Post", "owner": "brand", "due": "2026-02-01"}],
            }
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({"product": "beans", "voice": "warm", "launch_date": "2026-02-01"}))

    assert main(["--skip-images", str(brief)]) == 0

    lines = capsys.readouterr().out.strip().splitlines()
    assert [line.split()[1] for line in lines[:-1]] == ["strategist", "copywriter", "critic", "pm"]
    assert lines[2].split()[2] == "APPROVED"
    assert lines[-1].split()[0] == "APPROVED"
