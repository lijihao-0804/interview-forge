"""History page state transitions with local static assets and synthetic API data."""
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from interview_forge.api.routers.static import _inject_html

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
SITE = "https://study.test"
PAGE = SITE + "/pages/history.html"

USER_A = {"id": 42, "username": "student-a", "email": "a@example.test", "role": "user"}
USER_B = {"id": 51, "username": "student-b", "email": "b@example.test", "role": "user"}
ROUTE_49 = "/books/hot100/03-solutions/0049-group-anagrams.html"
MANIFEST = {
    "modules": [{
        "id": "hot100",
        "chapters": [{
            "id": "hot100:0049",
            "title": "字母异位词分组",
            "url": "../books/hot100/03-solutions/0049-group-anagrams.html",
        }],
    }],
}
HISTORY_A = {
    "summary": {
        "today_viewed": 7,
        "today_rounds": 2,
        "completed_problems": 18,
        "streak": 4,
    },
    "activity": [
        {
            "date": f"2026-01-{day:02}",
            "viewed": day,
            "rounds": 1 if day % 2 else 0,
            "submits": 1 if day % 3 == 0 else 0,
        }
        for day in range(1, 10)
    ],
    "recent": [{
        "problem_id": 49,
        "action": "complete",
        "round_no": 2,
        "studied_at": "2026-01-09T10:00:00+08:00",
    }],
    "recent_submissions": [{
        "content_id": "hot100:0049",
        "status": "accepted",
        "lang": "Python",
        "submitted_at": "2026-01-09T11:00:00+08:00",
    }],
}
HISTORY_B = {
    "summary": {
        "today_viewed": 99,
        "today_rounds": 8,
        "completed_problems": 120,
        "streak": 12,
    },
    "activity": [{"date": "2026-02-02", "viewed": 12, "rounds": 2, "submits": 1}],
    "recent": [{
        "problem_id": "hot100:0049",
        "action": "view",
        "studied_at": "2026-02-02T09:00:00+08:00",
    }],
    "recent_submissions": [],
}
EMPTY_HISTORY = {
    "summary": {},
    "activity": [],
    "recent": [],
    "recent_submissions": [],
}


def wait_until(page, predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        page.wait_for_timeout(10)
    raise AssertionError("timed out waiting for fixture state")


class SyntheticSite:
    def __init__(self, browser, width=1280, height=900):
        self.width = width
        self.context = browser.new_context(
            viewport={"width": width, "height": height},
            locale="zh-CN",
            is_mobile=width <= 400,
            has_touch=width <= 400,
            service_workers="block",
        )
        self.me_response = {"status": 200, "json": USER_A}
        self.dashboard_response = {"status": 200, "json": HISTORY_A}
        self.manifest_response = {"status": 200, "json": MANIFEST}
        self.hold_me = False
        self.hold_dashboard = False
        self.hold_manifest = False
        self.held_me = []
        self.held_dashboard = []
        self.held_manifest = []
        self.calls = []
        self.errors = []
        self.context.route("**/*", self._route)
        self.page = self.context.new_page()
        self.page.set_default_timeout(5000)
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))

    def close(self):
        self.context.close()

    def open(self, suffix=""):
        self.page.goto(PAGE + suffix, wait_until="domcontentloaded")

    @staticmethod
    def respond(route, spec):
        if spec.get("abort"):
            route.abort("failed")
            return
        route.fulfill(status=int(spec.get("status", 200)), json=spec.get("json", {}))

    def _route(self, route):
        url = urlsplit(route.request.url)
        if url.hostname != "study.test":
            route.abort()
            return
        path = url.path
        if path.startswith("/api/"):
            self.calls.append((route.request.method, path))
            if path == "/api/me":
                if self.hold_me:
                    self.held_me.append((route, self.me_response))
                    return
                self.respond(route, self.me_response)
                return
            if path == "/api/dashboard":
                if self.hold_dashboard:
                    self.held_dashboard.append((route, self.dashboard_response))
                    return
                self.respond(route, self.dashboard_response)
                return
            route.fulfill(status=200, json={})
            return
        if path == "/library/manifest.json":
            if self.hold_manifest:
                self.held_manifest.append((route, self.manifest_response))
                return
            self.respond(route, self.manifest_response)
            return
        file = (ROOT / path.lstrip("/")).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file():
            route.fulfill(status=404, body="")
            return
        if file.suffix != ".html":
            route.fulfill(path=file)
            return
        content = _inject_html(path, file.read_bytes(), embedded="embedded=1" in url.query)
        route.fulfill(body=content, content_type="text/html; charset=utf-8")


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
    fixture = SyntheticSite(browser)
    yield fixture
    fixture.close()
    assert not fixture.errors


