"""Private originals. Storing a file never creates a searchable document or a chat input."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Event
from uuid import uuid4

from interview_forge.ai.chat.project_context import Login
from interview_forge.ai.errors import AIServiceError
from interview_forge.services import personal_documents as library
from interview_forge.services.learning_owner import personal_db

MAX_UPLOAD_BYTES = 10 * 1024**2
_INVALID = "请核对资料空间操作和文件版本。"
_BAD_NAME = "请使用不含路径的 PDF、TXT 或 MD 文件名。"
_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:[ .]|$)", re.IGNORECASE)
_CONTROL = re.compile(rb"[\x00-\x08\x0b\x0e-\x1f\x7f]")


@dataclass(frozen=True, repr=False)
class Upload:
    login: Login
    username: str
    name: str
    kind: str
    replacing: tuple[str, str] | None


@dataclass(frozen=True, repr=False)
class Download:
    name: str
    payload: bytes


def _kind(name):
    if not isinstance(name, str) or not name.isprintable() or len(name.encode()) > 255:
        raise ValueError(_BAD_NAME)
    normalized = unicodedata.normalize("NFKC", name)
    stem, dot, kind = name.rpartition(".")
    if (not dot or not stem.strip(" .") or kind.lower() not in ("pdf", "txt", "md")
            or normalized != normalized.strip() or normalized.startswith(".")
            or _DEVICE.match(normalized) or any(c in normalized for c in '/\\:*?"<>|')):
        raise ValueError(_BAD_NAME)
    return kind.lower()


def _validate(kind, payload):
    if not isinstance(payload, (bytes, bytearray)) or not payload:
        raise ValueError("请选择非空文件。")
    if len(payload) > MAX_UPLOAD_BYTES:
        raise AIServiceError("space_file_size", "单个原件不能超过 10 MiB。", status=413)
    if kind == "pdf":
        # Archive only. Check the envelope without parsing embedded data or requiring text/OCR.
        if (not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)[ \t\r\n]", payload)
                or not payload.rstrip(b" \t\r\n\f\x00").endswith(b"%%EOF")):
            raise ValueError("请检查 PDF 的格式和完整性。")
        return
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("TXT 和 MD 原件须为 UTF-8 文本。") from None
    if _CONTROL.search(payload) or payload.startswith((b"%PDF-", b"\xef\xbb\xbf%PDF-")):
        raise ValueError("TXT 和 MD 原件须为 UTF-8 文本。")


def _check_cancelled(cancelled: Event | None):
    if cancelled is not None and cancelled.is_set():
        raise AIServiceError("space_cancelled", "本次资料操作已取消。", status=400)


def _initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS personal_files (
        id TEXT PRIMARY KEY NOT NULL, revision TEXT NOT NULL, name TEXT NOT NULL,
        created_at TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('pdf','txt','md')),
        payload BLOB NOT NULL CHECK(typeof(payload)='blob' AND length(payload)>0)
    )""")


def _listing(db, limit, login):
    files = []
    if library.files_exist(db):
        files = [dict(row) for row in db.execute(
            """SELECT id, revision, name, length(payload) AS size_bytes, created_at, kind
               FROM personal_files ORDER BY rowid DESC"""
        )]
    return {"scope": login.scope, "quota": library.storage_quota(db, limit), "files": files}


def _current(db, pair):
    if library.files_exist(db):
        row = db.execute(
            "SELECT name, length(payload) FROM personal_files WHERE id=? AND revision=?", pair
        ).fetchone()
        if row:
            return row
    raise AIServiceError("space_changed", "文件已变更或不可用，请刷新后重新选择。", status=409)


def prepare_upload(user, cookie, scope, name, consent, replacement):
    """Reject mismatched sessions and incomplete replacement metadata before reading bytes."""
    if consent != "1":
        raise AIServiceError("space_consent", "请先确认本次保存原件。", status=403)
    if not scope or set(replacement) not in (set(), {"id", "revision"}):
        raise ValueError(_INVALID)
    pair = library.version_pair(replacement) if replacement else None
    with library.library_errors():
        login = library.library_login(user, cookie, scope)
        return Upload(login, user["username"], name, _kind(name), pair)


def upload(permit: Upload, payload, *, cancelled=None):
    _check_cancelled(cancelled)
    _validate(permit.kind, payload)
    login, pair = permit.login, permit.replacing
    with library.library_errors():
        _check_cancelled(cancelled)
        login.check()
        if not pair:
            personal_db({"id": login.owner, "username": permit.username})
        with library.library_session(login, permit.username, write=True) as (db, limit):
            _check_cancelled(cancelled)
            old_bytes = _current(db, pair)[1] if pair else 0
            library.check_capacity(db, limit, len(payload) - old_bytes)
            fields = (str(uuid4()), permit.name, permit.kind, payload)
            if pair:
                db.execute("""UPDATE personal_files SET revision=?, name=?, kind=?, payload=?
                              WHERE id=? AND revision=?""", (*fields, *pair))
            else:
                _initialize(db)
                db.execute("""INSERT INTO personal_files(revision,name,kind,payload,id,created_at)
                              VALUES(?,?,?,?,?,?)""", (*fields, str(uuid4()), datetime.now(timezone.utc).isoformat()))
            result = _listing(db, limit, login)
            _check_cancelled(cancelled)
            return result


def manage(user, cookie, body=None, *, cancelled=None):
    with library.library_errors():
        if body is not None:
            if (not isinstance(body, dict) or set(body) != {"scope", "op", "id", "revision"}
                    or body["op"] not in ("drop", "download") or not body["scope"]):
                raise ValueError(_INVALID)
            pair = library.version_pair(body)
        login = library.library_login(user, cookie, body["scope"] if body is not None else None)
        if body is None:
            personal_db(user)
            with library.library_session(login, user["username"]) as (db, limit):
                return _listing(db, limit, login)
        _check_cancelled(cancelled)
        drop = body["op"] == "drop"
        with library.library_session(login, user["username"], write=drop) as (db, limit):
            name, size = _current(db, pair)
            if drop:
                db.execute("DELETE FROM personal_files WHERE id=? AND revision=?", pair)
                result = _listing(db, limit, login)
                _check_cancelled(cancelled)
                return result
            _kind(name)
            if not 0 < size <= MAX_UPLOAD_BYTES:
                raise ValueError(_INVALID)
            data = db.execute("SELECT payload FROM personal_files WHERE id=? AND revision=?", pair).fetchone()[0]
        # A replacement/deletion can commit while the BLOB is being copied from a WAL snapshot.
        with library.library_session(login, user["username"]) as (db, _):
            _current(db, pair)
        return Download(name, data)
