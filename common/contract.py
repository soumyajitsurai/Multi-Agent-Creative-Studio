import json
import re
from typing import Literal, Self

from pydantic import BaseModel, Field, ValidationError, model_validator


class Scores(BaseModel):
    on_brief: int = Field(ge=1, le=5)
    brand_voice: int = Field(ge=1, le=5)
    image_match: int = Field(ge=1, le=5)


class Verdict(BaseModel):
    verdict: Literal["APPROVED", "NEEDS_REVISION"]
    redo: Literal["copy", "image", "both", "none"]
    scores: Scores
    feedback: str = Field(max_length=299)

    @model_validator(mode="after")
    def redo_none_only_with_approved(self) -> Self:
        if self.verdict == "APPROVED" and self.redo != "none":
            raise ValueError("APPROVED allows redo none only")
        if self.redo == "none" and self.verdict != "APPROVED":
            raise ValueError("none is allowed only with APPROVED")
        return self


class CriticFormatError(Exception):
    pass


def parse_verdict(text: str) -> Verdict:
    payload = _json_object(text)
    if payload is None:
        raise CriticFormatError("verdict text has no JSON object")
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise CriticFormatError("verdict text is not JSON") from exc
    try:
        return Verdict.model_validate(_prepare(data))
    except ValidationError as exc:
        raise CriticFormatError(_validation_message(exc)) from exc


def _prepare(data):
    if not isinstance(data, dict):
        return data
    prepared = dict(data)
    if "feedback" in prepared:
        prepared["feedback"] = _feedback_text(prepared["feedback"])
    if "redo" in prepared:
        prepared["redo"] = _redo_word(prepared["redo"])
    scores = prepared.get("scores")
    if isinstance(scores, dict):
        fixed = dict(scores)
        for name in ("on_brief", "brand_voice", "image_match"):
            if fixed.get(name) == 0:
                fixed[name] = 1
        prepared["scores"] = fixed
    return prepared


def _redo_word(value):
    if not isinstance(value, str):
        return value
    word = value.strip().casefold()
    if word in {"copy", "image", "both", "none"}:
        return word
    return value


def _feedback_text(value):
    if not isinstance(value, dict):
        return value
    parts = []
    for item in value.values():
        if isinstance(item, str) and item.strip():
            parts.append(item.strip())
    return " ".join(parts)[:299]


def _validation_message(exc: ValidationError) -> str:
    lines = []
    seen = set()
    for err in exc.errors():
        loc = err.get("loc", ())
        msg = err.get("msg", "")
        if "APPROVED allows redo none only" in msg and "approved" not in seen:
            lines.append("APPROVED allows redo none only")
            seen.add("approved")
        elif "none is allowed only with APPROVED" in msg and "none" not in seen:
            lines.append("none is allowed only with APPROVED")
            seen.add("none")
        elif loc and loc[0] == "scores" and "scores" not in seen:
            lines.append("Scores must be whole numbers from 1 to 5.")
            seen.add("scores")
        elif loc and loc[0] == "feedback" and "feedback" not in seen:
            lines.append("Feedback must be one sentence.")
            seen.add("feedback")
        elif loc and loc[0] == "verdict" and "verdict" not in seen:
            lines.append("The verdict must be APPROVED or NEEDS_REVISION.")
            seen.add("verdict")
        elif loc and loc[0] == "redo" and "redo" not in seen:
            lines.append("The redo must be copy, image, both, or none.")
            seen.add("redo")
        elif "missing" in err.get("type", "") and "missing" not in seen:
            lines.append("The verdict is missing a required field.")
            seen.add("missing")
    if not lines:
        return "The critic reply does not match the verdict."
    return " ".join(lines)


def _json_object(text: str) -> str | None:
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return fenced.group(1)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return match.group(0)
    return None
