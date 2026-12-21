"""Private coach identities, pinned to an authenticated account and a site session."""
from __future__ import annotations

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from interview_forge.ai.chat import coach_client
from interview_forge.ai.chat.request_ledger import check_identity, validate_request_id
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


def _reserve(owner_id: int, session_id: str, key: str, fingerprint: str) -> CoachRequest:
    # Keep the full logical key. A retry may have a different site turn_id.
    validate_request_id(key)
    with closing(connect_auth()) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        binding = conn.execute(
            """SELECT s.subject, c.conversation_id, c.thread_id
               FROM coach_conversations c JOIN coach_subjects s ON s.user_id=c.user_id
               JOIN users u ON u.id=c.user_id
               WHERE c.session_id=? AND c.user_id=? AND u.is_active=1""",
            (session_id, owner_id),
        ).fetchone()
        if binding is None:
            raise coach_client.not_found()
        conn.execute(
            """INSERT INTO coach_requests(session_id, client_request_id, payload_hash, client_token)
               VALUES (?,?,?,?) ON CONFLICT(session_id, client_request_id) DO NOTHING""",
            (session_id, key, fingerprint, uuid4().hex),
        )
        row = conn.execute(
            "SELECT payload_hash, client_token FROM coach_requests WHERE session_id=? AND client_request_id=?",
            (session_id, key),
        ).fetchone()
        check_identity(row, fingerprint)
        return CoachRequest(
            UUID(binding["subject"]), UUID(binding["conversation_id"]),
            UUID(binding["thread_id"]) if binding["thread_id"] else None, row["client_token"],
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


async def prepare_request(owner_id: int, session_id: str, key: str, fingerprint: str) -> CoachRequest:
    """Caller has already authenticated and verified the site session in the user's DB."""
    request = await asyncio.to_thread(_reserve, owner_id, session_id, key, fingerprint)
    if request.thread_id is not None:
        return request
    thread = await coach_client.ensure_conversation(request.subject, request.conversation_id)
    await asyncio.to_thread(_bind_thread, owner_id, session_id, request, thread)
    return replace(request, thread_id=thread)
