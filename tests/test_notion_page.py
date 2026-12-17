import json

import httpx

from notion.server import create_campaign_page


class FakeNotion:
    def __init__(self, status: int = 200):
        self.status = status
        self.calls = []
        self.pages = []
        self.children = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def post(self, path, json=None, headers=None):
        self.calls.append((path, json))
        if self.status >= 400:
            return httpx.Response(self.status, json={"message": "unauthorized"})
        if path == "/search":
            return httpx.Response(200, json={"results": list(self.pages)})
        if path == "/file_uploads":
            return httpx.Response(
                200,
                json={"id": "file-1", "upload_url": "https://upload.example/send", "status": "pending"},
            )
        page = {"object": "page", "id": "page-1", "url": "https://www.notion.so/campaign"}
        self.pages.append(page)
        self.children = (json or {}).get("children") or []
        return httpx.Response(200, json=page)

    def get(self, path, params=None):
        return httpx.Response(200, json={"results": list(self.children)})


def _use(monkeypatch, fake: FakeNotion):
    monkeypatch.setenv("NOTION_TOKEN", "secret-token")
    monkeypatch.setenv("NOTION_PARENT_PAGE_ID", "parent-page")
    monkeypatch.setattr("notion.server._client", lambda: fake)


def test_same_run_id_does_not_create_another_page(monkeypatch):
    fake = FakeNotion()
    _use(monkeypatch, fake)

    first = create_campaign_page("Beans", "A warm shop", ["Morning beans."], [], [], "run-1")
    second = create_campaign_page("Beans", "A warm shop", ["Morning beans."], [], [], "run-1")

    assert first == {"page_url": "https://www.notion.so/campaign"}
    assert second == first
    creates = [body for path, body in fake.calls if path == "/pages"]
    assert len(creates) == 1
    assert creates[0]["parent"] == {"page_id": "parent-page"}
    assert "Needs review" in json.dumps(creates[0])


def test_notion_401_returns_error(monkeypatch):
    fake = FakeNotion(status=401)
    _use(monkeypatch, fake)

    result = create_campaign_page("Beans", "A warm shop", ["Morning beans."], [], [], "run-1")

    assert result == {"error": "Notion returned 401"}
    assert "secret-token" not in result["error"]
    assert not any(path == "/pages" for path, _body in fake.calls)


def test_private_image_is_stored_on_the_notion_page(monkeypatch):
    fake = FakeNotion()
    sent = {}

    def send(upload_url, filename, body):
        sent["url"] = upload_url
        sent["name"] = filename
        sent["body"] = body
        return httpx.Response(200, json={"status": "uploaded"})

    _use(monkeypatch, fake)
    monkeypatch.setattr("notion.server._send_file", send)
    monkeypatch.setattr("notion.server._read_private_image", lambda pathname: b"png-bytes")

    result = create_campaign_page(
        "Beans",
        "A warm shop",
        ["Morning beans."],
        ["campaigns/run-1/2-1.png"],
        [],
        "run-9",
    )

    assert result == {"page_url": "https://www.notion.so/campaign"}
    assert sent == {
        "url": "https://upload.example/send",
        "name": "2-1.png",
        "body": b"png-bytes",
    }
    page = json.dumps([body for path, body in fake.calls if path == "/pages"][0])
    assert "file-1" in page
    assert "file_upload" in page
    assert "campaigns/run-1/2-1.png" not in page
    assert "external" not in page
