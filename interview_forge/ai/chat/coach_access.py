"""Opt-in access to a learner's facts and durable, fail-closed revocation."""
from __future__ import annotations

import asyncio
import hashlib
import os
import sqlite3
from contextlib import closing
from http import HTTPStatus
from pathlib import Path
from uuid import UUID, uuid4

from interview_forge.ai.chat import coach_client, coach_revocations
from interview_forge.ai.errors import AIServiceError
from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path

_BINDING = """ FROM coach_conversations c
    JOIN coach_subjects s ON c.user_id=s.user_id
    JOIN users u ON c.user_id=u.id AND u.is_active=1
    LEFT JOIN coach_learning_sessions l ON l.session_id=c.session_id
    LEFT JOIN coach_learning_grants g ON g.user_id=u.id
    LEFT JOIN coach_profile_sessions p ON p.session_id=c.session_id
    LEFT JOIN coach_profile_access a ON a.grant_id=g.grant_id
    WHERE l.revoked_at IS NULL AND (
        (l.session_id IS NULL AND p.session_id IS NULL AND NOT EXISTS (
            SELECT 1 FROM coach_requests r JOIN coach_learning_receipts h ON h.client_token=r.client_token
            WHERE r.session_id=c.session_id))
        OR (l.grant_id=g.grant_id AND l.subject=s.subject AND l.conversation_id=c.conversation_id
            AND (p.session_id IS NULL OR a.revision IS NOT NULL)))"""


def proof(subject: str, conversation: str, grant: str, token: str, digest: str) -> str:
    """Opaque cross-DB evidence, not a credential. The learning DB never gets private IDs."""
    return hashlib.sha256("/".join((subject, conversation, grant, token, digest)).encode()).hexdigest()


def migration_proof(sid: str, subject: str, conversation: str) -> str:
    return hashlib.sha256(f"if-coach-migration/v1/{sid}/{subject}/{conversation}".encode()).hexdigest()


def protected_ids(db, sid: str | None = None, gate=None) -> set[str]:
    """Take the union of both databases' markers, scoped to this transcript."""
    if gate is None:
        with closing(connect_auth()) as conn:
            return protected_ids(db, sid, conn)
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    ids = [sid] if sid else [r[0] for r in db.execute("SELECT id FROM chat_sessions")]
    protected = {key for key in ids if key.startswith("coach_")}
    for start in range(0, len(ids), 400):
        batch = ids[start:start+400]
        slots = ",".join("?" for _ in batch)
        for table in ("coach_conversations", "coach_learning_sessions"):
            protected.update(r[0] for r in gate.execute(
                f"SELECT session_id FROM {table} WHERE session_id IN ({slots})", batch))
    for table in ("chat_coach_migrations", "chat_learning_disclosures"):
        if table in tables:
            rows = db.execute("SELECT session_id FROM " + table + (" WHERE session_id=?" if sid else ""),
                              (sid,) if sid else ())
            protected.update(r[0] for r in rows)
    return protected


def protected(path: Path, sid: str, gate=None) -> bool:
    if not path.is_file():
        raise coach_client.not_found()
    if sid.startswith("coach_"):
        return True
    if gate is None:
        with closing(connect_auth()) as conn:
            return protected(path, sid, conn)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as learning:
        return sid in protected_ids(learning, sid, gate)