def assert_shell_state(page, state):
    pw.expect(page.locator("#historyShell")).to_have_attribute("data-history-state", state)


def assert_fits_viewport(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    offenders = page.evaluate("""() => {
      const shell = document.getElementById('historyShell');
      return Array.from(shell.children)
        .filter(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden')
        .map(el => {
          const rect = el.getBoundingClientRect();
          return { id: el.id || el.className, left: rect.left, right: rect.right };
        })
        .filter(rect => rect.left < -0.5 || rect.right > window.innerWidth + 0.5);
    }""")
    assert offenders == []


def test_slow_verification_and_dashboard_loading_are_distinct(site):
    page, fixture = site.page, site
    fixture.hold_me = True
    fixture.hold_dashboard = True
    with page.expect_request(SITE + "/api/me"):
        fixture.open()
    wait_until(page, lambda: len(fixture.held_me) == 1)

    assert_shell_state(page, "verifying")
    pw.expect(page.locator("#historyState")).to_be_visible()
    pw.expect(page.locator("#historyStateTitle")).to_have_text("正在确认登录状态…")
    pw.expect(page.locator("#historyStats")).to_be_hidden()
    pw.expect(page.locator("#notice")).to_be_hidden()
    assert fixture.calls.count(("GET", "/api/dashboard")) == 0

    me_route, me_spec = fixture.held_me.pop(0)
    with page.expect_request(SITE + "/api/dashboard"):
        fixture.respond(me_route, me_spec)
    wait_until(page, lambda: len(fixture.held_dashboard) == 1)

    assert_shell_state(page, "loading")
    pw.expect(page.locator("#historyStateTitle")).to_have_text("正在加载学习记录…")
    pw.expect(page.locator("#historyStats")).to_be_hidden()
    pw.expect(page.locator("#historyColumns")).to_be_hidden()

    dashboard_route, dashboard_spec = fixture.held_dashboard.pop(0)
    fixture.respond(dashboard_route, dashboard_spec)
    assert_shell_state(page, "ready")
    pw.expect(page.locator("#historyState")).to_be_hidden()
    pw.expect(page.locator("#historyStats")).to_be_visible()
    pw.expect(page.locator("#todayViewed")).to_have_text("7")


def test_dashboard_failure_retry_shows_loading_then_recovers(site):
    page, fixture = site.page, site
    fixture.dashboard_response = {"status": 503, "json": {"error": "unavailable"}}
    fixture.open()

    assert_shell_state(page, "error")
    pw.expect(page.locator("#notice")).to_be_visible()
    pw.expect(page.locator("#notice [data-retry]")).to_be_visible()
    assert "学习记录暂时无法加载" in page.locator("#notice").inner_text()
    assert "等待学习记录加载" not in page.locator("#historyShell").inner_text()
    pw.expect(page.locator("#historyStats")).to_be_hidden()

    fixture.dashboard_response = {"status": 200, "json": HISTORY_A}
    fixture.hold_dashboard = True
    with page.expect_request(SITE + "/api/dashboard"):
        page.locator("#notice [data-retry]").click()
    wait_until(page, lambda: len(fixture.held_dashboard) == 1)

    assert_shell_state(page, "loading")
    pw.expect(page.locator("#historyStateTitle")).to_have_text("正在加载学习记录…")
    pw.expect(page.locator("#notice")).to_be_hidden()
    assert fixture.calls.count(("GET", "/api/dashboard")) == 2

    dashboard_route, dashboard_spec = fixture.held_dashboard.pop(0)
    fixture.respond(dashboard_route, dashboard_spec)
    assert_shell_state(page, "ready")
    pw.expect(page.locator("#todayViewed")).to_have_text("7")


def test_loaded_empty_is_distinct_from_loading(site):
    page, fixture = site.page, site
    fixture.dashboard_response = {"status": 200, "json": EMPTY_HISTORY}
    fixture.open()

    assert_shell_state(page, "empty")
    pw.expect(page.locator("#historyState")).to_be_visible()
    pw.expect(page.locator("#historyStateTitle")).to_have_text("还没有学习记录")
    pw.expect(page.locator("#historyStateCopy")).to_contain_text("打开题解或阅读章节后")
    pw.expect(page.locator("#historyStats")).to_be_visible()
    pw.expect(page.locator("#todayViewed")).to_have_text("0")
    pw.expect(page.locator("#todayRounds")).to_have_text("0")
    pw.expect(page.locator("#completedCount")).to_have_text("0")
    pw.expect(page.locator("#streakCount")).to_have_text("0")
    pw.expect(page.locator("#historyColumns")).to_be_hidden()
    pw.expect(page.locator("#historySubmits")).to_be_hidden()
    pw.expect(page.locator("#notice")).to_be_hidden()
    assert page.locator("#historyShell").get_attribute("aria-busy") is None
    pw.expect(page.locator("#historyState")).to_have_attribute("role", "status")
    assert "正在加载学习记录" not in page.locator("#historyShell").inner_text()


def test_guest_state_preserves_hash_and_does_not_fetch_dashboard(site):
    page, fixture = site.page, site
    fixture.me_response = {"status": 401, "json": {}}
    fixture.open("?from=audit#d-2026-01-02")

    assert_shell_state(page, "guest")
    pw.expect(page.locator("#notice")).to_be_visible()
    pw.expect(page.locator("#notice")).to_contain_text("学习记录需登录后查看")
    pw.expect(page.locator("#historyState")).to_be_hidden()
    pw.expect(page.locator("#historyStats")).to_be_hidden()
    pw.expect(page.locator("#historyColumns")).to_be_hidden()
    pw.expect(page.locator("#notice [data-retry]")).to_have_count(0)
    pw.expect(page.locator("#dayList .empty")).to_have_count(0)
    login_href = page.locator("#notice a").filter(has_text="登录").get_attribute("href")
    register_href = page.locator("#notice a").filter(has_text="注册").get_attribute("href")
    expected_next = "/pages/history.html?from=audit#d-2026-01-02"
    assert parse_qs(urlsplit(login_href).query)["next"] == [expected_next]
    assert parse_qs(urlsplit(register_href).query)["next"] == [expected_next]
    assert fixture.calls.count(("GET", "/api/dashboard")) == 0
    pw.expect(page.locator("#moreDays")).to_be_hidden()


def test_auth_switch_ignores_late_dashboard_response(site):
    page, fixture = site.page, site
    fixture.hold_dashboard = True
    with page.expect_request(SITE + "/api/dashboard"):
        fixture.open()
    wait_until(page, lambda: len(fixture.held_dashboard) == 1)
    assert_shell_state(page, "loading")

    fixture.me_response = {"status": 200, "json": USER_B}
    fixture.dashboard_response = {"status": 200, "json": HISTORY_B}
    with page.expect_request(SITE + "/api/dashboard"):
        page.evaluate("InterviewForgeAuth.refresh()")
    wait_until(page, lambda: len(fixture.held_dashboard) == 2)
    assert_shell_state(page, "loading")

    route_b, spec_b = fixture.held_dashboard[1]
    fixture.respond(route_b, spec_b)
    assert_shell_state(page, "ready")
    pw.expect(page.locator("#todayViewed")).to_have_text("99")
    pw.expect(page.locator("#dayList")).to_contain_text("2026-02-02")

    route_a, spec_a = fixture.held_dashboard[0]
    fixture.respond(route_a, spec_a)
    page.wait_for_timeout(100)
    assert_shell_state(page, "ready")
    pw.expect(page.locator("#todayViewed")).to_have_text("99")
    pw.expect(page.locator("#dayList")).not_to_contain_text("2026-01-09")


def test_late_response_after_guest_transition_is_ignored(site):
    page, fixture = site.page, site
    fixture.hold_dashboard = True
    with page.expect_request(SITE + "/api/dashboard"):
        fixture.open()
    wait_until(page, lambda: len(fixture.held_dashboard) == 1)

    page.evaluate("InterviewForgeAuth.markGuest('logout')")
    assert_shell_state(page, "guest")
    route_a, spec_a = fixture.held_dashboard.pop(0)
    fixture.respond(route_a, spec_a)
    page.wait_for_timeout(100)
    assert_shell_state(page, "guest")
    assert page.locator("#todayViewed").text_content() == "—"
    assert "2026-01-09" not in page.locator("#historyShell").inner_text()


def test_session_check_error_can_retry(site):
    page, fixture = site.page, site
    fixture.me_response = {"status": 503, "json": {"error": "unavailable"}}
    fixture.open()

    assert_shell_state(page, "error")
    pw.expect(page.locator("#notice")).to_contain_text("暂时无法确认登录状态")
    pw.expect(page.locator("#notice [data-retry]")).to_be_visible()
    pw.expect(page.locator("#historyStats")).to_be_hidden()

    fixture.me_response = {"status": 200, "json": USER_B}
    fixture.dashboard_response = {"status": 200, "json": HISTORY_B}
    fixture.hold_dashboard = True
    with page.expect_request(SITE + "/api/me"):
        page.locator("#notice [data-retry]").click()
    wait_until(page, lambda: len(fixture.held_dashboard) == 1)
    assert_shell_state(page, "loading")
    pw.expect(page.locator("#historyStateTitle")).to_have_text("正在加载学习记录…")

    dashboard_route, dashboard_spec = fixture.held_dashboard.pop(0)
    fixture.respond(dashboard_route, dashboard_spec)
    assert_shell_state(page, "ready")
    pw.expect(page.locator("#todayViewed")).to_have_text("99")
    assert fixture.calls.count(("GET", "/api/me")) == 2


def test_date_hash_expands_and_recent_links_resolve_from_manifest(site):
    page, fixture = site.page, site
    fixture.open("#d-2026-01-01")

    assert_shell_state(page, "ready")
    pw.expect(page.locator("#moreDays")).to_have_attribute("aria-expanded", "true")
    pw.expect(page.locator("#d-2026-01-01")).to_be_focused()

    event_link = page.locator("#eventList .event-title a").first
    submit_link = page.locator("#submitList .event-title a").first
    pw.expect(event_link).to_have_text("字母异位词分组")
    pw.expect(event_link).to_have_attribute("href", ROUTE_49)
    pw.expect(event_link).to_have_attribute("target", "_blank")
    pw.expect(event_link).to_have_attribute("rel", "noopener noreferrer")
    pw.expect(submit_link).to_have_attribute("href", ROUTE_49)

    page.locator("#moreDays").click()
    pw.expect(page.locator("#moreDays")).to_have_attribute("aria-expanded", "false")
    pw.expect(page.locator("#d-2026-01-02")).to_be_hidden()
    page.evaluate("location.hash = 'd-2026-01-02'")
    pw.expect(page.locator("#moreDays")).to_have_attribute("aria-expanded", "true")
    pw.expect(page.locator("#d-2026-01-02")).to_be_focused()


@pytest.mark.parametrize("width", [1280, 400, 320])
def test_history_states_fit_desktop_and_narrow_viewports(browser, width):
    fixture = SyntheticSite(browser, width=width, height=900)
    page = fixture.page
    try:
        fixture.hold_me = True
        fixture.hold_dashboard = True
        with page.expect_request(SITE + "/api/me"):
            fixture.open()
        wait_until(page, lambda: len(fixture.held_me) == 1)
        assert_shell_state(page, "verifying")
        assert_fits_viewport(page)

        me_route, me_spec = fixture.held_me.pop(0)
        with page.expect_request(SITE + "/api/dashboard"):
            fixture.respond(me_route, me_spec)
        wait_until(page, lambda: len(fixture.held_dashboard) == 1)
        assert_shell_state(page, "loading")
        assert_fits_viewport(page)

        dashboard_route, dashboard_spec = fixture.held_dashboard.pop(0)
        fixture.respond(dashboard_route, dashboard_spec)
        assert_shell_state(page, "ready")
        page.locator("#moreDays").click()
        pw.expect(page.locator("#moreDays")).to_have_attribute("aria-expanded", "true")
        assert_fits_viewport(page)

        fixture.hold_me = False
        fixture.hold_dashboard = False
        fixture.dashboard_response = {"status": 503, "json": {"error": "unavailable"}}
        page.reload(wait_until="domcontentloaded")
        assert_shell_state(page, "error")
        pw.expect(page.locator("#notice [data-retry]")).to_be_visible()
        assert_fits_viewport(page)

        fixture.dashboard_response = {"status": 200, "json": EMPTY_HISTORY}
        page.locator("#notice [data-retry]").click()
        assert_shell_state(page, "empty")
        assert_fits_viewport(page)

        page.evaluate("InterviewForgeAuth.markGuest('logout')")
        assert_shell_state(page, "guest")
        assert_fits_viewport(page)

        fixture.me_response = {"status": 503, "json": {"error": "unavailable"}}
        page.reload(wait_until="domcontentloaded")
        assert_shell_state(page, "error")
        pw.expect(page.locator("#notice [data-retry]")).to_be_visible()
        assert_fits_viewport(page)
    finally:
        fixture.close()
    assert not fixture.errors
