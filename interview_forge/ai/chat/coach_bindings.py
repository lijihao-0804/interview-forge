"""Private coach identities, pinned to an authenticated account and a site session."""
from __future__ import annotations

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from http import HTTPStatus
from uuid import UUID, uuid4

from interview_forge.ai.chat import coach_access, coach_client
from interview_forge.ai.chat.request_ledger import check_identity, validate_request_id
from interview_forge.ai.errors import AIServiceError
from interview_forge.services.auth import connect_auth

# This marks a server-generated *site* session, never a platform identifier.
# Losing a mapping must not silently route an existing thread to another model.
_PREFIX = "coach_"


@dataclass(frozen=True)
class CoachRequest:
    subject: UUID
    conversation_id: UUID
    thread_id: UUID | None
    client_token: str
    run_id: UUID | None = None
    turn_id: UUID | None = None
    version_id: UUID | None = None


def is_coach_session(session_id: str) -> bool:
    return session_id.startswith(_PREFIX)


def new_session_id(owner_id: int | None) -> str:
    if not coach_client.new_sessions_use_coach():
        return uuid4().hex
    if owner_id is None:
        raise coach_client.not_found()
    session_id = _PREFIX + uuid4().hex
    # Commit the private mapping before making a site session visible. No
    # network call happens until the owner sends a valid request for it.
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM users WHERE id=? AND is_active=1", (owner_id,)).fetchone():
            raise coach_client.not_found()
        conn.execute(
            "INSERT INTO coach_subjects(user_id, subject) VALUES (?,?) ON CONFLICT(user_id) DO NOTHING",
            (owner_id, str(uuid4())),
        )
        conn.execute(
            "INSERT INTO coach_conversations(session_id, user_id, conversation_id) VALUES (?,?,?)",
            (session_id, owner_id, str(uuid4())),
        )
    return session_id


def choose_coach(owner_id: int, session_id: str, *, supported: bool, legacy_first: bool = False) -> bool:
    """Only the first request can opt out. Never split an existing conversation."""
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """SELECT l.session_id IS NOT NULL AS legacy,
                      EXISTS(SELECT 1 FROM coach_requests r WHERE r.session_id=c.session_id) AS pinned
               FROM coach_conversations c JOIN users u ON u.id=c.user_id
               LEFT JOIN coach_legacy_sessions l ON l.session_id=c.session_id
               WHERE c.session_id=? AND c.user_id=? AND u.is_active=1
                 AND NOT EXISTS (SELECT 1 FROM coach_learning_sessions
                                 WHERE session_id=c.session_id AND revoked_at IS NOT NULL)""",
            (session_id, owner_id),
        ).fetchone()
        if row is None:
            raise coach_client.not_found()
        if row["legacy"]:
            return False
        if supported and (row["pinned"] or not legacy_first):
            return True
        if row["pinned"]:
            raise AIServiceError("coach_context_unavailable", "此会话暂不支持这个模式或附件，请新建会话。",
                                 status=HTTPStatus.CONFLICT)
        return False


def pin_legacy(owner_id: int, session_id: str) -> None:
    """Only a preflighted, quota-admitted turn can select the legacy backend."""
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        coach_access.check_session(owner_id, session_id, conn)
        if conn.execute("SELECT 1 FROM coach_requests WHERE session_id=?", (session_id,)).fetchone():
            raise coach_client.not_found()
        conn.execute("INSERT INTO coach_legacy_sessions VALUES (?) ON CONFLICT DO NOTHING", (session_id,))


