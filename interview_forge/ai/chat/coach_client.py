"""Server-to-server coach transport. No browser headers, URLs or credentials."""
from __future__ import annotations

import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import TYPE_CHECKING
from uuid import UUID, uuid5

import httpx

from interview_forge.ai.errors import AIServiceError

if TYPE_CHECKING:
    from interview_forge.ai.chat.coach_bindings import CoachRequest

_BASE = "http://127.0.0.1:18084/api/v1/coach/"
# The gateway may spend 90 s generating before a visible delta. IF's 12 s
# browser-facing pings cannot keep this private HTTP read alive.
_STREAM_TIMEOUT = httpx.Timeout(6, connect=2, read=105)


def base_url() -> str:
    # Only the server operator may choose a different loopback port for a local stack.
    port = os.environ.get("IF_COACH_LOOPBACK_PORT")
    if port is None:
        return _BASE
    if not re.fullmatch("[1-9][0-9]{3,4}", port) or not 1024 <= int(port) <= 65535:
        raise unavailable()
    return f"http://127.0.0.1:{port}/api/v1/coach/"


def unavailable() -> AIServiceError:
    return AIServiceError("coach_unavailable", "教练服务暂时不可用，请稍后重试。")


def not_found() -> AIServiceError:
    return AIServiceError("coach_not_found", "会话不存在", status=HTTPStatus.NOT_FOUND)


_DOMAINS = ("IF_COACH_TOKEN", "IF_COACH_LEARNING_KEY", "IF_VOICE_SOURCE_KEY")


def _credential(name: str) -> str:
    value = os.environ.get(name, "")
    if (not 32 <= len(value) <= 4096 or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", value)
            or any(value == os.environ.get(other) for other in _DOMAINS if other != name)):
        raise unavailable()
    return value


def _token() -> str:
    return _credential("IF_COACH_TOKEN")


def learning_key() -> bytes:
    return _credential("IF_COACH_LEARNING_KEY").encode("ascii")


def voice_source_key() -> bytes:
    return _credential("IF_VOICE_SOURCE_KEY").encode("ascii")


def new_sessions_use_coach() -> bool:
    """A local history container carries no authority to generate a reply."""
    backend = os.environ.get("IF_CHAT_BACKEND")
    if backend == "legacy" or (backend is None and "IF_COACH_TOKEN" not in os.environ):
        return False
    require_generation()
    return True


def require_generation() -> None:
    """This site has one chat backend. Configuration loss must fail closed."""
    if os.environ.get("IF_CHAT_BACKEND") != "agenthub":
        raise unavailable()
    _token()


def _client(subject: UUID) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=base_url(), trust_env=False, follow_redirects=False,
        timeout=httpx.Timeout(6, connect=2),
        headers={"Authorization": "Bearer " + _token(), "X-Coach-Subject": str(subject)},
    )


async def ensure_conversation(subject: UUID, conversation_id: UUID) -> UUID:
    """Idempotent even if the first successful PUT response never arrives."""
    try:
        async with _client(subject) as client:
            response = await client.put(f"conversations/{conversation_id}")
        if response.status_code == 404:
            raise not_found()
        if response.status_code not in (200, 201):
            raise unavailable()
        data = response.json()
        if UUID(data["conversation_id"]) != conversation_id:
            raise unavailable()
        thread = UUID(data["thread_id"])
        if not thread.int:
            raise unavailable()
        return thread
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        # The public response must never disclose credentials or upstream payloads.
        raise unavailable() from None


async def revoke(subject: UUID, conversation_id: UUID) -> None:
    try:
        async with _client(subject) as client:
            result = await client.delete(f"conversations/{conversation_id}", timeout=3)
        if result.status_code != 204:
            raise unavailable()
    except httpx.HTTPError:
        raise unavailable() from None


def _uuid(value: object) -> UUID:
    if not isinstance(value, str):
        raise unavailable()
    try:
        parsed = UUID(value)
    except ValueError:
        raise unavailable() from None
    if parsed.int == 0:
        raise unavailable()
    return parsed


def proposal_id(request: CoachRequest) -> UUID:
    if request.thread_id is None or request.run_id is not None:
        raise unavailable()
    return uuid5(request.thread_id, "coach-proposal-v1/" + request.client_token)


def _unique_fields(pairs: list[tuple]) -> dict:
    if len(dict(pairs)) != len(pairs):
        raise unavailable()
    return dict(pairs)


