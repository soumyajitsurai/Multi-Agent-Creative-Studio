import copy
import json
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from starlette.responses import RedirectResponse, Response
from vercel.blob.errors import BlobNotFoundError

from director.loop import ROUND_CAP, advance, caption_banned_word, new_work

RUNS = (
    Path("/tmp/creative-studio-runs")
    if os.environ.get("VERCEL")
    else Path(__file__).resolve().parents[1] / ".data" / "runs"
)
RUN_PREFIX = "runs/"
router = APIRouter()


def _use_blob() -> bool:
    return False


def _use_db() -> bool:
    return bool(os.environ.get("DATABASE_URL", "").strip())


_schema_ready = False

_CREATE_RUNS = """
CREATE TABLE IF NOT EXISTS runs (
    run_id text PRIMARY KEY,
    updated_at timestamptz NOT NULL DEFAULT now(),
    body jsonb NOT NULL
)
"""

_UPSERT_RUN = """
INSERT INTO runs (run_id, updated_at, body)
VALUES (%s, now(), %s::jsonb)
ON CONFLICT (run_id) DO UPDATE
SET updated_at = now(), body = EXCLUDED.body
"""

_CREATE_CAMPAIGN_COST = """
CREATE TABLE IF NOT EXISTS campaign_cost (
    run_id text PRIMARY KEY,
    cost numeric NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
)
"""

_UPSERT_CAMPAIGN_COST = """
INSERT INTO campaign_cost (run_id, cost, updated_at)
VALUES (%s, %s, now())
ON CONFLICT (run_id) DO UPDATE
SET cost = EXCLUDED.cost, updated_at = now()
"""


async def _connect():
    import psycopg

    return await psycopg.AsyncConnection.connect(
        os.environ["DATABASE_URL"],
        autocommit=True,
        connect_timeout=30,
        prepare_threshold=None,
    )


async def _ensure_schema(conn) -> None:
    global _schema_ready
    if _schema_ready:
        return
    await conn.execute(_CREATE_RUNS)
    await conn.execute(_CREATE_CAMPAIGN_COST)
    _schema_ready = True


def _body(value):
    if isinstance(value, str):
        return json.loads(value)
    return value


async def _db_load(run_id: str) -> dict:
    async with await _connect() as conn:
        await _ensure_schema(conn)
        cursor = await conn.execute("SELECT body FROM runs WHERE run_id = %s", (run_id,))
        row = await cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="run not found")
    return _body(row[0])


async def _db_save(work: dict) -> None:
    async with await _connect() as conn:
        await _ensure_schema(conn)
        await conn.execute(_UPSERT_RUN, (work["run_id"], json.dumps(work)))
        await conn.execute(_UPSERT_CAMPAIGN_COST, (work["run_id"], work.get("cost") or 0))


async def _db_list() -> list[dict]:
    async with await _connect() as conn:
        await _ensure_schema(conn)
        cursor = await conn.execute("SELECT body FROM runs ORDER BY updated_at DESC, run_id")
        rows = await cursor.fetchall()
    return [_body(row[0]) for row in rows]


def _check_id(run_id: str) -> str:
    if not run_id or run_id != Path(run_id).name:
        raise HTTPException(status_code=404, detail="run not found")
    return run_id


def _path(run_id: str) -> Path:
    return RUNS / f"{_check_id(run_id)}.json"


def _key(run_id: str) -> str:
    return f"{RUN_PREFIX}{_check_id(run_id)}.json"


async def _put_private(pathname: str, body: bytes) -> None:
    from vercel import blob

    await blob.put_blob(
        pathname,
        body,
        access="private",
        content_type="application/json",
        allow_overwrite=True,
    )


async def _get_private(pathname: str) -> bytes:
    from vercel import blob

    result = await blob.get_blob(pathname, access="private")
    return result.body


async def _read_image(pathname: str) -> bytes:
    return await _get_private(pathname)


async def _list_private(prefix: str) -> list[str]:
    from vercel import blob

    names = []
    async for item in blob.query_blobs(prefix=prefix):
        names.append(item.pathname)
    return names


async def _load(run_id: str) -> dict:
    if _use_db():
        return await _db_load(_check_id(run_id))
    if not _use_blob():
        path = _path(run_id)
        if not path.is_file():
            raise HTTPException(status_code=404, detail="run not found")
        return json.loads(path.read_text())
    try:
        body = await _get_private(_key(run_id))
    except BlobNotFoundError:
        raise HTTPException(status_code=404, detail="run not found") from None
    return json.loads(body)


async def _save(work: dict) -> None:
    if _use_db():
        await _db_save(work)
        return
    payload = json.dumps(work)
    if not _use_blob():
        RUNS.mkdir(parents=True, exist_ok=True)
        _path(work["run_id"]).write_text(payload)
        return
    await _put_private(_key(work["run_id"]), payload.encode())


