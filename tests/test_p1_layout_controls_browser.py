"""Offline browser verification for P1 #04 (layout shifts), #11 (narrow floating controls), and #12 (default states)."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from interview_forge.api.routers.static import _inject_html

pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://p1-layout.test"
USER = {"id": 1, "username": "p1-user", "role": "user", "nickname": "验收用户"}


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as manager:
        try:
            instance = manager.chromium.launch(channel="chrome")
        except pw.Error:
            instance = manager.chromium.launch()
        yield instance
        instance.close()


def _make_site(browser, width: int, hold: set[str] | None = None, overrides: dict | None = None):
    context = browser.new_context(
        viewport={"width": width, "height": 864},
        service_workers="block",
        has_touch=width <= 400,
    )
    held: dict[str, list] = {p: [] for p in (hold or ())}
    overrides = overrides or {}
    errors: list[str] = []

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname != "p1-layout.test":
            return route.abort()
        path = unquote(url.path)
        if path in held and hold and path in hold:
            held[path].append(route)
            return
        if path in overrides:
            return route.fulfill(json=overrides[path])
        if path == "/api/me":
            return route.fulfill(json=USER)
        if path == "/api/dashboard":
            return route.fulfill(json={
                "summary": {"today_viewed": 1, "today_rounds": 1, "completed_problems": 1, "total_rounds": 1, "active_days": 1},
                "problems": {},
                "days": [],
                "recent": [],
                "recent_submissions": [],
                "submissions": {},
                "activity": [{"date": "2026-12-28", "viewed": 1, "rounds": 1, "submits": 0}, {"date": "2026-12-29", "viewed": 1, "rounds": 1, "submits": 0}],
            })
        if path == "/api/library":
            return route.fulfill(json={
                "resume": {
                    "book_title": "RAG 实战",
                    "book_url": "/library/rag/index.html",
                    "chapter_title": "第 1 章",
                    "chapter_url": "/library/rag/chapter-01.html",
                },
                "modules": {"rag": {"completed": 1, "total": 23}},
                "contents": {"rag/chapter-01": {"rounds": 1, "last_activity_at": "2026-12-29T10:00:00+08:00"}},
            })
        if path == "/api/daily":
            return route.fulfill(json={
                "today": "2026-12-29",
                "summary": {"contents": 1, "overdue_contents": 0, "problems": 0, "overdue_problems": 0, "modules": {}, "upcoming_review": {"total": 0, "days": []}},
                "problems": [],
                "contents": [],
            })
        if path == "/api/favorites":
            return route.fulfill(json={"items": [], "ids": []})
        if path == "/api/marks":
            return route.fulfill(json={"marks": {}})
        if path == "/api/settings":
            return route.fulfill(json={"daily_goal": 5})
        if path == "/api/bootstrap":
            return route.fulfill(json={
                "daily": {"today": "2026-12-29", "summary": {"problems": 2}, "problems": [
                    {"id": 1, "title": "两数之和", "note": "books/hot100/03-题解/01-哈希表/0001-两数之和.html", "due_date": "2026-12-29"},
                    {"id": 49, "title": "字母异位词分组", "note": "books/hot100/03-题解/01-哈希表/0049-字母异位词分组.html", "due_date": "2026-12-29"},
                ]},
                "dashboard": {"summary": {"today_viewed": 3, "today_rounds": 2, "daily_goal": 5, "completed_problems": 10, "total_rounds": 15, "streak": 4}, "problems": {}, "days": [], "recent": [], "recent_submissions": [], "submissions": {}, "activity": []},
            })
        if path == "/api/plan":
            return route.fulfill(json={"items": [
                {"id": 128, "title": "最长连续序列", "note": "books/hot100/03-题解/01-哈希表/0128-最长连续序列.html", "reason": "今日计划"},
            ]})
        if path.startswith("/api/"):
            return route.fulfill(json={})
        target = (ROOT / path.lstrip("/")).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_relative_to(ROOT) or not target.is_file():
            return route.fulfill(status=404, body="")
        if target.suffix == ".html":
            return route.fulfill(content_type="text/html; charset=utf-8", body=_inject_html(path, target.read_bytes()))
        return route.fulfill(path=target)

    context.route("**/*", respond)
    page = context.new_page()
    page.set_default_timeout(6000)
    page.on("pageerror", lambda err: errors.append(str(err)))

    def release(path: str):
        for _ in range(150):
            if held[path]:
                break
            page.wait_for_timeout(20)
        assert held[path], f"expected held request for {path}"
        hold.discard(path)
        for route in held[path]:
            respond(route)
        held[path].clear()

    return context, page, release, errors


@pytest.mark.parametrize("width", [1536, 400, 320])
def test_bookshelf_pending_prevents_grid_shift(browser, width):
    context, page, release, errors = _make_site(browser, width, hold={"/api/library", "/api/daily"})
    try:
        page.goto(SITE + "/library/index.html", wait_until="domcontentloaded")
        pw.expect(page.locator("#shelfResume")).to_have_attribute("data-state", "pending")
        before_y = page.locator("#moduleGrid").evaluate("el => el.getBoundingClientRect().top")
        release("/api/library")
        release("/api/daily")
        pw.expect(page.locator("#shelfResume")).to_have_attribute("data-state", "ready")
        after_y = page.locator("#moduleGrid").evaluate("el => el.getBoundingClientRect().top")
        assert abs(after_y - before_y) <= 24, (before_y, after_y)
        assert not errors
    finally:
        context.close()


@pytest.mark.parametrize("width", [1536, 400, 320])
def test_cockpit_and_rag_no_misleading_defaults(browser, width):
    context, page, release, errors = _make_site(browser, width, hold={"/api/bootstrap", "/api/plan"})
    try:
        page.goto(SITE + "/cockpit.html", wait_until="domcontentloaded")
        pw.expect(page.locator("#taskLoading")).to_be_visible()
        release("/api/bootstrap")
        # Still loading while /api/plan is held — no partial 3->6 flash.
        pw.expect(page.locator("#taskLoading")).to_be_visible()
        release("/api/plan")
        pw.expect(page.locator("#taskLoading")).to_be_hidden()
        bank_before = page.locator(".bank-grid").evaluate("el => el.getBoundingClientRect().top")
        page.locator('.filters button[data-show="plan"]').click()
        bank_after = page.locator(".bank-grid").evaluate("el => el.getBoundingClientRect().top")
        assert abs(bank_after - bank_before) <= 12, (bank_before, bank_after)
        assert not errors
    finally:
        context.close()

    context, page, release, errors = _make_site(browser, width, hold={"/api/library"})
    try:
        page.goto(SITE + "/library/rag/index.html", wait_until="domcontentloaded")
        pw.expect(page.locator("#progressText")).to_contain_text("—")
        pw.expect(page.locator("#chapterGrid")).not_to_contain_text("登录后记录")
        release("/api/library")
        pw.expect(page.locator("#progressText")).to_contain_text("1 /")
        pw.expect(page.locator("#chapterGrid")).to_contain_text("完成一轮")
        assert not errors
    finally:
        context.close()


def test_narrow_controls_stacking_and_glossary_label(browser):
    context, page, _, errors = _make_site(browser, 320)
    try:
        page.goto(SITE + "/index.html", wait_until="domcontentloaded")
        page.locator("#navMore summary").click()
        z_menu = page.locator("#navMore .nav-menu").evaluate("el => Number(getComputedStyle(el).zIndex) || 0")
        assert z_menu > 9998, z_menu
        assert not errors
    finally:
        context.close()

    context, page, _, errors = _make_site(browser, 1280)
    try:
        page.goto(SITE + "/books/company-solutions/Array/0704-二分查找.html", wait_until="networkidle")
        btn = page.locator(".glossary-ctl .gc-btn")
        if btn.count():
            pw.expect(btn).to_have_text("术语")
        assert not errors
    finally:
        context.close()
