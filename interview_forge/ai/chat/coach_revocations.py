"""Keep consent withdrawals observable after an auth-only restore.

The caller serializes consent changes with the auth write gate. Write a
one-way marker to the verified learning DB before committing auth. A partial
commit can only restrict access. Failed mirrors remain queued on the auth side.
"""
from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path


def _digest(value: str) -> str:
    return hashlib.sha256(("if-coach-invalid/v1/" + value).encode()).hexdigest()


def invalid(db, grant: str | None, revision: str | None = None) -> bool:
    if not grant:
        return False
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_coach_revocations'").fetchone():
        return False
    return bool(db.execute("SELECT 1 FROM chat_coach_revocations WHERE digest IN (?,?)",
                           (_digest(grant), _digest(revision) if revision else None)).fetchone())


def blocked(path: Path, grant: str, revision: str | None = None) -> bool:
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        return invalid(db, grant, revision)


def _write(gate, owner: int, markers: list[str]) -> None:
    name = gate.execute("SELECT username FROM users WHERE id=?", (owner,)).fetchone()[0]
    path = checked_path(owner, name, gate=gate)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=rw", uri=True, timeout=1)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        binding = gate.execute("SELECT binding FROM learning_db_owners WHERE user_id=?", (owner,)).fetchone()
        tag = db.execute("SELECT binding FROM if_learning_owner WHERE singleton=1").fetchone()
        if not binding or not tag or binding[0] != tag[0]:
            raise PermissionError("unverified learning store")
        db.execute("CREATE TABLE IF NOT EXISTS chat_coach_revocations(digest TEXT PRIMARY KEY NOT NULL)")
        db.executemany("INSERT OR IGNORE INTO chat_coach_revocations VALUES(?)", [(m,) for m in markers])


def _flush(gate, owner: int) -> None:
    markers = [r[0] for r in gate.execute("SELECT digest FROM coach_pending_markers WHERE user_id=?", (owner,))]
    if not markers:
        return
    try:
        _write(gate, owner, markers)
    except (sqlite3.Error, OSError, ValueError):
        # Never roll back the actual withdrawal because its mirror is busy.
        return
    gate.execute("DELETE FROM coach_pending_markers WHERE user_id=?", (owner,))


def invalidate(gate, owner: int, value: str) -> None:
    gate.execute("INSERT OR IGNORE INTO coach_pending_markers(user_id,digest) VALUES(?,?)",
                 (owner, _digest(value)))
    _flush(gate, owner)


def withdraw(gate, owner: int) -> None:
    row = gate.execute("SELECT grant_id FROM coach_learning_grants WHERE user_id=?", (owner,)).fetchone()
    if row:
        gate.execute("DELETE FROM coach_learning_grants WHERE user_id=?", (owner,))
        invalidate(gate, owner, row[0])


def retry(owner: int | None = None) -> None:
    with closing(connect_auth()) as gate:
        rows = gate.execute("SELECT DISTINCT user_id FROM coach_pending_markers "
                            "WHERE (? IS NULL OR user_id=?) ORDER BY user_id LIMIT 8", (owner, owner)).fetchall()
        for (uid,) in rows:
            with gate:
                gate.execute("BEGIN IMMEDIATE")
                _flush(gate, uid)
