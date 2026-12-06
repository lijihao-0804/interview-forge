"""Per-account gym browser session storage and SMS-login worker control.

Web 登录已经不再提供用户名密码表单，因此预约执行不再依赖密码，而是复用
一次人工短信登录产生的浏览器 storage_state。每个账号一份独立状态文件；
状态文件包含 CAS/场馆 cookie，按凭据级别保护，不写入日志。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from interview_forge.core.paths import DATA_DIR, ROOT

SESSION_DIR = DATA_DIR / "gym-sessions"
RUN_DIR = SESSION_DIR / "login-runs"
STATE_VERSION = 1


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _safe_key(username: str) -> str:
    return hashlib.sha256(str(username).encode("utf-8")).hexdigest()[:32]


def storage_path(username: str) -> Path:
    return SESSION_DIR / f"{_safe_key(username)}.json"


def meta_path(username: str) -> Path:
    return SESSION_DIR / f"{_safe_key(username)}.meta.json"


def account_masked(account: str) -> str:
    text = str(account or "")
    return text[:3] + "****" + text[-2:] if len(text) > 5 else "****"


def _challenge_dir(session_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", str(session_id or "")):
        raise ValueError("无效的登录会话编号")
    return RUN_DIR / session_id


def _read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _auth_cookie_names(state: dict) -> list[str]:
    names = []
    for cookie in state.get("cookies", []):
        name = str(cookie.get("name") or "")
        if name in {"CASTGC", "MOD_AUTH_CAS", "JSESSIONID", "asessionid"}:
            names.append(name)
    return names


def session_status(username: str, check: bool = False) -> dict:
    """Read the stored session. With check=True, also test it in a browser.

    The status endpoint should normally be cheap; the scheduler/worker performs
    the real navigation check before booking.
    """
    path = storage_path(username)
    meta = _read_json(meta_path(username), {}) or {}
    if not path.exists():
        return {
            "configured": False,
            "has_session": False,
            "valid": False,
            "detail": "尚未完成短信验证码登录",
            "account_masked": meta.get("account_masked", ""),
            "updated_at": meta.get("updated_at", ""),
            "last_checked_at": meta.get("last_checked_at", ""),
            "last_check_ok": meta.get("last_check_ok"),
            "expires": "missing",
        }
    state = _read_json(path, {}) or {}
    auth_names = _auth_cookie_names(state)
    expires_values = [
        c.get("expires") for c in state.get("cookies", [])
        if c.get("name") in set(auth_names) and c.get("domain", "").endswith("nju.edu.cn")
    ]
    non_session = [e for e in expires_values if isinstance(e, (int, float)) and e > 0]
    expires = "session-only"
    if non_session:
        expires = datetime.fromtimestamp(min(non_session), tz=timezone.utc).astimezone().isoformat(timespec="seconds")
    result = {
        "configured": True,
        "has_session": True,
        "valid": meta.get("last_check_ok") is True,
        "detail": "登录态文件已存在",
        "account_masked": meta.get("account_masked", ""),
        "logged_in_at": meta.get("logged_in_at", ""),
        "updated_at": meta.get("updated_at", datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(timespec="seconds")),
        "last_checked_at": meta.get("last_checked_at", ""),
        "last_check_ok": meta.get("last_check_ok"),
        "expires": expires,
        "auth_cookie_names": auth_names,
    }
    if check:
        result.update(check_session(username))
    return result


def _browser_launch(p, *, headless: bool, args: list[str]):
    """Use installed Chromium in production; fall back to Edge for Windows dev."""
    try:
        return p.chromium.launch(headless=headless, args=args)
    except Exception:
        if os.name == "nt":
            return p.chromium.launch(channel="msedge", headless=headless, args=args)
        raise


def check_session(username: str, timeout: int = 35) -> dict:
    """Navigate to the gym with the stored cookies and see whether it is usable."""
    path = storage_path(username)
    if not path.exists():
        return {"valid": False, "detail": "尚未完成短信验证码登录"}
    try:
        from playwright.sync_api import sync_playwright
        from interview_forge.services.gym_automation import _browser_launch_args
        with sync_playwright() as p:
            browser = _browser_launch(p, headless=True, args=_browser_launch_args())
            ctx = browser.new_context(
                storage_state=str(path),
                viewport={"width": 390, "height": 844},
                is_mobile=True, has_touch=True, device_scale_factor=3,
                user_agent=("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                            "Version/17.0 Mobile/15E148 Safari/604.1"),
                locale="zh-CN", timezone_id="Asia/Shanghai",
            )
            page = ctx.new_page()
            page.goto("https://ggtypt.nju.edu.cn/venue/venue-reservation/129",
                      wait_until="domcontentloaded", timeout=timeout * 1000)
            page.wait_for_timeout(2500)
            if "/venue/login" in page.url or "authserver" in page.url:
                try:
                    page.get_by_text("统一身份认证登录", exact=False).first.click(timeout=5000)
                    page.wait_for_timeout(7000)
                except Exception:
                    pass
            body = page.evaluate("() => (document.body.innerText || '').slice(0, 800)")
            valid = (
                "authserver" not in page.url
                and "/venue/login" not in page.url
                and ("venue-reservation" in page.url or "venue/home" in page.url)
                and "统一身份认证登录" not in body
            )
            if valid:
                ctx.storage_state(path=str(path))
            browser.close()
            meta = _read_json(meta_path(username), {}) or {}
            meta.update({"last_checked_at": _now(), "last_check_ok": valid})
            _write_json(meta_path(username), meta)
            return {"valid": valid, "detail": "登录态有效" if valid else "登录态已失效，请重新获取验证码",
                    "url": page.url, "checked_at": meta["last_checked_at"]}
    except Exception as exc:  # noqa: BLE001
        return {"valid": False, "detail": f"登录态检查异常：{type(exc).__name__}: {str(exc)[:160]}"}


def delete_session(username: str) -> dict:
    for path in (storage_path(username), meta_path(username)):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    return session_status(username)


def _tools_python() -> str:
    override = os.environ.get("GYM_TOOLS_PYTHON", "").strip()
    if override:
        return override
    for relative in ("Scripts/python.exe", "bin/python"):
        candidate = ROOT / ".venv-tools" / relative
        if candidate.exists():
            return str(candidate)
    # Production does not always have .venv-tools; the app's own Python is the
    # one that has Playwright/browser dependencies installed.
    return os.environ.get("PYTHON", "").strip() or sys.executable


def start_sms_login(username: str, account: str, timeout: float = 75) -> dict:
    """Spawn a one-shot login worker and wait until it reports that SMS was sent."""
    account = str(account or "").strip()
    if not account:
        raise ValueError("缺少登录账号/手机号")
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    session_id = uuid.uuid4().hex
    workdir = _challenge_dir(session_id)
    workdir.mkdir(parents=True, exist_ok=True)
    log_path = workdir / "worker.log"
    cmd = [
        _tools_python(), "-m", "interview_forge.services.gym_session_worker",
        "--username", username,
        "--account", account,
        "--session-id", session_id,
        "--state-path", str(storage_path(username)),
        "--workdir", str(workdir),
    ]
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    with log_path.open("w", encoding="utf-8") as log_file:
        subprocess.Popen(
            cmd, cwd=ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = _read_json(workdir / "status.json", {}) or {}
        phase = status.get("phase")
        if phase in {"sms_sent", "error"}:
            return {"session_id": session_id, **status}
        time.sleep(0.5)
    return {"session_id": session_id, "phase": "error", "detail": "验证码发送超时"}


def submit_code(session_id: str, code: str, timeout: float = 120) -> dict:
    workdir = _challenge_dir(session_id)
    if not workdir.exists():
        raise ValueError("登录会话已过期，请重新发送验证码")
    code = re.sub(r"\s+", "", str(code or ""))
    if not re.fullmatch(r"\d{4,8}", code):
        raise ValueError("验证码格式不正确")
    (workdir / "code.txt").write_text(code, encoding="utf-8")
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = _read_json(workdir / "result.json", {}) or {}
        if result.get("phase") in {"success", "error"}:
            if result.get("phase") == "success":
                # The worker has just tested the venue page; record that fact so
                # the UI can show a useful state immediately.
                username = result.get("username") or ""
                if username:
                    meta = _read_json(meta_path(username), {}) or {}
                    meta.update({"last_checked_at": _now(), "last_check_ok": True,
                                 "logged_in_at": _now()})
                    _write_json(meta_path(username), meta)
            return result
        time.sleep(0.5)
    return {"phase": "error", "detail": "验证码登录超时，请重新发送验证码"}


def begin_session(username: str, account: str) -> dict:
    """Start a login and return the challenge plus current session status."""
    started = start_sms_login(username, account)
    meta = _read_json(meta_path(username), {}) or {}
    meta.update({"account_masked": account_masked(account)})
    _write_json(meta_path(username), meta)
    return started
