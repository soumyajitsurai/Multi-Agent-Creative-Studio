import os
from pathlib import Path
from typing import TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from starlette.responses import JSONResponse

from common.cost import text_cost

SKILL_PATH = Path(__file__).parent / "skills" / "instagram-copywriting" / "SKILL.md"


class State(TypedDict):
    run_id: str
    round: int
    brief: dict
    insights: list
    tone: str
    feedback: str
    captions: list[str]
    cost: float


def prompt_for(state: State, skill: str) -> str:
    feedback = "" if state["round"] == 1 else state["feedback"]
    lines = [
        skill,
        f"run_id: {state['run_id']}",
        f"round: {state['round']}",
        f"brief: {state['brief']}",
        f"insights: {state['insights']}",
        f"tone: {state['tone']}",
        "Return exactly 3 captions, one per line.",
    ]
    if feedback:
        lines.append(f"Feedback: {feedback}")
        lines.append("Change only that.")
    return "\n".join(lines)


def _hashtags_only(line: str) -> bool:
    parts = line.split()
    return bool(parts) and all(part.startswith("#") for part in parts)


def captions_from(text: str) -> list[str]:
    captions = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if captions and _hashtags_only(line):
            captions[-1] = f"{captions[-1]} {line}"
        else:
            captions.append(line)
    if len(captions) != 3:
        raise ValueError("expected exactly 3 captions")
    return captions


def write(state: State) -> dict:
    skill = SKILL_PATH.read_text()
    model = ChatOpenAI(model=os.environ["TEXT_MODEL"])
    prompt = prompt_for(state, skill)
    reply = model.invoke(prompt)
    spent = text_cost(reply)
    try:
        captions = captions_from(reply.content)
    except ValueError as exc:
        retry = model.invoke(
            f"{prompt}\nThe previous reply failed: {exc}\nReturn exactly 3 captions, one per line, and nothing else."
        )
        spent += text_cost(retry)
        captions = captions_from(retry.content)
    return {"captions": captions, "cost": spent}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("write", write)
    graph.add_edge(START, "write")
    graph.add_edge("write", END)
    return graph.compile()


chain = build_graph()


async def copywriter_post(request):
    body = await request.json()
    result = chain.invoke(
        {
            "run_id": body["run_id"],
            "round": body["round"],
            "brief": body["brief"],
            "insights": body.get("insights", []),
            "tone": body.get("tone", ""),
            "feedback": body.get("feedback", ""),
            "captions": [],
            "cost": 0,
        }
    )
    return JSONResponse(
        {"agent": "copywriter", "captions": result["captions"], "cost": result.get("cost") or 0}
    )
