"""Opt-in, owner-local plain text. No file parsing, search index or learning events."""
from __future__ import annotations

import heapq
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from itertools import islice
from uuid import uuid4

from interview_forge.ai.chat import coach_context, project_context
from interview_forge.ai.errors import AIServiceError
from interview_forge.services.auth import connect_auth
from interview_forge.services.learning_owner import checked_path, personal_db

MAX_DOCUMENTS = 20
MAX_PAGES = 60
MAX_TEXT = 120_000
MAX_SELECTED = 5
MAX_HITS = 12
MAX_EXCERPT = 350
MAX_TITLE = 100
MAX_QUERY = 120
USER_STORAGE_BYTES = 100 * 1024**2
ADMIN_STORAGE_BYTES = 1024**3

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_PAIR = {"id", "revision"}
_REF = _PAIR | {"page", "start", "end"}
_SAVE = {"scope", "op", "consent", "title", "kind", "pages"}
_INVALID = "请核对资料操作、版本和选取范围。"
_CONTACT = re.compile(
    r"(?:\d[ .-]*){10}|[a-z0-9._%+-]{1,64}\s*@\s*[a-z0-9.-]{1,253}\s*[.。]\s*[a-z0-9-]+"
    r"|(?:姓名|住址|地址|身份证|银行卡|证件|手机号?|电话|联系方式|邮箱|微信|学号|工号|护照|出生日期|"
    r"full name|home address|passport|phone|e-?mail)(?:号码?)?[\s:=是为|,;]+\S",
    re.IGNORECASE,
)
_CREDENTIAL = re.compile(
    r"-----BEGIN|(?:密码|验证码|密钥|秘钥|私钥|口令|令牌|凭证|token|secret|pass(?:word|wd|phrase|code)"
    r"|pwd|authorization|cookie|(?:forge|leetcode)_session|session[_ -]?id|(?:api|access|private|secret)"
    r"[_ -]?key(?:[_ -]?id)?)[\x22'\x60]?\s*(?:[:=是为]|\bis\b)\s*\S"
    r"|(?:gh[pousr]_|github_pat_|sk-|glpat-|xox[baprs]-|[sr]k_live_|hf_|bearer\s+)[\w.-]{6,}",
    re.IGNORECASE,
)
_ACTIVE = re.compile(
    r"<\s*(?:[!?/]|[a-z][^<>]*>)|(?:javascript|vbscript)\s*:|data\s*:[^,\n]{0,128};base64,|^[ \t]*%PDF-",
    re.IGNORECASE | re.MULTILINE,
)


def _unavailable():
    return AIServiceError("document_changed", "资料已变更或未授权，请刷新后重新选择。", status=409)


@contextmanager
def library_errors():
    try:
        yield
    except PermissionError:
        raise AIServiceError("document_owner", "无法核实个人资料库归属。", status=403) from None
    except (sqlite3.Error, OSError):
        raise AIServiceError("document_store", "暂时无法核实个人资料库，请稍后重试。", status=503) from None


def library_login(user, cookie, supplied=None):
    try:
        owner, name = user["id"], user["username"]
    except (KeyError, IndexError, TypeError):
        raise ValueError(_INVALID) from None
    if (type(owner) is not int or not 0 < owner < 2**63 or not isinstance(name, str)
            or not isinstance(cookie, str) or not cookie.isascii()):
        raise ValueError(_INVALID)
    return project_context.Login.current(user, cookie, supplied)


@contextmanager
def _library(owner, gate, *, write=False, username=None):
    # Never enroll, start an auth transaction or change the caller's gate here.
    if type(owner) is not int or not 0 < owner < 2**63 or not getattr(gate, "in_transaction", False):
        raise ValueError(_INVALID)
    account = gate.execute(
        """SELECT u.username, o.binding, u.role FROM users u JOIN learning_db_owners o ON o.user_id=u.id
           WHERE u.id=? AND u.is_active=1""", (owner,),
    ).fetchone()
    if not account or (username is not None and username != account[0]):
        raise PermissionError
    path = checked_path(owner, account[0], gate=gate)
    mode = "rw" if write else "ro"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=3)) as db, db:
        db.row_factory = sqlite3.Row
        if write:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        # Check the actual open handle as well as the path checked above.
        tag = db.execute("SELECT binding FROM if_learning_owner WHERE singleton=1").fetchone()
        if not tag or tag[0] != account[1]:
            raise PermissionError
        yield db, ADMIN_STORAGE_BYTES if account[2] == "admin" else USER_STORAGE_BYTES


