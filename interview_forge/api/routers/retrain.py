"""Same-origin, authenticated access to the current learner's retraining cards."""
from __future__ import annotations

import asyncio
import sqlite3

from fastapi import APIRouter, Request

from interview_forge.ai.chat import coach_retrain
from interview_forge.ai.errors import AIServiceError
from interview_forge.api import support

router = APIRouter()
_HEADERS = {"Cache-Control": "private, no-store"}


def _same_origin(request: Request) -> bool:
    # The app checks its origin allowlist. Also reject a different allowed
    # origin (including another local port), and ambiguous browser headers.
    headers = request.headers
    if len(headers.getlist("host")) != 1 or headers.getlist("sec-fetch-site") not in ([], ["same-origin"]):
        return False
    origins = headers.getlist("origin")
    if not origins:
        return request.method == "GET"
    return origins == [f"{request.url.scheme}://{headers['host']}"]


@router.get("/api/chat/retrain")
@router.post("/api/chat/retrain")
async def retrain(request: Request):
    user, denied = await support.async_require_user(request)
    if denied is not None:
        denied.headers.update(_HEADERS)
        return denied
    if not _same_origin(request):
        return support.error_response("仅允许本站同源访问", 403, headers=_HEADERS)
    try:
        if request.scope.get("query_string"):
            raise ValueError("不接受查询参数。")
        body = None
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                raise ValueError("请使用 JSON 提交训练卡操作。")
            body = await support.read_json(request, max_length=1024)
        snapshot = await asyncio.to_thread(coach_retrain.manage, user, request.state.session_token, body)
        return support.json_response(snapshot, headers=_HEADERS)
    except (support.ApiError, AIServiceError, PermissionError, ValueError, sqlite3.Error) as exc:
        response = support.service_error(exc, write=request.method == "POST")
        if response is None:
            response = support.error_response("暂时无法核实训练卡，请刷新后查看。", 500)
        response.headers.update(_HEADERS)
        return response