async def _list() -> list[dict]:
    if _use_db():
        return await _db_list()
    if not _use_blob():
        if not RUNS.is_dir():
            return []
        return [json.loads(path.read_text()) for path in sorted(RUNS.glob("*.json"))]
    runs = []
    for pathname in sorted(await _list_private(RUN_PREFIX)):
        if not pathname.endswith(".json"):
            continue
        try:
            body = await _get_private(pathname)
        except BlobNotFoundError:
            continue
        runs.append(json.loads(body))
    return runs


def _present(work: dict) -> dict:
    shown = copy.deepcopy(work)
    run_id = shown.get("run_id") or shown.get("id")
    images = []
    for index, image in enumerate(shown.get("images") or []):
        if isinstance(image, dict) and image.get("pathname") and run_id:
            item = {key: value for key, value in image.items() if key != "pathname"}
            item["url"] = f"/api/runs/{run_id}/images/{index}"
            images.append(item)
        else:
            images.append(image)
    shown["images"] = images
    return shown


def _one_image(brief: dict) -> dict:
    stored = dict(brief) if isinstance(brief, dict) else {}
    stored["image_count"] = 1
    return stored


@router.post("/api/runs")
async def create_run(brief: dict) -> dict:
    run_id = str(uuid.uuid4())
    work = new_work({"run_id": run_id, "brief": _one_image(brief)})
    await _save(work)
    return _present(work)


@router.get("/api/runs")
async def list_runs() -> list[dict]:
    return [_present(work) for work in await _list()]


@router.get("/api/runs/{run_id}")
async def get_run(run_id: str) -> dict:
    return _present(await _load(run_id))


@router.get("/api/runs/{run_id}/images/{index}")
async def campaign_image(run_id: str, index: int):
    work = await _load(run_id)
    images = work.get("images") or []
    if index < 0 or index >= len(images) or not isinstance(images[index], dict):
        raise HTTPException(status_code=404, detail="image not found")
    image = images[index]
    pathname = image.get("pathname")
    if isinstance(pathname, str) and pathname.startswith("campaigns/") and ".." not in pathname:
        try:
            body = await _read_image(pathname)
        except BlobNotFoundError:
            raise HTTPException(status_code=404, detail="image not found") from None
        return Response(content=body, media_type="image/png")
    url = image.get("url")
    if isinstance(url, str) and url.startswith("https://"):
        return RedirectResponse(url)
    raise HTTPException(status_code=404, detail="image not found")


@router.post("/api/runs/{run_id}/next")
async def next_run(run_id: str) -> dict:
    work = await _load(run_id)
    await advance(work)
    if (await _load(run_id)).get("run_status") == "cancelled":
        work["run_status"] = "cancelled"
    await _save(work)
    return _present(work)


@router.post("/api/runs/{run_id}/approve")
async def approve_run(run_id: str) -> dict:
    work = await _load(run_id)
    verdict = work.get("verdict") or {}
    blocked = work.get("outcome") in {"IMAGES_MISSING", "MAX_REVISIONS_REACHED"}
    if work.get("run_status") == "cancelled" or work.get("stage") != "review":
        raise HTTPException(status_code=409, detail="run is not waiting for approval")
    if not isinstance(verdict, dict) or verdict.get("verdict") != "APPROVED" or verdict.get("redo") != "none" or blocked:
        raise HTTPException(status_code=409, detail="the critic has not approved this run")
    word = caption_banned_word(work)
    if word:
        work["blocked_word"] = word
        await _save(work)
        raise HTTPException(status_code=409, detail="a caption contains a banned word")
    work["human_approved"] = True
    work["outcome"] = "APPROVED"
    work["stage"] = "pm"
    await _save(work)
    return _present(work)


@router.post("/api/runs/{run_id}/send-back")
async def send_back(run_id: str, body: dict) -> dict:
    work = await _load(run_id)
    target = body.get("target") if isinstance(body, dict) else None
    note = body.get("note") if isinstance(body, dict) else None
    if work.get("run_status") == "cancelled" or work.get("stage") != "review":
        raise HTTPException(status_code=409, detail="run is not waiting for approval")
    if target not in {"copy", "image"}:
        raise HTTPException(status_code=409, detail="send the run to copy or image")
    if target == "image" and work.get("skip_images"):
        raise HTTPException(status_code=409, detail="this run has no image step")
    if not isinstance(note, str) or not note.strip():
        raise HTTPException(status_code=409, detail="a note is required")
    if int(work.get("round") or 1) + 1 > ROUND_CAP:
        raise HTTPException(status_code=409, detail="this run has used its five rounds")
    work["feedback"] = note.strip()
    work["lane"] = target
    work["lane_index"] = 0
    work["stage"] = "lane"
    work["round"] = int(work["round"]) + 1
    work["human_approved"] = False
    work["blocked_word"] = None
    work["outcome"] = None
    work["verdict"] = None
    await _save(work)
    return _present(work)


@router.post("/api/runs/{run_id}/cancel")
async def cancel_run(run_id: str) -> dict:
    work = await _load(run_id)
    work["run_status"] = "cancelled"
    await _save(work)
    return _present(work)
