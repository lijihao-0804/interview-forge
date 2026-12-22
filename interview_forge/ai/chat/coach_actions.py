"""Coach v1: only a learner's exact command may request a local confirmation."""
from __future__ import annotations

import asyncio
import hashlib
import re
from contextlib import closing, contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from uuid import UUID, uuid4

from interview_forge.ai.actions.service import UNKNOWN_MESSAGE, ActionService
from interview_forge.ai.actions.store import ActionRequestError, ActionRequestStore
from interview_forge.ai.chat import coach_access, coach_client
from interview_forge.ai.chat.coach_bindings import CoachRequest, prepare_request
from interview_forge.ai.chat.request_ledger import RequestAttempt
from interview_forge.ai.errors import AIServiceError
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import connect_auth, user_db_path

_MARKS = {"已掌握": "mastered", "复习中": "reviewing", "薄弱": "weak", "清除标记": "clear"}
_NUMBER = r"([1-9][0-9]{0,7}|100000000)"
# Negative routing guard only. It cannot authorize a command.
_WRITE = re.compile(r"加入明日学习计划|第.{1,16}题标记为|清除第.{1,16}题的?标记|每日学习目标设置为|"
                    r"同步\s*(?:leetcode|力扣)", re.I)
_DOMAIN = "proposal-v1/"


def candidate(message: str) -> bool:
    return bool(_WRITE.search(message)) and not message.startswith(("如何", "为什么", "什么是", "怎样", "怎么"))


def available(owner: int, sid: str) -> bool:
    with closing(connect_auth()) as gate:
        coach_access.check_session(owner, sid, gate)
        return not gate.execute("SELECT 1 FROM coach_legacy_sessions WHERE session_id=?", (sid,)).fetchone()


def unsupported() -> AIServiceError:
    return AIServiceError("coach_action_unsupported", "请单独发送一条完整操作指令，不要附带选区或代码。",
                          status=HTTPStatus.UNPROCESSABLE_ENTITY)


def parse(text: str) -> tuple[str, dict]:
    if len(text) <= 300:
        if match := re.fullmatch(rf"[把将]第{_NUMBER}题加入明日学习计划", text):
            return "pin_problem_for_tomorrow", {"problem_id": int(match[1])}
        if match := re.fullmatch(rf"[把将]第{_NUMBER}题标记为(已掌握|复习中|薄弱|清除标记)", text):
            return "mark_problem", {"problem_id": int(match[1]), "mark": _MARKS[match[2]]}
        if match := re.fullmatch(rf"清除第{_NUMBER}题的?标记", text):
            return "mark_problem", {"problem_id": int(match[1]), "mark": "clear"}
        if match := re.fullmatch(r"[把将]每日学习目标设置为([1-9]|[1-4][0-9]|50)轮", text):
            return "set_daily_goal", {"rounds": int(match[1])}
        if text in ("同步LeetCode", "完整同步LeetCode"):
            return "sync_leetcode", {"full": text == "完整同步LeetCode"}
    raise unsupported()


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _link(request: CoachRequest, proposal: UUID, command: str) -> str:
    # Commit the private link first. After a crash the same token recovers
    # the same site ID. No executable action exists until the user DB commits.
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, db)
        db.execute("""INSERT INTO coach_proposals(client_token,proposal_id,action_id,command_hash)
                      VALUES (?,?,?,?) ON CONFLICT(client_token) DO NOTHING""",
                   (request.client_token, str(proposal), uuid4().hex, _digest(command)))
        row = db.execute("""SELECT action_id FROM coach_proposals
                            WHERE client_token=? AND proposal_id=? AND command_hash=?""",
                         (request.client_token, str(proposal), _digest(command))).fetchone()
        if not row:
            raise coach_client.unavailable()
        return row[0]


