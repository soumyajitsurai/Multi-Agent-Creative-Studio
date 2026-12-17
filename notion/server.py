import json
import os
from pathlib import Path

import httpx
from fastmcp import FastMCP

FILE_VERSION = "2026-12-01"

mcp = FastMCP("notion")


def _client() -> httpx.Client:
    return httpx.Client(
        base_url="https://api.notion.com/v1",
        headers={
            "Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json",
        },
        timeout=30,
    )


def _rich(text: str) -> list[dict]:
    return [{"type": "text", "text": {"content": text[:2000]}}]


def _paragraph(text: str) -> dict:
    return {"object": "block", "type": "paragraph", "paragraph": {"rich_text": _rich(text)}}


def _heading(text: str) -> dict:
    return {"object": "block", "type": "heading_2", "heading_2": {"rich_text": _rich(text)}}


def _bullet(text: str) -> dict:
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": _rich(text)},
    }


def _numbered(text: str) -> dict:
    return {
        "object": "block",
        "type": "numbered_list_item",
        "numbered_list_item": {"rich_text": _rich(text)},
    }


def _brief_lines(brief: str) -> list[str]:
    try:
        data = json.loads(brief)
    except (json.JSONDecodeError, TypeError):
        return [brief] if brief else []
    if not isinstance(data, dict):
        return [brief]
    labels = (
        ("brand_name", "Brand"),
        ("product", "Product"),
        ("audience", "Audience"),
        ("voice", "Voice"),
        ("banned_words", "Banned words"),
        ("launch_date", "Launch date"),
        ("image_count", "Image count"),
    )
    lines = []
    for key, label in labels:
        if key not in data:
            continue
        value = data[key]
        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        lines.append(f"{label}: {value}")
    return lines or [brief]


def _private_path(value: str) -> bool:
    return value.startswith("campaigns/") and ".." not in value and "://" not in value


def _read_private_image(pathname: str) -> bytes:
    from vercel.blob.sync import get_blob

    return get_blob(pathname, access="private").body


def _send_file(upload_url: str, filename: str, body: bytes) -> httpx.Response:
    return httpx.post(
        upload_url,
        headers={
            "Authorization": f"Bearer {os.environ['NOTION_TOKEN']}",
            "Notion-Version": FILE_VERSION,
        },
        files={"file": (filename, body, "image/png")},
        timeout=30,
    )


def _file_upload(client: httpx.Client, pathname: str) -> str | None:
    body = _read_private_image(pathname)
    created = client.post(
        "/file_uploads",
        headers={"Notion-Version": FILE_VERSION},
        json={
            "mode": "single_part",
            "filename": Path(pathname).name,
            "content_type": "image/png",
        },
    )
    if created.status_code >= 400:
        return None
    payload = created.json()
    upload_id = payload.get("id")
    upload_url = payload.get("upload_url")
    if not upload_id or not upload_url:
        return None
    sent = _send_file(upload_url, Path(pathname).name, body)
    if sent.status_code >= 400:
        return None
    return upload_id


def _image_block(url: str, upload_id: str | None) -> dict:
    if upload_id:
        image = {"type": "file_upload", "file_upload": {"id": upload_id}}
    else:
        image = {"type": "external", "external": {"url": url}}
    return {"object": "block", "type": "image", "image": image}


def _children(brief: str, captions: list[str], image_urls: list[str], timeline: list[dict], run_id: str, uploads: dict[str, str]) -> list[dict]:
    children = [_paragraph("Needs review"), _heading("Brief")]
    children.extend(_bullet(line) for line in _brief_lines(brief))
    if captions:
        children.append(_heading("Captions"))
        children.extend(_numbered(caption) for caption in captions)
    if image_urls:
        children.append(_heading("Image"))
        children.extend(_image_block(url, uploads.get(url)) for url in image_urls)
    if timeline:
        children.append(_heading("Timeline"))
        children.extend(
            _numbered(f"{item.get('task', '')} — {item.get('owner', '')} — {item.get('due', '')}")
            for item in timeline
        )
    children.append(_paragraph(f"run_id: {run_id}"))
    return children


def _page(parent_id: str, title: str, brief: str, captions: list[str], image_urls: list[str], timeline: list[dict], run_id: str, uploads: dict[str, str]) -> dict:
    children = _children(brief, captions, image_urls, timeline, run_id, uploads)
    return {
        "parent": {"page_id": parent_id},
        "properties": {"title": {"title": [{"type": "text", "text": {"content": title[:2000]}}]}},
        "children": children,
    }


def _error(response: httpx.Response) -> dict | None:
    if response.status_code < 400:
        return None
    return {"error": f"Notion returned {response.status_code}"}


def _contains_run(client: httpx.Client, page_id: str, run_id: str) -> bool:
    response = client.get(f"/blocks/{page_id}/children", params={"page_size": 100})
    if response.status_code >= 400:
        return False
    return run_id in json.dumps(response.json())


def _existing_page(client: httpx.Client, run_id: str) -> dict | None:
    response = client.post(
        "/search",
        json={"query": run_id, "filter": {"property": "object", "value": "page"}},
    )
    failed = _error(response)
    if failed:
        return failed
    for page in response.json().get("results") or []:
        url = page.get("url")
        page_id = page.get("id")
        if url and page_id and _contains_run(client, page_id, run_id):
            return {"page_url": url}
    return None


@mcp.tool
def create_campaign_page(
    title: str,
    brief: str,
    captions: list[str],
    image_urls: list[str],
    timeline: list[dict],
    run_id: str,
) -> dict:
    if not os.environ.get("NOTION_TOKEN"):
        return {"error": "NOTION_TOKEN is not set"}
    parent_id = os.environ.get("NOTION_PARENT_PAGE_ID", "")
    if not parent_id:
        return {"error": "NOTION_PARENT_PAGE_ID is not set"}
    try:
        with _client() as client:
            existing = _existing_page(client, run_id)
            if existing:
                return existing
            uploads = {}
            for url in image_urls:
                if not _private_path(url):
                    continue
                upload_id = _file_upload(client, url)
                if not upload_id:
                    return {"error": "Notion could not store the image"}
                uploads[url] = upload_id
            page = _page(parent_id, title, brief, captions, image_urls, timeline, run_id, uploads)
            if uploads:
                response = client.post("/pages", headers={"Notion-Version": FILE_VERSION}, json=page)
            else:
                response = client.post("/pages", json=page)
            failed = _error(response)
            if failed:
                return failed
            url = response.json().get("url")
            if not url:
                return {"error": "Notion returned no page url"}
            return {"page_url": url}
    except httpx.HTTPError:
        return {"error": "Notion request failed"}
