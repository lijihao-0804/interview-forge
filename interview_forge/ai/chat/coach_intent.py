"""Explicit, single-use planning previews. Never execute an action from a model output."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import unicodedata
from contextlib import closing
from uuid import UUID

from interview_forge.ai.chat import (
    coach_access,
    coach_client,
    coach_context,
    project_context,
    voice_practice,
)
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.quota import _today_iso
from interview_forge.services.auth import connect_auth
from interview_forge.services.github_prepare import reserved_request

LIMIT = 5
_ACTIONS = ("interview", "materials", "voice", "practice", "review", "chat", "clarify")
_MATERIAL = re.compile(
    r"[\r\n<>@/\\{}\x60]|(?:github|仓库|repo|仓名|项目名(?:称)?)\s*(?:[:=]|叫|为|是|\s+[a-z0-9_.-])"
    r"|(?:仓库|项目)\s+(?!面试|深挖|材料|经历|经验|复盘|方向|中|的|用|做|准备|练习|模拟)\w+"
    r"|(?:项目|材料|简历|代码|文件|经历|摘要|姓名|单位|公司|地址|学校)\s*[:=]|(?:我叫|就职于|任职于)"
    r"|(?:\bS\d+|来源\s*\d+)\s*[:：\]】]|(?:\w+\.)+(?:com|cn|org|net|dev|io|pdf|py|js|java)(?![a-z0-9])"
    r"|[a-z0-9_-]{32,}|(?:token|secret|password|密码|口令|密钥)\s*[:=]",
    re.I,
)


def _names_repository(value):
    # Describing a source type or a position is not a request to read a named repository.
    probe = re.sub(
        r"(?<![a-z0-9_.-])(?:github|pdf)(?![a-z0-9_.-])", "", value, flags=re.I
    )
    if re.search(r"(?:仓库|项目)\s*[a-z0-9_.-]+", probe, re.I):
        return True
    if not re.search(r"读|仓库|打开|查阅|扫描|查看|核验|分析一下", probe):
        probe = re.sub(
            r"[a-z][a-z0-9+#.]{0,24}\s*(?=前端|后端|全栈|开发|工程师|测试|架构师|岗位)",
            "",
            probe,
            flags=re.I,
        )
    return reserved_request(probe)


def enabled() -> bool:
    return (
        os.getenv("IF_COACH_INTENT_ENABLED") == "1"
        and os.getenv("IF_CHAT_BACKEND") == "agenthub"
    )


def _invalid():
    return AIServiceError(
        "intent_input",
        "请仅输入一句练习目标，去掉链接、仓库名、个人资料和代码。",
        status=422,
    )


def _fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise _invalid()
    return dict(pairs)


def parse(raw: bytes) -> str:
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_fields)
        if (
            type(obj) is not dict
            or set(obj) != {"text", "model_consent"}
            or obj["model_consent"] is not True
            or type(obj["text"]) is not str
        ):
            raise _invalid()
        text = obj["text"]
        if not 1 <= len(text) <= 240 or text != text.strip():
            raise _invalid()
        voice_practice._plain(text, limit=240)
        if (
            coach_context.contains_private_text(text)
            or (project_context.narration_enabled() and project_context.reserved_narration(text))
            or any(_MATERIAL.search(v) for v in coach_context.scan_variants(text))
            or _names_repository(unicodedata.normalize("NFKC", text))
        ):
            raise _invalid()
        return text
    except (ValueError, TypeError, RecursionError):
        raise _invalid() from None


def validate(plan, text):
    if type(plan) is not dict or set(plan) != {"action", "role", "style", "source"}:
        raise coach_client.unavailable()
    action, role, style, source = (
        plan[k] for k in ("action", "role", "style", "source")
    )
    if (
        action not in _ACTIONS
        or source is not None
        and (action != "materials" or source not in ("pdf", "github", "library"))
        or style is not None
        and (action != "interview" or style not in voice_practice.STYLES)
        or role is not None
        and (
            action != "interview"
            or type(role) is not str
            or role not in text
            or voice_practice._plain(role, role=True) != role
            or _MATERIAL.search(unicodedata.normalize("NFKC", role))
        )
    ):
        raise coach_client.unavailable()
    return plan


def _binding(gate, login, sid):
    if not enabled():
        raise coach_client.not_found()
    login.check(gate)
    coach_access.check_session(login.owner, sid, gate)
    row = gate.execute(
        """SELECT subject,conversation_id FROM coach_conversations JOIN coach_subjects USING(user_id)
           WHERE user_id=? AND session_id=?""",
        (login.owner, sid),
    ).fetchone()
    if not row:
        raise coach_client.not_found()
    return UUID(row[0]), UUID(row[1])


def _remaining(gate, owner, day):
    used = gate.execute(
        "SELECT count(*) FROM coach_intent_attempts WHERE user_id=? AND day_key=?",
        (owner, day),
    ).fetchone()[0]
    return max(0, LIMIT - used)


def _ticket(login, sid, binding, day, nonce):
    payload = f"intent-v1/{sid}/{binding[0]}/{binding[1]}/{day}/{nonce}"
    return (
        nonce
        + "."
        + hmac.digest(login.scope.encode(), payload.encode(), "sha256").hex()
    )


def allowance(login, sid):
    coach_client.require_generation()
    with closing(connect_auth()) as gate:
        binding = _binding(gate, login, sid)
        day = _today_iso()
        remaining = _remaining(gate, login.owner, day)
        nonce = f"{int(time.time())}.{secrets.token_hex(16)}"
        return {
            "limit": LIMIT,
            "remaining": remaining,
            "request_id": _ticket(login, sid, binding, day, nonce)
            if remaining
            else None,
        }


def reserve(login, sid, ticket):
    # The preview is bound to a single login, session, owner, mapping and quota day.
    coach_client.require_generation()
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        binding = _binding(gate, login, sid)
        day = _today_iso()
        if (
            not re.fullmatch(r"[0-9]{10}\.[a-f0-9]{32}\.[a-f0-9]{64}", ticket)
            or not 0 <= int(time.time()) - int(ticket[:10]) < 180
            or not hmac.compare_digest(
                ticket, _ticket(login, sid, binding, day, ticket.rsplit(".", 1)[0])
            )
        ):
            raise AIServiceError(
                "intent_expired", "规划确认已失效，请重新查看额度。", status=403
            )
        key = (login.owner, day, hashlib.sha256(ticket.encode()).hexdigest())
        left = _remaining(gate, login.owner, day)
        if not left:
            raise AIServiceError(
                "intent_limit", "今天的规划次数已用完，可直接选择练习方式。", status=429
            )
        if not gate.execute(
            """INSERT INTO coach_intent_attempts(user_id,day_key,request_hash,status)
               VALUES(?,?,?,'reserved') ON CONFLICT DO NOTHING""",
            key,
        ).rowcount:
            raise AIServiceError(
                "intent_duplicate", "已接收本次规划，不会重复发起。", status=409
            )
        return key, binding, left - 1


def settle(login, sid, key, binding, usage):
    denied = None
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        try:
            if _binding(gate, login, sid) != binding:
                raise coach_client.not_found()
        except AIServiceError as exc:
            denied = exc
        status = "discarded" if denied else ("received" if usage else "unknown")
        if not gate.execute(
            """UPDATE coach_intent_attempts SET status=?,input_tokens=?,output_tokens=?
               WHERE user_id=? AND day_key=? AND request_hash=? AND status='reserved'""",
            (status, *(usage or (None, None)), *key),
        ).rowcount:
            raise coach_client.not_found()
    if denied:
        raise denied


async def preview(login, sid, ticket, text):
    key, binding, left = await asyncio.to_thread(reserve, login, sid, ticket)
    usage = None
    try:
        answer, tokens_in, tokens_out = await asyncio.wait_for(
            coach_client.plan_intent(binding[0], text), 18
        )
        plan = validate(answer, text)
        usage = (tokens_in, tokens_out)
    except Exception:
        raise AIServiceError(
            "intent_unknown", "未获得有效建议，本次已计次，不会自动重试。", status=503
        ) from None
    finally:
        await asyncio.to_thread(settle, login, sid, key, binding, usage)
    return {"plan": plan, "remaining": left}
