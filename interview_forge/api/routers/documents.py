"""Private source library. The browser sends selected text, never the original binary."""

from __future__ import annotations

import asyncio
import sqlite3

from fastapi import APIRouter, Request

from interview_forge.ai.chat.project_context import Login
from interview_forge.ai.errors import AIServiceError
from interview_forge.api import support
from interview_forge.services import personal_documents

router = APIRouter()
_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def _operate(user, cookie, body):
    if body is not None:
        if not body.get("scope"):
            raise ValueError("请重新打开资料库。")
        if body.get("op") == "verify":
            if set(body) != {"scope", "op", "refs"}:
                raise ValueError("请选择本次资料的来源。")
            Login.current(user, cookie, body["scope"])
            personal_documents.verify(user, cookie, body["refs"])
            return {"valid": True}
    return personal_documents.manage(user, cookie, body)


@router.get("/api/chat/documents")
@router.post("/api/chat/documents")
async def documents(request: Request):
    user, denied = await support.async_require_user(request)
    if denied is not None:
        denied.headers.update(_HEADERS)
        return denied
    if not support.exact_origin(request) or request.scope.get("query_string"):
        return support.error_response("请在本站使用个人资料库。", 403, headers=_HEADERS)
    try:
        body = None
        if request.method == "POST":
            if (
                request.headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                raise ValueError("仅接受本站资料库提交的文本。")
            body = await support.read_json(request, max_length=560000)
        data = await asyncio.to_thread(
            _operate, user, request.state.session_token, body
        )
        return support.json_response(data, headers=_HEADERS)
    except (
        AIServiceError,
        support.ApiError,
        PermissionError,
        ValueError,
        sqlite3.Error,
    ) as exc:
        response = support.service_error(exc, write=request.method == "POST")
        if response is None:
            return support.error_response(
                "资料暂不可用，请刷新核对。", 503, headers=_HEADERS
            )
        response.headers.update(_HEADERS)
        return response