def _intent_tokens(headers: httpx.Headers, side: str) -> int | None:
    raw = headers.get(f"X-Intent-{side}-Tokens", "")
    return int(raw) if re.fullmatch(r"[0-9]{1,18}", raw) else None


async def plan_intent(subject: UUID, text: str) -> tuple[dict, int | None, int | None]:
    """One stateless generation. No conversation, page, material or tool grants."""
    require_generation()
    async with _client(subject) as client:
        async with client.stream(
            "POST", "intent/plan", json={"text": text, "model_consent": True},
            headers={"Accept-Encoding": "identity"}, timeout=httpx.Timeout(15, connect=2),
        ) as response:
            if response.status_code != 200 or response.headers.get("content-encoding", "identity") != "identity":
                raise unavailable()
            raw = bytearray()
            async for chunk in response.aiter_bytes():
                if len(raw) + len(chunk) > 2048:
                    raise unavailable()
                raw.extend(chunk)
            return (
                json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields),
                _intent_tokens(response.headers, "Input"),
                _intent_tokens(response.headers, "Output"),
            )


async def propose(request: CoachRequest, command: str, tool: str, arguments: dict) -> UUID:
    expected = proposal_id(request)
    try:
        async with _client(request.subject) as client:
            response = await client.post(
                f"conversations/{request.conversation_id}/proposals",
                json={"input_text": command, "client_token": request.client_token},
            )
        if response.status_code == 404:
            raise not_found()
        if response.status_code == 409:
            raise AIServiceError("idempotency_conflict", "该请求已用于不同的操作。", status=HTTPStatus.CONFLICT)
        if response.status_code == 422:
            raise AIServiceError("coach_action_unsupported", "请单独发送一条支持的操作指令。",
                                 status=HTTPStatus.UNPROCESSABLE_ENTITY)
        if response.status_code != 200 or len(response.content) > 2048:
            raise unavailable()
        data = json.loads(response.content, object_pairs_hook=_unique_fields)
        if not isinstance(data, dict) or set(data) != {"thread_id", "proposal_id", "tool_name", "arguments"}:
            raise unavailable()
        args = data["arguments"]
        if (data["thread_id"] != str(request.thread_id) or data["proposal_id"] != str(expected)
                or data["tool_name"] != tool or not isinstance(args, dict) or args != arguments
                or any(type(args[k]) is not type(v) for k, v in arguments.items())):
            raise unavailable()
        return expected
    except (httpx.HTTPError, ValueError, TypeError, RecursionError):
        raise unavailable() from None


def _run_path(request: CoachRequest) -> str:
    if request.run_id is None:
        raise unavailable()
    return f"conversations/{request.conversation_id}/runs/{request.run_id}"


async def resolve_turn(request: CoachRequest) -> tuple[UUID, UUID] | None:
    """A missing binding is inconclusive. This endpoint never starts a Run."""
    if not request.thread_id or request.run_id or not re.fullmatch("[a-f0-9]{32}", request.client_token):
        raise unavailable()
    try:
        async with _client(request.subject) as client:
            response = await client.post(
                f"conversations/{request.conversation_id}/turns/resolve",
                json={"client_token": request.client_token},
            )
        if response.status_code == 404:
            return None
        if response.status_code != 200 or len(response.content) > 1024:
            raise unavailable()
        data = json.loads(response.content, object_pairs_hook=_unique_fields)
        if not isinstance(data, dict) or set(data) != {"run_id", "turn_id", "thread_id"}:
            raise unavailable()
        if _uuid(data["thread_id"]) != request.thread_id:
            raise unavailable()
        return _uuid(data["run_id"]), _uuid(data["turn_id"])
    except (httpx.HTTPError, ValueError, TypeError, RecursionError):
        raise unavailable() from None


class TurnRejected(Exception):
    """Validation failed before admission. Only conclusive on the first POST."""


def _stream_id(response: httpx.Response, name: str) -> UUID:
    values = response.headers.get_list(name)
    if len(values) != 1:
        raise unavailable()
    value = _uuid(values[0])
    if values[0] != str(value):
        raise unavailable()
    return value


def stream_version(response: httpx.Response, request: CoachRequest) -> UUID | None:
    """Optional identity on the private authenticated stream, never client input.

    Older Coach servers do not supply this pair. They still need a status
    read before the first delta. Partial, repeated or conflicting headers
    are not a reason to relax validation.
    """
    thread, version = "X-AgentHub-Thread-Id", "X-AgentHub-Agent-Version-Id"
    if thread not in response.headers and version not in response.headers:
        return None
    if _stream_id(response, thread) != request.thread_id:
        raise unavailable()
    value = _stream_id(response, version)
    if request.version_id not in (None, value):
        raise unavailable()
    return value


