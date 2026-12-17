import asyncio
import re
import time
from datetime import datetime

import httpx
from pydantic import ValidationError

from common.contract import Verdict
from director.client import call_agent

_RETRY_PAUSES = (2, 5)
ROUND_CAP = 5


async def step(state: dict) -> dict:
    reply = await call_agent(state["agent"], state["payload"])
    new_state = dict(state)
    new_state["reply"] = reply
    return new_state


async def _pause(seconds: float) -> None:
    await asyncio.sleep(seconds)


def _score(verdict: dict) -> int:
    scores = verdict["scores"]
    return scores["on_brief"] + scores["brand_voice"] + scores["image_match"]


def _payload(agent: str, work: dict) -> dict:
    if agent == "strategist":
        return {"run_id": work["run_id"], "brief": work["brief"]}
    if agent == "copywriter":
        return {
            "run_id": work["run_id"],
            "round": work["round"],
            "brief": work["brief"],
            "insights": work["insights"],
            "tone": work["tone"],
            "feedback": "" if work["round"] == 1 else work["feedback"],
        }
    if agent == "designer":
        return {
            "run_id": work["run_id"],
            "round": work["round"],
            "brief": work["brief"],
            "captions": list(work["captions"]),
            "feedback": work["feedback"],
        }
    if agent == "pm":
        return {
            "run_id": work["run_id"],
            "brief": work["brief"],
            "captions": list(work["captions"]),
            "images": list(work["images"]),
            "launch_date": work["brief"].get("launch_date", ""),
            "created_at": work.get("created_at", ""),
        }
    return {
        "run_id": work["run_id"],
        "round": work["round"],
        "brief": work["brief"],
        "captions": list(work["captions"]),
        "images": list(work["images"]),
    }


def _parse_verdict(reply: dict) -> dict | None:
    if not isinstance(reply, dict):
        return None
    try:
        return Verdict.model_validate(reply["verdict"]).model_dump()
    except (KeyError, TypeError, ValidationError):
        return None


def _agents(phase: str, skip_images: bool) -> tuple[str, ...]:
    if phase == "image":
        agents = ("designer",)
    elif phase == "both":
        agents = ("copywriter", "designer")
    else:
        agents = ("copywriter",)
    if skip_images:
        return tuple(agent for agent in agents if agent != "designer")
    return agents


def _cost(reply: dict) -> float:
    if not isinstance(reply, dict):
        return 0.0
    try:
        return float(reply.get("cost") or 0)
    except (TypeError, ValueError):
        return 0.0


def _note(work: dict, agent: str, reply: dict, seconds: float) -> None:
    parsed = _parse_verdict(reply) if agent == "critic" and isinstance(reply, dict) else None
    cost = _cost(reply)
    work["steps"].append(
        {
            "round": work["round"],
            "agent": agent,
            "verdict": parsed["verdict"] if parsed else "-",
            "seconds": seconds,
            "reply": reply if isinstance(reply, dict) else {},
            "cost": cost,
        }
    )
    work["cost"] = sum(step["cost"] for step in work["steps"])


async def _call(agent: str, work: dict) -> dict:
    attempt = 0
    started = time.perf_counter()
    while True:
        try:
            result = await step({"agent": agent, "payload": _payload(agent, work)})
            _note(work, agent, result["reply"], time.perf_counter() - started)
            return result["reply"]
        except (TimeoutError, httpx.TimeoutException):
            if attempt >= len(_RETRY_PAUSES):
                _note(work, agent, {}, time.perf_counter() - started)
                raise TimeoutError(agent)
            await _pause(_RETRY_PAUSES[attempt])
            attempt += 1
        except Exception:
            _note(work, agent, {"error": "agent error"}, time.perf_counter() - started)
            raise


