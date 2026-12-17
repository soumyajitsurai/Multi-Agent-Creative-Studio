import asyncio

import httpx

from director.loop import caption_banned_word, run

BRIEF = {"product": "beans", "voice": "warm", "launch_date": "2026-02-01"}


def _verdict(name, redo, score, feedback):
    return {
        "agent": "critic",
        "verdict": {
            "verdict": name,
            "redo": redo,
            "scores": {"on_brief": score, "brand_voice": score, "image_match": score},
            "feedback": feedback,
        },
    }


def _install(
    monkeypatch,
    verdicts,
    *,
    strategist_reply=None,
    designer_reply=None,
    pm_reply=None,
    timeout_agent=None,
    timeout_exc=TimeoutError,
):
    calls = []
    pending = list(verdicts)

    async def fake_call(name, payload, **_kwargs):
        calls.append((name, payload))
        if timeout_agent == name:
            raise timeout_exc(name)
        if name == "strategist":
            return strategist_reply or {
                "agent": "strategist",
                "insights": ["morning rush"],
                "tone": "warm",
            }
        if name == "copywriter":
            return {"agent": "copywriter", "captions": [f"round-{payload['round']}"]}
        if name == "designer":
            return designer_reply or {
                "agent": "designer",
                "images": [{"url": "http://img", "prompt": "beans"}],
            }
        if name == "critic":
            return pending.pop(0)
        if name == "pm":
            return pm_reply or {
                "agent": "pm",
                "timeline": [{"task": "Post", "owner": "brand", "due": "2026-02-01"}],
            }
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    return calls


def _names(calls):
    return [name for name, _payload in calls]


def test_revise_once_then_approve(monkeypatch):
    calls = _install(
        monkeypatch,
        [
            _verdict("NEEDS_REVISION", "copy", 2, "Drop the banned word."),
            _verdict("APPROVED", "none", 5, "On brief."),
            _verdict("APPROVED", "none", 5, "Images match."),
        ],
        pm_reply={
            "agent": "pm",
            "timeline": [{"task": "Post", "owner": "brand", "due": "2026-02-01"}],
            "notion_page_url": "https://www.notion.so/campaign",
        },
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls) == [
        "strategist",
        "copywriter",
        "critic",
        "copywriter",
        "critic",
        "designer",
        "critic",
        "pm",
    ]
    assert calls[1][1]["feedback"] == ""
    assert calls[3][1]["feedback"] == "Drop the banned word."
    assert calls[3][1]["round"] == 2
    assert state["outcome"] == "APPROVED"
    assert state["round"] == 2
    assert state["captions"] == ["round-2"]
    assert state["notion_page_url"] == "https://www.notion.so/campaign"
    assert state["critic_comments"]["copywriter"] == [
        {"round": 1, "verdict": "NEEDS_REVISION", "feedback": "Drop the banned word."},
        {"round": 2, "verdict": "APPROVED", "feedback": "On brief."},
    ]
    assert state["critic_comments"]["designer"] == [
        {"round": 2, "verdict": "APPROVED", "feedback": "Images match."},
    ]


