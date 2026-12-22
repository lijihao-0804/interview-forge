"""Issue a short-lived server assertion only for an explicitly requested personal read."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date
from http import HTTPStatus
from pathlib import Path

from interview_forge.ai.chat import coach_access, coach_client, coach_profile, coach_revocations
from interview_forge.ai.chat.coach_bindings import CoachRequest
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.tools.builtins.review import GetReviewQueueArgs, get_review_queue
from interview_forge.ai.tools.contracts import ToolExecutionContext
from interview_forge.core.problem_catalog import PROBLEM_BY_ID
from interview_forge.services import study
from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path

# Authorization and intent are separate. Only consume an entire, single-line
# question. The topic detector below only prevents fallback to legacy tools.
_PERSONAL_TOPIC = re.compile(r"学习画像|进度|提交次数|提交记录|通过了?几|掌握情况|复习队列|到期|逾期|"
                             r"待复习|个人数据|学习记录|练习记录|刷题记录|学情|练习轮数")
_PREFIX = (r"(?:请问|请|麻烦)?(?:你)?(?P<verb>(?:帮我|给我|为我|帮忙|我想)?"
           r"(?:查询|查一下|查下|查|查看|看看|列出|显示|复盘|回顾|告诉我|说说)(?:一下)?)?"
           r"(?P<owner>我的?|本人的?)?")
_END = r"(?:如何|怎么样|怎样|是什么|是多少|有多少|多少|有哪些|有哪些题|有几道题|有哪些题目)?(?:呢|吗)?[。?!.]*"
_QUEUE_NAME = r"(?:今天|今日|当前)?(?:到期复习|逾期复习|复习|到期|逾期|待复习)队列"
_QUEUE_QUERY = re.compile(_PREFIX + _QUEUE_NAME + _END)
_QUEUE_TODAY = re.compile(
    r"(?:请问|请|告诉我)?(?:我(?:今天|今日)?|(?:今天|今日)我?)(?:该|应该|需要|要)?复习"
    r"(?:什么|哪些题?|哪几道题|几道题|多少道?题)(?:呢|吗)?[。?!.]*|"
    r"(?:请问|请)?(?:我|今天|今日)(?:有)?(?:多少|哪些|几道)题(?:到期|逾期|待复习)[。?!.]*"
)
_PROGRESS_QUERY = re.compile(
    _PREFIX + r"(?:在)?(?P<target>本题|这道题|这题|当前题目?|"
    r"(?:第|#|题号|题目?|力扣|leetcode|lc|problem|exercise|\d)[a-z0-9#.+−\-:第题号道零〇一二三四五六七八九十百千万两和与、]{0,36})?"
    r"(?:的)?(?:学习|刷题|练习)?(?:进度|提交次数|提交记录|掌握情况|练习轮数|"
    r"(?:提交|通过|刷|做|练习)了?(?:几|多少)(?:次|轮)|(?:学习|练习|刷题|错题)(?:记录|情况))"
    r"(?P<queue>(?:和|与|以及)(?:我的)?" + _QUEUE_NAME + r")?" + _END, re.I,
)
_PROBLEM = re.compile(r"第\d{1,9}道?题|(?:题号|题目?|力扣|leetcode|lc|problem|exercise)[:#]?\d{1,9}|"
                      r"#\d{1,9}题?|\d{1,9}号?题", re.I)


@dataclass(frozen=True)
class LearningRead:
    problem_id: int | None
    queue: bool
    profile: tuple[int, int] | None = None


@dataclass(frozen=True)
class Projection:
    grant_id: str
    facts: dict = field(repr=False)
    revision: str | None = field(default=None, repr=False)


def public_only(message: str) -> bool:
    """Keep discussions and examples of private queries away from legacy personal tools."""
    return bool(_PERSONAL_TOPIC.search(message) or re.search(
        r"(?:[“‘「『\x22\x27\u0060>\n\r]|不要|拒绝|不涉及|请勿|只解释|什么是|这段代码).*(?:复盘|复习|提交)"
        r"|(?:复盘|复习).*(?:解法|代码|复杂度|个人数据)", message, re.S,
    ))


def intent(message: str, page: PageContext | None) -> LearningRead | None:
    # Never concatenate lines or strip Markdown/quotation syntax to obtain a command.
    if len(message.splitlines()) != 1 or len(message) > 160:
        return None
    if requested := coach_profile.query(message):
        return LearningRead(None, False, requested)
    text = re.sub(r"[ \t]+", "", unicodedata.normalize("NFKC", message))
    if _QUEUE_TODAY.fullmatch(text):
        return LearningRead(None, True)
    queue = _QUEUE_QUERY.fullmatch(text)
    if queue and (queue["verb"] or queue["owner"]):
        return LearningRead(None, True)
    progress = _PROGRESS_QUERY.fullmatch(text)
    if not progress or not (progress["verb"] or progress["owner"]):
        return None
    target = progress["target"]
    if not target or target in {"本题", "这道题", "这题", "当前题", "当前题目"}:
        pid = page.problem_id if page and page.page_type == "problem" else None
        if not pid:
            raise AIServiceError("learning_target", "请提供要查询的题号，或明确询问到期复习队列。",
                                 status=HTTPStatus.BAD_REQUEST)
    else:
        if not _PROBLEM.fullmatch(target) or not (pid := int(re.search(r"\d+", target)[0])):
            raise AIServiceError("learning_target", "请用一个有效数字题号查询进度，例如第 1 题。",
                                 status=HTTPStatus.BAD_REQUEST)
    if pid not in PROBLEM_BY_ID:
        raise AIServiceError("learning_unknown_problem", "暂时查不到该题的进度，请核对公开题号。",
                             status=HTTPStatus.NOT_FOUND)
    return LearningRead(pid, bool(progress["queue"]))


def _number(value, minimum=0) -> int:
    if type(value) is not int or not minimum <= value <= 100_000_000:
        raise ValueError("invalid count")
    return value


def project(owner_id: int, db_path: Path, read: LearningRead) -> Projection:
    with closing(connect_auth()) as db:
        owner = db.execute(
            """SELECT u.username,g.grant_id,p.revision FROM users u JOIN coach_learning_grants g ON u.id=g.user_id
               LEFT JOIN coach_profile_access p ON p.grant_id=g.grant_id
               WHERE u.id=? AND u.is_active=1""", (owner_id,),
        ).fetchone()
    if (not owner or checked_path(owner_id, owner["username"]).resolve() != db_path.resolve()
            or coach_revocations.blocked(db_path, owner["grant_id"], owner["revision"])):
        raise coach_access.denied()
    facts = {}
    try:
        if read.profile:
            if read.problem_id or read.queue:
                raise ValueError("profile must be requested separately")
            data = coach_profile.snapshot(owner_id, db_path, *read.profile)
            return Projection(owner["grant_id"], {"profile": data["profile"]}, data["revision"])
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
        if "profile" in projection.facts:
            coach_profile.bind(db, projection.grant_id, projection.revision, sid)
        db.execute("""INSERT INTO coach_learning_receipts(client_token,facts_hash)
                      VALUES(?,?) ON CONFLICT(client_token) DO NOTHING""", (request.client_token, digest))
        if not db.execute("SELECT 1 FROM coach_learning_receipts WHERE client_token=? AND facts_hash=?",
                          (request.client_token, digest)).fetchone():
            raise AIServiceError("idempotency_conflict", "原请求的学习记录已变化，不能替换原请求。",
                                 status=HTTPStatus.CONFLICT)


def proof(request: CoachRequest, projection: Projection) -> tuple[str, bool]:
    digest = hashlib.sha256(_json(projection.facts)).hexdigest()
    return (coach_access.proof(str(request.subject), str(request.conversation_id), projection.grant_id,
                               request.client_token, digest), "profile" in projection.facts)


def signed(request: CoachRequest, projection: Projection) -> dict:
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        verify_projection(gate, request, projection)
        return _issue(request, projection)


def verify_projection(gate, request: CoachRequest, projection: Projection) -> None:
    coach_access.check_binding(request, gate)
    receipt = gate.execute(
        """SELECT r.client_token,h.facts_hash,u.id,u.username FROM coach_requests r
           JOIN coach_learning_receipts h ON h.client_token=r.client_token
           JOIN coach_learning_sessions l ON l.session_id=r.session_id
           JOIN coach_conversations c ON c.session_id=r.session_id
           JOIN users u ON c.user_id=u.id AND u.is_active=1
           WHERE r.client_token=? AND l.grant_id=? AND l.conversation_id=? AND l.subject=?
           AND l.revoked_at IS NULL""",
        (request.client_token,projection.grant_id,str(request.conversation_id),str(request.subject)),
    ).fetchone()
    if not receipt or receipt["facts_hash"] != hashlib.sha256(_json(projection.facts)).hexdigest():
        raise coach_access.denied()
    checked_path(receipt["id"], receipt["username"], gate=gate)
    if "profile" in projection.facts:
        coach_profile.check_revision(gate, projection.grant_id, projection.revision)


def _issue(request: CoachRequest, projection: Projection) -> dict:
    now = int(time.time())
    envelope = {"subject_id": str(request.subject), "conversation_id": str(request.conversation_id),
                "client_token": request.client_token, "issued_at": now, "expires_at": now + 60,
                "facts": projection.facts}
    envelope["signature"] = hmac.new(coach_client._token().encode(), b"coach-learning-v1\n" + _json(envelope),
                                     hashlib.sha256).hexdigest()
    return envelope
