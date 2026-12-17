import json
import os
from datetime import date, datetime, timedelta
from typing import TypedDict

from fastmcp import Client
from langgraph.graph import END, START, StateGraph
from starlette.responses import JSONResponse

from common.public_url import public_base

_STEPS = (
    (0, "Publish the campaign", "brand"),
    (2, "Schedule the posts", "brand"),
    (5, "Review the captions", "brand"),
    (7, "Prepare the images", "brand"),
)


class State(TypedDict):
    run_id: str
    brief: dict
    captions: list
    images: list
    launch_date: str
    created_at: str
    timeline: list
    notion_page_url: str
    notion_error: str


def campaign_title(brief: dict, created_at: str) -> str:
    name = brief.get("brand_name") or brief.get("product") or "Campaign"
    when = created_at or datetime.now().astimezone().isoformat(timespec="seconds")
    try:
        moment = datetime.fromisoformat(when).astimezone()
        stamp = moment.strftime("%Y-%m-%d %H:%M")
    except ValueError:
        stamp = when
    return f"{name} — {stamp}"


def timeline_from(launch_date: str) -> list[dict]:
    launch = date.fromisoformat(launch_date)
    items = [
        {
            "task": task,
            "owner": owner,
            "due": (launch - timedelta(days=days_before)).isoformat(),
        }
        for days_before, task, owner in _STEPS
    ]
    return sorted(items, key=lambda item: item["due"])


def _image_urls(images: list) -> list[str]:
    urls = []
    for image in images:
        if isinstance(image, str):
            urls.append(image)
        elif isinstance(image, dict) and image.get("pathname"):
            urls.append(image["pathname"])
        elif isinstance(image, dict) and image.get("url"):
            urls.append(image["url"])
    return urls


def mcp_url() -> str:
    return f"{public_base()}/mcp/"


def _tool_result(result) -> dict:
    if isinstance(result, dict):
        return result
    data = getattr(result, "data", None)
    if isinstance(data, dict):
        return data
    return {}


async def save_page(state: State, timeline: list[dict]) -> dict:
    brief = state["brief"]
    title = campaign_title(brief, state.get("created_at", ""))
    arguments = {
        "title": title,
        "brief": json.dumps(brief),
        "captions": state["captions"],
        "image_urls": _image_urls(state["images"]),
        "timeline": timeline,
        "run_id": state["run_id"],
    }
    try:
        async with Client(mcp_url(), auth=os.environ["AGENT_TOKEN"]) as client:
            result = _tool_result(await client.call_tool("create_campaign_page", arguments))
    except Exception as exc:
        return {"notion_error": str(exc)}
    if not isinstance(result, dict):
        return {"notion_error": "Notion returned no page url"}
    if result.get("error"):
        return {"notion_error": result["error"]}
    if result.get("page_url"):
        return {"notion_page_url": result["page_url"]}
    return {"notion_error": "Notion returned no page url"}


async def plan(state: State) -> dict:
    timeline = timeline_from(state["launch_date"])
    saved = await save_page(state, timeline)
    return {"timeline": timeline, **saved}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("plan", plan)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", END)
    return graph.compile()


chain = build_graph()


async def pm_post(request):
    body = await request.json()
    brief = body.get("brief") or {}
    result = await chain.ainvoke(
        {
            "run_id": body["run_id"],
            "brief": brief,
            "captions": body.get("captions", []),
            "images": body.get("images", []),
            "launch_date": body.get("launch_date") or brief.get("launch_date", ""),
            "created_at": body.get("created_at") or "",
            "timeline": [],
            "notion_page_url": "",
            "notion_error": "",
        }
    )
    reply = {"agent": "pm", "timeline": result["timeline"], "cost": 0}
    if result.get("notion_error"):
        reply["notion_error"] = result["notion_error"]
    else:
        reply["notion_page_url"] = result["notion_page_url"]
    return JSONResponse(reply)
