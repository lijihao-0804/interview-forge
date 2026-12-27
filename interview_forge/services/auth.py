"""Authentication, sessions, registration and account administration.

This module owns the account rules while resolving deployment/test state from
the server assembly lazily.  In particular, auth initialization remains a
single process-wide state machine and all existing server symbols are
re-exported by the assembly module.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import stat
import threading
import unicodedata
from contextlib import closing, suppress
from datetime import datetime, timedelta
from pathlib import Path
from typing import Mapping

from interview_forge.core.paths import DATA_DIR, DB_PATH, USERS_DIR
from interview_forge.core.runtime import server_runtime
from interview_forge.core.roles import effective_role, role_fields

_LAST_SEEN_TS: dict[int, float] = {}
_LAST_SEEN_LOCK = threading.Lock()
_LAST_SEEN_INTERVAL = 60.0
_SESSION_HASH_RE = re.compile(r"^[0-9a-f]{64}$")

_NICKNAME_MAX = 16
_NICKNAME_WORDLIST_PATH = DATA_DIR / "nickname_banned_words.txt"
_NICKNAME_LEET_MAP = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "6": "g", "7": "t", "8": "b", "9": "g",
    "@": "a", "$": "s",
})
_NICKNAME_TRADITIONAL_MAP = str.maketrans({
    "爺": "爷", "媽": "妈", "妳": "你", "兒": "儿", "孫": "孙", "腦": "脑", "殘": "残",
    "廢": "废", "東": "东", "畜": "畜",
})
_NICKNAME_REPEAT_RE = re.compile(r"(.)\1+")
_NICKNAME_TARGETED_RE = re.compile(
    r"(?:[\u4e00-\u9fffA-Za-z0-9]{1,12}(?:的|是|叫|当|做|为)|"
    r"(?:我|你|他|她)(?:是|叫|当|做|为)?(?:你|我|他|她)?)"
    r"(?:爹地|爸比|爸爸|爹爹|爹|妈咪|妈妈|妈|爷爷|爷|儿子|孙子|祖宗)"
)
_NICKNAME_FALLBACK_WORDS = (
    "傻逼", "傻比", "傻币", "煞笔", "沙比", "脑残", "弱智", "智障", "垃圾", "废物",
    "狗东西", "狗日", "畜生", "杂种", "贱人", "婊子", "臭婊", "妈的", "他妈", "他妈的",
    "操你妈", "草泥马", "日你妈", "去你妈", "干你娘",
    "shabi", "sabi", "shaibi", "naocan", "ruozhi", "zhizhang", "feiwu", "laji", "goutongxi",
    "zazhong", "jianren", "biaozi", "nima", "nmsl", "cnm", "caonima", "qunima", "ganniang",
    "fuck", "shit", "bitch", "爹地", "爸比", "die", "diedi", "diedie", "baba", "babi", "mami", "yeye", "erzi", "sunzi", "zuzong", "laozi",
)


def _nickname_key(value: str) -> str:
    value = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", value)).casefold()
    value = value.translate(_NICKNAME_TRADITIONAL_MAP).translate(_NICKNAME_LEET_MAP)
    return "".join(
        ch for ch in value
        if unicodedata.category(ch) != "Mn" and (ch.isalnum() or "\u4e00" <= ch <= "\u9fff")
    )


def _nickname_compact_key(value: str) -> str:
    return _NICKNAME_REPEAT_RE.sub(r"\1", _nickname_key(value))


class _NicknameTrie:
    _END = "\0"

    def __init__(self, words: tuple[str, ...]):
        self.root: dict[str, object] = {}
        for word in words:
            node = self.root
            for char in word:
                node = node.setdefault(char, {})  # type: ignore[assignment]
            node[self._END] = word

    def find(self, value: str) -> str:
        for start in range(len(value)):
            node: dict[str, object] = self.root
            for char in value[start:]:
                child = node.get(char)
                if not isinstance(child, dict):
                    break
                node = child
                matched = node.get(self._END)
                if isinstance(matched, str):
                    return matched
        return ""


def _load_nickname_words() -> tuple[str, ...]:
    words = list(_NICKNAME_FALLBACK_WORDS)
    try:
        lines = _NICKNAME_WORDLIST_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    for line in lines:
        word = line.split("#", 1)[0].strip()
        if word:
            words.append(word)
    normalized = {_nickname_compact_key(word) for word in words}
    normalized.discard("")
    return tuple(sorted(normalized, key=lambda word: (-len(word), word)))


_NICKNAME_BANNED_KEYS = _load_nickname_words()
_NICKNAME_MATCHER = _NicknameTrie(_NICKNAME_BANNED_KEYS)
_NICKNAME_COMPACT_MATCHER = _NicknameTrie(_NICKNAME_BANNED_KEYS)


def validate_nickname(nickname: str) -> str:
    nickname = nickname.strip()
    if not (1 <= len(nickname) <= _NICKNAME_MAX):
        raise ValueError(f"昵称需为 1~{_NICKNAME_MAX} 个字符")
    key = _nickname_key(nickname)
    compact_key = _nickname_compact_key(nickname)
    if _NICKNAME_MATCHER.find(key) or _NICKNAME_COMPACT_MATCHER.find(compact_key):
        raise ValueError("昵称包含不当或攻击性内容，请换一个昵称")
    if _NICKNAME_TARGETED_RE.search(key):
        raise ValueError("昵称包含针对他人的侮辱或疑似谐音变体，请换一个昵称")
    return nickname


def reset_invalid_nicknames(connection: sqlite3.Connection) -> int:
    changed = 0
    rows = connection.execute(
        "SELECT id, username, nickname FROM users WHERE COALESCE(nickname, '') <> ''"
    ).fetchall()
    for row in rows:
        try:
            validate_nickname(str(row["nickname"]))
        except ValueError:
            connection.execute("UPDATE users SET nickname = ? WHERE id = ?", (row["username"], row["id"]))
            changed += 1
    return changed


LEARNING_OWNER_SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_db_owners (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    binding TEXT NOT NULL UNIQUE CHECK(length(binding)=64)
);
CREATE TABLE IF NOT EXISTS learning_db_admissions (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    snapshot TEXT NOT NULL CHECK(length(snapshot)=64)
);
"""

