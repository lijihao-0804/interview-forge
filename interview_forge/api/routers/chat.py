"""Authenticated persistent AI chat routes."""
from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from contextlib import closing, suppress
from pathlib import Path
from typing import Any

from anyio import CancelScope, from_thread, to_thread
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from interview_forge.ai.actions.service import ActionService
from interview_forge.ai.actions.store import ActionRequestStore
from interview_forge.ai.chat import (
    coach_access, coach_actions, coach_client, coach_intent, coach_learning, coach_player, coach_profile, coach_selection,
    coach_teaching, coach_turns, project_context,
)
from interview_forge.ai.chat.coach_bindings import activate, prepare_request
from interview_forge.core.runtime import server_runtime
from interview_forge.ai.chat.coach_context import check_inputs, shareable_page
from interview_forge.ai.chat.diagnostics import turn_context
from interview_forge.ai.chat.history_sources import read_source
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.ai.chat.study_modes import validate_practice_snapshot, validate_study_mode
from interview_forge.ai.chat.request_ledger import (
    RequestAttempt, check_identity, payload_hash, pending_coach, public_status, read_request, reconcile_owned_session,
    reconcile_session, replay, validate_request_id,
)
from interview_forge.ai.chat.service import (
    MAX_CHAT_BODY_BYTES,
    ChatService,
    claim_chat_session,
    normalize_message,
    release_chat_session,
)
from interview_forge.ai.errors import AIServiceError
from interview_forge.api.support import (
    async_require_user,
    error_response,
    exact_origin,
    json_response,
    read_json,
    require_user,
    service_error,
    user_db,
)
from interview_forge.runtime.streaming import sse_events

router = APIRouter()
chat_service = ChatService()
action_service = ActionService(registry=chat_service.tool_registry, store=ActionRequestStore())


def _handled(exc: BaseException, *, write: bool = False):
    return service_error(exc, write=write) or error_response("服务暂时不可用", 500)


def _authorize_session(user, sid: str) -> bool:
    if coach_access.protected(user_db(user), sid):
        coach_access.check_session(int(user["id"]), sid)
        return True
    return False


