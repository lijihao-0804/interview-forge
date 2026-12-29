"""Read-only P2 checks for the booking and LeetCode connection pages.

All responses are synthetic and every non-GET/HEAD request is rejected.
No real credentials, tokens, or reservations are used.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest

from interview_forge.api.routers.static import _inject_html

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://p2-surfaces.test"
ADMIN = {"id": 7, "username": "synthetic-admin", "role": "admin", "nickname": "合成管理员"}
USER = {"id": 8, "username": "synthetic-user", "role": "user", "nickname": "合成用户"}


class SyntheticSite:
    def __init__(self, browser, *, width: int, gym_configured: bool = True,
                 leetcode_saved: bool = True) -> None:
        self.context = browser.new_context(
            viewport={"width": width, "height": 900},
            locale="zh-CN",
            is_mobile=width <= 400,
            has_touch=width <= 400,
            service_workers="block",
        )
        self.gym_configured = gym_configured
        self.leetcode_saved = leetcode_saved
        self.calls: list[tuple[str, str]] = []
        self.errors: list[str] = []
        self.context.route("**/*", self._route)
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))

    def close(self) -> None:
        self.context.close()

    def open(self, path: str) -> None:
        self.page.goto(SITE + path, wait_until="domcontentloaded")

    def _route(self, route) -> None:
        url = urlsplit(route.request.url)
        if url.hostname != "p2-surfaces.test":
            route.abort()
            return
        method = route.request.method
        path = url.path
        self.calls.append((method, path))
        if method not in {"GET", "HEAD"}:
            route.fulfill(status=405, json={"error": "read-only synthetic fixture"})
            return
        if path == "/api/me":
            is_gym = self.page.url.find("/pages/tools/nju-booking.html") >= 0
            route.fulfill(json=ADMIN if is_gym else USER)
            return
        if path == "/api/tools/gym/credentials":
            route.fulfill(json={
                "configured": self.gym_configured,
                "account_masked": "522****35" if self.gym_configured else "",
                "updated_at": "2026-12-29T09:30:00+08:00" if self.gym_configured else "",
            })
            return
        if path == "/api/tools/gym/notify":
            route.fulfill(json={"configured": False, "recipient": "", "smtp": {"configured": False}})
            return
        if path == "/api/tools/gym/jobs":
            route.fulfill(json={"items": []})
            return
        if path == "/api/leetcode/status":
            if self.leetcode_saved:
                route.fulfill(json={
                    "credentials_saved": True,
                    "connected": False,
                    "reason": "expired",
                    "message": "LEETCODE_SESSION 或 csrftoken 已过期/无效（合成）",
                })
            else:
                route.fulfill(json={"credentials_saved": False, "connected": False})
            return
        if path.startswith("/api/"):
            route.fulfill(json={})
            return
        file = (ROOT / path.lstrip("/")).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():
            route.fulfill(status=404, body="")
            return
        if file.suffix == ".html":
            route.fulfill(
                body=_inject_html(path, file.read_bytes()),
                content_type="text/html; charset=utf-8",
            )
            return
        route.fulfill(path=file)


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as manager:
        try:
            instance = manager.chromium.launch(channel="chrome")
        except pw.Error:
            if not Path(manager.chromium.executable_path).is_file():
                pytest.skip("Install Chromium or Chrome for the browser tests")
            instance = manager.chromium.launch()
        yield instance
        instance.close()


def _assert_page_fits(page) -> None:
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.evaluate("document.body.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize("width", [320, 400, 1280])
def test_booking_saved_status_is_distinct_from_blank_inputs(browser, width):
    site = SyntheticSite(browser, width=width, gym_configured=True)
    page = site.page
    try:
        site.open("/pages/tools/nju-booking.html")
        state = page.locator("#cred-state")
        pw.expect(state).to_contain_text("已保存账号：522****35")
        pw.expect(state).to_contain_text("密码不会回显")
        assert page.locator("#cred-account").input_value() == ""
        assert page.locator("#cred-password").input_value() == ""
        assert "已保存" in page.locator("#cred-account").get_attribute("placeholder")
        assert "已保存" in page.locator("#cred-password").get_attribute("placeholder")
        assert "输入框空白时请以上方状态为准" in page.locator("#cred-blank-note").inner_text()
        assert "只有点击“清除账号”才会删除" in page.locator("#cred-blank-note").inner_text()
        assert page.locator("#cred-delete").is_enabled()
        assert "更新已保存账号" in page.locator("#cred-save").inner_text()
        before = len(site.calls)
        page.locator("#cred-save").click()
        pw.expect(page.locator("#cred-msg")).to_contain_text("输入框空白不会修改或删除已保存账号")
        assert site.calls[before:] == []
        assert page.locator("#job-date").get_attribute("min")
        _assert_page_fits(page)
        assert not [call for call in site.calls if call[0] not in {"GET", "HEAD"}]
        assert not site.errors
    finally:
        site.close()


@pytest.mark.parametrize("width", [320, 400])
def test_booking_unsaved_status_keeps_blank_form_explicit(browser, width):
    site = SyntheticSite(browser, width=width, gym_configured=False)
    page = site.page
    try:
        site.open("/pages/tools/nju-booking.html")
        pw.expect(page.locator("#cred-state")).to_contain_text("尚未保存账号密码")
        assert page.locator("#cred-account").input_value() == ""
        assert page.locator("#cred-password").input_value() == ""
        assert "输入学号" in page.locator("#cred-account").get_attribute("placeholder")
        assert page.locator("#cred-delete").is_disabled()
        assert "留空不会修改或删除账号" in page.locator("#cred-blank-note").inner_text()
        before = len(site.calls)
        page.locator("#cred-save").click()
        pw.expect(page.locator("#cred-msg")).to_contain_text("请同时填写学号和密码")
        assert site.calls[before:] == []
        _assert_page_fits(page)
        assert not [call for call in site.calls if call[0] not in {"GET", "HEAD"}]
        assert not site.errors
    finally:
        site.close()


@pytest.mark.parametrize("width", [320, 400, 1280])
def test_leetcode_connection_explains_actual_session_behavior_without_writes(browser, width):
    site = SyntheticSite(browser, width=width, leetcode_saved=True)
    page = site.page
    try:
        site.open("/pages/leetcode-connect.html")
        pw.expect(page.locator("#status")).to_contain_text("凭证已保存，但连接测试未通过")
        pw.expect(page.locator("#status")).to_contain_text("清除本站凭证")
        assert page.locator("#session").input_value() == ""
        assert page.locator("#csrf").input_value() == ""
        disclosure = " ".join(page.locator(".disclosure").inner_text().split())
        for text in (
            "不是只读授权",
            "没有可按本站需要缩小的权限范围",
            "只读取题目与提交记录",
            "过期时间由力扣控制",
            "最多缓存约 60 秒",
            "不会让该登录会话在力扣侧失效",
            "已经开始的一次同步仍可能完成",
            "留空的一项会被清空",
        ):
            assert text in disclosure
        sync_note = " ".join(page.locator(".sync-note").inner_text().split())
        assert "最多读取 50 页" in sync_note
        assert "最多检查最新 3 页" in sync_note
        assert "不会沿用全量续读位置" in sync_note
        before = len(site.calls)
        page.locator("#saveBtn").click()
        pw.expect(page.locator("#status")).to_contain_text("请先粘贴 LEETCODE_SESSION")
        assert site.calls[before:] == []
        cursors = page.evaluate("""() => {
          sessionStorage.clear();
          sessionStorage.setItem("forge_leetcode_sync_offset_incremental", "77");
          saveLeetcodeSyncCursor(true, {has_more: true, next_offset: 250});
          const afterFull = {
            full: leetcodeSyncCursor(true),
            incrementalRaw: sessionStorage.getItem("forge_leetcode_sync_offset_incremental"),
            storedFull: sessionStorage.getItem("forge_leetcode_sync_offset_full"),
          };
          sessionStorage.setItem("forge_leetcode_sync_offset_incremental", "99");
          saveLeetcodeSyncCursor(false, {has_more: true, next_offset: 300});
          return {
            afterFull,
            full: leetcodeSyncCursor(true),
            incremental: leetcodeSyncCursor(false),
            storedFull: sessionStorage.getItem("forge_leetcode_sync_offset_full"),
            incrementalRaw: sessionStorage.getItem("forge_leetcode_sync_offset_incremental"),
          };
        }""")
        assert cursors == {
            "afterFull": {"full": 250, "incrementalRaw": "77", "storedFull": "250"},
            "full": 250,
            "incremental": 0,
            "storedFull": "250",
            "incrementalRaw": None,
        }
        _assert_page_fits(page)
        assert not [call for call in site.calls if call[0] not in {"GET", "HEAD"}]
        assert not site.errors
    finally:
        site.close()


def test_leetcode_unsaved_copy_and_explicit_clear_label(browser):
    site = SyntheticSite(browser, width=400, leetcode_saved=False)
    page = site.page
    try:
        site.open("/pages/leetcode-connect.html")
        pw.expect(page.locator("#status")).to_contain_text("尚未保存凭证")
        assert page.locator("#clearBtn").inner_text() == "清除本站凭证"
        dialogs = []

        def dismiss_dialog(dialog):
            dialogs.append(dialog.message)
            dialog.dismiss()

        page.once("dialog", dismiss_dialog)
        before = len(site.calls)
        page.locator("#clearBtn").click()
        page.wait_for_timeout(50)
        assert dialogs == ["清除本站保存的力扣凭证？这不会在力扣侧退出登录，也不会删除已同步的学习记录。"]
        assert site.calls[before:] == []
        clear_script = (ROOT / "pages/leetcode-connect.html").read_text(encoding="utf-8")
        assert "不会在力扣侧退出登录，也不会删除已同步的学习记录" in clear_script
        assert "力扣侧会话未被本站注销" in clear_script
        _assert_page_fits(page)
        assert not [call for call in site.calls if call[0] not in {"GET", "HEAD"}]
        assert not site.errors
    finally:
        site.close()
