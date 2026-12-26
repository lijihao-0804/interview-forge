"""Transient, same-login project import. Source data is never put in a URL or a chat."""

from __future__ import annotations

import asyncio
import threading

from fastapi import APIRouter, Request

from interview_forge.ai.chat.project_context import Login
from interview_forge.ai.errors import AIServiceError
from interview_forge.api import support
from interview_forge.services import github_app, project_github, repository_access

router = APIRouter()
_HEADERS = {"Cache-Control": "private, no-store"}
_SLOTS = threading.BoundedSemaphore(4)


def _import(login, body):
    if not _SLOTS.acquire(blocking=False):
        raise AIServiceError("project_busy", "导入繁忙，请稍后再试。", status=429)
    try:
        login.check()
        if set(body) == {"op", "repo", "scope"} and body["op"] == "catalog":
            data = project_github.catalog(body["repo"])
        elif set(body) == {"op", "repo", "scope"} and body["op"] == "sync":
            data = project_github.catalog(body["repo"], with_blobs=True)
        elif (
            set(body) == {"op", "repo", "scope", "sha", "paths"}
            and body["op"] == "read"
        ):
            data = project_github.read(body["repo"], body["sha"], body["paths"])
        else:
            raise ValueError("请先选择公开仓库，再选择文件。")
        login.check()
        return data
    finally:
        _SLOTS.release()


@router.get("/api/chat/materials")
@router.post("/api/chat/materials")
async def materials(request: Request):
    user, denied = await support.async_require_user(request)
    if denied is not None:
        denied.headers.update(_HEADERS)
        return denied
    if not support.exact_origin(request) or request.scope.get("query_string"):
        return support.error_response("只允许本站同源使用资料。", 403, headers=_HEADERS)
    try:
        cookie = request.state.session_token
        if request.method == "GET":
            login = await asyncio.to_thread(Login.current, user, cookie)
            data = {"scope": login.scope, "github": github_app.enabled()}
            if data["github"]:
                data.update(await asyncio.to_thread(
                    github_app.connection_status, repository_access.identity(login.digest), login
                ))
        else:
            if (
                request.headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                raise ValueError("请通过资料面板提交。")
            body = await support.read_json(request, max_length=8192)
            if not body.get("scope"):
                raise ValueError("请重新打开资料。")
            login = await asyncio.to_thread(Login.current, user, cookie, body["scope"])
            data = await asyncio.to_thread(_import, login, body)
        return support.json_response(data, headers=_HEADERS)
    except project_github.PublicReadLimited:
        return support.error_response("GitHub 暂时限制了公开读取次数，请稍后再试。", 429, headers=_HEADERS)
    except project_github.PublicReadUnavailable:
        return support.error_response("暂时无法连接 GitHub 读取公开仓库，请稍后再试。", 503, headers=_HEADERS)
    except (AIServiceError, ValueError, support.ApiError) as exc:
        response = support.service_error(exc, write=True)
        if response is None:
            return support.error_response(
                "读取失败，请核实仓库和文件。", 400, headers=_HEADERS
            )
        response.headers.update(_HEADERS)
        return response
