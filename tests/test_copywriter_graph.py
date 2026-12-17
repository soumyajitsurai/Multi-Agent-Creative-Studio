from agents.copywriter.graph import chain


class FakeChat:
    def __init__(self, model):
        self.model = model
        self.prompt = None

    def invoke(self, text):
        self.prompt = text
        return type("Reply", (), {"content": "One caption\nTwo caption\nThree caption"})()


def _run(monkeypatch, **overrides):
    fake = FakeChat(model=None)

    def fake_chat(*, model):
        fake.model = model
        return fake

    monkeypatch.setenv("TEXT_MODEL", "gpt-4o-mini")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("agents.copywriter.graph.ChatOpenAI", fake_chat)
    state = {
        "run_id": "run-1",
        "round": 1,
        "brief": {"product": "beans", "banned_words": ["cheap"]},
        "insights": ["people want a slower morning"],
        "tone": "warm",
        "feedback": "",
        "captions": [],
    }
    state.update(overrides)
    return chain.invoke(state), fake


def test_copywriter_returns_three_captions_and_includes_banned_word(monkeypatch):
    result, fake = _run(monkeypatch)
    assert fake.model == "gpt-4o-mini"
    assert result["captions"] == ["One caption", "Two caption", "Three caption"]
    assert "cheap" in fake.prompt
    assert "Change only that." not in fake.prompt


def test_copywriter_redo_changes_only_the_feedback(monkeypatch):
    _result, fake = _run(monkeypatch, round=2, feedback="Caption 2 is too long.")
    assert "Caption 2 is too long." in fake.prompt
    assert "Change only that." in fake.prompt
