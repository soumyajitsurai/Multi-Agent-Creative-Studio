import base64
import os
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from openai import OpenAI
from starlette.responses import JSONResponse
from vercel import blob

from common.cost import image_cost

SAFER = "Safer retry: a plain product photo, no people, no faces, no logos, and no text."


class State(TypedDict, total=False):
    run_id: str
    round: int
    brief: dict
    captions: list[str]
    feedback: str
    prompt: str
    images: list
    error: str
    cost: float


def image_prompt(state: State) -> dict:
    brief = state.get("brief") or {}
    product = str(brief.get("product", "")).strip()
    audience = str(brief.get("audience", "")).strip()
    voice = str(brief.get("voice", "")).strip()
    captions = [caption.strip() for caption in state.get("captions") or [] if str(caption).strip()]
    lines = [f"Product: {product}."]
    if audience:
        lines.append(f"For: {audience}.")
    if voice:
        lines.append(f"The picture should feel {voice}.")
    lines.extend(
        [
            "Approved captions: " + " ".join(captions) + ".",
            "No real faces.",
            "No other brands' logos.",
            "No text in the picture.",
        ]
    )
    return {"prompt": " ".join(lines)}


def _pictures(prompt: str) -> tuple[list[bytes], float]:
    response = OpenAI().images.generate(
        model=os.environ["IMAGE_MODEL"],
        prompt=prompt,
        n=int(os.environ["IMAGE_COUNT"]),
        quality=os.environ["IMAGE_QUALITY"],
        output_format="png",
    )
    pictures = []
    for item in response.data or []:
        if not item.b64_json:
            raise ValueError("image response has no bytes")
        pictures.append(base64.b64decode(item.b64_json))
    if len(pictures) != int(os.environ["IMAGE_COUNT"]):
        raise ValueError("image count mismatch")
    return pictures, image_cost(response)


async def render(state: State) -> dict:
    prompt = state["prompt"]
    last_error = "image generation failed"
    spent = 0.0
    for attempt in range(2):
        text = prompt if attempt == 0 else f"{prompt} {SAFER}"
        try:
            pictures, attempt_cost = _pictures(text)
            spent += attempt_cost
            images = []
            for index, image_bytes in enumerate(pictures, start=1):
                uploaded = await blob.put_blob(
                    f"campaigns/{state['run_id']}/{state['round']}-{index}.png",
                    image_bytes,
                    access="public",
                    content_type="image/png",
                    allow_overwrite=True,
                )
                images.append({"url": uploaded.url, "prompt": text})
            return {"images": images, "cost": spent}
        except Exception:
            last_error = "image generation failed"
    return {"images": [], "error": last_error, "cost": spent}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("prompt", image_prompt)
    graph.add_node("render", render)
    graph.add_edge(START, "prompt")
    graph.add_edge("prompt", "render")
    graph.add_edge("render", END)
    return graph.compile()


chain = build_graph()


async def designer_post(request):
    body = await request.json()
    result = await chain.ainvoke(
        {
            "run_id": body["run_id"],
            "round": body["round"],
            "brief": body.get("brief") or {},
            "captions": body.get("captions") or [],
            "feedback": body.get("feedback") or "",
        }
    )
    reply = {
        "agent": "designer",
        "images": result.get("images") or [],
        "cost": result.get("cost") or 0,
    }
    if result.get("error"):
        reply["images"] = []
        reply["error"] = result["error"]
    return JSONResponse(reply)