def _reserve(owner_id: int, session_id: str, key: str, fingerprint: str, *, existing=False) -> CoachRequest:
    # Keep the full logical key. A retry may have a different site turn_id.
    validate_request_id(key)
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        binding = conn.execute(
            """SELECT s.subject, c.conversation_id, c.thread_id
               FROM coach_conversations c JOIN coach_subjects s ON s.user_id=c.user_id
               JOIN users u ON u.id=c.user_id
               WHERE c.session_id=? AND c.user_id=? AND u.is_active=1
                 AND NOT EXISTS (SELECT 1 FROM coach_learning_sessions
                                 WHERE session_id=c.session_id AND revoked_at IS NOT NULL)
                 AND NOT EXISTS (SELECT 1 FROM coach_legacy_sessions WHERE session_id=c.session_id)""",
            (session_id, owner_id),
        ).fetchone()
        if binding is None:
            raise coach_client.not_found()
        if not existing:
            conn.execute(
                """INSERT INTO coach_requests(session_id, client_request_id, payload_hash, client_token)
                   VALUES (?,?,?,?) ON CONFLICT(session_id, client_request_id) DO NOTHING""",
                (session_id, key, fingerprint, uuid4().hex),
            )
        row = conn.execute(
            """SELECT r.payload_hash, r.client_token, a.run_id, a.turn_id, a.version_id
               FROM coach_requests r LEFT JOIN coach_runs a ON a.client_token=r.client_token
               WHERE r.session_id=? AND r.client_request_id=?""",
            (session_id, key),
        ).fetchone()
        if row is None or (existing and not binding["thread_id"]):
            raise coach_client.not_found()
        check_identity(row, fingerprint)
        return CoachRequest(
            UUID(binding["subject"]), UUID(binding["conversation_id"]),
            UUID(binding["thread_id"]) if binding["thread_id"] else None, row["client_token"],
            *(UUID(row[k]) if row[k] else None for k in ("run_id", "turn_id", "version_id")),
        )


def _bind_thread(owner_id: int, session_id: str, request: CoachRequest, thread: UUID) -> None:
    # A late reply cannot replace a competing binding or revive a deleted owner.
    with closing(connect_auth()) as conn:
        try:
            changed = conn.execute(
                """UPDATE coach_conversations SET thread_id=?
                   WHERE session_id=? AND user_id=? AND conversation_id=?
                     AND (thread_id IS NULL OR thread_id=?)
                     AND EXISTS (SELECT 1 FROM users u JOIN coach_subjects s ON s.user_id=u.id
                                 WHERE u.id=? AND u.is_active=1 AND s.subject=?)""",
                (str(thread), session_id, owner_id, str(request.conversation_id), str(thread),
                 owner_id, str(request.subject)),
            ).rowcount
        except sqlite3.IntegrityError:
            raise coach_client.unavailable() from None
        if changed != 1:
            raise coach_client.unavailable()


def bind_run(request: CoachRequest, run_id: UUID, turn_id: UUID) -> CoachRequest:
    """Persist upstream identity before the first event or status query."""
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, conn)
        try:
            conn.execute(
                """INSERT INTO coach_runs(client_token, run_id, turn_id)
                   SELECT r.client_token, ?, ? FROM coach_requests r
                   JOIN coach_conversations c ON c.session_id=r.session_id
                   JOIN coach_subjects s ON s.user_id=c.user_id JOIN users u ON u.id=c.user_id
                   WHERE r.client_token=? AND s.subject=? AND c.conversation_id=? AND c.thread_id=? AND u.is_active=1
                   ON CONFLICT(client_token) DO NOTHING""",
                (str(run_id), str(turn_id), request.client_token, str(request.subject),
                 str(request.conversation_id), str(request.thread_id)),
            )
        except sqlite3.IntegrityError:
            raise coach_client.unavailable() from None
        if not conn.execute(
            "SELECT 1 FROM coach_runs WHERE client_token=? AND run_id=? AND turn_id=?",
            (request.client_token, str(run_id), str(turn_id)),
        ).fetchone():
            raise coach_client.unavailable()
    return replace(request, run_id=run_id, turn_id=turn_id)


def store_version(request: CoachRequest, version: UUID) -> None:
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        coach_access.check_binding(request, conn)
        if conn.execute(
            """UPDATE coach_runs SET version_id=? WHERE client_token=? AND run_id=?
               AND (version_id IS NULL OR version_id=?)""",
            (str(version), request.client_token, str(request.run_id), str(version)),
        ).rowcount != 1:
            raise coach_client.unavailable()


async def prepare_request(owner_id: int, session_id: str, key: str, fingerprint: str,
                          *, existing=False) -> CoachRequest:
    """Caller has already authenticated and verified the site session in the user's DB."""
    request = await asyncio.to_thread(_reserve, owner_id, session_id, key, fingerprint, existing=existing)
    if request.thread_id is not None:
        return request
    thread = await coach_client.ensure_conversation(request.subject, request.conversation_id)
    await asyncio.to_thread(_bind_thread, owner_id, session_id, request, thread)
    return replace(request, thread_id=thread)
