"""One-shot SMS login worker for the gym tool.

The web authserver now serves dynamic-code login to this host.  The worker:
  1. opens the auth page in a mobile browser,
  2. requests an SMS code and solves the slider,
  3. waits for a code file supplied by the API/frontend,
  4. completes login, opens the gym, and saves Playwright storage_state.

It never enters the booking/payment flow and never writes credentials/password
or SMS codes into logs.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

EHALL_URL = (
    "https://authserver.nju.edu.cn/authserver/login?service="
    "https%3A%2F%2Fehall.nju.edu.cn%3A443%2Flogin%3Fservice%3D"
    "https%3A%2F%2Fehall.nju.edu.cn%2Fywtb-portal%2Fofficial%2Findex.html"
)
GYM_URL = "https://ggtypt.nju.edu.cn/venue/venue-reservation/129"
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def _write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _body(page, limit: int = 500) -> str:
    try:
        return " | ".join((page.evaluate("() => document.body.innerText || ''") or "")[:limit].split())
    except Exception:
        return ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    parser.add_argument("--account", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--state-path", required=True)
    parser.add_argument("--workdir", required=True)
    args = parser.parse_args()
    workdir = Path(args.workdir)
    status_path = workdir / "status.json"
    result_path = workdir / "result.json"
    code_path = workdir / "code.txt"

    with sync_playwright() as p:
        browser = _launch_browser(p)
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True, has_touch=True, device_scale_factor=3,
            user_agent=UA, locale="zh-CN", timezone_id="Asia/Shanghai",
        )
        page = ctx.new_page()
        try:
            page.goto(EHALL_URL, wait_until="domcontentloaded", timeout=35000)
            # The page has multiple hidden forms; pick the visible dynamic-code username.
            try:
                page.get_by_placeholder("请输入手机号/学号").first.fill(args.account, timeout=10000)
            except Exception:
                page.locator("#username:visible").first.fill(args.account, timeout=10000)
            btn = page.locator("#getTelCode")
            if not btn.count():
                btn = page.get_by_text("获取验证码", exact=True)
            # SMS is rate-limited.  If the first click lands inside an existing
            # countdown, wait out the countdown and retry once instead of
            # reporting success even though no SMS was actually sent.
            request_ok = False
            for request_attempt in range(1, 3):
                btn.first.click(timeout=8000)
                slider_deadline = time.time() + 15
                while time.time() < slider_deadline and not page.locator(".sliderContainer").count():
                    page.wait_for_timeout(500)
                if page.locator(".sliderContainer").count():
                    from interview_forge.services.gym_automation import solve_slider
                    ok = solve_slider(page)
                    if not ok:
                        _write(status_path, {"phase": "error", "detail": "滑块验证未通过，请重试"})
                        _write(result_path, {"phase": "error", "detail": "滑块验证未通过，请重试"})
                        return
                page.wait_for_timeout(1500)
                body_now = page.evaluate("() => (document.body.innerText || '')")
                sent = "验证码已发送" in body_now or "已发送至手机" in body_now
                rate_limited = (not sent) and (
                    "后重发" in body_now or "重复发送" in body_now or "请稍后再试" in body_now
                )
                _write(status_path, {"phase": "sms_sent" if not rate_limited else "retry_wait",
                                     "detail": "验证码已发送至手机" if not rate_limited else "发送过于频繁，等待后重试",
                                     "url": page.url, "body": " | ".join(body_now.split())[:500]})
                if not rate_limited:
                    request_ok = True
                    break
                if request_attempt < 2:
                    page.wait_for_timeout(12000)
            if not request_ok:
                _write(status_path, {"phase": "error", "detail": "验证码发送过于频繁，请稍后重试",
                                     "url": page.url})
                _write(result_path, {"phase": "error", "detail": "验证码发送过于频繁，请稍后重试"})
                return
            _write(status_path, {"phase": "sms_sent", "detail": "验证码已发送至手机", "url": page.url})

            deadline = time.time() + 300
            while not code_path.exists() and time.time() < deadline:
                time.sleep(1)
            if not code_path.exists():
                _write(result_path, {"phase": "error", "detail": "等待验证码超时"})
                return
            code = code_path.read_text(encoding="utf-8").strip()
            code_path.unlink(missing_ok=True)
            if not code:
                _write(result_path, {"phase": "error", "detail": "验证码为空"})
                return
            try:
                page.get_by_placeholder("请输入短信验证码").first.fill(code, timeout=8000)
            except Exception:
                page.locator("#dynamicCode:visible").first.fill(code, timeout=8000)
            page.locator("#login_submit:visible").first.click(timeout=8000)
            page.wait_for_timeout(12000)
            if "authserver" in page.url:
                _write(result_path, {"phase": "error", "detail": "验证码登录未完成，请重试",
                                     "url": page.url, "body": _body(page)})
                return

            # Enter the gym through the venue login page; the ehall CAS cookie
            # should let this complete without another password/code.
            page.goto(GYM_URL, wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(2500)
            if "/venue/login" in page.url:
                try:
                    page.get_by_text("统一身份认证登录", exact=False).first.click(timeout=5000)
                    page.wait_for_timeout(7000)
                except Exception:
                    pass
            body = _body(page, 900)
            blocks = page.locator(".reserveBlock").count()
            valid = (
                "authserver" not in page.url
                and "/venue/login" not in page.url
                and ("venue-reservation" in page.url or "venue/home" in page.url)
                and "统一身份认证登录" not in body
            )
            if valid:
                state_path = Path(args.state_path)
                state_path.parent.mkdir(parents=True, exist_ok=True)
                # Keep cookies and localStorage from the live context.
                ctx.storage_state(path=str(state_path))
                try:
                    os.chmod(state_path, 0o600)
                except OSError:
                    pass
                _write(result_path, {"phase": "success", "detail": "短信登录成功，登录态已保存",
                                     "username": args.username,
                                     "url": page.url, "blocks": blocks, "body": body[:500]})
            else:
                _write(result_path, {"phase": "error", "detail": "登录后仍无法进入体育馆",
                                     "url": page.url, "body": body[:500]})
        except Exception as exc:  # noqa: BLE001
            _write(result_path, {"phase": "error", "detail": f"登录流程异常：{type(exc).__name__}: {str(exc)[:240]}"})
        finally:
            try:
                browser.close()
            except Exception:
                pass


def _launch_browser(p):
    args = _launch_args()
    try:
        return p.chromium.launch(headless=True, args=args)
    except Exception:
        if os.name == "nt":
            return p.chromium.launch(channel="msedge", headless=True, args=args)
        raise


def _launch_args():
    from interview_forge.services.gym_automation import _browser_launch_args
    return _browser_launch_args()


if __name__ == "__main__":
    main()
