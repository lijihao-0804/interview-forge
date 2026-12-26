"""FastAPI + Uvicorn application assembly.

All current API and Web Root paths are registered by domain routers.  The
former StudyHandler adapter remains importable for legacy unit tests and an
explicit fallback command, but is intentionally not included in this app.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
import asyncio
import os
import time
import threading
import uuid
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.responses import JSONResponse, Response
from interview_forge.services.learning_owner import OwnershipConflict

from interview_forge.api.routers.health import router as health_router
from interview_forge.api.routers.auth import router as auth_router
from interview_forge.api.routers.catalog import router as catalog_router
from interview_forge.api.routers.code_focus import router as code_focus_router
from interview_forge.api.routers.admin import router as admin_router
from interview_forge.api.routers.analytics import router as analytics_router
from interview_forge.api.routers.community import router as community_router
from interview_forge.api.routers.leetcode import router as leetcode_router
from interview_forge.api.routers.study import router as study_router
from interview_forge.api.routers.weather import router as weather_router
from interview_forge.api.routers.static import router as static_router
from interview_forge.api.routers.private_archive import router as private_archive_router
from interview_forge.api.routers.chat import router as chat_router
from interview_forge.api.routers.connected_repositories import router as repo_router
from interview_forge.api.routers.documents import router as documents_router
from interview_forge.api.routers.material_space import router as material_space_router
from interview_forge.api.routers.project_materials import router as materials_router
from interview_forge.api.routers.retrain import router as retrain_router
from interview_forge.api.routers.voice import router as voice_router
from interview_forge.api.routers.hint_mcp import router as hint_mcp_router
from interview_forge.api.routers.admin_observability import router as admin_observability_router
from interview_forge.api.routers.admin_operations import router as admin_operations_router
from interview_forge.api.routers.admin_ai_config import router as admin_ai_config_router
from interview_forge.api.routers.gym import router as gym_router
from interview_forge.api.routers.practice import router as practice_router
from interview_forge.core.async_http import AsyncHttpClient
from interview_forge.ai.chat.recovery import run_recovery
from interview_forge.core.runtime import server_runtime
from interview_forge.runtime.task_manager import task_manager

# Import only the lightweight task facades so their existing backends register
# once.  Optional provider SDKs remain lazy and are not imported here.
from interview_forge.services import leetcode as _leetcode_service  # noqa: F401
from interview_forge.services import gym as _gym_service  # noqa: F401
from interview_forge.ai import tasks as _ai_tasks  # noqa: F401
from interview_forge.core.public_api import PUBLIC_API_OPERATIONS
from interview_forge.observability.logging import log_event
from interview_forge.observability.store import enqueue_request, start_metrics_writer, stop_metrics_writer


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Keep startup/shutdown explicit without eagerly importing optional AI SDKs
    # or opening a production database connection during module import.
    client = AsyncHttpClient()
    await client.start()
    start_metrics_writer()
    _gym_service.start_gym_scheduler()
    app.state.http_client = client
    app.state.task_manager = task_manager
    recovery_stop = threading.Event()
    recovery = asyncio.create_task(run_recovery(server_runtime.USERS_DIR, recovery_stop))
    try:
        yield
    finally:
        recovery_stop.set()
        await recovery
        _gym_service.stop_gym_scheduler()
        stop_metrics_writer()
        await client.close()


app = FastAPI(
    title="InterviewForge API",
    version="2",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)


@app.exception_handler(OwnershipConflict)
async def ownership_conflict(request, exc):
    return JSONResponse({"error": str(exc)}, status_code=403, headers={"Cache-Control": "no-store"})


_DEFAULT_ALLOWED_ORIGINS = frozenset({
    "https://hot100.xyz",
    "https://www.hot100.xyz",
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:8765",
    "http://127.0.0.1:8765",
})

# Compatibility alias for existing callers; the reviewed list is defined once
# in interview_forge.core.public_api, which web_access and the tests share.
_PUBLIC_API_OPERATIONS = PUBLIC_API_OPERATIONS


def _allowed_origins() -> set[str]:
    """Return a fixed origin allowlist; never derive trust from request Host."""
    configured = {
        item.strip().rstrip("/").lower()
        for item in os.environ.get("INTERVIEW_FORGE_ALLOWED_ORIGINS", "").split(",")
        if item.strip()
    }
    return set(_DEFAULT_ALLOWED_ORIGINS) | configured


def _is_loopback_origin(origin: str) -> bool:
    """Allow loopback origins on any port.

    The default allowlist pins port 8765, but local development and custom
    `--port` deployments legitimately serve other ports.  Loopback + SameSite
    cookies + server-side sessions keep this low risk; non-loopback hosts must
    still be allowlisted explicitly via INTERVIEW_FORGE_ALLOWED_ORIGINS.
    """
    try:
        parts = urlsplit(origin)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or parts.path not in ("", "/"):
        return False
    return (parts.hostname or "").lower() in ("localhost", "127.0.0.1", "::1")


def _same_origin_request(request) -> bool:
    """Reject cross-site state-changing requests without breaking CLI clients."""
    origin = (request.headers.get("origin") or "").strip().rstrip("/").lower()
    if not origin:
        return True
    return origin in _allowed_origins() or _is_loopback_origin(origin)


_API_ROUTE_SURFACE: tuple[tuple[tuple[object, frozenset[str], str], ...], dict[str, tuple[tuple[object, frozenset[str], str], ...]]] | None = None


def _api_route_surface():
    """Index ``/api`` routes once by first path segment.

    The middleware runs for every request, so walking and regex-matching the
    whole route table per request is wasteful.  First-segment buckets keep the
    common case to one or two compiled regex checks while still supporting
    parameterized routes such as ``/api/avatar/{username}``.
    """
    global _API_ROUTE_SURFACE
    if _API_ROUTE_SURFACE is not None:
        return _API_ROUTE_SURFACE
    buckets: dict[str, list[tuple[object, frozenset[str], str]]] = {}
    wildcard: list[tuple[object, frozenset[str], str]] = []
    for route in app.router.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/"):
            continue
        methods = frozenset(method.upper() for method in route.methods)
        entry = (route.path_regex, methods, route.path)
        parts = route.path.split("/", 3)
        segment = parts[2] if len(parts) > 2 else ""
        if "{" in segment:
            wildcard.append(entry)
        else:
            buckets.setdefault(segment, []).append(entry)
    _API_ROUTE_SURFACE = (tuple(wildcard), {key: tuple(value) for key, value in buckets.items()})
    return _API_ROUTE_SURFACE


def _api_access_decision(method: str, path: str) -> tuple[str, tuple[str, ...]] | None:
    """Classify one request against the registered API surface.

    Returns ``None`` when no API route matches the path, ``("public", ())`` or
    ``("private", ())`` for an allowed method, and ``("method_not_allowed",
    allow)`` when the path exists under another method.  Reporting 405 instead
    of a misleading 401 keeps clients and operators from misdiagnosing a
    method mismatch as an authentication problem.
    """
    wildcard, buckets = _api_route_surface()
    parts = path.split("/", 3)
    segment = parts[2] if len(parts) > 2 else ""
    matched: list[tuple[str, frozenset[str]]] = []
    for pattern, methods, template in buckets.get(segment, ()) + wildcard:
        if pattern.match(path):
            matched.append((template, methods))
    if not matched:
        return None
    allowed: set[str] = set()
    private = False
    method_allowed = False
    for template, methods in matched:
        allowed.update(methods)
        if method in methods:
            method_allowed = True
            if (method, template) not in PUBLIC_API_OPERATIONS:
                private = True
    if not method_allowed:
        return "method_not_allowed", tuple(sorted(allowed))
    return ("private" if private else "public"), ()


@app.middleware("http")
async def request_observability(request, call_next):
    """Add a bounded request id and structured, credential-free access log."""
    if request.scope["path"] == "/api/chat/github/callback":
        # Strip the one-use code before auth failures and ASGI response logging.
        if len(request.scope.get("query_string", b"")) <= 2048:
            request.state.github_response = request.query_params
        request.scope["query_string"] = b""
    supplied = (request.headers.get("X-Request-ID") or "").strip()
    request_id = (
        supplied[:96]
        if supplied and all(ch.isalnum() or ch in "-_." for ch in supplied)
        else uuid.uuid4().hex
    )
    started = time.perf_counter()
    request.state.request_id = request_id
    origin = (request.headers.get("origin", "") or "").strip().rstrip("/").lower()
    cors_origins = _allowed_origins()
    try:
        if request.method == "OPTIONS":
            if origin in cors_origins:
                response = Response(status_code=204, headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Headers": "Content-Type, X-CSRFToken",
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Access-Control-Max-Age": "3600",
                })
            else:
                response = Response(status_code=405)
        elif request.method in {"POST", "PUT", "PATCH", "DELETE"} and not _same_origin_request(request):
            response = JSONResponse(
                {"error": "跨站请求被拒绝：当前访问地址不在允许列表中。"
                          "本机任意端口可直接访问；若经域名或非本机地址访问，"
                          "请设置环境变量 INTERVIEW_FORGE_ALLOWED_ORIGINS（逗号分隔）后重启服务。"},
                status_code=403,
            )
        else:
            decision = _api_access_decision(request.method, request.url.path)
            if decision is not None and decision[0] == "method_not_allowed":
                response = JSONResponse(
                    {"error": "请求方法不被允许"},
                    status_code=405,
                    headers={"Allow": ", ".join((*decision[1], "OPTIONS"))},
                )
            elif decision is not None and decision[0] == "private":
                from interview_forge.api.support import current_user
                user = await asyncio.to_thread(current_user, request)
                if user is None:
                    response = JSONResponse({"error": "未登录"}, status_code=401)
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
    except Exception as exc:
        # Exception handlers may turn this into a 500 response later, but the
        # request event must still exist even when the router never returned.
        await asyncio.to_thread(
            log_event,
            "api_request",
            module="api",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=500,
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
            error_type=type(exc).__name__,
        )
        enqueue_request(
            route=getattr(request.scope.get("route"), "path", ""),
            path=request.url.path,
            method=request.method,
            status=500,
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        raise
    elapsed = round((time.perf_counter() - started) * 1000, 2)
    if request.url.path.startswith(("/api/private-archive/", "/api/private-archive-status")):
        # Also protect middleware-generated authentication failures from caches.
        from interview_forge.api.routers.private_archive import HEADERS
        response.headers.update(HEADERS)
    response.headers["X-Request-ID"] = request_id
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    response.headers.setdefault(
        "Content-Security-Policy-Report-Only",
        "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; "
        "font-src 'self' data:; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'self'; form-action 'self'",
    )
    session_token = getattr(request.state, "session_token", "")
    # An in-flight private source or download response must never overwrite
    # a newer login. The UI checks the session separately before and after it.
    private_source = request.url.path.rstrip("/") in {
        "/api/chat/space", "/api/chat/documents", "/api/chat/materials", "/api/chat/github",
    } or request.url.path.startswith("/api/chat/github/")
    if session_token and not private_source and response.headers.get("set-cookie") is None:
        from interview_forge.api.support import session_cookie
        response.headers.append("Set-Cookie", session_cookie(request, session_token))
    if origin in cors_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    await asyncio.to_thread(
        log_event,
        "api_request",
        module="api",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        elapsed_ms=elapsed,
    )
    enqueue_request(
        route=getattr(request.scope.get("route"), "path", ""),
        path=request.url.path,
        method=request.method,
        status=response.status_code,
        elapsed_ms=elapsed,
    )
    return response


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(catalog_router)
app.include_router(code_focus_router)
app.include_router(study_router)
app.include_router(leetcode_router)
app.include_router(analytics_router)
app.include_router(community_router)
app.include_router(weather_router)
app.include_router(admin_router)
app.include_router(chat_router)
app.include_router(retrain_router)
app.include_router(materials_router)
app.include_router(documents_router)
app.include_router(material_space_router)
app.include_router(repo_router)
app.include_router(voice_router)
app.include_router(hint_mcp_router)
app.include_router(admin_observability_router)
app.include_router(admin_operations_router)
app.include_router(admin_ai_config_router)
app.include_router(gym_router)
app.include_router(practice_router)
app.include_router(private_archive_router)
app.include_router(static_router)