@router.get("/api/chat/learning-access")
@router.post("/api/chat/learning-access")
@router.delete("/api/chat/learning-access")
async def learning_access(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        owner = int(user["id"])
        if request.method != "GET":
            empty_delete = (request.method == "DELETE" and request.headers.get("content-length", "0") == "0"
                            and not request.headers.get("transfer-encoding"))
            if request.query_params or (not empty_delete and await read_json(request)):
                raise ValueError("请求参数不正确")
            await asyncio.to_thread(coach_access.change_access, owner, request.method == "POST")
            if request.method == "DELETE":
                await coach_access.retry_revocations(owner)
        return json_response(await asyncio.to_thread(coach_access.settings, owner),
                             headers={"Cache-Control": "private, no-store"})
    except Exception as exc:
        return _handled(exc, write=request.method != "GET")


@router.post("/api/chat/learning-profile/enable")
@router.post("/api/chat/learning-profile")
@router.put("/api/chat/learning-profile/memory")
@router.delete("/api/chat/learning-profile/memory")
async def learning_profile(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        owner, path = int(user["id"]), user_db(user)
        body = await read_json(request, max_length=2048)
        if request.query_params or not isinstance(body, dict):
            raise ValueError("请求参数不正确")
        if request.method in ("PUT", "DELETE"):
            invalidate = await asyncio.to_thread(coach_profile.remember, owner, path, body,
                                                 delete=request.method == "DELETE")
            if invalidate:
                await coach_access.retry_revocations(owner)
            data = {"updated": True, "invalidated": invalidate}
        elif request.url.path.endswith("/enable"):
            if set(body) != {"profile_gate"}:
                raise ValueError("请确认当前授权。")
            await asyncio.to_thread(coach_profile.enable, owner, path, body["profile_gate"])
            data = {"profile": True}
        else:
            if set(body) != {"days", "minutes"}:
                raise ValueError("请提供统计周期和可用分钟。")
            data = await asyncio.to_thread(coach_profile.snapshot, owner, path, body["days"], body["minutes"])
        return json_response(data, headers={"Cache-Control": "private, no-store"})
    except Exception as exc:
        return _handled(exc, write=request.method != "POST")


@router.post("/api/chat/sessions")
async def create_session(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        if payload:
            raise ValueError("请求参数不正确")
        session = await asyncio.to_thread(chat_service.create_session, user_db=user_db(user), owner_id=int(user["id"]))
        return json_response(session, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/chat/sessions")
def list_sessions(request: Request):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        path = user_db(user)
        items = chat_service.list_sessions(user_db=path)
        with closing(server_runtime.connect(path)) as db:
            protected = coach_access.protected_ids(db)
        if protected:
            visible = coach_access.visible_sessions(int(user["id"]))
            items = [item for item in items if item["id"] not in protected or item["id"] in visible]
        return json_response({"items": items}, headers={"Cache-Control": "private, no-store"})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/chat/sessions/{session_id}/messages")
def list_messages(request: Request, session_id: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        _authorize_session(user, session_id)
        db_path = user_db(user)
        session = chat_service.get_session(user_db=db_path, session_id=session_id)
        if session is None:
            return error_response("会话不存在", 404)
        messages = chat_service.list_messages(user_db=db_path, session_id=session_id)
        protected = _authorize_session(user, session_id)
        if os.environ.get("IF_CHAT_BACKEND") == "agenthub" and messages:
            # Previous replies stay on this site. The remote thread begins
            # with the first new turn, even for an already pinned site ID.
            if any(m["role"] == "assistant" and
                   ((m.get("metadata") or {}).get("usage") or {}).get("backend") not in {"site_animation","agenthub"}
                   for m in messages):
                session = {**session, "local_history": True}
        if protected and coach_intent.enabled():
            session = {**session, "intent_planning": True}
        if protected and project_context.narration_enabled():
            session = {**session, "project_narration": True}
        return json_response({"session": session, "items": messages}, headers={"Cache-Control": "private, no-store"})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/chat/sessions/{session_id}/intent")
@router.post("/api/chat/sessions/{session_id}/intent")
async def plan_intent(request: Request, session_id: str):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        if not coach_intent.enabled():
            raise coach_client.not_found()
        if not exact_origin(request) or request.url.query:
            return error_response("请从本站打开规划。", 403)
        login = await asyncio.to_thread(project_context.Login.current, user, request.state.session_token)
        if not await asyncio.to_thread(chat_service.get_session, user_db=user_db(user), session_id=session_id):
            raise coach_client.not_found()
        if request.method == "GET":
            result = await asyncio.to_thread(coach_intent.allowance, login, session_id)
        else:
            tickets = request.headers.getlist("x-intent-request-id")
            if len(tickets) != 1 or request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
                return error_response("请先确认规划范围和额度。", 400)
            await read_json(request, max_length=4096)
            text = coach_intent.parse(await request.body())
            result = await coach_intent.preview(login, session_id, tickets[0], text)
        return json_response(result, headers={"Cache-Control": "private, no-store"})
    except Exception as exc:
        return _handled(exc)


@router.get("/api/chat/sessions/{session_id}/messages/{message_id}/excerpt")
def history_excerpt(request: Request, session_id: str, message_id: int, offset: int, length: int, sha256: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        _authorize_session(user, session_id)
        excerpt = read_source(user_db(user), session_id, message_id, offset, length, sha256)
        _authorize_session(user, session_id)
    except Exception as exc:
        return _handled(exc)
    headers = {"Cache-Control": "private, no-store"}
    if excerpt is None:
        return error_response("这段原文已无法核对。", 404, headers=headers)
    return json_response(excerpt, headers=headers)


@router.get("/api/chat/sessions/{session_id}/turns/{turn_id}/context")
def context_details(request: Request, session_id: str, turn_id: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        _authorize_session(user, session_id)
        result = turn_context(user_db(user), session_id, turn_id)
        _authorize_session(user, session_id)
        if result is None:
            return error_response("该轮暂无上下文记录", 404)
        return json_response(result)
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/chat/memories")
def list_memories(request: Request):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        return json_response({"items": chat_service.list_memories(user_db=user_db(user))})
    except BaseException as exc:
        return _handled(exc)


@router.delete("/api/chat/memories/{memory_id}")
def delete_memory(request: Request, memory_id: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        deleted = chat_service.delete_memory(user_db=user_db(user), memory_id=memory_id)
        if not deleted:
            return error_response("记忆不存在", 404)
        return json_response({"deleted": True})
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/chat/sessions/{session_id}/actions")
def pending_actions(request: Request, session_id: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        _authorize_session(user, session_id)
        db_path = user_db(user)
        if chat_service.get_session(user_db=db_path, session_id=session_id) is None:
            return error_response("会话不存在", 404)
        store = ActionRequestStore()
        items = store.list_pending(user_db=db_path, session_id=session_id)
        managed = _authorize_session(user, session_id)
        enabled = os.environ.get("IF_CHAT_BACKEND") == "agenthub"
        if (managed or enabled) and request.query_params.get("receipts") == "1":
            recent = store.list_recent(user_db=db_path, session_id=session_id)
            enabled = enabled or coach_actions.available(int(user["id"]), session_id)
            for item in items:
                _, approval = coach_actions.lookup(int(user["id"]), db_path, item["action_id"])
                if approval is None:
                    item["cancel_only"] = True
            _authorize_session(user, session_id)
            return json_response({"items": items, "proposals": enabled,
                                  "receipts": [coach_actions.receipt(x) for x in recent] if enabled else []},
                                 headers={"Cache-Control": "no-store"})
        _authorize_session(user, session_id)
        return json_response({"items": items}, headers={"Cache-Control": "private, no-store"})
    except BaseException as exc:
        return _handled(exc)


@router.get("/api/chat/actions/{action_id}")
def action_status(request: Request, action_id: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        item, _ = coach_actions.lookup(int(user["id"]), user_db(user), action_id)
        return json_response(coach_actions.receipt(item), headers={"Cache-Control": "no-store"})
    except Exception as exc:
        return _handled(exc)


@router.post("/api/chat/actions/{action_id}/confirm")
async def confirm_action(request: Request, action_id: str):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        if payload or request.query_params:
            raise ValueError("确认请求不应包含工具参数")
        result = await coach_actions.decide(action_service, int(user["id"]), user_db(user), action_id, confirm=True)
        return json_response(result)
    except asyncio.CancelledError:
        raise
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/chat/actions/{action_id}/cancel")
async def cancel_action(request: Request, action_id: str):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        if payload or request.query_params:
            raise ValueError("取消请求不应包含工具参数")
        result = await coach_actions.decide(action_service, int(user["id"]), user_db(user), action_id, confirm=False)
        return json_response(result)
    except BaseException as exc:
        return _handled(exc, write=True)


class _ChatAdmission:
    """Own the lease through any offloaded reservation and response cleanup."""

    def __init__(self, db_path: Path, attempt: RequestAttempt):
        self.db_path = db_path
        self.attempt = attempt
        self.reserved = False
        self.closed = False

    def charge(self, fingerprint: str, role: str) -> None:
        self.attempt.reserve(self.db_path, fingerprint, role)
        self.reserved = True

    async def acquire_quota(self, fingerprint: str, role: str) -> None:
        charge = asyncio.create_task(asyncio.to_thread(self.charge, fingerprint, role))
        try:
            await asyncio.shield(charge)
        except asyncio.CancelledError:
            # A cancelled await cannot interrupt SQLite. Finish settlement even
            # under Starlette's cancel scope or a second direct task cancellation.
            with CancelScope(shield=True):
                while not charge.done():
                    with suppress(asyncio.CancelledError, Exception):
                        await asyncio.shield(charge)
            if not charge.cancelled():
                charge.exception()
            raise

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        try:
            if self.reserved:
                reconcile_owned_session(self.db_path, self.attempt.session_id, closing_attempt=self.attempt)
        finally:
            release_chat_session(self.db_path, self.attempt.session_id)


class _SessionStreamResponse(StreamingResponse):
    """The response owns the admission even if the connection closes before iteration."""

    def __init__(self, source, request, admission: _ChatAdmission | None = None):
        frames = sse_events(source, request=request)
        super().__init__(frames, media_type="text/event-stream", headers={
            "Cache-Control": "no-cache, no-transform", "Connection": "keep-alive", "X-Accel-Buffering": "no",
        })
        self.admission = admission

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            try:
                await self.body_iterator.aclose()
            finally:
                if self.admission is not None:
                    self.admission.close()


def _prior_response(request: Request, db_path: Path, row, fingerprint: str, user, admission=None):
    if row is None:
        return None
    check_identity(row, fingerprint)
    if row["status"] == "completed":
        frames = replay(db_path, row)
        # Replaying a proposal preserves its original ID, never its obsolete
        # right to confirm. The ledger itself remains an immutable receipt.
        for frame in frames:
            if frame["event"] == "tool.confirmation_required" and (
                    frame["data"].get("proposal") or os.environ.get("IF_CHAT_BACKEND") == "agenthub"):
                item, approval = coach_actions.lookup(int(user["id"]), db_path, frame["data"]["action_id"])
                if item["status"] != "pending":
                    frame.update(event="tool.receipt", data=coach_actions.receipt(item))
                elif approval is None:
                    frame["data"]["cancel_only"] = True

        async def source() -> AsyncGenerator[dict[str, Any], None]:
            for frame in frames:
                try:
                    _authorize_session(user, row["session_id"])
                except AIServiceError:
                    yield {"event": "error", "data": {"code": "session_not_found", "message": "会话已停用。"}}
                    return
                yield frame

        return _SessionStreamResponse(source(), request, admission)
    if row["status"] == "interrupted":
        info = public_status(row)
        message = ("本轮已停止，请发送新消息。" if info["error_category"].startswith("coach_")
                   else "回复中断。该轮已记录操作或记忆，可在会话中查看。")
        return json_response({"error": message, **info}, 409)
    return None


@router.get("/api/chat/sessions/{session_id}/requests/{client_request_id}")
def request_status(request: Request, session_id: str, client_request_id: str):
    return _request_status(request, session_id, client_request_id, False)


@router.post("/api/chat/sessions/{session_id}/requests/{client_request_id}/cancel")
async def cancel_request(request: Request, session_id: str, client_request_id: str):
    _, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        if await read_json(request):
            raise ValueError("请求参数不正确")
        return await to_thread.run_sync(_request_status, request, session_id, client_request_id, True)
    except Exception as exc:
        return _handled(exc)


def _request_status(request: Request, session_id: str, client_request_id: str, cancel: bool):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        key = validate_request_id(client_request_id)
        _authorize_session(user, session_id)
        db_path = user_db(user)
        row = read_request(db_path, session_id, key)
        if row is None:
            return error_response("请求记录不存在", 404, error_category="chat_request_not_found",
                                  headers={"Cache-Control": "no-store"})
        if row["status"] in {"reserved", "started"}:
            if coach_access.protected(db_path, session_id) and pending_coach(db_path, session_id):
                result = from_thread.run(coach_turns.recover_status, chat_service, db_path, int(user["id"]), row, cancel)
                _authorize_session(user, session_id)
                return json_response(result, headers={"Cache-Control": "no-store"})
            # A live generator owns the OS lease even before the first SSE.
            # Only a reader that acquires that lease may repair the account.
            reconcile_session(db_path, session_id)
            row = read_request(db_path, session_id, key)
        _authorize_session(user, session_id)
        return json_response(public_status(row), headers={"Cache-Control": "no-store"})
    except Exception as exc:
        return _handled(exc)


@router.post("/api/chat/sessions/{session_id}/stream")
async def stream_session(request: Request, session_id: str):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request, max_length=MAX_CHAT_BODY_BYTES)
        allowed = {"message", "page_context", "client_request_id", "study_mode", "practice_snapshot",
                   "teaching_step", "practice_source", "view_event", "project"}
        if "message" not in payload or set(payload) - allowed:
            raise ValueError("请求参数不正确")
        check_inputs(payload)
        message = normalize_message(payload.get("message"))
        project = None
        if "project" in payload:
            from interview_forge.api.support import exact_origin
            if not exact_origin(request) or request.scope.get("query_string"):
                return error_response("请在本站确认资料。", 403)
            if not _authorize_session(user, session_id):
                raise coach_client.not_found()
            project = await asyncio.to_thread(project_context.validate, payload, user, request.state.session_token)
        selection = payload.get("view_event")
        if "view_event" in payload:
            if not _authorize_session(user, session_id):
                raise coach_client.not_found()
            coach_selection.validate(selection)
            if (set(payload) - {"message", "client_request_id", "view_event", "study_mode"}
                    or payload.get("study_mode", "auto") != "auto" or coach_actions.candidate(message)
                    or coach_profile.query(message)):
                raise coach_selection.unsupported()
            try:
                learning = coach_learning.intent(message, None)
            except AIServiceError:
                raise coach_selection.unsupported() from None
            if learning:
                raise coach_selection.unsupported()
        page_context = PageContext.from_payload(payload.get("page_context"))
        key = validate_request_id(payload["client_request_id"]) if "client_request_id" in payload else None
        mode = validate_study_mode(payload.get("study_mode", "auto"))
        step, editor = coach_teaching.validate_extensions(payload, mode)
        extended = bool(step or editor or selection or project)
        snapshot = payload["practice_snapshot"] if editor else validate_practice_snapshot(payload.get("practice_snapshot"), mode)
        fingerprint = payload_hash(message, page_context.to_dict() if page_context else None, mode, snapshot,
                                   teaching_step=step, editor=editor, view_event=selection,
                                   project=project.material if project else None, document_refs=project.refs if project else None,
                                   repository_ref=project.scope_digest if project else None)
        _authorize_session(user, session_id)
        db_path = user_db(user)
        session = chat_service.get_session(user_db=db_path, session_id=session_id)
        if session is None:
            return error_response("会话不存在", 404)
        action = coach_actions.candidate(message)
        if action and payload["message"] != message:
            fingerprint = payload_hash(payload["message"], page_context.to_dict() if page_context else None,
                                       mode, snapshot)
        # Historical receipts are local, including when Coach is offline.
        if key is not None:
            prior = _prior_response(request, db_path, read_request(db_path, session_id, key), fingerprint, user)
            if prior is not None:
                return prior
        if project is None:
            # The reserved project prompt requires a fresh grant on this turn.
            # Resolve existing keys first so a conflict cannot look unsent.
            if message == project_context.PROMPT or (
                project_context.narration_enabled() and project_context.reserved_narration(message)
            ):
                return error_response("请在「我的资料与项目面试」重新确认本轮摘要后发起追问。", 422,
                                      error_category="project_consent_required", not_dispatched=True)
            from interview_forge.services.github_prepare import reserved_request
            if reserved_request(message):
                return error_response("项目请求没有转给模型。请刷新页面，或在 GitHub 面板准备面试。", 422,
                                      error_category="project_prepare_required")
        coach_client.require_generation()
        if key is None:
            raise ValueError("教练会话需要 client_request_id，请刷新或升级客户端后重试。")
        if coach_profile.query(message) and (mode != "auto" or payload["message"] != message
                                             or "page_context" in payload or "practice_snapshot" in payload):
            raise ValueError("请单独发送画像解读请求，不附页面或代码。")
        if extended and action:
            raise coach_actions.unsupported()
        # Hash and replay the original body unchanged. New turns must not
        # inherit an attachment, personal topic or evidence from a private page.
        safe_page = shareable_page(page_context)
        if action and page_context and not safe_page and (page_context.selected_text or page_context.chapter_excerpt):
            raise coach_actions.unsupported()
        page_context = safe_page
        # Acquire synchronously: cancelling an offloaded acquisition can lose
        # ownership after the thread has obtained the OS lock.
        if not claim_chat_session(db_path, session_id):
            return error_response("该会话正在生成，请先停止当前生成。", 409, error_category="chat_in_progress")
        attempt = RequestAttempt.new(session_id, key)
        admission = _ChatAdmission(db_path, attempt)
        try:
            reconcile_owned_session(db_path, session_id)
            prior = _prior_response(request, db_path, read_request(db_path, session_id, key), fingerprint, user)
            if prior is not None:
                admission.close()
                return prior
            role = str(dict(user).get("role", "user"))
            pending = pending_coach(db_path, session_id)
            if pending and pending["client_request_id"] != key:
                raise AIServiceError("chat_in_progress", "请先恢复上一条请求。", status=409)
            view_event = (await coach_selection.resolve(int(user["id"]), db_path, session_id, selection)
                          if selection else None)
            await asyncio.to_thread(activate, int(user["id"]), db_path, session_id)
            read = None if action or extended else coach_learning.intent(message, page_context)
            if (not pending and not extended and not action and mode == "auto" and not snapshot
                    and read is None):
                target = coach_player.target(db_path, session_id, message, page_context)
                if target:
                    attempt.reserve(db_path, fingerprint, role, local_only=True)
                    admission.reserved = True
                    coach_player.emit(chat_service, db_path, int(user["id"]), attempt, message, target)
                    return _prior_response(request, db_path, read_request(db_path, session_id, attempt.client_request_id),
                                           fingerprint, user, admission=admission)
            if action:
                if (mode != "auto" or "practice_snapshot" in payload
                        or page_context and (page_context.selected_text or page_context.chapter_excerpt)):
                    raise coach_actions.unsupported()
                coach_actions.parse(payload["message"])
                if pending:
                    raise AIServiceError("idempotency_conflict", "此请求正在生成回复。", status=409)
                attempt.reserve(db_path, fingerprint, role, local_only=True)
                admission.reserved = True
                await coach_actions.create(chat_service, db_path, int(user["id"]), attempt,
                                           fingerprint, payload["message"])
                return _prior_response(request, db_path, read_request(db_path, session_id, key), fingerprint, user,
                                       admission=admission)
            limit = await asyncio.to_thread(coach_turns.admission_limit)
            projection = None
            if read and not pending:
                try:
                    projection = await asyncio.to_thread(coach_learning.project, int(user["id"]), db_path, read)
                except AIServiceError as exc:
                    if exc.category == "learning_consent_required":
                        # Only this fresh, pre-reservation branch proves there
                        # was no dispatch. Revoked sessions must still be hidden.
                        await asyncio.to_thread(coach_access.check_session, int(user["id"]), session_id)
                        exc.details = {"not_dispatched": True}
                    raise
            # Missing material signing configuration must not consume a turn.
            # Prior receipts and pending reconciliation need only service auth.
            if not pending and (projection is not None or project is not None):
                try:
                    coach_client.learning_key()
                except AIServiceError:
                    await asyncio.to_thread(coach_access.check_session, int(user["id"]), session_id)
                    raise AIServiceError("coach_material_unavailable", "资料服务暂不可用。",
                                         details={"not_dispatched": True}) from None
            if pending:
                attempt = RequestAttempt(session_id, key, pending["turn_id"])
            else:
                await admission.acquire_quota(fingerprint, role)
                if not extended and not read:
                    problem = coach_turns.first_hint(db_path, session_id, message, page_context, mode, snapshot)
                    if problem:
                        source = coach_turns.hint_reply(chat_service, db_path, int(user["id"]), attempt,
                                                        message, problem, limit)
                        return _SessionStreamResponse(source, request, admission)
            binding = await prepare_request(int(user["id"]), session_id, key, fingerprint,
                                            existing=pending is not None)
            if pending:
                binding = await coach_turns.resolve_pending(binding)
                if binding.run_id is None:
                    raise AIServiceError("coach_needs_attention", "原请求待核对，额度暂时保留。请勿重发。", status=409)
            envelope = None
            if projection is not None:
                await asyncio.to_thread(coach_learning.reserve, int(user["id"]), session_id, binding, projection)
                # A concurrent correction must be rejected before SSE headers and before dispatch.
                envelope = await asyncio.to_thread(coach_learning.signed, binding, projection)
            source = coach_turns.stream_reply(chat_service, db_path, attempt, binding, message,
                                              page_context, mode, snapshot, limit, pending, projection,
                                              teaching_step=step, editor=editor, envelope=envelope,
                                              view_event=view_event, project=project)
            return _SessionStreamResponse(source, request, admission)
        except BaseException:
            admission.close()
            raise
    except asyncio.CancelledError:
        raise
    except BaseException as exc:
        return _handled(exc, write=True)