def _checked_sessions(owner_id: int, db, sid: str | None = None) -> set[str]:
    args = (owner_id, sid) if sid else (owner_id,)
    where = " AND c.user_id=?" + (" AND c.session_id=?" if sid else "")
    rows = {row[0]:row for row in db.execute(
        "SELECT c.session_id,u.username,s.subject,c.conversation_id,l.grant_id,p.session_id,"
        "a.revision" + _BINDING + where, args)}
    if not rows:
        return set()
    path = checked_path(owner_id, next(iter(rows.values()))[1], gate=db)
    if not path.is_file():
        return set()
    valid = set(rows)
    requests = {
        (session, key): (payload, token, digest)
        for session, key, payload, token, digest in db.execute(
            """SELECT r.session_id,r.client_request_id,r.payload_hash,r.client_token,h.facts_hash
               FROM coach_conversations c JOIN coach_requests r ON r.session_id=c.session_id
               LEFT JOIN coach_learning_receipts h ON h.client_token=r.client_token
               WHERE c.user_id=?""" + (" AND c.session_id=?" if sid else ""), args)
    }
    # A restored authentication DB can predate the first disclosure. Check
    # evidence on the learning side as well, without creating a missing DB.
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as learning:
        learning.execute("BEGIN")
        tables = {r[0] for r in learning.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        migrated = {}
        if "chat_coach_migrations" in tables:
            migrated = dict(learning.execute("SELECT session_id,proof FROM chat_coach_migrations"
                                             + (" WHERE session_id=?" if sid else ""), (sid,) if sid else ()))
        for session, row in rows.items():
            if coach_revocations.invalid(learning, row[4], row[6]):
                valid.discard(session)
            if not session.startswith("coach_") and migrated.get(session) != migration_proof(session, row[2], row[3]):
                valid.discard(session)
        if "chat_learning_disclosures" in tables:
            q = "SELECT session_id,client_request_id,proof,profile FROM chat_learning_disclosures"
            for session, key, expected, profile in learning.execute(
                    q + (" WHERE session_id=?" if sid else ""), (sid,) if sid else ()):
                if session not in valid:
                    continue
                _, _, subject, conversation, grant, marked, _ = rows[session]
                receipt = requests.get((session,key))
                if (not grant or not receipt or not receipt[2] or (profile and not marked)
                        or proof(subject, conversation, grant, *receipt[1:]) != expected):
                    valid.discard(session)
        # Covers already committed, pre-marker Coach turns after a mismatched
        # restore. Legacy local hints have no AgentHub chat backend field.
        if {"chat_messages","chat_request_ledger"} <= tables:
            q = """SELECT r.session_id,r.client_request_id,r.payload_hash FROM chat_request_ledger r
                   JOIN chat_messages m ON m.id=r.assistant_message_id AND m.session_id=r.session_id
                   WHERE r.status='completed'
                   AND json_extract(m.metadata_json,'$.usage.backend')='agenthub'"""
            for session, key, digest in learning.execute(
                    q + (" AND r.session_id=?" if sid else ""), (sid,) if sid else ()):
                if session in valid and requests.get((session,key), (None,))[0] != digest:
                    valid.discard(session)
    return valid.intersection(row[0] for row in db.execute("SELECT c.session_id" + _BINDING + where, args))


def visible_sessions(owner_id: int) -> set[str]:
    with closing(connect_auth()) as db:
        return _checked_sessions(owner_id, db)


def check_session(owner_id: int, sid: str, db=None) -> None:
    if db is None:
        with closing(connect_auth()) as conn:
            return check_session(owner_id, sid, conn)
    if sid not in _checked_sessions(owner_id, db, sid):
        raise coach_client.not_found()


def check_binding(request, db=None) -> None:
    if db is None:
        with closing(connect_auth()) as conn:
            return check_binding(request, conn)
    row = db.execute(
        "SELECT u.id,u.username,l.grant_id,a.revision"
        + _BINDING + " AND c.conversation_id=? AND c.thread_id=? AND s.subject=?",
        (str(request.conversation_id), str(request.thread_id), str(request.subject)),
    ).fetchone()
    if not row or (row[2] and coach_revocations.blocked(checked_path(row[0], row[1], gate=db), row[2], row[3])):
        raise coach_client.not_found()


def denied() -> AIServiceError:
    return AIServiceError("learning_consent_required", "尚未授权读取学习数据，请在「记忆与授权」中开启。",
                          status=HTTPStatus.FORBIDDEN)


def profile_gate(grant_id: str) -> str:
    # A stale tab cannot enable a different grant. Never send the actual grant ID.
    return hashlib.sha256(("profile-opt-in/" + grant_id).encode()).hexdigest()


def settings(owner_id: int) -> dict:
    with closing(connect_auth()) as db:
        row = db.execute(
            """SELECT g.grant_id IS NOT NULL,
                      (SELECT COUNT(*) FROM coach_learning_sessions l WHERE l.subject=s.subject
                       AND l.revoked_at IS NOT NULL AND l.delivered_at IS NULL),
                      g.grant_id,p.revision,u.username,
                      (SELECT COUNT(*) FROM coach_pending_markers m WHERE m.user_id=u.id)
               FROM users u LEFT JOIN coach_subjects s ON u.id=s.user_id
               LEFT JOIN coach_learning_grants g ON u.id=g.user_id
               LEFT JOIN coach_profile_access p ON p.grant_id=g.grant_id
               WHERE u.id=? AND u.is_active=1""", (owner_id,),
        ).fetchone()
    if row is None:
        raise coach_client.not_found()
    enabled = bool(row[0]) and not coach_revocations.blocked(checked_path(owner_id, row[4]), row[2], row[3])
    return {"enabled": enabled, "pending": row[1] + row[5],
            "profile": enabled and bool(row[3]), "profile_gate": profile_gate(row[2]) if enabled and not row[3] else None,
            "available": os.environ.get("IF_CHAT_BACKEND") == "agenthub"}


def change_access(owner_id: int, enable: bool) -> None:
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        user = db.execute("SELECT username FROM users WHERE id=? AND is_active=1", (owner_id,)).fetchone()
        if not user:
            raise coach_client.not_found()
        if enable:
            if not coach_client.new_sessions_use_coach():
                raise coach_client.unavailable()
            previous = db.execute(
                "SELECT g.grant_id,p.revision FROM coach_learning_grants g "
                "LEFT JOIN coach_profile_access p ON p.grant_id=g.grant_id WHERE user_id=?", (owner_id,)
            ).fetchone()
            if previous and coach_revocations.blocked(checked_path(owner_id, user[0], gate=db), *previous):
                coach_revocations.withdraw(db, owner_id)
            db.execute("INSERT INTO coach_learning_grants(user_id,grant_id) VALUES (?,?) "
                       "ON CONFLICT(user_id) DO NOTHING", (owner_id, str(uuid4())))
        else:
            # The same transaction marks every affected conversation revoked.
            coach_revocations.withdraw(db, owner_id)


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

    if owner_id is None:
        from interview_forge.ai.chat.coach_voice import expire_panels
        await asyncio.to_thread(expire_panels)
    await asyncio.to_thread(coach_revocations.retry, owner_id)
    if os.environ.get("IF_COACH_TOKEN"):
        rows = await asyncio.to_thread(_outbox, owner_id)
        await asyncio.gather(*(deliver(row) for row in rows))
