"""Local, same-origin voice control and one-turn audio transport."""
from __future__ import annotations

import asyncio
import re
from contextlib import suppress

from anyio import CancelScope, fail_after
from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect

from interview_forge.ai.chat import coach_access, coach_voice, voice_relay
from interview_forge.api import support

router = APIRouter()
_HEADERS = {"Cache-Control": "private, no-store"}


def _local(connection) -> bool:
    # WS does not pass through the HTTP authorization or CSRF middleware.
    if connection.scope["query_string"] or len(connection.headers.getlist("host")) != 1:
        return False
    host = connection.headers["host"]
    if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[1-9][0-9]{0,4})?", host):
        return False
    scheme = "https" if connection.scope["scheme"] in ("https", "wss") else "http"
    origin = connection.headers.getlist("origin")
    if connection.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return False
    return origin == [f"{scheme}://{host}"] or (not origin and connection.scope.get("method") == "GET")


@router.get("/api/chat/voice")
@router.post("/api/chat/voice")
async def access(request: Request):
    if not _local(request):
        return support.error_response("仅允许本站本机访问", 403, headers=_HEADERS)
    user, denied = await support.async_require_user(request)
    if denied is not None:
        return denied
    try:
        body = None
        if request.method == "POST":
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                raise coach_voice.Denied()
            body = await support.read_json(request, max_length=256)
        result = await asyncio.to_thread(coach_voice.manage, int(user["id"]), request.state.session_token, body)
        if result.get("closed"):
            await coach_access.retry_revocations(int(user["id"]))
        return support.json_response(result, headers=_HEADERS)
    except support.ApiError:
        return support.error_response("语音请求无效", 400, headers=_HEADERS)
    except coach_voice.Busy:
        return support.error_response("已有语音会话，请先结束或撤销。", 409, headers=_HEADERS)
    except coach_voice.Denied:
        return support.error_response("语音授权已失效", 403, headers=_HEADERS)


async def _consume(owner, cookie, ticket):
    # On handshake cancellation a worker may already have consumed the one-shot ticket.
    task = asyncio.create_task(asyncio.to_thread(coach_voice.consume, owner, cookie, ticket))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        def release(completed):
            if not completed.cancelled() and completed.exception() is None:
                asyncio.create_task(asyncio.to_thread(completed.result().release))
        task.add_done_callback(release)
        raise


@router.websocket("/api/chat/voice/stream")
async def stream(ws: WebSocket):
    if not _local(ws) or not coach_voice.enabled() or ws.scope.get("subprotocols"):
        await ws.close(code=1008)
        return
    user = await support.async_current_user(ws)
    if not user:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        first = await asyncio.wait_for(ws.receive(), timeout=5)
        if first["type"] == "websocket.disconnect":
            return
        msg = voice_relay.packet(first.get("text"))
        if set(msg) != {"type", "ticket"} or msg["type"] != "start":
            raise coach_voice.Denied()
        turn = await _consume(int(user["id"]), ws.state.session_token, msg["ticket"])
        try:
            with fail_after(135):
                result = await voice_relay.relay(ws, turn)
            # An upstream close handshake may outlast the consent or login
            # checked by the relay. Keep the turn reserved until delivery.
            if result["type"] == "done":
                await asyncio.to_thread(turn.check)
            await ws.send_json(result)
        finally:
            with CancelScope(shield=True):
                await asyncio.shield(asyncio.to_thread(turn.release))
        with suppress(WebSocketDisconnect, RuntimeError, OSError):
            await ws.close()
        return
    except WebSocketDisconnect:
        return
    except coach_voice.Denied:
        result = {"type": "error", "code": "revoked"}
    except Exception:  # noqa: BLE001 - the WS edge must redact every upstream failure.
        # Do not log identifiers, raw frames or upstream errors.
        result = {"type": "error", "code": "unavailable"}
    with suppress(WebSocketDisconnect, RuntimeError, OSError):
        await ws.send_json(result)
        await ws.close()