def _take_strategist(work: dict, reply: dict) -> None:
    if reply.get("status") == "SEARCH_UNAVAILABLE":
        work["insights"] = []
        work["status"] = "SEARCH_UNAVAILABLE"
        return
    work["insights"] = reply.get("insights", [])
    if reply.get("tone"):
        work["tone"] = reply["tone"]


def _stop(work: dict, outcome: str) -> None:
    work["outcome"] = outcome
    work["stage"] = "done"


def _critic_approved(work: dict) -> bool:
    verdict = work.get("verdict") or {}
    return isinstance(verdict, dict) and verdict.get("verdict") == "APPROVED" and verdict.get("redo") == "none"


def caption_banned_word(work: dict) -> str | None:
    brief = work.get("brief") or {}
    raw = brief.get("banned_words") or []
    if isinstance(raw, str):
        words = [part.strip() for part in raw.split(",")]
    elif isinstance(raw, list):
        words = [str(part).strip() for part in raw]
    else:
        return None
    captions = [item for item in (work.get("captions") or []) if isinstance(item, str)]
    text = "\n".join(captions)
    for word in words:
        if word and re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
            return word
    return None


def _comment_targets(work: dict, verdict: dict) -> tuple[str, ...]:
    redo = verdict.get("redo")
    if redo == "both":
        return ("copywriter", "designer")
    if redo == "image":
        return ("designer",)
    if redo == "copy":
        return ("copywriter",)
    if work.get("lane") == "image":
        return ("designer",)
    if work.get("lane") == "both":
        return ("copywriter", "designer")
    return ("copywriter",)


def _add_critic_comment(work: dict, verdict: dict) -> None:
    feedback = verdict.get("feedback")
    if not isinstance(feedback, str) or not feedback.strip():
        return
    comments = work.setdefault("critic_comments", {"copywriter": [], "designer": []})
    item = {"round": work["round"], "verdict": verdict.get("verdict"), "feedback": feedback}
    for agent in _comment_targets(work, verdict):
        comments.setdefault(agent, []).append(dict(item))


def _hold_for_review(work: dict) -> None:
    work["stage"] = "review"
    work["human_approved"] = False
    work["blocked_word"] = caption_banned_word(work)


def _captions_ok(reply: dict) -> bool:
    captions = reply.get("captions") if isinstance(reply, dict) else None
    return isinstance(captions, list) and bool(captions) and all(isinstance(item, str) and item.strip() for item in captions)


def _designer_failed(reply: dict) -> bool:
    return not reply.get("images") or bool(reply.get("error"))


def _remember(work: dict) -> None:
    work["versions"].append(
        {
            "captions": list(work["captions"]),
            "images": list(work["images"]),
            "verdict": work["verdict"],
        }
    )


def _keep_best(work: dict) -> None:
    best = max(work["versions"], key=lambda version: _score(version["verdict"]))
    work["captions"] = best["captions"]
    work["images"] = best["images"]
    work["verdict"] = best["verdict"]
    work["feedback"] = best["verdict"]["feedback"]
    work["round"] = ROUND_CAP
    work["outcome"] = "MAX_REVISIONS_REACHED"


async def _ask_pm(work: dict) -> dict:
    reply = await _call("pm", work)
    if not isinstance(reply, dict):
        _stop(work, "BAD_REPLY")
        return work
    work["timeline"] = reply.get("timeline", [])
    if reply.get("notion_page_url"):
        work["notion_page_url"] = reply["notion_page_url"]
    if reply.get("notion_error"):
        work["notion_error"] = reply["notion_error"]
        work["outcome"] = "NOTION_SYNC_FAILED"
    return work


def new_work(state: dict) -> dict:
    brief = state["brief"]
    return {
        "id": state["run_id"],
        "run_id": state["run_id"],
        "brief": brief,
        "round": 1,
        "insights": [],
        "tone": brief.get("voice", ""),
        "captions": [],
        "images": [],
        "feedback": "",
        "critic_comments": {"copywriter": [], "designer": []},
        "verdict": None,
        "outcome": None,
        "timeline": [],
        "steps": [],
        "versions": [],
        "skip_images": bool(state.get("skip_images")),
        "stage": "strategist",
        "lane": "copy",
        "lane_index": 0,
        "critic_attempt": 0,
        "run_status": "active",
        "human_approved": False,
        "cost": 0,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }


