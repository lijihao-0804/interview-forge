"""Run the study pages in Chromium with local assets and synthetic API responses only."""
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from interview_forge.api.routers.static import _inject_html

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
SITE = "https://study.test"
USER = {"id": 42, "username": "student", "email": "student@example.test", "role": "user"}


def favorites(*titles):
    items = [
        {"title": title, "target_type": "content" if i else "problem", "target_id": str(i + 1),
         "module_id": "a" if i else "hot100", "url": "/pages/tools.html"}
        for i, title in enumerate(titles)
    ]
    return {"items": items, "stats": {"hot100": 1, "a": len(items) - 1}}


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


@pytest.fixture
def site(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN",
                                  is_mobile=True, has_touch=True, service_workers="block")
    calls, errors = [], []
    data = {
        "/api/me": USER,
        "/api/favorites": favorites("两数之和", "检索增强"),
        "/api/dashboard": {
            "summary": {"today_viewed": 42},
            "activity": [{"date": f"2026-01-{day:02}", "viewed": day} for day in range(1, 10)],
        },
    }

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname != "study.test":
            return route.abort()
        path = url.path
        if path.startswith("/api/"):
            calls.append((route.request.method, path))
            value = data.get(path, {})
            if isinstance(value, int):
                return route.fulfill(status=value, json={})
            return route.fulfill(json=value)
        if path == "/library/manifest.json":
            return route.fulfill(json={"modules": []})
        file = (ROOT / path.lstrip("/")).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():
            return route.fulfill(status=404, body="")
        if file.suffix != ".html":
            return route.fulfill(path=file)
        content = _inject_html(path, file.read_bytes(), embedded="embedded=1" in url.query)
        return route.fulfill(body=content, content_type="text/html; charset=utf-8")

    context.route("**/*", respond)
    page = context.new_page()
    page.set_default_timeout(5000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    yield page, data, calls
    context.close()
    assert not errors


def open_page(page, name, suffix=""):
    page.goto(f"{SITE}/pages/{name}.html{suffix}", wait_until="domcontentloaded")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_account_navigation_and_guest_views(site):
    page, data, calls = site
    data["/api/me"] = 401
    for name, link in [("login", "#registerLink"), ("register", "#loginLink"),
                       ("forgot-password", "#loginLink"), ("account", "#guestLogin")]:
        open_page(page, name, "?next=https://study.test//example.invalid")
        target = urlsplit(page.locator(link).get_attribute("href"))
        expected = "/pages/account.html" if name == "account" else "/index.html"
        assert parse_qs(target.query)["next"] == [expected]
    open_page(page, "login", "?next=%2Fpages%2Fhistory.html%23d-2026-01-02")
    target = urlsplit(page.locator("#forgotLink").get_attribute("href"))
    assert parse_qs(target.query)["next"] == ["/pages/history.html#d-2026-01-02"]
    open_page(page, "leetcode-connect")
    page.locator("#authGate").wait_for()
    page.locator("#syncBtn").click()
    assert not [path for method, path in calls if method == "POST"]
    data["/api/me"] = USER
    open_page(page, "account")
    page.locator("#account").wait_for()
    assert USER["email"] in page.locator("#account").inner_text()


def test_favorites_filter_remove_and_sign_out(site):
    page, _, calls = site
    open_page(page, "favorites")
    pw.expect(page.locator(".fav")).to_have_count(2)
    page.locator("#typeContent").click()
    pw.expect(page.locator(".fav-title")).to_have_text("检索增强")
    page.locator("#searchInput").fill("两数")
    pw.expect(page.locator(".fav")).to_have_count(0)
    page.locator("#typeAll").click()
    pw.expect(page.locator(".fav-title")).to_have_text("两数之和")
    page.locator("#searchInput").clear()
    page.locator('[data-module="hot100"]').click()
    page.locator("[data-remove]").click()
    pw.expect(page.locator(".fav-title")).to_have_text("检索增强")
    page.locator("[data-remove]").click()
    page.locator("#emptyBox").wait_for()
    assert calls.count(("POST", "/api/favorites/remove")) == 2
    page.reload()
    page.locator(".fav-title").first.wait_for()
    page.locator("#searchInput").fill("两数")
    page.evaluate("InterviewForgeAuth.markGuest('logout')")
    page.locator("#searchInput").dispatch_event("input")
    assert page.locator("#searchInput").input_value() == ""
    assert "两数之和" not in page.locator(".shell").text_content()
    pw.expect(page.locator("#countText")).to_have_text("登录后查看")


def test_bookmarks_layout_and_reading_state_follow_the_account(site):
    page, data, calls = site
    data["/api/library"] = {
        "resume": {"book_title": "Redis", "book_url": "redis/index.html",
                   "chapter_title": "缓存机制", "chapter_url": "redis/chapter-04.html"},
        "modules": {"redis": {"completed": 3, "total": 9}},
    }
    data["/api/daily"] = {"summary": {"contents": 1, "modules": {"redis": {"due": 1}}}}
    data["/api/favorites/toggle"] = {"favorited": True}
    page.goto(SITE + "/library/index.html")
    pw.expect(page.locator("[data-resume-chapter]")).to_have_text("缓存机制")
    pw.expect(page.locator('[data-module-pct="redis"]')).to_have_text("33%")
    pw.expect(page.locator('[data-module-due="redis"]')).to_be_visible()
    page.locator("#shelfMore").click()
    pw.expect(page.locator("#forge-auth-pill")).to_be_visible()
    page.keyboard.press("Escape")
    pw.expect(page.locator("#shelfExtras")).to_be_hidden()
    page.locator("#shelfSearch").fill("redis")
    button = page.locator('[data-save-book="redis"]')
    with page.expect_request("**/api/favorites/toggle") as write:
        button.click()
    payload = write.value.post_data_json
    assert payload["target_id"] == "redis:@book"
    assert payload["target_type"] == "content"
    assert payload["url"] == "/library/redis/index.html"
    pw.expect(button).to_have_attribute("aria-pressed", "true")
    page.locator("#shelfSearch").clear()
    page.locator("#shelfSaved").click()
    pw.expect(page.locator("#moduleGrid .module-card:visible")).to_have_count(1)
    page.locator('[data-view="list"]').first.click()
    pw.expect(page.locator("#moduleGrid")).to_have_attribute("data-view", "list")
    page.evaluate("InterviewForgeAuth.markGuest('logout')")
    pw.expect(page.locator("#shelfResume")).to_be_hidden()
    pw.expect(button).to_have_attribute("aria-pressed", "false")
    pw.expect(page.locator("#shelfSaved")).to_have_attribute("aria-pressed", "false")
    pw.expect(page.locator('[data-module-due="redis"]')).to_be_hidden()
    assert calls.count(("POST", "/api/favorites/toggle")) == 1
    data["/api/favorites"]["items"].append(payload)
    open_page(page, "favorites")
    page.locator("#typeBook").click()
    pw.expect(page.locator(".fav-title")).to_have_text(payload["title"])
    page.locator("#typeContent").click()
    pw.expect(page.locator(".fav-title")).to_have_text("检索增强")


def test_history_retry_expand_and_deep_link(site):
    page, data, calls = site
    history = data["/api/dashboard"]
    data["/api/dashboard"] = 503
    open_page(page, "history")
    data["/api/dashboard"] = history
    page.locator("#notice [data-retry]").click()
    days = page.locator("#dayList li:visible")
    pw.expect(days).to_have_count(7)
    assert calls.count(("GET", "/api/dashboard")) == 2
    # Activity includes book chapters, while today's headline counts problems only.
    pw.expect(page.locator("#todayViewed")).to_have_text("42")
    pw.expect(page.locator("#todayRounds")).to_have_attribute("data-unit", "题")
    pw.expect(days.first).to_contain_text("浏览 9")
    pw.expect(page.locator(".list-head")).to_contain_text("题目和章节")
    page.locator("#moreDays").click()
    pw.expect(days).to_have_count(9)
    page.locator("#moreDays").click()
    pw.expect(days).to_have_count(7)
    page.evaluate("location.hash = 'd-2026-01-01'")
    pw.expect(page.locator("#d-2026-01-01")).to_be_focused()
    page.evaluate("InterviewForgeAuth.markGuest('logout')")
    assert page.locator("#todayViewed").inner_text() == "—"
    assert page.locator("#moreDays").text_content() == ""
    assert "2026-01-01" not in page.locator("#dayList").text_content()


@pytest.mark.parametrize(("name", "path"), [
    ("favorites", "/api/favorites"),
    ("history", "/api/dashboard"),
])
def test_late_result_after_logout(site, name, path):
    page, data, _ = site
    held = []
    page.route(SITE + path, lambda route: held.append(route))
    with page.expect_request(SITE + path):
        open_page(page, name)
    page.evaluate("InterviewForgeAuth.markGuest('logout')")
    assert len(held) == 1
    with page.expect_response(SITE + path):
        held[0].fulfill(json=data[path])
    page.wait_for_load_state("networkidle")
    content = page.locator(".shell").text_content()
    assert "登录" in content and "两数之和" not in content and "2026-01-09" not in content
    assert not page.locator(".fav, #dayList .day").count()


def test_two_tabs_refresh_same_identity_then_change(site):
    page, data, _ = site
    open_page(page, "favorites")
    page.locator("#searchInput").fill("两数之和")
    other = page.context.new_page()
    open_page(other, "history")
    pw.expect(other.locator("#todayViewed")).to_have_text("42")
    assert page.locator("#searchInput").input_value() == "两数之和"
    data["/api/me"] = {"id": 51, "username": "guest-51"}
    data["/api/favorites"] = favorites("第二位同学的收藏")
    with page.expect_navigation():
        other.evaluate("InterviewForgeAuth.refresh()")
    pw.expect(page.locator(".fav-title")).to_have_text("第二位同学的收藏")
    assert page.locator("#searchInput").input_value() == ""
    assert "两数之和" not in page.locator(".shell").text_content()



@pytest.mark.parametrize("name", ["account", "leetcode-connect", "history", "favorites"])
def test_snapshot_clear_does_not_reload_before_logout(site, name):
    page, _, calls = site
    other = page.context.new_page()
    open_page(other, "tools")
    other.locator("#forge-auth-pill").wait_for()
    open_page(page, name)
    ready = {"account": "#account", "leetcode-connect": "#status",
             "history": "#moreDays", "favorites": "#searchInput"}
    page.locator(ready[name]).wait_for()
    if name == "account":
        page.locator("#newEmail").fill("temporary@example.test")
    count = len(calls)
    other.evaluate("localStorage.removeItem('forge.auth.snapshot.v1')")
    page.locator(".session-notice").wait_for()
    assert not page.locator(ready[name]).is_visible()
    assert not page.locator("input").evaluate_all("items => items.some(item => item.value)")
    assert not {p for _, p in calls[count:]} & {
        "/api/me", "/api/favorites", "/api/dashboard", "/api/leetcode/status",
    }


@pytest.mark.parametrize("width", [320, 1280])
def test_header_tools_dont_cover_content(site, width):
    page, _, calls = site
    page.set_viewport_size({"width": width, "height": 820})
    open_page(page, "history")
    page.locator("#moreDays").wait_for()
    page.locator("#forge-auth-pill").wait_for()
    assistant = page.get_by_role("button", name="打开 AI 助手", exact=True)
    pw.expect(assistant).to_have_count(1)
    for item in ["#forge-auth-pill", "#forge-fb-btn", "#forge-theme-btn"]:
        assert page.locator(item).evaluate("el => getComputedStyle(el).position") == "static"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.route(SITE + "/pages/ai-assistant.html?embedded=1",
               lambda route: route.fulfill(content_type="text/html", body="<main>Test</main>"))
    assistant.click()
    page.locator(".if-ai-drawer-wrap .if-ai-close").click()
    page.locator(".if-ai-drawer-wrap").wait_for(state="hidden")
    assert not [path for method, path in calls if method == "POST"]


def test_tool_links_and_notice_reader(site):
    page, _, calls = site
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async text => {window.copy = text}}
    })""")
    open_page(page, "tools")
    page.locator("#copy-code-focus-link").click()
    assert page.evaluate("window.copy") == SITE + "/pages/code-focus-live.html"
    open_page(page, "notices")
    page.locator("#noticeFilter").fill("GitHub")
    page.locator(".notice-item").click()
    pw.expect(page.locator("#frameTitle")).to_contain_text("GitHub")
    frame = page.locator("#noticeFrame")
    assert "embedded=1" in frame.get_attribute("src")
    page.locator("#btnReload").click()
    assert "embedded=1" in frame.get_attribute("src")
    assert not [path for method, path in calls if method == "POST"]
