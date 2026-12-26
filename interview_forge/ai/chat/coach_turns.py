"""One site receipt per authenticated coach turn, including interrupted streams."""
from __future__ import annotations

import asyncio
import json
import logging
from contextlib import aclosing, closing
from dataclasses import replace
from pathlib import Path
from uuid import UUID

from interview_forge.ai.chat import agenthub_hint, coach_access, coach_basis, coach_client, coach_learning, coach_teaching
from interview_forge.ai.chat.agenthub_hint import eligible_problem
from interview_forge.ai.chat.session_titles import draft
from interview_forge.ai.chat.coach_bindings import CoachRequest, bind_run, prepare_request, store_version
from interview_forge.ai.chat.coach_context import turn_fields, turn_page
from interview_forge.ai.chat.coach_text import PublicDeltas, has_body, public_answer
from interview_forge.ai.chat.page_context import PageContext
from interview_forge.core.runtime import server_runtime
from interview_forge.ai.chat.request_ledger import (
    RequestAttempt, claim_chat_session, pending_coach, public_status, read_request, release_chat_session,
)
from interview_forge.ai.chat.service import ChatService, _event, _release_model, _usage_payload
from interview_forge.ai.config import _env_bool, _env_int
from interview_forge.ai.config_store import AIConfigStore
from interview_forge.ai.errors import AIServiceError
from interview_forge.ai.tasks import _try_claim_model_slot
from interview_forge.services.auth import connect_auth

_LOG = logging.getLogger(__name__)
_TERMINAL = {"SUCCEEDED", "FAILED", "CANCELLED", "NEEDS_ATTENTION"}


def admission_limit() -> int:
    """Respect the site switch and concurrency cap without loading any model credentials."""
    if not _env_bool("AI_ENABLED"):
        profile = AIConfigStore().get_profile("chat")
        if not profile or not profile.enabled:
            raise AIServiceError("disabled", "AI 聊天暂未启用，请稍后重试。")
    return _env_int("AI_MAX_CONCURRENT_REQUESTS", 2, 1, 8)


def first_hint(db: Path, sid: str, message: str, page: PageContext | None, mode: str, snapshot: str | None):
    problem = eligible_problem(message, page, mode=mode, first=True, snapshot=snapshot)
    if problem:
        with closing(server_runtime.connect(db)) as conn:
            if not conn.execute("SELECT 1 FROM chat_messages WHERE session_id=? LIMIT 1", (sid,)).fetchone():
                return problem
    return None


async def hint_reply(service, db: Path, owner: int, attempt: RequestAttempt, message, problem, limit):
    """One dedicated public MCP request. It never changes the conversation backend."""
    if not _try_claim_model_slot(limit):
        yield _event("error", {"code": "busy", "message": "AI 当前请求较多，请稍后重试。"})
        return
    sid = attempt.session_id
    try:
        with closing(connect_auth()) as gate, gate:
            gate.execute("BEGIN IMMEDIATE")
            coach_access.check_session(owner, sid, gate)
            saved = service._save_user_message(
                user_db=db, session_id=sid, content=message, attempt=attempt,
                naming=(f"{problem['title']} · 提示", False),
            )
        yield _event("message.start", {"message_id": attempt.turn_id, "created_at": saved["created_at"]})
        coach_access.check_session(owner, sid)
        with closing(server_runtime.connect(db)) as conn, conn:
            # Mark the irreversible dispatch before crossing the HTTP boundary.
            attempt.record_action(conn)
        answer, receipt = await agenthub_hint.public_hint(problem)
        with closing(connect_auth()) as gate, gate:
            gate.execute("BEGIN IMMEDIATE")
            coach_access.check_session(owner, sid, gate)
            done = service._save_assistant_message(
                user_db=db, session_id=sid, content=answer, stream_message_id=attempt.turn_id,
                usage={**_usage_payload(receipt), **receipt}, attempt=attempt,
            )
        yield _event("message.delta", {"delta": answer})
        yield _event("message.done", done)
    finally:
        _release_model()