@contextmanager
def library_session(login, username, *, write=False):
    """Lock auth before the owner DB. Never use a role cached at request admission."""
    with closing(connect_auth()) as gate, gate:
        gate.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        login.check(gate)
        with _library(login.owner, gate, write=write, username=username) as session:
            yield session
            login.check(gate)
            if write:
                # The auth transaction spans the library commit. Invalidate
                # cached range checks across workers before acknowledging a
                # change. No source IDs or text enter the voice panel.
                gate.execute(
                    """UPDATE coach_voice_panels SET document_epoch=document_epoch+1
                       WHERE user_id=? AND active IS NOT NULL""", (login.owner,)
                )
    # Reads may have held an older WAL snapshot while the session was revoked.
    login.check()


def _initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS personal_documents (
        id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, title_key TEXT NOT NULL UNIQUE,
        version INTEGER NOT NULL, revision TEXT NOT NULL, kind TEXT NOT NULL,
        pages INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1))
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS personal_document_pages (
        document_id TEXT NOT NULL REFERENCES personal_documents(id) ON DELETE CASCADE,
        page INTEGER NOT NULL, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL,
        content TEXT NOT NULL, PRIMARY KEY(document_id,page,start_line)
    ) WITHOUT ROWID""")


def _exists(db):
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_documents'"
    ).fetchone() is not None


def files_exist(db):
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_files'"
    ).fetchone() is not None


def storage_quota(db, limit):
    # Count stored bytes, including disabled texts. No migration or mutable counters.
    text = db.execute(
        "SELECT coalesce(sum(length(CAST(content AS BLOB))),0) FROM personal_document_pages"
    ).fetchone()[0] if _exists(db) else 0
    files = db.execute(
        "SELECT coalesce(sum(length(payload)),0) FROM personal_files"
    ).fetchone()[0] if files_exist(db) else 0
    return {"used_bytes": text + files, "limit_bytes": limit, "file_bytes": files, "text_bytes": text}


def check_capacity(db, limit, delta=0):
    if storage_quota(db, limit)["used_bytes"] + delta > limit:
        raise AIServiceError("space_quota", "资料空间容量不足，请删除部分原件或文本后重试。", status=413)


def _list(db):
    return [dict(row, enabled=bool(row["enabled"])) for row in db.execute(
        """SELECT id,title,version,revision,pages,kind,enabled,
                  (SELECT coalesce(sum(length(CAST(content AS BLOB))),0)
                   FROM personal_document_pages WHERE document_id=d.id) AS size_bytes
           FROM personal_documents d ORDER BY d.rowid DESC"""
    )]


def _plain(value):
    # Detect secrets before splitting into excerpts, including across line/page breaks.
    if any(ch not in "\n\t" and unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Zl", "Zp") for ch in value):
        raise ValueError("资料含无效或隐藏字符，请改用纯文本。")
    coach_context.check_inputs({"message": value})
    scan = re.sub(r"[‐‑‒–—−]", "-", unicodedata.normalize("NFKC", value))
    if _CONTACT.search(scan) or _CREDENTIAL.search(scan) or _ACTIVE.search(scan):
        raise ValueError("请移除个人联系方式、凭据和活动内容后重新确认。")


def _segments(page, text):
    """Keep physical, 1-based lines. Never invent line numbers by wrapping a long line."""
    start, block = 0, ""
    for line_no, line in enumerate(text.split("\n"), 1):
        if block and (not line.strip() or len(block) + 1 + len(line) > MAX_EXCERPT):
            yield page, start, line_no - 1, block
            block = ""
        if not line.strip():
            continue
        if not block:
            start = line_no
        block = block + "\n" + line if block else line
    if block:
        yield page, start, line_no, block


def _prepare(body):
    title, kind, pages = body["title"], body["kind"], body["pages"]
    if (not isinstance(title, str) or not 1 <= len(title) <= MAX_TITLE or not title.strip()
            or not title.isprintable() or any(c in title for c in "/\\<>")):
        raise ValueError("请填写不含路径的纯文本标题，最多 100 字。")
    if kind not in ("pdf", "md", "txt") or not isinstance(pages, list) or not 1 <= len(pages) <= MAX_PAGES:
        raise ValueError("仅接受 PDF、MD、TXT 的提取文本，最多 60 页。")
    _plain(title)
    key = " ".join(unicodedata.normalize("NFKC", title).casefold().split())
    texts = {}
    previous = total = 0
    for item in pages:
        if not isinstance(item, dict) or set(item) != {"page", "text"}:
            raise ValueError(_INVALID)
        page, text = item["page"], item["text"]
        if type(page) is not int or not previous < page <= MAX_PAGES or not isinstance(text, str):
            raise ValueError("请按原文页码顺序提交纯文本。")
        previous = page
        total += len(text)
        if total > MAX_TEXT:
            raise ValueError("单份资料最多 12 万字。")
        texts[page] = text.replace("\r\n", "\n").replace("\r", "\n")
    whole = "\n".join(texts.values())
    if not whole.strip():
        raise ValueError("未找到可保存的正文。")
    _plain(whole)
    return title.strip(), key, texts


def version_pair(item):
    if any(not isinstance(item.get(k), str) or not _UUID.fullmatch(item[k]) for k in _PAIR):
        raise ValueError(_INVALID)
    return item["id"], item["revision"]


def _check_body(body):
    op = body.get("op")
    if op == "save" and set(body) in (_SAVE, _SAVE | _PAIR):
        if "id" in body:
            version_pair(body)
    elif op in ("grant", "revoke", "drop") and set(body) == (
        {"scope", "op", "id", "revision"} | ({"consent"} if op == "grant" else set())
    ):
        version_pair(body)
    elif op == "search" and set(body) == {"op", "scope", "allow", "query"}:
        return
    else:
        raise ValueError(_INVALID)
    if op in ("save", "grant") and body["consent"] is not True:
        raise AIServiceError("document_consent", "请先明确确认本次保存或授权。", status=403)


def _current(db, pair, *, enabled=False):
    row = db.execute("SELECT enabled FROM personal_documents WHERE id=? AND revision=?", pair).fetchone()
    if not row or (enabled and not row[0]):
        raise _unavailable()


def _save(db, body, prepared):
    title, key, pages = prepared
    doc_id, revision = body.get("id") or str(uuid4()), str(uuid4())
    if "id" in body:
        _current(db, version_pair(body))
    elif db.execute("SELECT count(*) FROM personal_documents").fetchone()[0] >= MAX_DOCUMENTS:
        raise ValueError("个人资料库最多保存 20 份资料。")
    if db.execute("SELECT 1 FROM personal_documents WHERE title_key=? AND id<>?", (key, doc_id)).fetchone():
        raise AIServiceError("document_title", "已有同名资料，请改名或明确选择更新。", status=409)
    fields = (title, key, revision, body["kind"], len(pages), doc_id)
    if "id" in body:
        db.execute("""UPDATE personal_documents SET title=?,title_key=?,revision=?,kind=?,pages=?,
                      version=version+1,enabled=0 WHERE id=?""", fields)
        db.execute("DELETE FROM personal_document_pages WHERE document_id=?", (doc_id,))
    else:
        db.execute("""INSERT INTO personal_documents(title,title_key,revision,kind,pages,id,version)
                      VALUES(?,?,?,?,?,?,1)""", fields)
    db.executemany(
        "INSERT INTO personal_document_pages(document_id,page,start_line,end_line,content) VALUES(?,?,?,?,?)",
        ((doc_id, *segment) for page, text in pages.items() for segment in _segments(page, text)),
    )
    return doc_id


def _change(db, body):
    pair = version_pair(body)
    _current(db, pair)
    if body["op"] == "drop":
        db.execute("DELETE FROM personal_documents WHERE id=? AND revision=?", pair)
    else:
        db.execute("UPDATE personal_documents SET enabled=?, revision=? WHERE id=? AND revision=?",
                   (int(body["op"] == "grant"), str(uuid4()), *pair))


def _matches(db, pair, keywords):
    for row in db.execute("""SELECT page,start_line,end_line,content FROM personal_document_pages
                            WHERE document_id=? ORDER BY page,start_line""", (pair[0],)):
        text = row["content"]
        found = [m.start() for word in keywords if (m := word.search(text))]
        if keywords and not found:
            continue
        # A long physical line is still exactly one cited line. Show its matched window.
        offset = max(0, min(min(found, default=0) - 64, len(text) - MAX_EXCERPT))
        yield -len(found), {"id": pair[0], "revision": pair[1], "page": row["page"],
                            "start": row["start_line"], "end": row["end_line"],
                            "text": text[offset:offset + MAX_EXCERPT]}


def _search(db, body):
    allow, query = body["allow"], body["query"]
    if (not isinstance(allow, list) or not 1 <= len(allow) <= MAX_SELECTED
            or not isinstance(query, str) or len(query) > MAX_QUERY):
        raise ValueError("请选择 1 至 5 份已授权资料，检索词最多 120 字。")
    _plain(query)
    pairs = []
    for item in allow:
        if not isinstance(item, dict) or set(item) != _PAIR:
            raise ValueError(_INVALID)
        pair = version_pair(item)
        if any(pair[0] == other[0] for other in pairs):
            raise ValueError(_INVALID)
        _current(db, pair, enabled=True)
        pairs.append(pair)
    terms = dict.fromkeys(re.findall(r"[\u3400-\u9fff]+|[a-zA-Z0-9_+#.-]+", query.casefold()))
    if query.strip() and not terms:
        raise ValueError("请使用中文或英文关键词。")
    keywords = [re.compile(re.escape(word), re.IGNORECASE) for word in terms]
    # Interleave equally ranked hits so an empty query can browse every selected document.
    ranked = []
    for pair in pairs:
        matches = _matches(db, pair, keywords)
        best = (heapq.nsmallest(MAX_HITS, matches, key=lambda match: match[0])
                if keywords else islice(matches, MAX_HITS))
        ranked.extend((score, position, hit) for position, (score, hit) in enumerate(best))
    ranked.sort(key=lambda item: item[:2])
    return pairs, [hit for _, _, hit in ranked[:MAX_HITS]]


def manage(user, cookie: str, body: dict | None) -> dict:
    """List metadata or perform exactly one operation under the current login."""
    with library_errors():
        if body is not None and (not isinstance(body, dict) or not body.get("scope")):
            raise ValueError(_INVALID)
        login = library_login(user, cookie, body["scope"] if body is not None else None)
        if body is not None:
            _check_body(body)
        op = body["op"] if body is not None else None
        prepared = _prepare(body) if op == "save" else None
        if op in (None, "save"):
            personal_db(user)
        write = op not in (None, "search")
        result = {"scope": login.scope, "documents": []}
        with library_session(login, user["username"], write=write) as (db, limit):
            if op == "save":
                _initialize(db)
                result["saved"] = _save(db, body, prepared)
                check_capacity(db, limit)
            elif not _exists(db):
                if op is not None:
                    raise _unavailable()
                return result
            elif op == "search":
                pairs, hits = _search(db, body)
            elif write:
                _change(db, body)
            if op != "search":
                result["documents"] = _list(db)
        if op == "search":
            # A concurrent withdrawal can commit while we scan a WAL snapshot.
            # Recheck every selection, including those with zero hits, in a fresh snapshot.
            with library_session(login, user["username"]) as (db, _):
                for selected in pairs:
                    _current(db, selected, enabled=True)
                result["documents"] = _list(db)
                result["hits"] = hits
        return result


def verify_current(owner: int, refs: list[dict], gate) -> None:
    """Check only ranges in the caller's authorized auth transaction, never select text."""
    if not isinstance(refs, list) or not 1 <= len(refs) <= MAX_HITS:
        raise ValueError(_INVALID)
    keys = set()
    for ref in refs:
        if not isinstance(ref, dict) or set(ref) != _REF:
            raise ValueError(_INVALID)
        page, start, end = ref["page"], ref["start"], ref["end"]
        if (any(type(n) is not int for n in (page, start, end))
                or not 1 <= page <= MAX_PAGES or not 1 <= start <= end <= MAX_TEXT):
            raise ValueError(_INVALID)
        keys.add((*version_pair(ref), page, start, end))
    if len(keys) != len(refs) or len({key[0] for key in keys}) > MAX_SELECTED:
        raise ValueError(_INVALID)
    with library_errors(), _library(owner, gate) as (db, _):
        if not _exists(db):
            raise _unavailable()
        for key in keys:
            if not db.execute(
                """SELECT 1 FROM personal_documents d JOIN personal_document_pages p ON p.document_id=d.id
                   WHERE d.id=? AND d.revision=? AND d.enabled=1
                   AND p.page=? AND p.start_line=? AND p.end_line=?""", key,
            ).fetchone():
                raise _unavailable()


def verify(user, cookie, refs: list[dict]) -> None:
    """Recheck a caller's live login as well as all selected document references."""
    with library_errors():
        login = library_login(user, cookie)
        with closing(connect_auth()) as gate, gate:
            gate.execute("BEGIN")
            login.check(gate)
            verify_current(login.owner, refs, gate)
        login.check()
