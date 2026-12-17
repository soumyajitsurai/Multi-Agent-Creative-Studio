import os
from typing import TypedDict

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from starlette.responses import JSONResponse

from common.contract import CriticFormatError, parse_verdict
from common.cost import text_cost


class State(TypedDict):
    run_id: str
    round: int
    brief: dict
    captions: list[str]
    images: list
    verdict: dict
    error: str
    cost: float


def prompt_for(state: State) -> str:
    return "\n".join(
        [
            "Score the captions.",
            "Score tone, banned words, and whether the captions are on topic.",
            "Return one verdict JSON object with verdict, redo, scores.on_brief, scores.brand_voice, scores.image_match, and feedback.",
            "Each score is a whole number from 1 to 5. If there is no image, set image_match to 1.",
            "feedback is one sentence, not an object.",
            "This review decides whether the run is ready for the project manager.",
            "If the work is ready, verdict is APPROVED and redo is none. If it needs a rewrite, verdict is NEEDS_REVISION and redo is copy, image, or both.",
            "redo must be exactly one of these words: copy, image, both, none.",
            f"run_id: {state['run_id']}",
            f"round: {state['round']}",
            f"brief: {state['brief']}",
            f"captions: {state['captions']}",
            f"images: {state['images']}",
        ]
    )


def _image_urls(images) -> list[str]:
    urls = []
    for item in images or []:
        url = item.get("url") if isinstance(item, dict) else item
        text = str(url or "").strip()
        if text.startswith("http://") or text.startswith("https://"):
            urls.append(text)
    return urls


def _ask(model, prompt: str, images):
    urls = _image_urls(images)
    if not urls:
        return model.invoke(prompt)
    text = f"{prompt}\nThe picture is attached. Score image_match from what you see."
    content = [{"type": "text", "text": text}]
    content.extend({"type": "image_url", "image_url": {"url": url}} for url in urls)
    try:
        return model.invoke([HumanMessage(content=content)])
    except Exception:
        return model.invoke(f"{prompt}\nThe picture could not be opened. Set image_match to 1.")


def _failure_message(exc: CriticFormatError) -> str:
    text = str(exc)
    if "APPROVED allows redo none only" in text:
        return "The critic approved the work and also asked for a rewrite."
    if "none is allowed only with APPROVED" in text:
        return "The critic skipped a rewrite without approving the work."
    if text in {"verdict text has no JSON object", "verdict text is not JSON"}:
        return "The critic reply is not valid JSON."
    if "validation error" in text.lower() or "pydantic.dev" in text:
        return "The critic reply does not match the verdict."
    return text


def score(state: State) -> dict:
    model = ChatOpenAI(model=os.environ["TEXT_MODEL"])
    prompt = prompt_for(state)
    images = state.get("images")
    reply = _ask(model, prompt, images)
    spent = text_cost(reply)
    try:
        verdict = parse_verdict(reply.content)
    except CriticFormatError as exc:
        if "APPROVED allows redo none only" in str(exc):
            return {"error": _failure_message(exc), "cost": spent}
        retry = _ask(model, f"{prompt}\nThe previous reply failed: {exc}", images)
        spent += text_cost(retry)
        try:
            verdict = parse_verdict(retry.content)
        except CriticFormatError as retry_exc:
            return {"error": _failure_message(retry_exc), "cost": spent}
    if verdict.verdict == "APPROVED" and verdict.redo != "none":
        return {"error": "The critic approved the work and also asked for a rewrite.", "cost": spent}
    return {"verdict": verdict.model_dump(), "error": "", "cost": spent}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("score", score)
    graph.add_edge(START, "score")
    graph.add_edge("score", END)
    return graph.compile()


chain = build_graph()


async def critic_post(request):
    body = await request.json()
    result = chain.invoke(
        {
            "run_id": body["run_id"],
            "round": body["round"],
            "brief": body["brief"],
            "captions": body.get("captions", []),
            "images": body.get("images", []),
            "verdict": {},
            "error": "",
            "cost": 0,
        }
    )
    spent = result.get("cost") or 0
    if result.get("error"):
        return JSONResponse({"agent": "critic", "error": result["error"], "cost": spent})
    return JSONResponse({"agent": "critic", "verdict": result["verdict"], "cost": spent})