async def create(service, db_path: Path, owner: int, attempt: RequestAttempt, fingerprint: str, text: str):
    tool, args = parse(text)
    spec = service.tool_registry.get(tool)
    if not spec or not spec.requires_confirmation or not spec.confirmation_builder:
        raise coach_client.unavailable()
    change = spec.confirmation_builder(spec.args_model.model_validate(args, strict=True))
    if tool == "sync_leetcode":
        change += ("。将重新检查关联账号的全部历史提交，可能耗时较长并更新已有学习记录。"
                   if args["full"] else "。仅拉取关联账号的近期提交并更新学习记录。")
    description = "仅当前账号。确认后" + change
    request = await prepare_request(owner, attempt.session_id, attempt.client_request_id, _DOMAIN + fingerprint)
    coach_access.check_binding(request)
    proposal = await coach_client.propose(request, text, tool, args)
    action_id = _link(request, proposal, text)
    card = {"action_id": action_id, "name": tool, "display_name": spec.display_name,
            "message": description, "proposal": True}
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, gate)
        user = service._save_user_message(user_db=db_path, session_id=attempt.session_id,
                                          content=text, attempt=attempt)
        ActionRequestStore().create(user_db=db_path, session_id=attempt.session_id, turn_id=attempt.turn_id,
                                    user_message_id=user["id"], tool_name=tool, arguments=args,
                                    confirmation_text=description, attempt=attempt, proposal_card=card)


@dataclass(frozen=True)
class Approval:
    binding: CoachRequest
    text: str


def _approval(owner: int, path: Path, item: dict, gate) -> Approval | None:
    sid = item["session_id"]
    if not coach_access.protected(path, sid, gate):
        return None
    coach_access.check_session(owner, sid, gate)
    if gate.execute("SELECT 1 FROM coach_legacy_sessions WHERE session_id=?", (sid,)).fetchone():
        return None
    row = gate.execute(
        """SELECT s.subject,c.conversation_id,c.thread_id,u.username,r.client_token,r.client_request_id,
                  r.payload_hash,p.proposal_id,p.command_hash
           FROM coach_proposals p JOIN coach_requests r ON r.client_token=p.client_token
           JOIN coach_conversations c ON c.session_id=r.session_id
           JOIN coach_subjects s ON s.user_id=c.user_id JOIN users u ON u.id=c.user_id
           WHERE c.session_id=? AND c.user_id=? AND p.action_id=?
             AND NOT EXISTS (SELECT 1 FROM coach_runs WHERE client_token=p.client_token)""",
        (sid, owner, item["action_id"]),
    ).fetchone()
    if not row:
        # A pre-migration confirmation has no platform receipt. It remains
        # readable and cancellable, but never gains execution authority.
        if gate.execute("SELECT 1 FROM coach_proposals WHERE action_id=?", (item["action_id"],)).fetchone():
            raise coach_client.not_found()
        return None
    if user_db_path(row["username"]) != path:
        raise coach_client.not_found()
    binding = CoachRequest(UUID(row["subject"]), UUID(row["conversation_id"]),
                           UUID(row["thread_id"]), row["client_token"])
    with closing(server_runtime.connect(path)) as db:
        saved = db.execute(
            """SELECT m.content,l.payload_hash FROM chat_request_ledger l
               JOIN chat_messages m ON m.session_id=l.session_id AND m.id=l.user_message_id
               WHERE l.session_id=? AND l.client_request_id=? AND l.turn_id=? AND m.id=?
                 AND l.status='completed' AND l.has_action_effect=1 AND m.role='user'""",
            (sid, row["client_request_id"], item["turn_id"], item["user_message_id"]),
        ).fetchone()
    if (not saved or _DOMAIN + saved["payload_hash"] != row["payload_hash"]
            or _digest(saved["content"]) != row["command_hash"]
            or str(coach_client.proposal_id(binding)) != row["proposal_id"]):
        raise coach_client.not_found()
    tool, args = parse(saved["content"])
    if (item["tool_name"] != tool or args != item["arguments"]
            or any(type(item["arguments"][k]) is not type(v) for k, v in args.items())):
        raise coach_client.not_found()
    return Approval(binding, saved["content"])


