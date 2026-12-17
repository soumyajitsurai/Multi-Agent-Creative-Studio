import hashlib
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.staticfiles import NotModifiedResponse

from app.runs import router as runs_router
from app.smoke import AGENTS, smoke_app
from common.auth import PASSCODE_COOKIE, AgentTokenMiddleware, passcode_matches, require_agent_token
from notion.server import mcp

mcp_app = mcp.http_app(path="/", stateless_http=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    require_agent_token()
    async with mcp_app.router.lifespan_context(mcp_app):
        yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(AgentTokenMiddleware)
app.include_router(runs_router)
app.mount("/mcp", mcp_app)
for _slug, _name in AGENTS:
    app.mount(f"/a2a/{_slug}", smoke_app(_slug, _name))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/passcode")
async def submit_passcode(request: Request):
    try:
        payload = await request.json()
    except Exception:
        payload = None
    given = ""
    if isinstance(payload, dict):
        given = str(payload.get("passcode", ""))
    elif isinstance(payload, str):
        given = payload
    if not passcode_matches(given):
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    response = JSONResponse({"ok": True})
    response.set_cookie(PASSCODE_COOKIE, given, httponly=True, samesite="lax", path="/")
    return response


class SiteFiles(StaticFiles):
    """HTML must not answer 304 from the deploy package's frozen file date."""

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = FileResponse(full_path, status_code=status_code, stat_result=stat_result)
        if str(full_path).endswith(".html"):
            body = Path(full_path).read_bytes()
            response.headers["cache-control"] = "no-cache"
            response.headers["etag"] = '"' + hashlib.sha256(body).hexdigest()[:16] + '"'
            del response.headers["last-modified"]
        headers = Headers(scope=scope)
        if self.is_not_modified(response.headers, headers):
            return NotModifiedResponse(response.headers)
        return response


_web_out = Path(__file__).resolve().parents[1] / "web" / "out"
if _web_out.is_dir():
    app.mount("/", SiteFiles(directory=_web_out, html=True), name="site")
