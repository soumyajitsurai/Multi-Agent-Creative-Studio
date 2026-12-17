import os
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from starlette.responses import JSONResponse

TAVILY_URL = "https://api.tavily.com"


class State(TypedDict, total=False):
    run_id: str
    brief: dict
    insights: list
    sources: list
    tone: str
    status: str


def _unavailable() -> dict:
    return {
        "status": "SEARCH_UNAVAILABLE",
        "insights": [],
        "sources": [],
        "tone": "",
    }


def _query(brief: dict) -> str:
    parts = [
        brief.get("brand_name") or brief.get("brand") or "",
        brief.get("product") or "",
        brief.get("audience") or "",
    ]
    return " ".join(str(part).strip() for part in parts if str(part).strip())


def _insights(results: list) -> list[dict]:
    found = []
    for item in results:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        text = str(item.get("title") or item.get("content") or "").strip()
        if not url or not text:
            continue
        found.append({"text": text, "url": url})
        if len(found) == 5:
            break
    return found


def research(state: State) -> dict:
    brief = state.get("brief") or {}
    query = _query(brief)
    key = os.environ.get("SEARCH_API_KEY", "")
    if not query or not key:
        return _unavailable()
    try:
        with httpx.Client(
            base_url=TAVILY_URL,
            headers={"Authorization": f"Bearer {key}"},
            timeout=30,
        ) as client:
            response = client.post("/search", json={"query": query, "max_results": 5})
    except httpx.HTTPError:
        return _unavailable()
    if response.status_code >= 400:
        return _unavailable()
    try:
        results = response.json().get("results") or []
    except ValueError:
        return _unavailable()
    insights = _insights(results)
    if len(insights) < 3:
        return _unavailable()
    return {
        "insights": insights,
        "sources": [item["url"] for item in insights],
        "tone": str(brief.get("voice") or "").strip(),
        "status": "",
    }


def build_graph():
    graph = StateGraph(State)
    graph.add_node("research", research)
    graph.add_edge(START, "research")
    graph.add_edge("research", END)
    return graph.compile()


chain = build_graph()


async def strategist_post(request):
    body = await request.json()
    result = chain.invoke(
        {
            "run_id": body.get("run_id", ""),
            "brief": body.get("brief") or {},
        }
    )
    reply = {
        "agent": "strategist",
        "insights": result.get("insights") or [],
        "sources": result.get("sources") or [],
        "tone": result.get("tone") or "",
    }
    if result.get("status") == "SEARCH_UNAVAILABLE":
        reply["status"] = "SEARCH_UNAVAILABLE"
        reply["insights"] = []
        reply["sources"] = []
        reply["tone"] = ""
    reply["cost"] = 0
    return JSONResponse(reply)