def _run_fields(pairs: list[tuple]) -> dict:
    # Ambiguous view keys invalidate only the optional decoration. Keep
    # validating the required Run identity independently of this extension.
    result = {}
    for name, value in pairs:
        if name in result:
            value = None
        result[name] = value
    return result


async def run_detail(request: CoachRequest, *, cancel: bool = False) -> dict:
    path = _run_path(request)
    try:
        async with _client(request.subject) as client:
            response = await (client.post(path + "/cancel") if cancel else client.get(path))
        if response.status_code == 404:
            raise not_found()
        if response.status_code not in (200, 202):
            raise unavailable()
        run = response.json(object_pairs_hook=_run_fields)
        if (_uuid(run["id"]) != request.run_id or _uuid(run["thread_id"]) != request.thread_id
                or not isinstance(run["status"], str)):
            raise unavailable()
        for field in ("turn_id", "thread_turn_id"):
            if field in run and _uuid(run[field]) != request.turn_id:
                raise unavailable()
        version = _uuid(run["agent_version_id"])
        if request.version_id and version != request.version_id:
            raise unavailable()
        return run
    except (httpx.HTTPError, ValueError, KeyError, TypeError, RecursionError):
        raise unavailable() from None


@asynccontextmanager
async def turn_stream(request: CoachRequest, message: str, fields: dict):
    """Only an unknown Run may POST. Its stable token survives missing headers."""
    if request.run_id:
        method, path = "GET", _run_path(request) + "/stream?after_sequence=0"
        kwargs = {}
    else:
        method, path = "POST", f"conversations/{request.conversation_id}/turns/stream"
        kwargs = {"json": {"input_text": message, "client_token": request.client_token, **fields}}
    async with _client(request.subject) as client:
        async with client.stream(method, path, headers={"Accept": "text/event-stream", "Accept-Encoding": "identity"},
                                 timeout=_STREAM_TIMEOUT, **kwargs) as response:
            if method == "POST" and response.status_code == 422:
                raise TurnRejected()
            if response.status_code != 200:
                raise unavailable()
            run_id, turn_id = request.run_id, request.turn_id
            if not run_id:
                run_id = _stream_id(response, "X-AgentHub-Run-Id")
                turn_id = _stream_id(response, "X-AgentHub-Turn-Id")
            else:
                # Resume is normally headerless. If the upstream supplies
                # identity, never silently ignore a partial or conflicting pair.
                has_ids = "X-AgentHub-Run-Id" in response.headers or "X-AgentHub-Turn-Id" in response.headers
                if has_ids and (_stream_id(response, "X-AgentHub-Run-Id") != run_id
                                or _stream_id(response, "X-AgentHub-Turn-Id") != turn_id):
                    raise unavailable()
                stream_version(response, request)
            yield run_id, turn_id, response


async def _sse_lines(response: httpx.Response) -> AsyncIterator[str]:
    # Frame bytes before decoding. HTTPX aiter_lines uses str.splitlines,
    # which also splits valid JSON strings at U+0085, U+2028 and U+2029.
    pending = bytearray()
    async for chunk in response.aiter_bytes():
        for part in chunk.splitlines(keepends=True):
            pending.extend(part)
            if part.endswith((b"\r", b"\n")):
                # A CRLF split across reads adds an empty line, ignored by events().
                line = pending.decode("utf-8").rstrip("\r\n")
                pending.clear()
                yield line
    if pending:
        yield pending.decode("utf-8")


async def events(response: httpx.Response, run_id: UUID, version: UUID) -> AsyncIterator[dict]:
    """AgentHub emits one JSON data line per event. Sequence gaps are legal on replay."""
    if response.headers.get("content-type", "").split(";")[0].strip() != "text/event-stream":
        raise unavailable()
    sequence, name = 0, ""
    async for line in _sse_lines(response):
        if not line or line.startswith(":"):
            continue
        if line.startswith("event:"):
            name = line[6:].strip()
        elif line.startswith("data:"):
            event = json.loads(line[5:], object_pairs_hook=_unique_fields)
            if (not name or event["type"] != name or _uuid(event["run_id"]) != run_id
                    or _uuid(event["agent_version_id"]) != version or not isinstance(event["payload"], dict)
                    or type(event["sequence"]) is not int or event["sequence"] <= sequence):
                raise unavailable()
            sequence, name = event["sequence"], ""
            yield event
