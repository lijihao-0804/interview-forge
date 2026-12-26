"""Same-origin access to the signed-in user's original files."""

from __future__ import annotations

import asyncio
import json
import re
from contextlib import suppress
from threading import Event
from urllib.parse import quote, unquote

from fastapi import APIRouter, Request
from fastapi.responses import Response
from starlette.requests import ClientDisconnect

from interview_forge.ai.errors import AIServiceError
from interview_forge.api import support
from interview_forge.services import material_space as space

router = APIRouter()
_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
_UPLOAD = {"x-space-name", "x-space-scope", "x-space-consent", "x-space-id", "x-space-revision"}
_SIZE = "请求大小不正确。"


def _filename(value):
    # Exactly one decode of the encodeURIComponent header. Never interpret '+' as a space.
    if not value or len(value) > 3 * 255 or not re.fullmatch(r"(?:[A-Za-z0-9_.!~*'()-]|%[a-fA-F0-9]{2})+", value):
        raise ValueError("请检查文件名。")
    try:
        return unquote(value, encoding="utf-8", errors="strict")
    except UnicodeDecodeError:
        raise ValueError("请检查文件名。") from None


async def _read(request, maximum):
    headers = request.headers
    value = headers.get("content-length", "")
    if (len(headers.getlist("content-length")) != 1 or not re.fullmatch(r"[0-9]{1,18}", value)
            or "transfer-encoding" in headers or "content-encoding" in headers or not int(value)):
        raise ValueError(_SIZE)
    size = int(value)
    if size > maximum:
        raise support.ApiError("上传内容超过大小限制。", 413)
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > maximum:
            raise support.ApiError("上传内容超过大小限制。", 413)
        if len(raw) + len(chunk) > size:
            raise ValueError(_SIZE)
        raw.extend(chunk)
    if len(raw) != size:
        raise ValueError(_SIZE)
    return raw


async def _run(request, operation, *args):
    # Cancelling the await does not stop a worker thread waiting for the SQLite write lock.
    cancelled = Event()

    async def watch_disconnect():
        if (await request.receive())["type"] == "http.disconnect":
            cancelled.set()

    watcher = asyncio.create_task(watch_disconnect())
    try:
        return await asyncio.to_thread(operation, *args, cancelled=cancelled)
    finally:
        cancelled.set()
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("重复的资料操作字段。")
    return fields


async def _post(request, user, cookie):
    headers = request.headers
    if len(headers.getlist("content-type")) != 1:
        raise ValueError("请核对提交格式。")
    media = headers["content-type"].split(";", 1)[0].strip().lower()
    custom = {h for h in headers if h.startswith("x-space-")}
    if media == "application/octet-stream":
        if custom - _UPLOAD or any(len(headers.getlist(h)) != 1 for h in custom):
            raise ValueError("请核对原件信息。")
        pair = {k: headers["x-space-" + k] for k in ("id", "revision") if "x-space-" + k in headers}
        permit = await asyncio.to_thread(
            space.prepare_upload, user, cookie, headers.get("x-space-scope"),
            _filename(headers.get("x-space-name")), headers.get("x-space-consent"), pair,
        )
        payload = await _read(request, space.MAX_UPLOAD_BYTES)
        return await _run(request, space.upload, permit, payload)
    if media != "application/json" or custom:
        raise support.ApiError("请使用资料空间提交原件或操作。", 415)
    raw = await _read(request, 4096)
    try:
        body = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError):
        raise ValueError("请核对资料操作。") from None
    if not isinstance(body, dict):
        raise support.ApiError("请核对资料操作。")
    return await _run(request, space.manage, user, cookie, body)


@router.get("/api/chat/space")
@router.post("/api/chat/space")
async def material_space(request: Request):
    user, denied = await support.async_require_user(request)
    if denied is not None:
        denied.headers.update(_HEADERS)
        return denied
    if not support.exact_origin(request) or request.scope.get("query_string"):
        return support.error_response("请在本站使用资料空间。", 403, headers=_HEADERS)
    try:
        cookie = request.state.session_token
        if request.method == "GET":
            data = await asyncio.to_thread(space.manage, user, cookie)
        else:
            data = await _post(request, user, cookie)
        if isinstance(data, space.Download):
            disposition = "attachment; filename*=UTF-8''" + quote(data.name, safe="")
            return Response(data.payload, media_type="application/octet-stream",
                            headers={**_HEADERS, "Content-Disposition": disposition})
        return support.json_response(data, headers=_HEADERS)
    except ClientDisconnect:
        return support.error_response("本次资料操作已取消。", 400, headers=_HEADERS)
    except (AIServiceError, support.ApiError, ValueError) as exc:
        response = support.service_error(exc, write=request.method == "POST")
        response.headers.update(_HEADERS)
        return response
