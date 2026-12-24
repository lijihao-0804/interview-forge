"""Operator-side only. Never mount this reader on an HTTP endpoint."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from .batch import require


def one(db, query, *args):
    rows = db.execute(query, args).fetchmany(2)
    require(len(rows) == 1, "scope")
    return rows[0]


def reader(path):
    require(path.is_file() and not path.is_symlink(), "scope")
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


@dataclass(frozen=True, repr=False)
class Roster:
    """Created out of band, exclusively from this run's freshly provisioned users."""

    auth: Path
    users: Path
    accounts: tuple[tuple[int, str], ...]

    def __post_init__(self):
        require(
            len(self.accounts) >= 2
            and len(set(dict(self.accounts))) == len(self.accounts)
            and len({name for _, name in self.accounts}) == len(self.accounts)
            and all(re.fullmatch(r"ifev3_[0-9a-f]{18}", n) for _, n in self.accounts),
            "identity",
        )

    def read(self, name, *, sid=None, key=None, panel=None):
        require((panel is None) != (sid is None), "scope")
        uid = next((i for i, n in self.accounts if n == name), None)
        require(uid is not None, "identity")
        with reader(self.auth) as db:
            db.execute("BEGIN")
            one(
                db, "SELECT 1 FROM users WHERE id=? AND username=? AND is_active=1 AND role='user'", uid, name
            )
            if panel is not None:
                require(key is None, "scope")
                sid, active = one(
                    db,
                    """SELECT session_id,active FROM coach_voice_panels
                    WHERE user_id=? AND panel=?""",
                    uid,
                    sha256(panel.encode()).hexdigest(),
                )
            subject, cid, thread = one(
                db,
                """SELECT p.subject,c.conversation_id,c.thread_id
                FROM coach_conversations c JOIN coach_subjects p ON c.user_id=p.user_id
                WHERE c.user_id=? AND c.session_id=? AND NOT EXISTS (
                SELECT 1 FROM coach_learning_sessions WHERE session_id=c.session_id)""",
                uid,
                sid,
            )
            result = {
                "subject_id": str(UUID(subject)),
                "conversation_id": str(UUID(cid)),
                "thread_id": thread,
            }
            if panel is not None:
                require(sid.startswith("voice_"), "scope")
                return dict(result, voice_singleton=True, request_id=active)
            require(re.fullmatch(r"coach_[0-9a-f]{32}", sid), "scope")
            if key is None:
                one(db, "SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM coach_requests WHERE session_id=?)", sid)
                return result
            (binding,) = one(db, "SELECT binding FROM learning_db_owners WHERE user_id=?", uid)
            folder = self.users / name
            require(folder.resolve().parent == self.users.resolve() and not folder.is_symlink(), "scope")
            with reader(folder / "hot100-study.db") as local:
                local.execute("BEGIN")
                one(local, "SELECT 1 FROM if_learning_owner WHERE singleton=1 AND binding=?", binding)
                status, quota, attempts, msg, count = one(
                    local,
                    """SELECT l.status,l.quota_state,l.attempt_count,
                    m.content,(SELECT COUNT(*) FROM chat_messages WHERE session_id=l.session_id AND role='assistant')
                    FROM chat_request_ledger l LEFT JOIN chat_messages m ON m.id=l.assistant_message_id
                    AND m.session_id=l.session_id AND m.role='assistant'
                    WHERE l.session_id=? AND l.client_request_id=?""",
                    sid,
                    key,
                )
                require(attempts == 1, "duplicate")
                result.update(assistant_messages=count, attempts=attempts, quota_state=quota)
                if status == "interrupted":
                    require(count == 0 and msg is None, "duplicate")
                    result["interrupted"] = True
                else:
                    require(status == "completed" and count == 1 and isinstance(msg, str), "duplicate")
                    result["final_sha256"] = sha256(msg.encode()).hexdigest()
            rows = db.execute(
                """SELECT r.run_id,r.turn_id,r.version_id FROM coach_requests q
                LEFT JOIN coach_runs r ON q.client_token=r.client_token
                WHERE q.session_id=? AND q.client_request_id=?""",
                (sid, key),
            ).fetchall()
            if rows:
                require(len(rows) == 1, "scope")
                run, turn, version = rows[0]
                if run:
                    result.update(run_id=str(UUID(run)), turn_id=str(UUID(turn)), version_id=version)
            return result
