"""Authentication, profile and session routes backed by services."""
from __future__ import annotations

import asyncio
from interview_forge.core.roles import role_fields

from fastapi import APIRouter, Request
from fastapi.responses import Response

from interview_forge.api.support import (
    async_require_user, client_ip, current_user,
    error_response, json_response, read_json, require_user, service_error, session_cookie,
)
from interview_forge.core.rate_limit import (
    login_rate_limit_clear, login_rate_limit_fail, login_rate_limit_ok,
)
from interview_forge.services.auth import (
    auth_login, change_own_password, create_session, destroy_session,
)
from interview_forge.services.community import (
    feedback_rate_limit_ok, feedback_rate_limit_record, feedback_replies, get_avatar, get_profile,
    save_feedback_image, set_profile, submit_feedback,
)
from interview_forge.services.registration import (
    captcha_config, confirm_email_change, registration_email_executor,
    register_with_email_code, reset_password_with_code, send_email_change_code,
    request_password_reset_code as send_password_reset_code, send_registration_code, verify_captcha,
)

router = APIRouter()


def _send_registration_job(email: object, token: object, ip: str):
    verify_captcha(token, ip)
    return send_registration_code(email, ip)


def _send_reset_job(email: object, token: object, ip: str):
    verify_captcha(token, ip)
    return send_password_reset_code(email, ip)


def _send_email_change_job(user_id: int, email: object, ip: str):
    return send_email_change_code(user_id, email, ip)


def _cookie(request: Request) -> str:
    for part in request.headers.get("cookie", "").split(";"):
        name, separator, value = part.strip().partition("=")
        if separator and name == "forge_session":
            return value
    return ""


def _handled(exc: BaseException, *, write: bool = False):
    return service_error(exc, write=write) or error_response("服务暂时不可用", 500)


@router.get("/api/me")
def me(request: Request):
    user = current_user(request)
    if user is None:
        return error_response("未登录", 401)
    return json_response({
        "username": str(user["username"]),
        "email": str(user["email"] or ""),
        "nickname": str(user["nickname"]),
        "lang": str(user["lang"]),
        **role_fields(user),
    })


@router.post("/api/login")
async def login(request: Request):
    try:
        payload = await read_json(request)
        ip = client_ip(request)
        if not login_rate_limit_ok(ip):
            raise ValueError("尝试次数过多，请 10 分钟后再试")
        identifier = ""
        for key in ("identifier", "username", "email", "account"):
            candidate = str(payload.get(key) or "").strip()
            if candidate:
                identifier = candidate
                break
        try:
            user = await asyncio.to_thread(
                auth_login, identifier, str(payload.get("password", ""))
            )
        except ValueError:
            login_rate_limit_fail(ip)
            raise
        login_rate_limit_clear(ip)
        token = await asyncio.to_thread(create_session, int(user["id"]))
        await _forget_voice(request)
        response = json_response({
            "ok": True,
            "username": str(user["username"]),
            "email": str(user["email"] or ""),
            **role_fields(user),
        }, 201)
        response.headers["set-cookie"] = session_cookie(request, token)
        return response
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/register/config")
def register_config():
    """Tell the public registration pages whether a bot check is required."""
    try:
        return json_response({"captcha": captcha_config()}, headers={"Cache-Control": "no-store"})
    except Exception as exc:
        response = _handled(exc)
        response.headers["Cache-Control"] = "no-store"
        return response


@router.post("/api/register/send-code")
async def register_send_code(request: Request):
    try:
        payload = await read_json(request)
        result = await asyncio.get_running_loop().run_in_executor(
            registration_email_executor,
            _send_registration_job,
            payload.get("email", ""),
            payload.get("captcha", ""),
            client_ip(request),
        )
        return json_response(result)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/register")
async def register(request: Request):
    try:
        payload = await read_json(request)
        user = await asyncio.to_thread(
            register_with_email_code,
            payload.get("email", ""),
            payload.get("username", ""),
            payload.get("password", ""),
            payload.get("code", ""),
            client_ip(request),
        )
        token = await asyncio.to_thread(create_session, int(user["id"]))
        await _forget_voice(request)
        response = json_response({"ok": True, "username": str(user["username"]), **role_fields(user)}, 201)
        response.headers["set-cookie"] = session_cookie(request, token)
        return response
    except BaseException as exc:
        return _handled(exc, write=True)


