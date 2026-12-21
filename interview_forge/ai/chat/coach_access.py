"""Opt-in access to a learner's facts and durable, fail-closed revocation."""
from __future__ import annotations

import asyncio
import os
from contextlib import closing
from http import HTTPStatus
from uuid import UUID, uuid4

from interview_forge.ai.chat import coach_client
from interview_forge.ai.errors import AIServiceError
from interview_forge.services.auth import connect_auth

_VISIBLE = """SELECT c.session_id FROM coach_conversations c
    JOIN users u ON c.user_id=u.id AND u.is_active=1
    LEFT JOIN coach_learning_sessions l ON l.session_id=c.session_id
    WHERE c.user_id=? AND l.revoked_at IS NULL"""


def visible_sessions(owner_id: int) -> set[str]:
    with closing(connect_auth()) as db:
        return {row[0] for row in db.execute(_VISIBLE, (owner_id,))}


def check_session(owner_id: int, sid: str, db=None) -> None:
    if db is None:
        with closing(connect_auth()) as conn:
            return check_session(owner_id, sid, conn)
    if not db.execute(_VISIBLE + " AND c.session_id=?", (owner_id, sid)).fetchone():
        raise coach_client.not_found()


def check_binding(request, db=None) -> None:
    if db is None:
        with closing(connect_auth()) as conn:
            return check_binding(request, conn)
    if not db.execute(
        """SELECT 1 FROM coach_conversations c JOIN coach_subjects s ON s.user_id=c.user_id
           JOIN users u ON u.id=c.user_id AND u.is_active=1
           LEFT JOIN coach_learning_sessions l ON l.session_id=c.session_id
           WHERE c.conversation_id=? AND c.thread_id=? AND s.subject=? AND l.revoked_at IS NULL""",
        (str(request.conversation_id), str(request.thread_id), str(request.subject)),
    ).fetchone():
        raise coach_client.not_found()


def denied() -> AIServiceError:
    return AIServiceError("learning_consent_required", "尚未授权读取学习数据，请在「记忆与授权」中开启。",
                          status=HTTPStatus.FORBIDDEN)


def settings(owner_id: int) -> dict:
    with closing(connect_auth()) as db:
        row = db.execute(
            """SELECT g.grant_id IS NOT NULL,
                      (SELECT COUNT(*) FROM coach_learning_sessions l WHERE l.subject=s.subject
                       AND l.revoked_at IS NOT NULL AND l.delivered_at IS NULL)
               FROM users u LEFT JOIN coach_subjects s ON u.id=s.user_id
               LEFT JOIN coach_learning_grants g ON u.id=g.user_id
               WHERE u.id=? AND u.is_active=1""", (owner_id,),
        ).fetchone()
    if row is None:
        raise coach_client.not_found()
    return {"enabled": bool(row[0]), "pending": row[1],
            "available": os.environ.get("IF_CHAT_BACKEND") == "agenthub"}


def change_access(owner_id: int, enable: bool) -> None:
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM users WHERE id=? AND is_active=1", (owner_id,)).fetchone():
            raise coach_client.not_found()
        if enable:
            if not coach_client.new_sessions_use_coach():
                raise coach_client.unavailable()
            db.execute("INSERT INTO coach_learning_grants(user_id,grant_id) VALUES (?,?) "
                       "ON CONFLICT(user_id) DO NOTHING", (owner_id, str(uuid4())))
        else:
            # The same transaction marks every affected conversation revoked.
            db.execute("DELETE FROM coach_learning_grants WHERE user_id=?", (owner_id,))


def _outbox(owner_id: int | None) -> list:
    with closing(connect_auth()) as db:
        return db.execute(
            """SELECT session_id,subject,conversation_id FROM coach_learning_sessions
               WHERE revoked_at IS NOT NULL AND delivered_at IS NULL
               AND (? IS NULL OR subject=(SELECT subject FROM coach_subjects WHERE user_id=?))
               ORDER BY attempts,revoked_at,session_id LIMIT 8""", (owner_id, owner_id),
        ).fetchall()


def _delivery(sid: str, ok: bool) -> None:
    with closing(connect_auth()) as db:
        db.execute("""UPDATE coach_learning_sessions SET attempts=attempts+1,
                      delivered_at=CASE WHEN ? THEN CURRENT_TIMESTAMP ELSE NULL END
                      WHERE session_id=? AND revoked_at IS NOT NULL AND delivered_at IS NULL""", (ok, sid))


async def retry_revocations(owner_id: int | None = None) -> None:
    async def deliver(row):
        try:
            await coach_client.revoke(UUID(row["subject"]), UUID(row["conversation_id"]))
        except (AIServiceError, ValueError, OSError):
            ok = False
        else:
            ok = True
        await asyncio.to_thread(_delivery, row["session_id"], ok)

    if os.environ.get("IF_COACH_TOKEN"):
        rows = await asyncio.to_thread(_outbox, owner_id)
        await asyncio.gather(*(deliver(row) for row in rows))