async def _detail(request: CoachRequest, *, cancel: bool = False):
    coach_access.check_binding(request)
    run = await coach_client.run_detail(request, cancel=cancel)
    coach_access.check_binding(request)
    version = UUID(run["agent_version_id"])
    if request.version_id is None:
        await asyncio.to_thread(store_version, request, version)
        request = replace(request, version_id=version)
    if run["status"] == "SUCCEEDED":
        run = {**run, "final_output": public_answer(run.get("final_output"))}
    return request, run


def _notice(mode: str, clipped: bool) -> str:
    info = "静态走查，未运行代码。" if mode == "code" else ""
    if clipped:
        info += "附件过长，已保留开头和结尾，中间内容已截断。"
    return info + "\n\n" if info else ""


def _finish(service: ChatService, db: Path, attempt: RequestAttempt, run: dict, notice: str,
            request: CoachRequest, negotiated: dict | None, basis: dict | None):
    # Serialize the final local write with opt-out. No network I/O under this lock.
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, gate)
        return _commit(service, db, attempt, run, notice, negotiated, basis)


def _empty_failure(run: dict) -> bool:
    # Only the bound terminal GET can supply this distinction. Never infer
    # emptiness from a missing delta, a provider message or a dropped stream.
    return run["status"] == "FAILED" and run.get("error_code") == "AGENT_MODEL_EMPTY_RESPONSE"


def _commit(service: ChatService, db: Path, attempt: RequestAttempt, run: dict, notice: str,
            negotiated: dict | None, basis: dict | None = None):
    """Use the committed projection. Replay streams may omit every text delta."""
    status = run["status"]
    if status in {"FAILED", "CANCELLED"}:
        attempt.finish_coach_error(db, cancelled=status == "CANCELLED", empty=_empty_failure(run))
        return None
    answer = run.get("final_output")
    if status != "SUCCEEDED":
        raise coach_client.unavailable()
    # Only a verified terminal GET can return the reservation. A missing
    # detail response or ambiguous dispatch must remain recoverable.
    if not answer:
        attempt.finish_coach_error(db, cancelled=False, empty=True)
        return None
    usage = _usage_payload({
        key: run.get("total_" + key) for key in ("input_tokens", "output_tokens")
        if type(run.get("total_" + key)) is int
    })
    usage["backend"] = "agenthub"
    for key in ("model_step_count", "tool_call_count"):
        if type(run.get(key)) is int and run[key] >= 0:
            usage[key] = run[key]
    view = coach_teaching.project(run, negotiated)
    return service._save_assistant_message(
        user_db=db, session_id=attempt.session_id, content=notice + answer, stream_message_id=attempt.turn_id,
        usage=usage, attempt=attempt, turn_basis=coach_basis.receipt(basis, run, view), **view,
    )


def _attempt(row) -> RequestAttempt:
    return RequestAttempt(row["session_id"], row["client_request_id"], row["turn_id"])


async def resolve_pending(request: CoachRequest) -> CoachRequest:
    if request.run_id is not None:
        return request
    coach_access.check_binding(request)
    ids = await coach_client.resolve_turn(request)
    coach_access.check_binding(request)
    if ids is None:
        return request
    return await asyncio.to_thread(bind_run, request, *ids)


async def recover_status(service: ChatService, db: Path, owner_id: int, row, cancel: bool = False) -> dict:
    """A status read may finish a known Run, but never starts paid work."""
    attempt = _attempt(row)
    sid, key = attempt.session_id, attempt.client_request_id
    locked = claim_chat_session(db, sid)
    try:
        if not locked and not cancel:
            return public_status(row)
        active = pending_coach(db, sid)
        if not active or active["turn_id"] != attempt.turn_id:
            return public_status(read_request(db, sid, key))
        request = await prepare_request(owner_id, sid, key, active["payload_hash"], existing=True)
        request = await resolve_pending(request)
        if not request.run_id:
            # Absence is inconclusive, even on explicit same-key replay.
            if not locked:
                return {"status": "in_progress", "cancel_pending": cancel}
            return {"status": "in_progress", "error_category": "coach_needs_attention", "resume_only": True}
        _, run = await _detail(request, cancel=cancel)
        if run["status"] == "NEEDS_ATTENTION":
            # No definitive outcome. Keep the reservation and original binding.
            return {"status": "in_progress", "error_category": "coach_needs_attention"}
        if locked and run["status"] in _TERMINAL:
            metadata = json.loads(active["message_metadata"])
            notice = _notice(metadata.get("study_mode", "auto"), metadata.get("attachment_clipped", False))
            _finish(service, db, attempt, run, notice, request, coach_teaching.restored_offer(metadata),
                    metadata.get("_dispatch_basis"))
            return public_status(read_request(db, sid, key))
        return {"status": "in_progress"}
    finally:
        if locked:
            release_chat_session(db, sid)


