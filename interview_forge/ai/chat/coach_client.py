"""Server-to-server coach transport. No browser headers, URLs or credentials."""
from __future__ import annotations

import os
import re
from http import HTTPStatus
from uuid import UUID

import httpx

from interview_forge.ai.errors import AIServiceError

_BASE = "http://127.0.0.1:18084/api/v1/coach/"


def unavailable() -> AIServiceError:
    return AIServiceError("coach_unavailable", "教练服务暂时不可用，请稍后重试。")


def not_found() -> AIServiceError:
    return AIServiceError("coach_not_found", "会话不存在", status=HTTPStatus.NOT_FOUND)


def _token() -> str:
    value = os.environ.get("IF_COACH_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{32,512}", value):
        raise unavailable()
    return value


def new_sessions_use_coach() -> bool:
    backend = os.environ.get("IF_CHAT_BACKEND", "legacy")
    if backend == "legacy":
        return False
    if backend != "agenthub":
        raise unavailable()
    _token()
    return True


def _client(subject: UUID) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=_BASE, trust_env=False, follow_redirects=False,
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
