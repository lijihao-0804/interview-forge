"""Opt-in GitHub App connection. Bound to a current site login, read-only."""

from __future__ import annotations

import asyncio
import threading

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from interview_forge.ai.chat.project_context import Login
from interview_forge.ai.errors import AIServiceError
from interview_forge.api import support
from interview_forge.services import github_app as github
from interview_forge.services import github_connections, github_history, project_github
from interview_forge.services import repository_access as access

router = APIRouter()
_HEADERS = {
    "Cache-Control": "private, no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}
_SLOTS = threading.BoundedSemaphore(4)


def _apply(login, op, args):
    session = access.identity(login.digest)
    if op == "disconnect" and not args:
        github_connections.disconnect(login)
        access.release(login.digest)
        github.disconnect(session)
        return {"disconnected": True}
    if op == "release" and set(args) == {"ref"} and isinstance(args["ref"], str):
        access.release(login.digest, args["ref"])
        return {"released": True}
    if not github.enabled():
        raise ValueError("本站暂未配置 GitHub App。")
    if (op == "begin" and args.get("consent") is True
            and set(args) <= {"consent", "remember", "include_all"}
            and all(type(value) is bool for value in args.values())):
        if github_connections.enabled() and github_connections.find(login, github._config().binding):
            raise ValueError("请先断开已有的关联。")
        access.release(login.digest)
        if args.get("remember") or args.get("include_all"):
            return {"authorize": github.begin(
                session, login=login if args.get("remember") else None,
                include_all=args.get("include_all", False),
            )}
        return {"authorize": github.begin(session)}
    if op in ("repositories", "recommend", "prepare", "catalog", "history", "read", "repin", "verify"):
        github.resume(session, login)
    if op == "prepare" and set(args) == {"request", "consent"} and args["consent"] is True:
        from interview_forge.services import github_prepare
        account = github.account_link(session)
        result, pin, snapshot = github_prepare.prepare(session, args["request"])
        login.check()
        if result.get("clarify"):
            return result
        return {**result, "ref": access.issue(
            login.digest, result["repo"], result["sha"], pin, account=account, snapshot=snapshot
        )}
    if op == "repositories" and not args:
        return {"repositories": github.repositories(session)}
    if (op == "recommend" and args.get("consent") is True and set(args) <= {"consent", "language", "tie_break"}
            and ("tie_break" not in args or args["tie_break"] == "latest_push")):
        from interview_forge.ai.chat.repository_choice import recommend

        return recommend(login, session, args.get("language"), prefer_latest="tie_break" in args)
    if op == "catalog" and set(args) == {"repo"}:
        return github.catalog(session, args["repo"])
    if op == "history" and set(args) == {"repo", "sha", "kind", "page"}:
        return github_history.history(session, args["repo"], args["sha"], args["kind"], args["page"])
    if op == "read" and set(args) in ({"repo", "sha", "paths"}, {"repo", "sha", "paths", "changes"}):
        account = github.account_link(session)
        pin = None
        try:
            if "changes" in args:
                result, pin = github_history.read(session, args["repo"], args["sha"], args["paths"], args["changes"])
                snapshot = pin.snapshot
            else:
                result, snapshot = github.read_bound(session, args["repo"], args["sha"], args["paths"])
        except project_github.BlockedFile:
            login.check()
            raise
        login.check()
        return {
            **result,
            "ref": access.issue(login.digest, result["repo"], result["sha"], pin, account=account, snapshot=snapshot),
        }
    if op == "repin" and set(args) == {"repo", "sha"}:
        # The new commit can point to the very same blobs. Verify the new
        # revision even when there is no file content to download.
        if not isinstance(args["repo"], str) or not isinstance(args["sha"], str):
            raise ValueError
        account = github.account_link(session)
        snapshot = github.check(session, args["repo"], args["sha"])
        login.check()
        return {"ref": access.issue(login.digest, args["repo"], args["sha"], account=account, snapshot=snapshot)}
    if op == "verify" and set(args) == {"ref"}:
        access.validate(login.digest, args["ref"])
        return {"valid": True}
    raise ValueError("请在登录后选择授权仓库。")


def _operate(user, cookie, body):
    if not body.get("scope") or not isinstance(body.get("op"), str):
        raise ValueError("请重新打开资料面板。")
    login = Login.current(user, cookie, body.pop("scope"))
    if not _SLOTS.acquire(blocking=False):
        raise AIServiceError("github_busy", "请稍后再试。", status=429)
    try:
        result = _apply(login, body.pop("op"), body)
        login.check()
        return result
    finally:
        _SLOTS.release()


@router.post("/api/chat/github")
async def projects(request: Request):
    user, denied = await support.async_require_user(request)
    if denied is not None:
        return denied
    if not support.exact_origin(request) or request.scope.get("query_string"):
        return support.error_response("请在本站操作。", 403, headers=_HEADERS)
    try:
        if (
            request.headers.get("content-type", "").split(";")[0].lower().strip()
            != "application/json"
        ):
            raise ValueError
        body = await support.read_json(request, max_length=8192)
        result = await asyncio.to_thread(
            _operate, user, request.state.session_token, body
        )
        return support.json_response(result, headers=_HEADERS)
    except project_github.BlockedFile as exc:
        return support.error_response(
            str(exc), 422, headers=_HEADERS, error_category="github_file_blocked", blocked_index=exc.index
        )
    except github.ReadTimedOut:
        return support.error_response(
            "GitHub 响应超时，请稍后重试。", 504, headers=_HEADERS, error_category="github_timeout"
        )
    except (ValueError, AIServiceError, support.ApiError) as exc:
        if isinstance(exc, ValueError):
            return support.error_response(
                "请核实只读授权、仓库版本和文件范围。", 400, headers=_HEADERS
            )
        result = support.service_error(exc, write=True)
        if result is None:
            return support.error_response("暂时无法核实授权。", 403, headers=_HEADERS)
        result.headers.update(_HEADERS)
        return result


def _complete(user, cookie, state, code):
    login = Login.current(user, cookie)
    session = access.identity(login.digest)
    github.complete(session, state, code)
    try:
        login.check()
    except AIServiceError:
        github.disconnect(session)
        raise


@router.get("/api/chat/github/callback")
async def callback(request: Request):
    # Top-level redirect from GitHub. The state is single-use and bound to this
    # login. No visitor-controlled redirect, HTML, scripts or external assets.
    user, denied = await support.async_require_user(request)
    params = getattr(request.state, "github_response", None)
    valid = False
    if (
        denied is None
        and params is not None
        and github.enabled()
        # GitHub.com may include the RFC 9207 issuer. Never infer an endpoint
        # from the callback or collapse duplicate parameters before validation.
        and len(params.multi_items()) == len(params)
        and set(params) in ({"state", "code"}, {"state", "code", "iss"})
        and ("iss" not in params or params["iss"] == github.OAUTH_ISSUER)
        and all(0 < len(v) <= 512 and v.isascii() for v in params.values())
    ):
        try:
            await asyncio.to_thread(
                _complete,
                user,
                request.state.session_token,
                params["state"],
                params["code"],
            )
            valid = True
        except (AIServiceError, ValueError):
            pass
    return RedirectResponse(
        "/api/chat/github/" + ("connected" if valid else "unavailable"),
        status_code=303,
        headers=_HEADERS,
    )


@router.get("/api/chat/github/connected")
@router.get("/api/chat/github/unavailable")
async def confirmation(request: Request):
    ok = request.url.path.endswith("/connected")
    if ok:
        # No query parameters or GitHub identity reach the application page.
        # The picker checks this login again before it even offers to list names.
        return RedirectResponse("/pages/ai-assistant.html#github-linked", status_code=303, headers=_HEADERS)
    return PlainTextResponse(
        "本次授权未完成。请关闭本页，从原站重新开始。",
        headers=_HEADERS,
    )