AUTH_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    email TEXT,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    last_login TEXT,
    ai_daily_limit INTEGER CHECK (ai_daily_limit IS NULL OR (ai_daily_limit >= 0 AND ai_daily_limit <= 100))
);
-- The on-disk learning namespace is the username. Never hand an old path
-- or a recycled numeric identity to a later registration, even after restore.
CREATE TABLE IF NOT EXISTS retired_learning_accounts (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE
);
CREATE TRIGGER IF NOT EXISTS reserve_deleted_learning_account AFTER DELETE ON users
BEGIN
    INSERT OR IGNORE INTO retired_learning_accounts(id,username) VALUES(OLD.id,OLD.username);
END;
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_sessions_expiry ON sessions(expires_at);
-- An opt-in GitHub App connection is account-scoped. Its encrypted token
-- pair is never part of a user's learning DB or downloadable study history.
CREATE TABLE IF NOT EXISTS github_connections (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    generation TEXT NOT NULL,
    sealed BLOB,
    rotating TEXT
);
CREATE TRIGGER IF NOT EXISTS github_connection_disabled AFTER UPDATE OF is_active ON users
WHEN NEW.is_active=0
BEGIN
    DELETE FROM github_connections WHERE user_id=NEW.id;
END;
-- Private integration identifiers must stay out of downloadable learning DBs.
CREATE TABLE IF NOT EXISTS coach_subjects (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    subject TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS coach_conversations (
    session_id TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER NOT NULL REFERENCES coach_subjects(user_id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL UNIQUE,
    thread_id TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS ix_coach_conversations_user ON coach_conversations(user_id);
-- Independent, account-wide planning allowance. No prompts or plan contents.
CREATE TABLE IF NOT EXISTS coach_intent_attempts (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('reserved','received','unknown','discarded')),
    input_tokens INTEGER,
    output_tokens INTEGER,
    PRIMARY KEY (user_id, day_key, request_hash)
);
CREATE TABLE IF NOT EXISTS coach_legacy_sessions (
    session_id TEXT PRIMARY KEY NOT NULL REFERENCES coach_conversations(session_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS coach_requests (
    session_id TEXT NOT NULL REFERENCES coach_conversations(session_id) ON DELETE CASCADE,
    client_request_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    client_token TEXT NOT NULL UNIQUE,
    PRIMARY KEY (session_id, client_request_id)
);
CREATE TABLE IF NOT EXISTS coach_runs (
    client_token TEXT PRIMARY KEY NOT NULL REFERENCES coach_requests(client_token) ON DELETE CASCADE,
    run_id TEXT NOT NULL UNIQUE,
    turn_id TEXT NOT NULL UNIQUE,
    version_id TEXT
);
-- Private proposal receipts. Only the independently allocated action_id
-- appears in the user's chat DB. No commands, arguments or credentials here.
CREATE TABLE IF NOT EXISTS coach_proposals (
    client_token TEXT PRIMARY KEY NOT NULL REFERENCES coach_requests(client_token) ON DELETE CASCADE,
    proposal_id TEXT NOT NULL UNIQUE,
    action_id TEXT NOT NULL UNIQUE,
    command_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coach_learning_grants (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    grant_id TEXT NOT NULL UNIQUE,
    granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS coach_pending_markers (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    digest TEXT NOT NULL,
    PRIMARY KEY(user_id, digest)
);
-- Independent of the account FK so deletion cannot lose a pending remote revoke.
CREATE TABLE IF NOT EXISTS coach_learning_sessions (
    session_id TEXT PRIMARY KEY NOT NULL,
    subject TEXT NOT NULL,
    conversation_id TEXT NOT NULL UNIQUE,
    grant_id TEXT NOT NULL,
    revoked_at TEXT,
    delivered_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_coach_learning_grant ON coach_learning_sessions(grant_id);
CREATE INDEX IF NOT EXISTS ix_coach_revoke_queue ON coach_learning_sessions(attempts, revoked_at)
    WHERE revoked_at IS NOT NULL AND delivered_at IS NULL;
CREATE TABLE IF NOT EXISTS coach_learning_receipts (
    client_token TEXT PRIMARY KEY NOT NULL REFERENCES coach_requests(client_token) ON DELETE CASCADE,
    facts_hash TEXT NOT NULL
);
-- Separate opt-in: an earlier grant to read progress never enables profiling.
CREATE TABLE IF NOT EXISTS coach_profile_access (
    grant_id TEXT PRIMARY KEY NOT NULL REFERENCES coach_learning_grants(grant_id) ON DELETE CASCADE,
    revision TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS coach_profile_memory (
    grant_id TEXT NOT NULL REFERENCES coach_profile_access(grant_id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL,
    study_date TEXT NOT NULL,
    completion TEXT NOT NULL CHECK(completion IN ('none','independent','assisted')),
    error TEXT NOT NULL CHECK(error IN ('none','boundary','logic','implementation','complexity','syntax')),
    PRIMARY KEY(grant_id,problem_id,study_date)
);
CREATE TABLE IF NOT EXISTS coach_profile_sessions (
    session_id TEXT PRIMARY KEY NOT NULL REFERENCES coach_learning_sessions(session_id) ON DELETE CASCADE
);
CREATE TRIGGER IF NOT EXISTS coach_learning_withdraw AFTER DELETE ON coach_learning_grants
BEGIN
    UPDATE coach_learning_sessions SET revoked_at=CURRENT_TIMESTAMP
    WHERE grant_id=OLD.grant_id AND revoked_at IS NULL;
END;
CREATE TRIGGER IF NOT EXISTS coach_learning_disabled AFTER UPDATE OF is_active ON users
WHEN NEW.is_active=0
BEGIN
    DELETE FROM coach_learning_grants WHERE user_id=NEW.id;
END;
CREATE TRIGGER IF NOT EXISTS coach_learning_unbind BEFORE DELETE ON coach_conversations
BEGIN
    UPDATE coach_learning_sessions SET revoked_at=CURRENT_TIMESTAMP
    WHERE session_id=OLD.session_id AND revoked_at IS NULL;
END;
-- Capture ordinary Coach threads before either side of the FK cascade
-- disappears. Empty grants are tombstones and cannot authorize a disclosure.
CREATE TRIGGER IF NOT EXISTS coach_subject_unbind_v2 BEFORE DELETE ON coach_subjects
BEGIN
    INSERT INTO coach_learning_sessions(session_id,subject,conversation_id,grant_id,revoked_at,delivered_at)
    SELECT c.session_id,OLD.subject,c.conversation_id,'',CURRENT_TIMESTAMP,
           CASE WHEN c.thread_id IS NULL AND NOT EXISTS (
               SELECT 1 FROM coach_requests r WHERE r.session_id=c.session_id) THEN CURRENT_TIMESTAMP END
    FROM coach_conversations c WHERE c.user_id=OLD.user_id
    ON CONFLICT(session_id) DO NOTHING;
END;
CREATE TRIGGER IF NOT EXISTS coach_conversation_unbind_v2 BEFORE DELETE ON coach_conversations
BEGIN
    INSERT INTO coach_learning_sessions(session_id,subject,conversation_id,grant_id,revoked_at,delivered_at)
    SELECT OLD.session_id,s.subject,OLD.conversation_id,'',CURRENT_TIMESTAMP,
           CASE WHEN OLD.thread_id IS NULL AND NOT EXISTS (
               SELECT 1 FROM coach_requests r WHERE r.session_id=OLD.session_id) THEN CURRENT_TIMESTAMP END
    FROM coach_subjects s WHERE s.user_id=OLD.user_id
    ON CONFLICT(session_id) DO NOTHING;
END;
-- A voice panel owns an independent private binding. Only digests of its
-- browser handles are kept. No utterances, audio, transcripts or text history.
CREATE TABLE IF NOT EXISTS coach_voice_panels (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    login TEXT NOT NULL REFERENCES sessions(token) ON DELETE CASCADE,
    session_id TEXT UNIQUE NOT NULL REFERENCES coach_conversations(session_id) ON DELETE CASCADE,
    panel TEXT NOT NULL UNIQUE,
    expires INTEGER NOT NULL,
    ticket TEXT UNIQUE,
    ticket_until INTEGER,
    active TEXT,
    continuous_left INTEGER,
    practice_digest TEXT,
    practice_left INTEGER,
    document_epoch INTEGER NOT NULL DEFAULT 0,
    started INTEGER NOT NULL DEFAULT 0
);
CREATE TRIGGER IF NOT EXISTS coach_voice_cleanup AFTER DELETE ON coach_voice_panels
BEGIN
    -- A PUT can have succeeded even if its response never reached this site.
    INSERT INTO coach_learning_sessions(session_id,subject,conversation_id,grant_id,revoked_at)
    SELECT c.session_id,s.subject,c.conversation_id,'',CURRENT_TIMESTAMP
    FROM coach_conversations c JOIN coach_subjects s ON c.user_id=s.user_id
    WHERE c.session_id=OLD.session_id AND c.user_id=OLD.user_id AND OLD.started=1
    ON CONFLICT(session_id) DO NOTHING;
    DELETE FROM coach_conversations WHERE session_id=OLD.session_id AND user_id=OLD.user_id;
END;
CREATE TABLE IF NOT EXISTS invite_codes (
    code TEXT PRIMARY KEY,
    status TEXT NOT NULL DEFAULT 'unused' CHECK (status IN ('unused', 'used', 'revoked')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    expires_at TEXT,
    used_by INTEGER,
    used_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_invite_status ON invite_codes(status);
CREATE TABLE IF NOT EXISTS registration_send_attempts (
    id INTEGER PRIMARY KEY,
    ip_hash TEXT NOT NULL,
    email_hash TEXT NOT NULL,
    domain_hash TEXT NOT NULL DEFAULT '',
    purpose TEXT NOT NULL DEFAULT 'register',
    requested_at INTEGER NOT NULL,
    completed_at INTEGER,
    status TEXT NOT NULL CHECK (status IN ('reserved', 'sent', 'failed')),
    failure_category TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_registration_attempt_time
    ON registration_send_attempts(requested_at);
CREATE INDEX IF NOT EXISTS ix_registration_attempt_ip
    ON registration_send_attempts(ip_hash, requested_at);
CREATE INDEX IF NOT EXISTS ix_registration_attempt_email
    ON registration_send_attempts(email_hash, requested_at);
CREATE TABLE IF NOT EXISTS registration_email_codes (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    code_salt TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'register',
    user_id INTEGER,
    status TEXT NOT NULL CHECK (status IN ('pending', 'active', 'consumed', 'invalidated')),
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    send_attempt_id INTEGER NOT NULL REFERENCES registration_send_attempts(id),
    consumed_at INTEGER,
    invalidated_at INTEGER
);
CREATE INDEX IF NOT EXISTS ix_registration_code_email
    ON registration_email_codes(email COLLATE NOCASE, id DESC);
CREATE TABLE IF NOT EXISTS public_rate_events (
    id INTEGER PRIMARY KEY,
    namespace TEXT NOT NULL,
    subject_hash TEXT NOT NULL,
    occurred_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_public_rate_events_lookup
    ON public_rate_events(namespace, subject_hash, occurred_at);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY,
    content TEXT NOT NULL,
    username TEXT NOT NULL DEFAULT '',
    contact TEXT NOT NULL DEFAULT '',
    page TEXT NOT NULL DEFAULT '',
    user_agent TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    resolved_note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_feedback_status ON feedback(status, id DESC);
CREATE TABLE IF NOT EXISTS feedback_attachments (
    id INTEGER PRIMARY KEY,
    feedback_id INTEGER REFERENCES feedback(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mime TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    data BLOB NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_feedback_attachments_feedback ON feedback_attachments(feedback_id, id);
CREATE INDEX IF NOT EXISTS ix_feedback_attachments_pending ON feedback_attachments(user_id, feedback_id);
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS avatars (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    mime TEXT NOT NULL,
    data BLOB NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_quota_reset_audit (
    id INTEGER PRIMARY KEY,
    actor_admin_id INTEGER NOT NULL REFERENCES users(id),
    target_user_id INTEGER NOT NULL REFERENCES users(id),
    reset_at TEXT NOT NULL,
    before_used INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS weather_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    mode TEXT NOT NULL CHECK (mode IN ('city', 'geolocation')),
    display_name TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    timezone TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS site_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS code_focus_publication (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL,
    code TEXT NOT NULL,
    language TEXT NOT NULL,
    answers TEXT NOT NULL
);
INSERT OR IGNORE INTO code_focus_publication(id, version, code, language, answers)
VALUES (1, 0, '', 'auto', '');
"""


def connect_auth() -> sqlite3.Connection:
    from interview_forge.db.tuning import configure_connection
    from interview_forge.runtime.shared import mutex

    runtime = server_runtime
    connection = sqlite3.connect(runtime.AUTH_DB_PATH, timeout=10, isolation_level=None)
    connection.row_factory = sqlite3.Row
    configure_connection(connection, auth=True)
    connection.execute("PRAGMA foreign_keys = ON")
    if not runtime._AUTH_READY:
        with runtime._AUTH_LOCK, mutex("schema", str(Path(runtime.AUTH_DB_PATH).resolve())):
            if not runtime._AUTH_READY:
                connection.execute("PRAGMA journal_mode = WAL")
                connection.executescript(AUTH_SCHEMA + LEARNING_OWNER_SCHEMA)
                for statement in (
                    "ALTER TABLE users ADD COLUMN nickname TEXT NOT NULL DEFAULT ''",
                    "ALTER TABLE users ADD COLUMN email TEXT",
                    "ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'java'",
                    "ALTER TABLE users ADD COLUMN last_seen TEXT",
                    "ALTER TABLE users ADD COLUMN ai_daily_limit INTEGER CHECK (ai_daily_limit IS NULL OR (ai_daily_limit >= 0 AND ai_daily_limit <= 100))",
                    "ALTER TABLE feedback ADD COLUMN username TEXT NOT NULL DEFAULT ''",
                    "ALTER TABLE feedback ADD COLUMN reply_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL",
                    "ALTER TABLE registration_send_attempts ADD COLUMN domain_hash TEXT NOT NULL DEFAULT ''",
                    "ALTER TABLE registration_send_attempts ADD COLUMN purpose TEXT NOT NULL DEFAULT 'register'",
                    "ALTER TABLE registration_email_codes ADD COLUMN purpose TEXT NOT NULL DEFAULT 'register'",
                    "ALTER TABLE registration_email_codes ADD COLUMN user_id INTEGER",
                    "ALTER TABLE coach_voice_panels ADD COLUMN continuous_left INTEGER",
                    "ALTER TABLE coach_voice_panels ADD COLUMN practice_digest TEXT",
                    "ALTER TABLE coach_voice_panels ADD COLUMN practice_left INTEGER",
                    "ALTER TABLE coach_voice_panels ADD COLUMN document_epoch INTEGER NOT NULL DEFAULT 0",
                ):
                    try:
                        connection.execute(statement)
                    except sqlite3.OperationalError:
                        pass
                # One active code per (address, purpose, account) instead of one
                # per address, so a pending registration code can never be
                # redeemed by the password-reset flow (or vice versa).
                connection.execute("DROP INDEX IF EXISTS ux_registration_code_active_email")
                connection.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ux_registration_code_active_scope "
                    "ON registration_email_codes(email COLLATE NOCASE, purpose, IFNULL(user_id, 0)) "
                    "WHERE status IN ('pending', 'active')"
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS ix_registration_attempt_domain "
                    "ON registration_send_attempts(domain_hash, requested_at)"
                )
                # Older databases stored the bearer token itself.  Hash it
                # in-place once so active sessions survive the migration while
                # the auth database no longer contains reusable credentials.
                for row in connection.execute("SELECT token FROM sessions").fetchall():
                    token = str(row["token"])
                    if not _SESSION_HASH_RE.fullmatch(token):
                        connection.execute(
                            "UPDATE sessions SET token = ? WHERE token = ?",
                            (_session_digest(token), token),
                        )
                reset_invalid_nicknames(connection)
                connection.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email_nocase "
                    "ON users(email COLLATE NOCASE) WHERE email IS NOT NULL AND email <> ''"
                )
                # Configuration identifies an existing administrator; it is not
                # authority to elevate a user during schema initialization.
                connection.execute("DELETE FROM sessions WHERE expires_at < ?", (runtime.now_iso(),))
                runtime._AUTH_READY = True
    return connection


FSRS_RETENTION_KEY = "fsrs_desired_retention"
FSRS_RETENTION_DEFAULT = 0.9


def get_fsrs_desired_retention() -> float:
    """Read the admin-controlled global target; fail safe to FSRS default."""
    try:
        with closing(connect_auth()) as connection:
            row = connection.execute(
                "SELECT value FROM site_settings WHERE key = ?", (FSRS_RETENTION_KEY,)
            ).fetchone()
        value = float(row["value"]) if row else FSRS_RETENTION_DEFAULT
        if 0.8 <= value <= 0.95:
            return value
    except (sqlite3.Error, TypeError, ValueError, OverflowError):
        pass
    return FSRS_RETENTION_DEFAULT


def set_fsrs_desired_retention(value: object) -> dict[str, float]:
    """Persist a validated global target retention for future FSRS reviews."""
    if isinstance(value, bool):
        raise ValueError("目标保持率必须是 0.80 到 0.95 之间的数字")
    try:
        retention = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("目标保持率必须是 0.80 到 0.95 之间的数字") from exc
    if not 0.8 <= retention <= 0.95:
        raise ValueError("目标保持率必须是 0.80 到 0.95 之间的数字")
    encoded = f"{retention:.4f}".rstrip("0").rstrip(".")
    with closing(connect_auth()) as connection:
        connection.execute(
            """INSERT INTO site_settings(key, value, updated_at) VALUES (?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value = excluded.value,
                                             updated_at = excluded.updated_at""",
            (FSRS_RETENTION_KEY, encoded, server_runtime.now_iso()),
        )
    return {"desired_retention": retention}


def business_now() -> datetime:
    return datetime.now(server_runtime.BUSINESS_TZ)


def now_iso() -> str:
    return business_now().isoformat(timespec="seconds")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=1 << 14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex),
                                n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def user_db_path(username: str) -> Path:
    runtime = server_runtime
    if not runtime.USERNAME_RE.fullmatch(username):
        raise ValueError("非法用户名")
    path = runtime.USERS_DIR / username / "hot100-study.db"
    for item in (path.parent, path, *(path.with_name(path.name + suffix) for suffix in ("-wal", "-shm", "-journal"))):
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                or (item == path.parent and not stat.S_ISDIR(info.st_mode))
                or (item != path.parent and (not stat.S_ISREG(info.st_mode) or info.st_nlink > 1))):
            raise PermissionError("学习数据目录不可用")
    return path


def _reserved_learning_path(connection: sqlite3.Connection, username: str) -> bool:
    if connection.execute("SELECT 1 FROM retired_learning_accounts WHERE username=?", (username,)).fetchone():
        return True
    # Do not follow links, including dangling links, or touch orphaned files.
    try:
        return any(entry.name.casefold() == username.casefold() for entry in server_runtime.USERS_DIR.iterdir())
    except FileNotFoundError:
        return False


def _username_case_collision(connection: sqlite3.Connection, username: str, *, exclude_user_id: int | None = None) -> bool:
    if exclude_user_id is None:
        row = connection.execute("SELECT id FROM users WHERE username = ? COLLATE NOCASE LIMIT 1", (username,)).fetchone()
    else:
        row = connection.execute(
            "SELECT id FROM users WHERE username = ? COLLATE NOCASE AND id <> ? LIMIT 1",
            (username, exclude_user_id),
        ).fetchone()
    return row is not None


def _unique_violation_message(exc: sqlite3.IntegrityError, email: str | None) -> str:
    """Attribute a unique-constraint failure to the column SQLite names.

    A registration always supplies both columns, so guessing from ``email``
    alone mislabels a username collision that happened to include an email.
    """
    detail = str(exc).casefold()
    if "users.email" in detail:
        return "该邮箱已注册"
    if "users.username" in detail:
        return "用户名已被占用"
    return "该邮箱已注册" if email is not None else "用户名已被占用"


def create_user(username: str, password: str, role: str = "user", conn: sqlite3.Connection | None = None,
                email: str | None = None) -> dict[str, object]:
    runtime = server_runtime
    if not runtime.USERNAME_RE.fullmatch(username):
        raise ValueError("用户名限 2~32 位字母数字下划线连字符")
    if len(password) < 8:
        raise ValueError("密码至少 8 位")
    if role not in ("admin", "user"):
        raise ValueError("非法角色")
    email = str(email or "").strip().lower() or None
    own_connection = conn is None
    connection = conn or connect_auth()
    started_transaction = False
    try:
        if not connection.in_transaction:
            connection.execute("BEGIN IMMEDIATE")
            started_transaction = True
        if _username_case_collision(connection, username) or _reserved_learning_path(connection, username):
            raise ValueError("用户名已被占用")
        if email is not None and connection.execute(
            "SELECT 1 FROM users WHERE email = ? COLLATE NOCASE LIMIT 1", (email,)
        ).fetchone() is not None:
            raise ValueError("该邮箱已注册")
        connection.execute(
            "INSERT INTO users(id, username, email, password_hash, role, is_active, created_at) "
            "VALUES ((SELECT max(coalesce((SELECT max(id) FROM users),0),"
            "coalesce((SELECT max(id) FROM retired_learning_accounts),0))+1), ?, ?, ?, ?, 1, ?)",
            (username, email, hash_password(password), role, runtime.now_iso()),
        )
        row = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if started_transaction:
            connection.execute("COMMIT")
        return dict(row)
    except ValueError:
        if started_transaction:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
        raise
    except sqlite3.IntegrityError as exc:
        if started_transaction:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
        raise ValueError(_unique_violation_message(exc, email)) from exc
    except BaseException:
        if started_transaction:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
        raise
    finally:
        if own_connection:
            connection.close()


def ensure_admin(username: str, password: str) -> dict[str, object]:
    runtime = server_runtime
    if not runtime.USERNAME_RE.match(username):
        raise ValueError("用户名限 2~32 位字母数字下划线连字符")
    with closing(connect_auth()) as connection:
        row = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if row is not None:
        return dict(row)
    return create_user(username, password, role="admin")


def auth_login(identifier: str, password: str) -> sqlite3.Row:
    """Authenticate with either the username or the verified email address.

    Usernames never contain ``@`` (``USERNAME_RE``), so an ``@`` in the input
    is an unambiguous hint to try the email column second.  Both lookup paths
    run the same dummy-hash verification when no account matches, keeping the
    response time independent of account existence.
    """
    runtime = server_runtime
    identifier = str(identifier or "").strip()
    with closing(connect_auth()) as connection:
        row = connection.execute("SELECT * FROM users WHERE username = ?", (identifier,)).fetchone()
        if row is None and "@" in identifier:
            row = connection.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE LIMIT 1", (identifier,)
            ).fetchone()
        if row is None and identifier and "@" not in identifier:
            # Tolerate only the unambiguous case variant: legacy databases can
            # still contain case-colliding usernames, and those must keep
            # failing closed (the collision check below rejects them).
            variants = connection.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE LIMIT 2", (identifier,)
            ).fetchall()
            if len(variants) == 1:
                row = variants[0]
        if row is None:
            verify_password(password, runtime._DUMMY_HASH)
            raise ValueError("用户名或密码错误")
        if _username_case_collision(
            connection, str(row["username"]), exclude_user_id=int(row["id"])
        ):
            verify_password(password, runtime._DUMMY_HASH)
            raise ValueError("用户名或密码错误")
        if int(row["is_active"]) != 1 or not verify_password(password, str(row["password_hash"])):
            raise ValueError("用户名或密码错误")
        connection.execute("UPDATE users SET last_login = ? WHERE id = ?", (runtime.now_iso(), row["id"]))
        connection.execute("UPDATE users SET last_seen = ? WHERE id = ?", (runtime.now_iso(), row["id"]))
        return row


def create_session(user_id: int) -> str:
    runtime = server_runtime
    token = secrets.token_urlsafe(32)
    expires = (business_now() + runtime.SESSION_TTL).isoformat(timespec="seconds")
    with closing(connect_auth()) as connection:
        connection.execute(
            "INSERT INTO sessions(token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (_session_digest(token), user_id, runtime.now_iso(), expires),
        )
    return token


def destroy_session(token: str) -> None:
    with closing(connect_auth()) as connection:
        connection.execute("DELETE FROM sessions WHERE token = ?", (_session_digest(token),))


def _session_digest(token: str) -> str:
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


def session_user(token: str) -> sqlite3.Row | None:
    from interview_forge.runtime import shared
    from interview_forge.runtime.cache import session_cache

    runtime = server_runtime
    if not token:
        return None
    runtime._maybe_purge_sessions()
    cache_key = (str(Path(runtime.AUTH_DB_PATH).resolve()), _session_digest(token))
    if shared.enabled():
        signature = shared.db_signature(Path(runtime.AUTH_DB_PATH))
        cached = session_cache.get(cache_key, signature)
        if cached is not None and str(cached["session_expires_at"]) > runtime.now_iso():
            return cached
    with closing(connect_auth()) as connection:
        row = connection.execute(
            """SELECT u.id, u.username, u.email, u.role, u.is_active, u.ai_daily_limit,
                      COALESCE(NULLIF(u.nickname, ''), u.username) AS nickname, COALESCE(u.lang, 'java') AS lang,
                      s.expires_at AS session_expires_at
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token = ? AND s.expires_at > ? AND u.is_active = 1
                 AND NOT EXISTS (
                     SELECT 1 FROM users collision
                     WHERE collision.username COLLATE NOCASE = u.username COLLATE NOCASE
                       AND collision.id <> u.id
                 )""",
            (_session_digest(token), runtime.now_iso()),
        ).fetchone()
        changed_here = False
        if row is not None:
            # Sliding renewal keeps active users signed in without extending
            # abandoned sessions.  The HTTP boundary refreshes Max-Age too.
            now = business_now()
            renew_before = (now + runtime.SESSION_TTL / 3).isoformat(timespec="seconds")
            renewed = connection.execute(
                "UPDATE sessions SET expires_at = ? WHERE token = ? AND expires_at <= ?",
                ((now + runtime.SESSION_TTL).isoformat(timespec="seconds"), _session_digest(token), renew_before),
            )
            changed_here = renewed.rowcount > 0
            seen_now = runtime.time.time()
            with _LAST_SEEN_LOCK:
                if seen_now - _LAST_SEEN_TS.get(row["id"], 0) >= _LAST_SEEN_INTERVAL:
                    _LAST_SEEN_TS[row["id"]] = seen_now
                    try:
                        connection.execute("UPDATE users SET last_seen = ? WHERE id = ?", (runtime.now_iso(), row["id"]))
                        changed_here = True
                    except sqlite3.Error:
                        pass
        # A concurrent revocation/role change during the read must not be
        # stamped with the new fingerprint and cached as a fresh old row.
    if shared.enabled() and row is not None and not changed_here:
        final_signature = shared.db_signature(Path(runtime.AUTH_DB_PATH))
        if final_signature == signature:
            session_cache.put(cache_key, signature, row)
    return row


def generate_invite_codes(count: int, days: int, note: str, created_by: int) -> list[str]:
    runtime = server_runtime
    count = max(1, min(count, 50))
    days = max(0, min(days, 365))
    expires = (business_now().date() + timedelta(days=days)).isoformat() if days else None
    codes: list[str] = []
    with closing(connect_auth()) as connection:
        while len(codes) < count:
            body = "-".join("".join(secrets.choice(runtime._CODE_ALPHABET) for _ in range(4)) for _ in range(2))
            code = f"FORGE-{body}"
            try:
                connection.execute(
                    "INSERT INTO invite_codes(code, status, note, created_at, expires_at) VALUES (?, 'unused', ?, ?, ?)",
                    (code, note[:64], runtime.now_iso(), expires),
                )
                codes.append(code)
            except sqlite3.IntegrityError:
                continue
    return codes


def list_invite_codes() -> list[dict[str, object]]:
    with closing(connect_auth()) as connection:
        return [dict(row) for row in connection.execute("SELECT * FROM invite_codes ORDER BY created_at DESC, code LIMIT 500")]


def revoke_invite_code(code: str) -> dict[str, object]:
    with closing(connect_auth()) as connection:
        cursor = connection.execute("UPDATE invite_codes SET status = 'revoked' WHERE code = ? AND status = 'unused'", (code,))
        if cursor.rowcount != 1:
            raise ValueError("注册码不存在或不可吊销")
    return {"code": code, "status": "revoked"}


def list_users() -> list[dict[str, object]]:
    runtime = server_runtime
    items: list[dict[str, object]] = []
    with closing(connect_auth()) as connection:
        for row in connection.execute(
            "SELECT id, username, COALESCE(email, '') AS email, COALESCE(nickname, '') AS nickname, role, is_active, created_at, last_login, "
            "COALESCE(last_seen, last_login) AS last_active, ai_daily_limit FROM users ORDER BY id"
        ):
            item = dict(row)
            item.update(role_fields(item))
            item["permanent_admin"] = effective_role(item) == "super_admin"
            custom_limit = item.get("ai_daily_limit")
            effective_limit = runtime.AI_DAILY_LIMIT_DEFAULT if custom_limit is None else int(custom_limit)
            item["ai_daily_limit_custom"] = custom_limit is not None
            item["ai_daily_limit_effective"] = None if item["role"] == "admin" else effective_limit
            db_file = user_db_path(str(item["username"]))
            item["db_bytes"] = db_file.stat().st_size if db_file.is_file() else 0
            item["ai_quota"] = runtime.get_ai_quota(db_file, str(item["role"]), daily_limit=effective_limit)
            items.append(item)
    return items


def effective_ai_daily_limit(user: Mapping[str, object] | sqlite3.Row) -> int:
    runtime = server_runtime
    value = user["ai_daily_limit"] if "ai_daily_limit" in user.keys() else None
    return runtime.AI_DAILY_LIMIT_DEFAULT if value is None else int(value)


def admin_set_user_ai_daily_limit(username: str, daily_limit: int | None, actor_user_id: int) -> dict[str, object]:
    runtime = server_runtime
    username = username.strip()
    if not username:
        raise ValueError("用户名不能为空")
    if daily_limit is not None and (isinstance(daily_limit, bool) or not isinstance(daily_limit, int) or not 0 <= daily_limit <= runtime.AI_DAILY_LIMIT_MAX):
        raise ValueError(f"每日 AI 分析上限必须是 0~{runtime.AI_DAILY_LIMIT_MAX} 的整数或 null")
    with closing(connect_auth()) as connection:
        actor = connection.execute("SELECT id, role FROM users WHERE id = ?", (actor_user_id,)).fetchone()
        target = connection.execute("SELECT id, username, role, ai_daily_limit FROM users WHERE username = ?", (username,)).fetchone()
        if actor is None or str(actor["role"]) != "admin":
            raise PermissionError("需要管理员权限")
        if target is None:
            raise ValueError("用户不存在")
        if str(target["role"]) == "admin":
            raise ValueError("管理员账号不设有限 AI 分析额度")
        connection.execute("UPDATE users SET ai_daily_limit = ? WHERE id = ?", (daily_limit, int(target["id"])))
    effective = runtime.AI_DAILY_LIMIT_DEFAULT if daily_limit is None else daily_limit
    quota = runtime.get_ai_quota(user_db_path(str(target["username"])), "user", daily_limit=effective)
    return {"username": str(target["username"]), "ai_daily_limit": daily_limit,
            "ai_daily_limit_custom": daily_limit is not None, "ai_daily_limit_effective": effective, "quota": quota}


def admin_reset_user_ai_quota(username: str, actor_user_id: int) -> dict[str, object]:
    runtime = server_runtime
    username = username.strip()
    if not username:
        raise ValueError("用户名不能为空")
    with closing(connect_auth()) as connection:
        actor = connection.execute("SELECT id, role FROM users WHERE id = ?", (actor_user_id,)).fetchone()
        target = connection.execute("SELECT id, username, role, ai_daily_limit FROM users WHERE username = ?", (username,)).fetchone()
        if actor is None or str(actor["role"]) != "admin":
            raise PermissionError("需要管理员权限")
        if target is None:
            raise ValueError("用户不存在")
        if str(target["role"]) == "admin":
            raise ValueError("不能重置管理员的分析次数")
        target_db = user_db_path(str(target["username"]))
        reset = runtime.reset_ai_quota(target_db, daily_limit=effective_ai_daily_limit(target))
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                """INSERT INTO ai_quota_reset_audit(actor_admin_id, target_user_id, reset_at, before_used)
                   VALUES (?, ?, ?, ?)""",
                (int(actor["id"]), int(target["id"]), runtime.now_iso(), int(reset["before_used"])),
            )
            connection.execute("COMMIT")
        except BaseException:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
            # SQLite cannot atomically commit two database files; compensate
            # the user DB if the audit DB write fails so the reset is not
            # silently applied without its audit record.
            runtime.restore_ai_quota(
                target_db,
                before_reset_offset=int(reset.get("before_reset_offset", 0)),
                before_row_exists=bool(reset.get("before_row_exists", True)),
            )
            raise
    return {"username": username, "reset": True, "quota": reset["quota"]}


def set_user_active(username: str, active: bool) -> dict[str, object]:
    username = username.strip()
    with closing(connect_auth()) as connection:
        row = connection.execute("SELECT id, role FROM users WHERE username = ?", (username,)).fetchone()
        if row is None:
            raise ValueError("用户不存在")
        if str(row["role"]) == "admin" or username == server_runtime.PERMANENT_ADMIN_USERNAME:
            raise ValueError("不能停用管理员账号")
        connection.execute("BEGIN IMMEDIATE")
        if not active:
            from interview_forge.ai.chat import coach_revocations
            coach_revocations.withdraw(connection, int(row["id"]))
        connection.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if active else 0, row["id"]))
        if not active:
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
        connection.execute("COMMIT")
    return {"username": username, "is_active": 1 if active else 0}


def set_user_role(username: str, role: str, actor_username: str = "") -> dict[str, object]:
    runtime = server_runtime
    username = username.strip()
    role = role.strip().lower()
    if role not in ("admin", "user"):
        raise ValueError("角色只能是 admin 或 user")
    if not username:
        raise ValueError("用户名不能为空")
    with closing(connect_auth()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT id, username, role FROM users WHERE username = ?", (username,)).fetchone()
        if row is None:
            raise ValueError("用户不存在")
        current_role = str(row["role"])
        if username == runtime.PERMANENT_ADMIN_USERNAME and (role != current_role or actor_username != username):
            raise ValueError("永久管理员（超级管理员）的角色不能通过管理接口修改")
        if current_role == role:
            connection.execute("COMMIT")
            return {"username": username, "role": role}
        if username == actor_username and role != "admin":
            raise ValueError("不能把当前管理员降为普通用户")
        if current_role == "admin" and role == "user":
            admin_count = connection.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
            if int(admin_count) <= 1:
                raise ValueError("不能降级最后一个管理员")
        connection.execute("UPDATE users SET role = ? WHERE id = ?", (role, row["id"]))
        connection.execute("COMMIT")
    return {"username": username, "role": role}


def reset_user_nickname(username: str, actor_username: str = "") -> dict[str, object]:
    username = username.strip()
    if not username:
        raise ValueError("用户名不能为空")
    with closing(connect_auth()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT id, username, role FROM users WHERE username = ?", (username,)).fetchone()
        if row is None:
            raise ValueError("用户不存在")
        if (str(row["role"]) == "admin" or username == server_runtime.PERMANENT_ADMIN_USERNAME) and username != actor_username:
            raise ValueError("不能修改其他管理员的昵称")
        connection.execute("UPDATE users SET nickname = ? WHERE id = ?", (username, row["id"]))
        connection.execute("COMMIT")
    return {"username": username, "nickname": username}


def reset_user_password(username: str, new_password: str, actor_username: str = "") -> dict[str, object]:
    if username == server_runtime.PERMANENT_ADMIN_USERNAME and actor_username != username:
        raise ValueError("不能修改超级管理员的密码")
    if len(new_password) < 8:
        raise ValueError("密码至少 8 位")
    with closing(connect_auth()) as connection:
        row = connection.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if row is None:
            raise ValueError("用户不存在")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), row["id"]))
        connection.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
        connection.execute("COMMIT")
    return {"username": username, "reset": True}


def change_own_password(user_id: int, old_password: str, new_password: str, keep_token: str = "") -> dict[str, object]:
    if len(new_password) < 8:
        raise ValueError("密码至少 8 位")
    with closing(connect_auth()) as connection:
        row = connection.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None or not verify_password(old_password, str(row["password_hash"])):
            raise ValueError("原密码错误")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
        keep_hash = _session_digest(keep_token) if keep_token else ""
        connection.execute("DELETE FROM sessions WHERE user_id = ? AND token != ?", (user_id, keep_hash))
        connection.execute("COMMIT")
    return {"changed": True}
