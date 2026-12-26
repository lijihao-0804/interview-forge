"""One isolated model recommendation. Only coarse, anonymous metadata crosses the boundary."""
from __future__ import annotations

import asyncio
import json
import secrets
import time
from contextlib import closing
from datetime import datetime, timezone
from uuid import UUID, uuid4

import httpx

from interview_forge.ai.chat import coach_bindings, coach_client
from interview_forge.ai.errors import AIServiceError
from interview_forge.services import github_app
from interview_forge.services.auth import connect_auth

_LANGUAGES = frozenset({
    "python", "java", "javascript", "typescript", "go", "rust", "c", "cpp", "csharp", "kotlin",
    "swift", "php", "ruby", "scala", "dart", "shell", "vue", "html",
})
_ALIASES = {"c++": "cpp", "c#": "csharp"}


def _features(code, item):
    raw = item.language.lower() if type(item.language) is str else ""
    language = _ALIASES.get(raw, raw)
    feature = {"code": code, "language": language if language in _LANGUAGES else "other" if raw else "unknown"}
    if type(item.size) is int and item.size >= 0:
        feature["size"] = sum(item.size >= n for n in (1, 100, 10000))
    if type(item.pushed) is str:
        try:
            date = datetime.strptime(item.pushed, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - date).days
            if age >= 0:
                feature["recent"] = sum(age <= n for n in (30, 90, 365))
        except ValueError:
            pass
    return feature


async def _choose(login, body, guard):
    # Do not bind the picker to an existing interview, transcript or learning grant.
    coach_client.require_generation()
    sid = "picker_" + uuid4().hex
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        login.check(db)
        coach_bindings.create_mapping(db, login.owner, sid)
        subject, conversation = map(UUID, db.execute(
            """SELECT s.subject,c.conversation_id FROM coach_subjects s JOIN coach_conversations c
               ON s.user_id=c.user_id WHERE c.session_id=?""", (sid,),
        ).fetchone())
    try:
        thread = await coach_client.ensure_conversation(subject, conversation)
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            login.check(db)
            if not db.execute("UPDATE coach_conversations SET thread_id=? WHERE session_id=? AND user_id=?",
                              (str(thread), sid, login.owner)).rowcount:
                raise ValueError
        guard()
        async with coach_client._client(subject) as client, client.stream(
            "POST", f"conversations/{conversation}/repository-choice", json=body,
            headers={"Accept-Encoding": "identity"},
        ) as response:
            if response.status_code != 200 or response.headers.get("content-encoding", "identity") != "identity":
                raise ValueError
            data = bytearray()
            async for part in response.aiter_bytes():
                if len(data) + len(part) > 1024:
                    raise ValueError
                data.extend(part)
            return json.loads(data, object_pairs_hook=coach_client._unique_fields)
    finally:
        # The existing trigger queues remote revocation. An uncertain PUT must
        # also be reconciled even if no thread id was returned to this process.
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM coach_conversations WHERE user_id=? AND session_id=?", (login.owner, sid))
            db.execute("UPDATE coach_learning_sessions SET delivered_at=NULL WHERE session_id=?", (sid,))
        try:
            await coach_client.revoke(subject, conversation)
        except (AIServiceError, httpx.HTTPError, OSError):
            pass
        else:
            with closing(connect_auth()) as db:
                db.execute("UPDATE coach_learning_sessions SET delivered_at=CURRENT_TIMESTAMP WHERE session_id=?", (sid,))


def _rank_pushes(body, choices):
    """Expose order, never timestamps. Incomplete metadata keeps the original policy."""
    rows = body["candidates"]
    if len(rows) < 2 or any("recent" not in row for row in rows):
        return
    # The dates were validated in _features. Compare instants, not repository
    # names, shuffled identifiers or GitHub's page order. Equal times share rank.
    times = {
        code: datetime.strptime(repo.pushed, "%Y-%m-%dT%H:%M:%SZ")
        for code, repo in choices.items()
    }
    body["tie_break"] = "latest_push"
    for row in rows:
        instant = times[row["code"]]
        row["push_rank"] = 1 + sum(other > instant for other in times.values())


def recommend(login, scope, language=None, *, prefer_latest=False):
    """No arbitrary model-supplied repo, path, host, instructions or tool calls."""
    if language is not None and (type(language) is not str or language not in _LANGUAGES):
        raise ValueError
    with github_app._api(scope) as api:
        original = github_app._allowed(api)
        items = [r for r in original.values() if not language or _features("", r)["language"] == language]
        if not items:
            return {"clarify": "no_match"}
        if len(items) > 20:
            # A shortlist is local. Do not forward raw dates or split into
            # extra model calls. If dates are unavailable, ask the caller.
            dated = [r for r in items if "recent" in _features("", r)]
            if len(dated) < 20:
                return {"clarify": "too_many"}
            items = sorted(dated, key=lambda r: r.pushed, reverse=True)[:20]
        secrets.SystemRandom().shuffle(items)
        choices = {f"R{i:02d}": item for i, item in enumerate(items, 1)}
        expiry = int(time.time()) + 90
        body = {"expires_at": expiry, "candidates": [_features(code, item) for code, item in choices.items()]}
        if language:
            body["target_language"] = language
        if prefer_latest:
            _rank_pushes(body, choices)
        api.guard()
        try:
            reply = asyncio.run(_choose(login, body, api.guard))
        except (httpx.HTTPError, AIServiceError, OSError, ValueError, RecursionError):
            raise ValueError("暂时无法推荐，请手动选仓。") from None
        api.guard()
        login.check()
        if type(reply) is not dict or set(reply) != {"decision", "candidate", "reason"} or time.time() >= expiry:
            raise ValueError
        if reply["decision"] == "clarify" and reply["candidate"] is None and reply["reason"] in (
            "insufficient", "ambiguous", "no_match"
        ):
            return {"clarify": reply["reason"]}
        code = reply["candidate"]
        by_recency = reply["reason"] == "latest_push" and body.get("tie_break") == "latest_push"
        if (reply["decision"] != "recommend" or (reply["reason"] != "evidence" and not by_recency)
                or type(code) is not str or code not in choices):
            raise ValueError
        selected = choices[code]
        if language and _features(code, selected)["language"] != language:
            raise ValueError
        if github_app._allowed(api) != original:
            raise ValueError
        entry = api.session
    catalog = github_app.catalog(scope, selected.name, expected=(entry, selected, expiry))
    if by_recency:
        catalog["tie_break"] = "latest_push"
    return catalog