def lookup(owner: int, path: Path, action_id: str) -> tuple[dict, Approval | None]:
    item = ActionRequestStore().get(user_db=path, action_id=action_id, check_expiry=True)
    if not item:
        raise coach_client.not_found()
    with closing(connect_auth()) as gate:
        return item, _approval(owner, path, item, gate)


def receipt(item: dict) -> dict:
    result = {key: item[key] for key in (
        "action_id", "tool_name", "status", "confirmation_text", "decided_at", "completed_at",
    )}
    if item["error_code"] == "UNKNOWN_OUTCOME":
        result.update(status="unknown", error_code="UNKNOWN_OUTCOME", display=UNKNOWN_MESSAGE)
    elif item["status"] == "succeeded" and item["tool_name"] == "sync_leetcode":
        # Dispatch acceptance does not imply that the background job succeeded.
        background = item["result_meta"].get("background")
        stage = background.get("status") if isinstance(background, dict) else None
        labels = {"running": "正在同步，请稍后核对。", "failed": "同步失败，请查看同步记录。",
                  "partial": "同步仅部分完成，请查看同步记录。", "succeeded": "同步已完成。"}
        if stage not in labels:
            result.update(status="accepted", display="同步任务已提交，请查看同步记录。")
        else:
            if stage == "succeeded" and background.get("partial"):
                stage = "partial"
            result.update(status=stage, background_status=stage, display=labels[stage])
    elif item["status"] == "succeeded":
        result["display"] = "操作已完成"
    return result


class _DecisionStore(ActionRequestStore):
    """Serialize the local dispatch decision with permission withdrawal."""

    def __init__(self, owner: int, expected: Approval | None):
        self.owner = owner
        self.expected = expected

    @contextmanager
    def _guard(self, user_db: Path, action_id: str):
        with closing(connect_auth()) as gate, gate:
            gate.execute("BEGIN IMMEDIATE")
            item = self.get(user_db=user_db, action_id=action_id)
            if not item or _approval(self.owner, user_db, item, gate) != self.expected:
                raise coach_client.not_found()
            yield

    def claim_pending(self, *, user_db, action_id):
        with self._guard(user_db, action_id):
            return super().claim_pending(user_db=user_db, action_id=action_id, proposal=True)

    def cancel(self, *, user_db, action_id):
        with self._guard(user_db, action_id):
            return super().cancel(user_db=user_db, action_id=action_id)


async def decide(service: ActionService, owner: int, path: Path, action_id: str, *, confirm: bool) -> dict:
    item, approval = await asyncio.to_thread(lookup, owner, path, action_id)
    if not approval and (coach_access.protected(path, item["session_id"]) or
                         coach_client.configured_backend() == "agenthub"):
        if confirm:
            raise ActionRequestError("旧操作仅可取消。请重新发送操作指令并核对新提议。", 409, "proposal_required")
        service = ActionService(registry=service.registry, store=_DecisionStore(owner, None))
    if approval:
        if item["status"] == "expired":
            raise ActionRequestError("确认已过期", 410, "expired")
        if confirm and item["status"] == "pending":
            # Recheck remote revocation using the exact original token. Never
            # perform network I/O while holding a local SQLite write lock.
            await coach_client.propose(approval.binding, approval.text, *parse(approval.text))
        service = ActionService(registry=service.registry, store=_DecisionStore(owner, approval))
    call = service.confirm if confirm else service.cancel
    decision = await call(user_db=path, action_id=action_id)
    if approval and confirm and item["tool_name"] == "sync_leetcode" and decision.get("ok"):
        current, _ = await asyncio.to_thread(lookup, owner, path, action_id)
        saved = receipt(current)
        if "background_status" in saved:
            return {**saved, "ok": saved["status"] == "succeeded"}
    return decision
