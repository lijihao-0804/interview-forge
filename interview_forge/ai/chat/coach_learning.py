"""Issue a short-lived server assertion only for an explicitly requested personal read."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from http import HTTPStatus
from pathlib import Path

from interview_forge.ai.chat import coach_access, coach_client
from interview_forge.ai.chat.coach_bindings import CoachRequest
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.relevance import referenced_problem_ids
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.tools.builtins.review import GetReviewQueueArgs, get_review_queue
from interview_forge.ai.tools.contracts import ToolExecutionContext
from interview_forge.core.problem_catalog import PROBLEM_BY_ID
from interview_forge.services import study
from interview_forge.services.auth import connect_auth, user_db_path

_QUEUE = re.compile(r"复习队列|(?:逾期|到期)队列|到期.{0,8}(?:复习|题)|(?:逾期|待复习).{0,8}(?:题|哪些|多少)|"
                    r"(?:今天|今日|我).{0,8}复习(?:什么|哪些|哪几|几道|多少)|(?:哪些|多少).{0,8}(?:到期|逾期)")
_PROGRESS = re.compile(r"我的?.{0,18}(?:进度|提交(?:次数|了?几|了?多少|记录)|通过了?几|掌握情况|刷了几|做了几)|"
                       r"(?:本题|这道题|这题|第?\s*\d+\s*题).{0,8}(?:提交次数|进度|掌握情况)|复盘")
_EXCLUDE = re.compile(r"不要.{0,8}(?:查|用|读|复盘)|无需.{0,8}(?:查|用|读)|别人|其他(?:人|用户)|"
                      r"他人|同学的|用户(?:名|编号|ID)|(?:user|subject)[_-]?id\s*[:=]|"
                      r"(?:修改|删除|取消|确认|标记|同步|写入|设置|重置)", re.I)


@dataclass(frozen=True)
class LearningRead:
    problem_id: int | None
    queue: bool


@dataclass(frozen=True)
class Projection:
    grant_id: str
    facts: dict = field(repr=False)


def intent(message: str, page: PageContext | None) -> LearningRead | None:
    # Page content, model output, snapshots and mode selection cannot request a read.
    if _EXCLUDE.search(message):
        return None
    queue = bool(_QUEUE.search(message))
    progress = bool(_PROGRESS.search(message))
    if not (progress or queue):
        return None
    ids = set(referenced_problem_ids(message))
    if len(ids) > 1 and progress:
        raise AIServiceError("learning_target", "请一次只查询一道题的进度。", status=HTTPStatus.BAD_REQUEST)
    pid = next(iter(ids), None) if progress else None
    if progress and pid is None and page and page.page_type == "problem":
        pid = page.problem_id
    if not pid and not queue:
        if "复盘" in message and not re.search(r"我的|学习记录|刷题记录", message):
            return None
        raise AIServiceError("learning_target", "请提供要查询的题号，或明确询问到期复习队列。",
                             status=HTTPStatus.BAD_REQUEST)
    if pid and pid not in PROBLEM_BY_ID:
        raise AIServiceError("learning_unknown_problem", "暂时查不到该题的进度，请核对公开题号。",
                             status=HTTPStatus.NOT_FOUND)
    return LearningRead(pid, queue)


def _number(value, minimum=0) -> int:
    if type(value) is not int or not minimum <= value <= 100_000_000:
        raise ValueError("invalid count")
    return value


def project(owner_id: int, db_path: Path, read: LearningRead) -> Projection:
    with closing(connect_auth()) as db:
        owner = db.execute(
            """SELECT u.username,g.grant_id FROM users u JOIN coach_learning_grants g ON u.id=g.user_id
               WHERE u.id=? AND u.is_active=1""", (owner_id,),
        ).fetchone()
    if not owner or user_db_path(owner["username"]).resolve() != db_path.resolve():
        raise coach_access.denied()
    facts = {}
    try:
        if read.problem_id:
            raw = study.problem_progress(read.problem_id, db_path)
            if raw["problem_id"] != read.problem_id:
                raise ValueError("wrong problem")
            counts = {key: _number(raw[key]) for key in ("rounds", "submits", "ac_submits")}
            if counts["ac_submits"] > counts["submits"]:
                raise ValueError("invalid submission counts")
            facts["progress"] = {"problem_id": _number(read.problem_id, 1), **counts}
        if read.queue:
            context = ToolExecutionContext(db_path, "", "", 0, "")
            queue = get_review_queue(context, GetReviewQueueArgs(limit=5)).data
            overdue, today = _number(queue["overdue"]), _number(queue["due_today"])
            day = date.fromisoformat(queue["date"]).isoformat()
            ids = list(dict.fromkeys(_number(item["problem_id"], 1) for item in queue["items"]))[:5]
            if len(ids) > overdue + today:
                raise ValueError("invalid review counts")
            facts["queue"] = {"date": day, "overdue": overdue, "due_today": today, "problem_ids": ids}
        if not facts:
            raise ValueError("missing facts")
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error):
        raise AIServiceError("learning_unavailable", "暂时无法核实学习记录，请稍后再试。") from None
    return Projection(owner["grant_id"], facts)


def _json(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def reserve(owner_id: int, sid: str, request: CoachRequest, projection: Projection) -> None:
    """Bind before disclosure. Only a fingerprint survives, never the underlying facts."""
    digest = hashlib.sha256(_json(projection.facts)).hexdigest()
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, db)
        if not db.execute(
            """SELECT 1 FROM coach_learning_grants g JOIN coach_conversations c ON c.user_id=g.user_id
               JOIN coach_requests r ON r.session_id=c.session_id
               WHERE g.user_id=? AND g.grant_id=? AND c.session_id=? AND c.conversation_id=? AND r.client_token=?""",
            (owner_id, projection.grant_id, sid, str(request.conversation_id), request.client_token),
        ).fetchone():
            raise coach_access.denied()
        db.execute("""INSERT INTO coach_learning_sessions(session_id,subject,conversation_id,grant_id)
                      VALUES(?,?,?,?) ON CONFLICT(session_id) DO NOTHING""",
                   (sid, str(request.subject), str(request.conversation_id), projection.grant_id))
        db.execute("""INSERT INTO coach_learning_receipts(client_token,facts_hash)
                      VALUES(?,?) ON CONFLICT(client_token) DO NOTHING""", (request.client_token, digest))
        if not db.execute("SELECT 1 FROM coach_learning_receipts WHERE client_token=? AND facts_hash=?",
                          (request.client_token, digest)).fetchone():
            raise AIServiceError("idempotency_conflict", "原请求的学习记录已变化，不能替换原请求。",
                                 status=HTTPStatus.CONFLICT)


def signed(request: CoachRequest, projection: Projection) -> dict:
    coach_access.check_binding(request)
    now = int(time.time())
    envelope = {"subject_id": str(request.subject), "conversation_id": str(request.conversation_id),
                "client_token": request.client_token, "issued_at": now, "expires_at": now + 60,
                "facts": projection.facts}
    envelope["signature"] = hmac.new(coach_client._token().encode(), b"coach-learning-v1\n" + _json(envelope),
                                     hashlib.sha256).hexdigest()
    return envelope
