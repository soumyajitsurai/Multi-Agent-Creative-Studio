import os
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


def require_agent_token() -> str:
    token = os.environ.get("AGENT_TOKEN")
    if not token:
        raise RuntimeError("AGENT_TOKEN is not set")
    return token


def _bearer_matches(header: str | None, expected: str) -> bool:
    prefix = "Bearer "
    if header is None or not header.startswith(prefix):
        return False
    return secrets.compare_digest(header[len(prefix) :], expected)


PASSCODE_COOKIE = "passcode"


def _needs_token(path: str) -> bool:
    if path.endswith("/.well-known/agent-card.json"):
        return False
    return path == "/a2a" or path.startswith("/a2a/") or path == "/mcp" or path.startswith("/mcp/")


def _needs_passcode(path: str) -> bool:
    return path == "/api/runs" or path.startswith("/api/runs/")


def passcode_matches(cookie: str | None) -> bool:
    expected = os.environ.get("APP_PASSCODE", "")
    if not expected or cookie is None:
        return False
    return secrets.compare_digest(cookie, expected)


class AgentTokenMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if _needs_passcode(request.url.path) and not passcode_matches(
            request.cookies.get(PASSCODE_COOKIE)
        ):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        if not _needs_token(request.url.path):
            return await call_next(request)
        if not _bearer_matches(request.headers.get("authorization"), require_agent_token()):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        return await call_next(request)
