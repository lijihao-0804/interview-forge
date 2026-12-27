"""Authenticated, single-use voice turns. Private identities never reach the browser."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from contextlib import closing
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from interview_forge.ai.chat import coach_bindings, coach_client
from interview_forge.ai.errors import AIServiceError
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import _session_digest, connect_auth

PANEL_SECONDS = 15 * 60
TICKET_SECONDS = 15
CONTINUOUS_LIMIT = 6


class Denied(Exception):
    pass


class Busy(Exception):
    pass


def enabled() -> bool:
    if os.environ.get("IF_VOICE_ENABLED") != "1":
        return False
    try:
        coach_client.require_generation()
        coach_client.base_url()
        return True
    except AIServiceError:
        return False


def _can_sign_sources() -> bool:
    try:
        coach_client.voice_source_key()
        return True
    except AIServiceError:
        return False


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def handle(value) -> bool:
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{32}", value))


def close_login(cookie: str) -> None:
    with closing(connect_auth()) as db:
        db.execute("DELETE FROM coach_voice_panels WHERE login=?", (_session_digest(cookie),))


def expire_panels() -> None:
    with closing(connect_auth()) as db:
        db.execute("""DELETE FROM coach_voice_panels WHERE expires<=? OR NOT EXISTS (
                   SELECT 1 FROM sessions s WHERE s.token=login AND s.expires_at>?)""",
                   (int(time.time()), server_runtime.now_iso()))


def _live(db, owner: int, login: str) -> None:
    if not db.execute("""SELECT 1 FROM sessions s JOIN users u ON s.user_id=u.id
        WHERE s.token=? AND u.id=? AND u.is_active=1 AND s.expires_at>?""",
                      (login, owner, server_runtime.now_iso())).fetchone():
        raise Denied()


def manage(owner: int, cookie: str, body: dict | None) -> dict:
    login = _session_digest(cookie)
    # This page-local guard detects a cookie replacement between disclosure and opt-in.
    scope = _hash("voice-scope/" + cookie)[:32]
    now = int(time.time())
    with closing(connect_auth()) as db, db:
        probe = body is not None and body.get("op") == "check"
        db.execute("BEGIN" if body is None or probe else "BEGIN IMMEDIATE")
        _live(db, owner, login)
        if body is None:
            active = db.execute("SELECT 1 FROM coach_voice_panels WHERE user_id=? AND expires>?",
                                (owner, now)).fetchone()
            available = enabled()
            return {"available": available, "active": bool(active), "scope": scope,
                    "project_available": available and _can_sign_sources()}
        if body == {"op": "revoke", "scope": scope}:
            db.execute("DELETE FROM coach_voice_panels WHERE user_id=?", (owner,))
            return {"closed": True}
        if set(body) == {"op", "panel"} and handle(body["panel"]) and body["op"] == "close":
            db.execute("DELETE FROM coach_voice_panels WHERE user_id=? AND login=? AND panel=?",
                       (owner, login, _hash(body["panel"])))
            return {"closed": True}
        if not enabled():
            raise Denied()
        opening = {"op": "open", "consent": True, "scope": scope}
        continuous = body == {**opening, "continuous": True} and body.get("continuous") is True
        if (body == opening or continuous) and body["consent"] is True:
            db.execute("DELETE FROM coach_voice_panels WHERE user_id=? AND expires<=?", (owner, now))
            if db.execute("SELECT 1 FROM coach_voice_panels WHERE user_id=?", (owner,)).fetchone():
                raise Busy()
            panel, sid = secrets.token_hex(16), "voice_" + uuid4().hex
            coach_bindings.create_mapping(db, owner, sid)
            db.execute("""INSERT INTO coach_voice_panels(user_id,login,session_id,panel,expires,continuous_left)
                          VALUES (?,?,?,?,?,?)""", (owner, login, sid, _hash(panel), now + PANEL_SECONDS,
                                                   CONTINUOUS_LIMIT if continuous else None))
            return {"panel": panel, "expires_in": PANEL_SECONDS}
        if set(body) != {"op", "panel"} or body["op"] not in ("ticket", "check") or not handle(body["panel"]):
            raise Denied()
        args = (owner, login, _hash(body["panel"]), now)
        row = db.execute("""SELECT active,ticket_until,continuous_left,practice_left FROM coach_voice_panels
                            WHERE user_id=? AND login=? AND panel=? AND expires>?""", args).fetchone()
        if not row:
            raise Denied()
        if probe:
            return {"active": True}
        if row["continuous_left"] == 0 or row["practice_left"] == 0:
            raise Denied()
        if row["active"] or (row["ticket_until"] or 0) > now:
            raise Busy()
        ticket = secrets.token_hex(16)
        db.execute("UPDATE coach_voice_panels SET ticket=?,ticket_until=? WHERE user_id=?",
                   (_hash(ticket), now + TICKET_SECONDS, owner))
        return {"ticket": ticket}


class _PracticeSources:
    """Short-lived per socket, shared by the two pumps and their monitor."""

    def __init__(self):
        self.refs = None
        self.repository_ref = None
        self.revoked = False
        self._next = 0.0
        self._document_epoch = None
        self._lock = threading.Lock()

    def check_documents(self, owner, gate, *, force, epoch):
        if self.refs is None:
            return
        with self._lock:
            if self.revoked:
                raise Denied()
            now = time.monotonic()
            if not force and self._document_epoch == epoch and now < self._next:
                return
            try:
                from interview_forge.services.personal_documents import verify_current

                verify_current(owner, self.refs, gate)
            except (ValueError, AIServiceError, ImportError):
                self.revoked = True
                raise Denied() from None
            self._document_epoch = epoch
            self._next = now + 1


@dataclass(frozen=True)
class Turn:
    owner: int
    login: str
    sid: str
    binding: coach_bindings.CoachRequest
    continuous: bool = False
    _sources: _PracticeSources = field(default_factory=_PracticeSources, compare=False, repr=False)

    def deny_sources(self) -> None:
        self._sources.revoked = True
        raise Denied() from None

    def _check_repository(self, *, refresh=False, gate=None):
        if self._sources.revoked:
            raise Denied()
        ref = self._sources.repository_ref
        if ref is None:
            return
        try:
            from interview_forge.services import repository_access

            if refresh:
                return repository_access.validate(self.login, ref)
            else:
                repository_access.local(self.login, ref, gate=gate)
        except (AIServiceError, ValueError, ImportError):
            self.deny_sources()

    def check(self, *, force=True) -> None:
        if not enabled():
            raise Denied()
        with closing(connect_auth()) as db:
            check_documents = self._sources.refs is not None
            if check_documents:
                db.execute("BEGIN")
            b = self.binding
            panel = db.execute("""SELECT v.document_epoch FROM coach_voice_panels v
                    JOIN sessions s ON s.token=v.login AND s.user_id=v.user_id
                    JOIN users u ON u.id=v.user_id AND u.is_active=1
                    JOIN coach_conversations c ON c.session_id=v.session_id AND c.user_id=u.id
                    JOIN coach_subjects p ON p.user_id=u.id
                    WHERE v.user_id=? AND v.login=? AND v.session_id=? AND v.active=?
                      AND v.expires>? AND s.expires_at>? AND c.conversation_id=? AND p.subject=?
                      AND NOT EXISTS (SELECT 1 FROM coach_learning_sessions l WHERE l.session_id=v.session_id)""",
                    (self.owner, self.login, self.sid, b.client_token, int(time.time()), server_runtime.now_iso(),
                     str(b.conversation_id), str(b.subject))).fetchone()
            if panel is None:
                raise Denied()
            if check_documents:
                self._sources.check_documents(self.owner, db, force=force, epoch=panel[0])
            # Use the open login gate for a remembered GitHub grant too.
            # Never cache this check or make network requests per audio packet.
            self._check_repository(gate=db)

    def _practice_row(self, db, stamp):
        row = db.execute("""SELECT practice_digest, practice_left, continuous_left, document_epoch
            FROM coach_voice_panels WHERE user_id=? AND login=? AND session_id=? AND active=?""",
            (self.owner, self.login, self.sid, self.binding.client_token)).fetchone()
        if row is None:
            raise Denied()
        if row[0] is not None and not hmac.compare_digest(stamp, row[0]):
            # A tagged digest lets us close a repository panel even if a later
            # client omits both the locator and the entire interview frame.
            if row[0].startswith("v2:") or stamp.startswith("v2:"):
                self.deny_sources()
            raise Denied()
        return row

    def lock_practice(self, encoded: str | None, refs: list[dict] | None = None,
                      repository_ref: str | None = None) -> str | None:
        """Pin plain voice or the exact authorized field set before the first PCM.

        The panel row holds only a per-session keyed digest and remaining turns.
        An unstarted ordinary panel cannot be upgraded after its first audio.
        """
        stamp = ""
        scope_digest = None
        if repository_ref is not None:
            from interview_forge.services.repository_access import guard_summary

            if encoded is None:
                self.deny_sources()
            try:
                guard_summary(self.login, repository_ref, encoded)
                material = json.loads(encoded)["material"]
            except (AIServiceError, ValueError):
                self.deny_sources()
        if refs is not None:
            if encoded is None:
                raise Denied()
            # Object field order is immaterial. Array order binds the selected
            # sources. Neither the locators nor the brief enter the auth DB.
            canonical = json.dumps(refs, sort_keys=True, separators=(",", ":"))
            encoded = f"documents-v1\n{canonical}\n{encoded}"
        if repository_ref is not None:
            encoded = f"repository-v1\n{repository_ref}\n{encoded}"
        if encoded is not None:
            stamp = hmac.new(coach_client._token().encode(),
                             f"voice-practice-v1\n{self.sid}\n{encoded}".encode(), hashlib.sha256).hexdigest()
        if repository_ref is not None:
            stamp = "v2:" + stamp
            # Check the existing pin before a potentially slow access refresh.
            # No auth connection or transaction spans that call. Recheck the
            # login, active turn and local grant before consuming a round.
            with closing(connect_auth()) as db:
                _live(db, self.owner, self.login)
                self._practice_row(db, stamp)
            self._sources.repository_ref = repository_ref
            source = self._check_repository(refresh=True)
            scope_digest = source.scope_digest(self.owner, material)
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = self._practice_row(db, stamp)
            if refs is not None or repository_ref is not None:
                _live(db, self.owner, self.login)
                self._sources.refs = refs
                self._sources.check_documents(self.owner, db, force=True, epoch=row[3])
                self._check_repository(gate=db)
            if row[0] is None:
                # At most twelve questions and one spoken wrap-up. The
                # shorter continuous limit still applies, including wrap-up.
                left = (row[2] if self.continuous else 12) if stamp else None
                db.execute("UPDATE coach_voice_panels SET practice_digest=?,practice_left=? WHERE session_id=?",
                           (stamp, left, self.sid))
            elif stamp:
                if not row[1]:
                    raise Denied()
                db.execute("UPDATE coach_voice_panels SET practice_left=practice_left-1 WHERE session_id=?",
                           (self.sid,))
        return scope_digest

    def finish_practice(self) -> None:
        with closing(connect_auth()) as db:
            db.execute("""UPDATE coach_voice_panels SET practice_left=0
                WHERE user_id=? AND login=? AND session_id=? AND active=?""",
                (self.owner, self.login, self.sid, self.binding.client_token))

    def reconcile_put(self) -> None:
        # A DELETE may have been acknowledged before the in-flight PUT completed.
        with closing(connect_auth()) as db:
            db.execute("""UPDATE coach_learning_sessions SET delivered_at=NULL
                       WHERE session_id=? AND conversation_id=? AND revoked_at IS NOT NULL""",
                       (self.sid, str(self.binding.conversation_id)))

    def release(self) -> None:
        with closing(connect_auth()) as db:
            if self._sources.revoked:
                # This invokes the existing panel revocation trigger. A later
                # re-enable must not resurrect this interrupted interview.
                db.execute("DELETE FROM coach_voice_panels WHERE user_id=? AND session_id=? AND active=?",
                           (self.owner, self.sid, self.binding.client_token))
                return
            db.execute("UPDATE coach_voice_panels SET active=NULL WHERE session_id=? AND active=?",
                       (self.sid, self.binding.client_token))


def consume(owner: int, cookie: str, ticket: str) -> Turn:
    if not enabled() or not handle(ticket):
        raise Denied()
    login, now = _session_digest(cookie), int(time.time())
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        _live(db, owner, login)
        row = db.execute("""SELECT v.session_id,s.subject,c.conversation_id,c.thread_id,v.continuous_left
            FROM coach_voice_panels v JOIN coach_subjects s ON s.user_id=v.user_id
            JOIN coach_conversations c ON c.session_id=v.session_id AND c.user_id=v.user_id
            WHERE v.user_id=? AND v.login=? AND v.ticket=? AND v.ticket_until>? AND v.expires>?
              AND (v.continuous_left IS NULL OR v.continuous_left>0)
              AND (v.practice_left IS NULL OR v.practice_left>0)
              AND v.active IS NULL AND NOT EXISTS (
                  SELECT 1 FROM coach_learning_sessions l WHERE l.session_id=v.session_id)""",
            (owner, login, _hash(ticket), now, now)).fetchone()
        if not row:
            raise Denied()
        request_id = secrets.token_hex(16)
        db.execute("""UPDATE coach_voice_panels SET ticket=NULL,ticket_until=NULL,active=?,started=1,
                      continuous_left=continuous_left-1
                      WHERE session_id=?""", (request_id, row[0]))
        return Turn(owner, login, row[0], coach_bindings.CoachRequest(
            UUID(row[1]), UUID(row[2]), UUID(row[3]) if row[3] else None, request_id),
            continuous=row[4] is not None)