async def _advance_once(work: dict) -> None:
    if work["stage"] == "review":
        return
    if work["stage"] == "strategist":
        reply = await _call("strategist", work)
        if not isinstance(reply, dict) or (
            reply.get("status") != "SEARCH_UNAVAILABLE" and not isinstance(reply.get("insights"), list)
        ):
            _stop(work, "BAD_REPLY")
            return
        _take_strategist(work, reply)
        work["stage"] = "lane"
        work["lane_index"] = 0
        return
    if work["stage"] == "lane":
        agents = _agents(work["lane"], work["skip_images"])
        agent = agents[work["lane_index"]]
        reply = await _call(agent, work)
        if agent == "copywriter":
            if not _captions_ok(reply):
                _stop(work, "BAD_REPLY")
                return
            work["captions"] = reply["captions"]
        elif not isinstance(reply, dict):
            _stop(work, "BAD_REPLY")
            return
        elif _designer_failed(reply):
            work["images"] = []
            work["outcome"] = "IMAGES_MISSING"
            _hold_for_review(work)
            return
        else:
            work["images"] = reply["images"]
        work["lane_index"] += 1
        if work["lane_index"] >= len(agents):
            work["stage"] = "critic"
            work["critic_attempt"] = 0
        return
    if work["stage"] == "critic":
        reply = await _call("critic", work)
        verdict = _parse_verdict(reply)
        if verdict is None:
            message = reply.get("error") if isinstance(reply, dict) else None
            if isinstance(message, str) and message:
                work["feedback"] = message
            if work["critic_attempt"] == 0:
                work["critic_attempt"] = 1
                return
            work["verdict"] = None
            work["outcome"] = "CRITIC_FORMAT_ERROR"
            work["stage"] = "done"
            return
        work["verdict"] = verdict
        work["feedback"] = verdict["feedback"]
        _add_critic_comment(work, verdict)
        _remember(work)
        agents = _agents(work["lane"], work["skip_images"])
        if verdict["verdict"] == "APPROVED":
            if work["skip_images"] or "designer" in agents:
                _hold_for_review(work)
                return
            work["lane"] = "image"
            work["lane_index"] = 0
            work["stage"] = "lane"
            return
        work["lane"] = verdict["redo"]
        work["round"] += 1
        if work["round"] > ROUND_CAP:
            _keep_best(work)
            _hold_for_review(work)
            return
        work["lane_index"] = 0
        work["stage"] = "lane"
        return
    if work["stage"] == "pm":
        await _ask_pm(work)
        if work["stage"] != "done":
            work["stage"] = "done"


async def advance(work: dict) -> dict:
    if work.get("run_status") == "cancelled" or work["stage"] == "done":
        return work
    try:
        await _advance_once(work)
    except TimeoutError:
        _stop(work, "AGENT_TIMEOUT")
    except Exception:
        _stop(work, "AGENT_ERROR")
    return work


async def run(state: dict) -> dict:
    work = new_work(state)
    while work["stage"] != "done":
        if work["stage"] == "review" and not work.get("human_approved"):
            if _critic_approved(work) and work.get("outcome") not in {"IMAGES_MISSING", "MAX_REVISIONS_REACHED"}:
                word = caption_banned_word(work)
                if word:
                    work["blocked_word"] = word
                    work["outcome"] = "BANNED_WORD"
                    work["stage"] = "done"
                    break
                work["human_approved"] = True
                work["outcome"] = "APPROVED"
                work["stage"] = "pm"
            else:
                break
        await advance(work)
    return work
