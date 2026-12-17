from scripts.hello_model import PROMPT, chain


class FakeChat:
    def __init__(self, model):
        self.model = model
        self.seen = None

    def invoke(self, text):
        self.seen = text
        return type("Reply", (), {"content": "The coffee shop smells like fresh cinnamon."})()


def test_hello_model_uses_a_fake_chat(monkeypatch):
    fake = FakeChat(model=None)

    def fake_chat(*, model):
        fake.model = model
        return fake

    monkeypatch.setenv("TEXT_MODEL", "gpt-4o-mini")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("scripts.hello_model.ChatOpenAI", fake_chat)

    result = chain.invoke({"text": ""})

    assert fake.model == "gpt-4o-mini"
    assert fake.seen == PROMPT
    assert result["text"] == "The coffee shop smells like fresh cinnamon."
