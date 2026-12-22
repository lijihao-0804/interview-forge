"""Check an independent owner binding on each personal learning database."""
from __future__ import annotations

import hashlib
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import connect_auth, user_db_path


class OwnershipConflict(PermissionError):
    def __init__(self):
        super().__init__("学习库归属无法核实，已暂停读写。请联系管理员核对成组备份。")


def snapshot_digest(db: sqlite3.Connection) -> str:
    """Compare a verified SQLite backup to its source, ignoring mutable header counters."""
    data = db.serialize()
    return hashlib.sha256(data[:24] + data[28:40] + data[44:92] + data[96:]).hexdigest()


def _account(auth, name, uid=None):
    row = auth.execute(
        """SELECT u.id, o.binding, a.snapshot FROM users u
           LEFT JOIN learning_db_owners o ON u.id=o.user_id
           LEFT JOIN learning_db_admissions a ON u.id=a.user_id
           WHERE u.username=?""", (name,),
    ).fetchone()
    if not row or (uid is not None and uid != row[0]):
        raise OwnershipConflict()
    return row


def _matches(connection, expected):
    if not expected:
        raise OwnershipConflict()
    try:
        row = connection.execute("SELECT binding FROM if_learning_owner WHERE singleton=1").fetchone()
    except sqlite3.DatabaseError:
        raise OwnershipConflict() from None
    if not row or row[0] != expected:
        raise OwnershipConflict()


def _can_enroll(auth, db, uid, snapshot):
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "if_learning_owner" in tables:
        return False  # Auth was restored without its partner. Never replace an existing tag.
    known = set()
    if "chat_sessions" in tables:
        for (sid,) in db.execute("SELECT id FROM chat_sessions WHERE id GLOB 'coach_*'"):
            row = auth.execute("SELECT user_id FROM coach_conversations WHERE session_id=?", (sid,)).fetchone()
            if row:
                known.add(row[0])
    if known - {uid}:
        return False
    if snapshot:
        return snapshot_digest(db) == snapshot
    if not tables:
        return not auth.execute("SELECT 1 FROM coach_conversations WHERE user_id=?", (uid,)).fetchone()
    return known == {uid}


def _enroll(auth, db, name, uid):
    # Locks always follow the same order as Coach finalization. A crash between
    # commits leaves a one-sided binding and requires offline verification.
    auth.execute("BEGIN IMMEDIATE")
    uid, binding, snapshot = _account(auth, name, uid)
    if binding:
        _matches(db, binding)
        return
    db.execute("BEGIN IMMEDIATE")
    if not _can_enroll(auth, db, uid, snapshot):
        raise OwnershipConflict()
    binding = secrets.token_hex(32)
    db.execute("""CREATE TABLE if_learning_owner (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), binding TEXT NOT NULL CHECK(length(binding)=64)
    )""")
    db.execute("INSERT INTO if_learning_owner VALUES(1,?)", (binding,))
    auth.execute("INSERT INTO learning_db_owners VALUES(?,?)", (uid, binding))
    auth.execute("DELETE FROM learning_db_admissions WHERE user_id=?", (uid,))
    db.commit()
    auth.commit()


def validate_connection(path: Path, connection: sqlite3.Connection, *, initialize=False, discovery=False) -> bool:
    """Guard the actual handle before schema writes, background work and exports."""
    if path.name != "hot100-study.db" or path.parent.parent != server_runtime.USERS_DIR:
        return True
    name = path.parent.name
    if user_db_path(name) != path:
        raise OwnershipConflict()
    with closing(connect_auth()) as auth:
        uid, binding, expected = _account(auth, name)
        if binding:
            _matches(connection, binding)
        elif (initialize or discovery) and expected and snapshot_digest(connection) == expected:
            # Admin lists and recovery scans must never enroll a batch of
            # accounts. Only a personal request may consume this admission.
            connection.execute("PRAGMA query_only=ON")
            return False
        elif initialize and not connection.execute("SELECT 1 FROM sqlite_master").fetchone():
            _enroll(auth, connection, name, uid)
        else:
            raise OwnershipConflict()
    return True


def checked_path(user_id: int, username: str, *, gate=None) -> Path:
    """Check before caches or SQL. Only the request boundary may enroll an old file."""
    path = user_db_path(username)
    if gate is None:
        with closing(connect_auth()) as auth:
            _, binding, expected = _account(auth, username, user_id)
            if not binding:
                if not path.is_file():
                    if expected:
                        raise OwnershipConflict()
                    path.parent.mkdir(parents=True, exist_ok=True)
                with closing(sqlite3.connect(path, timeout=5)) as db:
                    _enroll(auth, db, username, user_id)
                return path
    else:
        _, binding, _ = _account(gate, username, user_id)
    if not path.is_file() or not binding:
        raise OwnershipConflict()
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        _matches(db, binding)
    return path


def personal_db(user) -> Path:
    return checked_path(int(user["id"]), str(user["username"]))
