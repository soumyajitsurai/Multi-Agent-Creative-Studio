import base64
import json

from fastapi.testclient import TestClient

from app.main import app

TOKEN = "test-token"
PNG = b"png-bytes"
ENCODED = base64.b64encode(PNG).decode()


class _Image:
    def __init__(self, payload):
        self.b64_json = payload


class _Details:
    image_tokens = 0
    text_tokens = 0


class _Usage:
    input_tokens = 0
    output_tokens = 1_000_000
    input_tokens_details = _Details()


class _Response:
    def __init__(self, payloads, usage=None):
        self.data = [_Image(payload) for payload in payloads]
        self.usage = usage


class FakeImages:
    def __init__(self, payloads, failures=0, usage=None):
        self.payloads = payloads
        self.failures = failures
        self.usage = usage
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self.failures:
            self.failures -= 1
            raise RuntimeError("refused")
        return _Response(self.payloads, self.usage)


class FakeBlob:
    def __init__(self):
        self.calls = []

    async def put_blob(self, pathname, body, **kwargs):
        self.calls.append((pathname, body, kwargs))
        return type("Uploaded", (), {"url": f"https://blob.example/{pathname}"})()


def _install(monkeypatch, images, blob):
    monkeypatch.setenv("AGENT_TOKEN", TOKEN)
    monkeypatch.setenv("IMAGE_MODEL", "image-test")
    monkeypatch.setenv("IMAGE_QUALITY", "low")
    monkeypatch.setenv("IMAGE_COUNT", "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr("agents.designer.graph.OpenAI", lambda: type("Client", (), {"images": images})())
    monkeypatch.setattr("agents.designer.graph.blob.put_blob", blob.put_blob)


def _post():
    return TestClient(app).post(
        "/a2a/designer/",
        headers={"Authorization": f"Bearer {TOKEN}"},
        json={
            "run_id": "run-9",
            "round": 2,
            "brief": {"product": "Morning beans", "audience": "a quiet kitchen", "voice": "Warm"},
            "captions": ["One quiet cup."],
        },
    )


def test_designer_uploads_a_link_and_hides_the_bytes(monkeypatch):
    images = FakeImages([ENCODED])
    store = FakeBlob()
    _install(monkeypatch, images, store)

    response = _post()

    assert response.status_code == 200
    body = response.json()
    assert body["agent"] == "designer"
    assert body["images"] == [
        {
            "url": "https://blob.example/campaigns/run-9/2-1.png",
            "prompt": body["images"][0]["prompt"],
        }
    ]
    assert "Morning beans" in body["images"][0]["prompt"]
    assert "error" not in body
    assert body["cost"] == 0
    assert images.calls[0]["model"] == "image-test"
    assert images.calls[0]["quality"] == "low"
    assert images.calls[0]["n"] == 1
    pathname, payload, options = store.calls[0]
    assert pathname == "campaigns/run-9/2-1.png"
    assert payload == PNG
    assert options == {"access": "public", "content_type": "image/png", "allow_overwrite": True}
    sent = json.dumps(body)
    assert ENCODED not in sent
    assert "png-bytes" not in sent


def test_designer_retries_once_with_a_safer_prompt(monkeypatch):
    images = FakeImages([ENCODED], failures=1)
    store = FakeBlob()
    _install(monkeypatch, images, store)

    response = _post()

    assert response.status_code == 200
    body = response.json()
    assert len(images.calls) == 2
    assert "Safer retry" in images.calls[1]["prompt"]
    assert body["images"][0]["url"].endswith("2-1.png")
    assert "Safer retry" in body["images"][0]["prompt"]
    assert len(store.calls) == 1


def test_designer_returns_an_empty_list_after_the_retry(monkeypatch):
    images = FakeImages([ENCODED], failures=2)
    store = FakeBlob()
    _install(monkeypatch, images, store)

    response = _post()

    assert response.status_code == 200
    body = response.json()
    assert body["images"] == []
    assert body["error"] == "image generation failed"
    assert store.calls == []
    assert ENCODED not in json.dumps(body)
    assert body["cost"] == 0


def test_designer_reports_the_picture_estimate(monkeypatch):
    images = FakeImages([ENCODED], usage=_Usage())
    store = FakeBlob()
    _install(monkeypatch, images, store)

    response = _post()

    assert response.status_code == 200
    assert response.json()["cost"] == 30.0