async def _forget_voice(request: Request):
    # Replacing the cookie must also invalidate an already open socket in another tab.
    if old := _cookie(request):
        from interview_forge.ai.chat.coach_voice import close_login
        await asyncio.to_thread(close_login, old)


@router.post("/api/password/forgot/send-code")
async def password_forgot_send_code(request: Request):
    try:
        payload = await read_json(request)
        result = await asyncio.get_running_loop().run_in_executor(
            registration_email_executor,
            _send_reset_job,
            payload.get("email", ""),
            payload.get("captcha", ""),
            client_ip(request),
        )
        return json_response(result)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/password/forgot/reset")
async def password_forgot_reset(request: Request):
    try:
        payload = await read_json(request)
        result = await asyncio.to_thread(
            reset_password_with_code,
            payload.get("email", ""),
            payload.get("code", ""),
            payload.get("password", ""),
            client_ip(request),
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/account/email/send-code")
async def account_email_send_code(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        result = await asyncio.get_running_loop().run_in_executor(
            registration_email_executor,
            _send_email_change_job,
            int(user["id"]),
            payload.get("email", ""),
            client_ip(request),
        )
        return json_response(result)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/account/email")
async def account_email_confirm(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        result = await asyncio.to_thread(
            confirm_email_change,
            int(user["id"]),
            payload.get("email", ""),
            payload.get("code", ""),
            payload.get("password", ""),
            client_ip(request),
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/logout")
async def logout(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        await read_json(request)
        token = _cookie(request)
        if token:
            await asyncio.to_thread(destroy_session, token)
        response = json_response({"ok": True}, 201)
        response.headers["set-cookie"] = session_cookie(request, "", expire=True)
        return response
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/profile")
def profile_get(request: Request):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        return json_response(get_profile(str(user["username"])))
    except BaseException as exc:
        return _handled(exc)


@router.post("/api/profile")
async def profile_set(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request, max_length=262144)
        result = await asyncio.to_thread(
            set_profile, str(user["username"]), payload.get("nickname") if "nickname" in payload else None,
            payload.get("avatar") if "avatar" in payload else None,
            payload.get("lang") if "lang" in payload else None,
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/password")
async def password(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request)
        result = await asyncio.to_thread(
            change_own_password, int(user["id"]), str(payload.get("old_password", "")),
            str(payload.get("new_password", "")), keep_token=_cookie(request),
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.get("/api/avatar/{username}")
def avatar(request: Request, username: str):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    try:
        value = get_avatar(username)
        if value is None:
            return error_response("未设置头像", 404)
        mime, blob = value
        return Response(content=blob, media_type=mime, headers={"Cache-Control": "max-age=60"})
    except (ValueError, TypeError):
        return error_response("未设置头像", 404)


@router.get("/api/feedback/replies")
def my_feedback_replies(request: Request):
    user, denied = require_user(request)
    if denied is not None:
        return denied
    return json_response({"items": feedback_replies(int(user["id"]))}, headers={"Cache-Control": "private, no-store"})


@router.post("/api/feedback/images")
async def feedback_image(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request, max_length=1_000_000, too_large_message="图片过大")
        result = await asyncio.to_thread(
            save_feedback_image, int(user["id"]), str(payload.get("data", ""))
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)


@router.post("/api/feedback")
async def feedback(request: Request):
    user, denied = await async_require_user(request)
    if denied is not None:
        return denied
    try:
        payload = await read_json(request, max_length=16384)
        ip = client_ip(request)
        if not feedback_rate_limit_ok(ip):
            raise ValueError("提交过于频繁，请稍后再试")
        feedback_rate_limit_record(ip)
        image_ids = payload.get("image_ids") or []
        if not isinstance(image_ids, list):
            raise ValueError("图片附件参数不合法")
        result = await asyncio.to_thread(
            submit_feedback, str(payload.get("content", "")), str(payload.get("contact", "")),
            str(payload.get("page", "")), request.headers.get("user-agent", ""),
            str(user["username"]), user_id=int(user["id"]), image_ids=image_ids,
        )
        return json_response(result, 201)
    except BaseException as exc:
        return _handled(exc, write=True)
