import os
from urllib.parse import urlparse, urlunparse


def _host(name: str) -> str:
    return os.environ.get(name, "").strip().removeprefix("https://").removeprefix("http://").strip("/")


def public_base() -> str:
    configured = os.environ.get("PUBLIC_URL", "").strip().rstrip("/")
    local = not configured or "localhost" in configured or "127.0.0.1" in configured
    if not local:
        return configured
    if os.environ.get("VERCEL_ENV") in {"production", "preview"}:
        production = _host("VERCEL_PROJECT_PRODUCTION_URL")
        if production:
            return f"https://{production}"
    vercel = _host("VERCEL_URL")
    if vercel:
        return f"https://{vercel}"
    return configured or "http://localhost:8000"


def on_public_host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.hostname not in {"localhost", "127.0.0.1"}:
        return url
    base = urlparse(public_base())
    return urlunparse(parsed._replace(scheme=base.scheme, netloc=base.netloc))
