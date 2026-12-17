from agents.critic.graph import chain

FENCED = """```json
{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 5, "brand_voice": 4, "image_match": 4}, "feedback": "On brief."}
```"""

MISSING_FIELD = '{"verdict": "APPROVED", "redo": "none", "scores": {"on_brief": 5, "brand_voice": 4, "image_match": 4}}'


class FakeChat:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def invoke(self, text):
        self.prompts.append(text)
        content = self.replies.pop(0)
        return type("Reply", (), {"content": content})()


def _run(monkeypatch, replies, images=None):
    fake = FakeChat(replies)

    def fake_chat(*, model):
        assert model == "gpt-4o-mini"
        return fake

    monkeypatch.setenv("TEXT_MODEL", "gpt-4o-mini")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("agents.critic.graph.ChatOpenAI", fake_chat)
    result = chain.invoke(
        {
            "run_id": "run-1",
            "round": 1,
            "brief": {"product": "beans", "banned_words": ["cheap"]},
            "captions": ["Morning beans, no rush."],
            "images": images or [],
            "verdict": {},
            "error": "",
        }
    )
    return result, fake


def test_fenced_verdict_passes(monkeypatch):
    result, fake = _run(monkeypatch, [FENCED])
    assert result["verdict"]["verdict"] == "APPROVED"
    assert result["verdict"]["redo"] == "none"
    assert len(fake.prompts) == 1
    assert "banned words" in fake.prompts[0]
    assert "redo must be exactly one of these words: copy, image, both, none." in fake.prompts[0]


def test_missing_field_is_not_approved(monkeypatch):
    result, fake = _run(monkeypatch, [MISSING_FIELD, MISSING_FIELD])
    assert not result["verdict"].get("verdict")
    assert "not valid JSON" not in result["error"]
    assert result["error"]
    assert len(fake.prompts) == 2
    assert "failed" in fake.prompts[1].lower()


def test_plain_text_says_the_reply_is_not_json(monkeypatch):
    result, fake = _run(monkeypatch, ["Not a verdict.", "Still not a verdict."])
    assert result["error"] == "The critic reply is not valid JSON."
    assert len(fake.prompts) == 2


def test_zero_score_and_feedback_object_still_pass(monkeypatch):
    text = '{"verdict": "NEEDS_REVISION", "redo": "copy", "scores": {"on_brief": 4, "brand_voice": 4, "image_match": 0}, "feedback": {"on_brief": "All captions stay on the product.", "image_match": "No picture to judge."}}'
    result, fake = _run(monkeypatch, [text])
    assert result["verdict"]["scores"]["image_match"] == 1
    assert result["verdict"]["feedback"] == "All captions stay on the product. No picture to judge."
    assert result["error"] == ""
    assert len(fake.prompts) == 1


def test_revision_with_no_redo_says_so(monkeypatch):
    text = '{"verdict": "NEEDS_REVISION", "redo": "none", "scores": {"on_brief": 4, "brand_voice": 4, "image_match": 4}, "feedback": "Hold the captions."}'
    result, fake = _run(monkeypatch, [text, text])
    assert result["error"] == "The critic skipped a rewrite without approving the work."
    assert len(fake.prompts) == 2


def test_approved_with_a_redo_says_so(monkeypatch):
    text = '{"verdict": "APPROVED", "redo": "copy", "scores": {"on_brief": 5, "brand_voice": 4, "image_match": 4}, "feedback": "Change caption 1."}'
    result, fake = _run(monkeypatch, [text])
    assert result["error"] == "The critic approved the work and also asked for a rewrite."
    assert len(fake.prompts) == 1


def test_image_url_is_attached_for_the_model(monkeypatch):
    result, fake = _run(
        monkeypatch,
        [FENCED],
        images=[{"url": "https://blob.example/cup.png", "prompt": "beans"}],
    )
    assert result["verdict"]["verdict"] == "APPROVED"
    message = fake.prompts[0][0]
    parts = message.content
    assert parts[0]["type"] == "text"
    assert "Score image_match from what you see." in parts[0]["text"]
    assert parts[1] == {"type": "image_url", "image_url": {"url": "https://blob.example/cup.png"}}