def test_both_redo_is_kept_for_copywriter_and_designer(monkeypatch):
    _install(
        monkeypatch,
        [
            _verdict("NEEDS_REVISION", "both", 2, "Change the line and the picture."),
            _verdict("APPROVED", "none", 5, "On brief."),
        ],
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    shared = {"round": 1, "verdict": "NEEDS_REVISION", "feedback": "Change the line and the picture."}
    assert state["critic_comments"]["copywriter"][0] == shared
    assert state["critic_comments"]["designer"][0] == shared


def test_never_approve_keeps_best_version(monkeypatch):
    calls = _install(
        monkeypatch,
        [
            _verdict("NEEDS_REVISION", "copy", 2, "Weak."),
            _verdict("NEEDS_REVISION", "copy", 5, "Closer."),
            _verdict("NEEDS_REVISION", "copy", 1, "Worse."),
            _verdict("NEEDS_REVISION", "copy", 3, "Still off."),
            _verdict("NEEDS_REVISION", "copy", 1, "No."),
        ],
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls).count("critic") == 5
    assert _names(calls).count("copywriter") == 5
    assert "designer" not in _names(calls)
    assert state["outcome"] == "MAX_REVISIONS_REACHED"
    assert state["round"] == 5
    assert state["captions"] == ["round-2"]
    assert state["verdict"]["scores"]["on_brief"] == 5


def test_image_redo_leaves_captions_unchanged(monkeypatch):
    calls = _install(
        monkeypatch,
        [
            _verdict("APPROVED", "none", 5, "Captions pass."),
            _verdict("NEEDS_REVISION", "image", 2, "Wrong cup."),
            _verdict("APPROVED", "none", 5, "Images match."),
        ],
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls) == [
        "strategist",
        "copywriter",
        "critic",
        "designer",
        "critic",
        "designer",
        "critic",
        "pm",
    ]
    assert state["captions"] == ["round-1"]
    assert calls[5][1]["captions"] == ["round-1"]
    assert state["outcome"] == "APPROVED"


def test_designer_failure_asks_pm_for_a_timeline(monkeypatch):
    calls = _install(
        monkeypatch,
        [_verdict("APPROVED", "none", 5, "Captions pass.")],
        designer_reply={"agent": "designer", "images": [], "error": "refused"},
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert state["outcome"] == "IMAGES_MISSING"
    assert state["stage"] == "review"
    assert state["captions"] == ["round-1"]
    assert state["timeline"] == []
    assert "pm" not in _names(calls)
    assert _names(calls).count("critic") == 1


def test_notion_error_keeps_the_timeline(monkeypatch):
    timeline = [{"task": "Shoot", "owner": "Ada", "due": "2026-02-01"}]
    calls = _install(
        monkeypatch,
        [
            _verdict("APPROVED", "none", 5, "Captions pass."),
            _verdict("APPROVED", "none", 5, "Images match."),
        ],
        pm_reply={"agent": "pm", "timeline": timeline, "notion_error": "rejected"},
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert state["outcome"] == "NOTION_SYNC_FAILED"
    assert state["timeline"] == timeline
    assert _names(calls)[-1] == "pm"


def test_search_unavailable_still_reaches_the_copywriter(monkeypatch):
    calls = _install(
        monkeypatch,
        [
            _verdict("APPROVED", "none", 4, "Captions pass."),
            _verdict("APPROVED", "none", 4, "Images match."),
        ],
        strategist_reply={
            "agent": "strategist",
            "status": "SEARCH_UNAVAILABLE",
            "insights": [],
            "sources": [],
        },
    )

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls)[:2] == ["strategist", "copywriter"]
    assert calls[1][1]["insights"] == []
    assert state["outcome"] == "APPROVED"


def test_unparsed_critic_does_not_spend_a_round(monkeypatch):
    bad = {"agent": "critic", "error": "The critic reply is not valid JSON."}
    calls = _install(monkeypatch, [bad, bad])

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls).count("critic") == 2
    assert _names(calls).count("copywriter") == 1
    assert state["round"] == 1
    assert state["outcome"] == "CRITIC_FORMAT_ERROR"
    assert state["feedback"] == "The critic reply is not valid JSON."
    assert "pm" not in _names(calls)


def test_bad_verdict_is_retried_once(monkeypatch):
    bad = {"agent": "critic", "verdict": {"verdict": "APPROVED"}}
    calls = _install(monkeypatch, [bad, bad])

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert _names(calls).count("critic") == 2
    assert state["outcome"] == "CRITIC_FORMAT_ERROR"
    assert state["verdict"] is None
    assert "pm" not in _names(calls)


def test_timeout_retries_without_waiting(monkeypatch):
    waits = []

    async def fake_pause(seconds):
        waits.append(seconds)

    monkeypatch.setattr("director.loop._pause", fake_pause)
    calls = _install(monkeypatch, [], timeout_agent="strategist")

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert waits == [2, 5]
    assert _names(calls) == ["strategist", "strategist", "strategist"]
    assert state["outcome"] == "AGENT_TIMEOUT"


def test_httpx_timeout_retries_without_waiting(monkeypatch):
    waits = []

    async def fake_pause(seconds):
        waits.append(seconds)

    monkeypatch.setattr("director.loop._pause", fake_pause)
    calls = _install(monkeypatch, [], timeout_agent="strategist", timeout_exc=httpx.ReadTimeout)

    state = asyncio.run(run({"run_id": "run-1", "brief": BRIEF}))

    assert waits == [2, 5]
    assert _names(calls) == ["strategist", "strategist", "strategist"]
    assert state["outcome"] == "AGENT_TIMEOUT"


def test_command_line_stops_on_a_banned_word(monkeypatch):
    async def fake_call(name, payload, **_kwargs):
        if name == "strategist":
            return {"agent": "strategist", "insights": ["morning"], "tone": "warm"}
        if name == "copywriter":
            return {"agent": "copywriter", "captions": ["A cheap cup."]}
        if name == "critic":
            return _verdict("APPROVED", "none", 5, "Fine.")
        raise AssertionError(name)

    monkeypatch.setattr("director.loop.call_agent", fake_call)
    state = asyncio.run(
        run(
            {
                "run_id": "run-1",
                "brief": {**BRIEF, "banned_words": ["cheap"]},
                "skip_images": True,
            }
        )
    )
    assert state["outcome"] == "BANNED_WORD"
    assert state["blocked_word"] == "cheap"
    assert state["stage"] == "done"
    assert state["human_approved"] is False


def test_caption_banned_word_matches_the_whole_word():
    assert caption_banned_word({"brief": {"banned_words": ["cheap"]}, "captions": ["A cheap cup."]}) == "cheap"
    assert caption_banned_word({"brief": {"banned_words": ["cheap"]}, "captions": ["The cheapest cup."]}) is None
    assert caption_banned_word({"brief": {"banned_words": "Cheap"}, "captions": ["Keep it cheap."]}) == "Cheap"