async def stream_reply(service: ChatService, db: Path, attempt: RequestAttempt, request: CoachRequest,
                       message: str, page, mode: str, snapshot: str | None, limit, pending, projection=None,
                       *, teaching_step: str | None = None, editor: bool = False, envelope=None, view_event=None, project=None):
    if not _try_claim_model_slot(limit):
        yield _event("error", {"code": "busy", "message": "AI 当前请求较多，请稍后重试。"})
        return
    try:
        coach_access.check_binding(request)
        if editor and page:
            page = replace(page, selected_text=None, chapter_excerpt=None)
        if pending is None:
            page = turn_page(message, page, mode, page_action=bool(teaching_step or (snapshot and not editor)))
        clipped = (not editor and "…已截断…" in (snapshot or "")) or bool(page and any(
            "[…]" in (text or "") for text in (page.selected_text, page.chapter_excerpt)
        ))
        notice = _notice(mode, clipped)
        metadata = json.loads(pending["message_metadata"]) if pending is not None else {}
        negotiated = (coach_teaching.offer(message, page, mode, snapshot, personal=projection is not None or project is not None,
                                           step=teaching_step)
                      if pending is None else coach_teaching.restored_offer(metadata))
        if negotiated and negotiated.get("omit_page") and projection is None:
            page = None
        fields = turn_fields(page, mode, snapshot) if request.run_id is None else {}
        coach_access.check_binding(request)
        if teaching_step and request.run_id is None:
            fields["teaching_step"] = teaching_step
        if editor and request.run_id is None:
            fields["presentation"] = coach_teaching.CODE_PRESENTATION
        if negotiated and request.run_id is None and projection is None:
            fields["presentation"] = negotiated["presentation"]
        if view_event is not None and request.run_id is None:
            # The attachment is single-use. Recovery of a known Run always uses GET.
            fields = {"presentation": coach_teaching.INTERACTIVE, "view_event": view_event}
        if projection is not None:
            negotiated = None
            progress = projection.facts.get("progress")
            page_id = fields.get("page_context", {}).get("problem_id")
            if progress and page_id and progress["problem_id"] != page_id:
                fields.pop("page_context")
            if not envelope:
                raise coach_access.denied()
            fields["learning_context"] = envelope
        if project is not None and request.run_id is None:
            project.login.check()
            fields = {"learning_context": coach_learning.sign_facts(request, project.facts)}
            negotiated = None
        basis = metadata.get("_dispatch_basis")
        if pending is None:
            requested = teaching_step == "demo" or coach_teaching.explicitly_requested(message)
            personal = projection or project
            basis = coach_basis.capture(fields, personal.facts if personal else None, requested)
            with closing(connect_auth()) as gate, gate:
                gate.execute("BEGIN IMMEDIATE")
                coach_access.check_binding(request, gate)
                saved = service._save_user_message(
                    user_db=db, session_id=attempt.session_id, content=message,
                    study_mode=mode, attachment_clipped=clipped, attempt=attempt,
                    naming=("项目深挖面试", False) if project is not None else draft(
                                 message, mode, personal=personal is not None,
                                 attachment=bool(snapshot or view_event or page and (
                                     page.selected_text or page.chapter_excerpt))),
                    teaching_offer=negotiated, teaching_step=teaching_step, dispatch_basis=basis,
                    disclosure=coach_learning.proof(request, projection) if projection else None,
                )
            created_at = saved["created_at"]
        else:
            created_at = pending["message_created"]
        yield _event("message.start", {"message_id": attempt.turn_id, "created_at": created_at})
        # A profile note can change after signing, while the browser is
        # receiving message.start. Check under the same gate as dispatch.
        if projection is not None or project is not None:
            with closing(connect_auth()) as gate, gate:
                gate.execute("BEGIN IMMEDIATE")
                if project is not None:
                    project.check(gate)
                    coach_access.check_binding(request, gate)
                else:
                    coach_learning.verify_projection(gate, request, projection)
                if pending is None:
                    attempt.record_coach_dispatch(db)
        elif pending is None:
            attempt.record_coach_dispatch(db)
        run = None
        if request.run_id:
            request, run = await _detail(request)
        chunks = []
        visible = False
        public = PublicDeltas()
        if not run or run["status"] not in _TERMINAL:
            async with coach_client.turn_stream(request, message, fields) as (run_id, turn_id, response):
                if request.run_id is None:
                    version = coach_client.stream_version(response, request)
                    # Bind the private POST identity in one transaction. Validate
                    # every event against it and settle only from the final GET.
                    request = await asyncio.to_thread(bind_run, request, run_id, turn_id, version)
                    if version is None:
                        request, run = await _detail(request)
                if run is None or run["status"] not in _TERMINAL:
                    with closing(connect_auth()) as gate:
                        async with aclosing(coach_client.events(response, run_id, request.version_id)) as events:
                            async for event in events:
                                kind = event["type"]
                                if kind in ("run.completed", "run.failed", "run.cancelled"):
                                    break
                                if kind != "message.delta":
                                    continue
                                coach_access.check_binding(request, gate)
                                delta = public.feed(event["payload"])
                                if not delta:
                                    continue
                                chunks.append(delta)
                                if not visible:
                                    if not has_body(delta):
                                        continue
                                    # Preserve exact whitespace but never signal a first
                                    # answer for a notice, empty token or control frame.
                                    delta = notice + "".join(chunks)
                                    visible = True
                                yield _event("message.delta", {"delta": delta})
            if run is None or run["status"] not in _TERMINAL:
                request, run = await _detail(request)
        done = _finish(service, db, attempt, run, notice, request, negotiated, basis)
        if done is None:
            if run["status"] == "SUCCEEDED" or _empty_failure(run):
                yield _event("error", {"code": "coach_empty", "message": "未收到有效正文，额度已退回。"})
                return
            yield _event("error", {"code": "coach_stopped", "message": "本轮已停止，额度已退回。"})
            return
        emitted, answer = ("".join(chunks) if visible else ""), run["final_output"]
        if not answer.startswith(emitted):
            # A reconnect can start mid-answer. Ask the existing client to reload
            # the committed transcript instead of concatenating conflicting text.
            yield _event("error", {"code": "coach_reload", "message": "正在同步完整回复。"})
            return
        if len(answer) > len(emitted):
            coach_access.check_binding(request)
            yield _event("message.delta", {"delta": ("" if visible else notice) + answer[len(emitted):]})
        coach_access.check_binding(request)
        # A line number is meaningful only with this turn's exact source. Never
        # include it in stored messages, replay receipts or recovery responses.
        if editor and snapshot and (mark := coach_teaching.annotation(run.get("code_annotation"), snapshot)):
            done = {**done, "code_annotation": mark}
        yield _event("message.done", done)
    except coach_client.TurnRejected:
        if pending is not None:
            # A later validation error says nothing about the original attempt.
            yield _event("error", {"code": "coach_recover", "message": "正在核对原请求的结果。"})
            return
        with closing(connect_auth()) as gate, gate:
            gate.execute("BEGIN IMMEDIATE")
            coach_access.check_binding(request, gate)
            attempt.finish_coach_error(db, cancelled=False, rejected=True)
        yield _event("error", {"code": "coach_rejected", "message": "输入未通过校验，额度已退回。"})
    except Exception as exc:
        _LOG.warning("coach_turn_interrupted reason=%s", type(exc).__name__)
        yield _event("error", {"code": "coach_recover", "message": "正在核对原请求的结果。"})
    finally:
        _release_model()
