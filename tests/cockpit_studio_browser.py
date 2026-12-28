"""Offline cockpit UI regression. Run python -m tests.cockpit_studio_browser."""
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from interview_forge.api.routers.static import _inject_html
from interview_forge.services.catalog import public_catalog


ROOT = Path(__file__).resolve().parents[1]
BASE = "https://cockpit.test"
CATALOG = public_catalog()


def check(browser, width):
    today = date.today()
    day = today.isoformat()
    problems = CATALOG["problems"]
    tasks = [
        {"id": row["id"], "title": row["title"], "note": row["url"], "due_date": day}
        for row in problems[:3]
    ]
    dashboard = {
        "today": day,
        "problems": {str(tasks[0]["id"]): {"rounds": 1, "last_viewed_at": day + "T02:00:00Z"}},
        "summary": {"completed_problems": 1, "daily_goal": 3, "today_rounds": 1, "streak": 2},
        "activity": [{"date": day, "rounds": 1}, {"date": str(today - timedelta(days=1)), "viewed": 1}],
    }
    fixtures = {
        "/api/catalog": CATALOG,
        "/api/dashboard": dashboard,
        "/api/bootstrap": {
            "dashboard": {"summary": dashboard["summary"]},
            "daily": {"today": day, "problems": tasks[:2], "summary": {"problems": 2}},
        },
        "/api/plan": {"items": tasks[1:]},
        "/api/coach/insights/recent": {"items": []},
        "/api/library": {"contents": {}, "modules": {}},
        "/api/chat/sessions": {"items": [{"id": "coach_sample", "title": "新会话"}]},
        "/api/chat/sessions/coach_sample/messages": {
            "items": [], "session": {"id": "coach_sample", "title": "新会话"},
        },
        "/api/chat/sessions/coach_sample/actions": {"items": [], "receipts": [], "proposals": True},
        "/api/chat/materials": {"scope": "test", "github": False},
        "/api/weather": {
            "location": {"display_name": "南京", "mode": "default"},
            "current": {"temperature": 19, "apparent_temperature": 18, "description": "雨"},
            "daily": {"temperature_max": 21, "temperature_min": 13, "precipitation_probability_max": 70},
        },
    }
    context = browser.new_context(viewport={"width": width, "height": 820}, service_workers="block",
                                  reduced_motion="reduce", has_touch=width<740)
    errors, writes = [], []
    page = context.new_page()
    page.set_default_timeout(5500)
    page.on("pageerror", lambda error: errors.append(str(error)))
    guest = False

    def serve(route):
        url = urlsplit(route.request.url)
        if url.netloc != "cockpit.test" or url.path.endswith("service-worker.js"):
            return route.abort()
        if route.request.method not in {"GET", "HEAD"}:
            writes.append(url.path)
            return route.abort()
        if url.path == "/api/me":
            if guest:
                return route.fulfill(status=401, json={})
            return route.fulfill(json={"username":"test", "id":7, "nickname":"同学", "role":"user"})
        if url.path.startswith("/api/"):
            return route.fulfill(json=fixtures.get(url.path, {}))
        path = (ROOT / url.path.lstrip("/")).resolve()
        if path.is_relative_to(ROOT) and path.is_file():
            if path.suffix == ".html":
                return route.fulfill(content_type="text/html", body=_inject_html(url.path, path.read_bytes()))
            return route.fulfill(path=path)
        return route.abort()

    context.route("**/*", serve)
    node = page.locator

    def change_role(role):
        page.evaluate("""role => document.dispatchEvent(new CustomEvent("interviewforge:auth-change",
            {detail:{status:"authenticated", user:{id:7, username:"test", role}}}))""", role)

    try:
        page.goto(BASE+"/cockpit.html")
        expect(node(".task")).to_have_count(3)
        expect(node("#dataPage")).to_be_hidden()
        expect(node("#qaEntry")).to_be_hidden()
        expect(node(".quick-tools")).to_be_hidden()
        expect(node(".study-actions .data-link")).to_be_visible()
        expect(node("#resumeLink")).to_have_attribute("href", tasks[0]["note"])
        assert node(".task").first.bounding_box()["y"] < 560
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        node("[data-show=plan]").click()
        expect(node(".task")).to_have_count(2)
        node("[data-show=all]").click()
        node("#recentOpen").click()
        expect(node("#recentList a")).to_have_count(1)
        page.keyboard.press("Escape")
        node("#skyWeather").click()
        expect(node("#weather-temp")).to_have_text("19°")
        page.keyboard.press("Escape")
        node(".goal-footer [data-open=timer]").click()
        node("[data-minutes='45']").click()
        expect(node("#timerDisplay")).to_have_text("45:00")
        node("#timerSwitch").click()
        expect(node("#timerSwitch")).to_have_text("暂停")
        node("#timerReset").click()
        page.keyboard.press("Escape")
        node(".data-link").click()
        expect(node("#bankProgress")).to_contain_text("1 / " + str(len(problems)))
        expect(node(".ci-days button")).to_have_count(365)
        expect(node(".ci-topics")).to_contain_text(str(len(problems)) + " 题")
        for i in (0, 2, 1):
            node(".ci-period button").nth(i).click()
        node(".ci-days button").last.press("ArrowUp")
        expect(node(".ci-days [aria-pressed=true]")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        page.go_back()
        expect(node(".today-grid")).to_be_visible()
        node(".tools [data-open=apps]" if width<=1020 else ".side-apps button").click()
        expect(node("#entry-tools")).to_be_hidden()
        pin = node("[data-tool=pdf] button[aria-pressed]")
        pin.click()
        expect(pin).to_have_attribute("aria-pressed","true")
        page.keyboard.press("Escape")
        page.reload()
        expect(node("#appPins [data-tool=pdf]")).to_have_count(1)
        page.keyboard.press("Control+k")
        for q,title in (("146","LRU"),("9001","Softmax"),("Attention","Attention")):
            node("#launchQuery").fill(q)
            expect(node("#cp-options")).to_contain_text(title, ignore_case=True)
        node("#launchQuery").fill("/仓库")
        node("#launchQuery").press("Enter")
        expect(node("#projectRepo")).to_be_visible()
        expect(node("#materialsTitle")).to_have_text("GitHub 仓库")
        page.goto(BASE+"/cockpit.html")
        expect(node("#recentOpen")).to_be_visible()
        change_role("admin")
        shortcuts = node(".quick-tools a")
        expect(shortcuts).to_have_text(["工具箱", "南大预约", "代码纯享"])
        for i, path in enumerate(("tools.html", "tools/nju-booking.html", "tools/code-focus.html")):
            shortcut = shortcuts.nth(i)
            expect(shortcut).to_be_visible()
            expect(shortcut).to_have_attribute("href", "pages/" + path)
            expect(shortcut).to_have_attribute("data-navigation-policy", "same-tab")
            expect(shortcut.locator("svg").first).to_be_visible()
            assert shortcut.bounding_box()["height"] >= 44
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        node(".tools [data-open=apps]" if width<=1020 else ".side-apps button").click()
        expect(node("#appDirectory a").first).to_have_text("工具箱")
        expect(node("#entry-tools")).to_be_in_viewport()
        page.keyboard.press("Escape")
        page.keyboard.press("Control+k")
        for query in ("工具箱", "/南大预约", "代码纯享", "/工具箱"):
            node("#launchQuery").fill(query)
            expect(node("#cp-options")).to_contain_text(query)
        change_role("user")
        expect(node("#cp-options")).not_to_contain_text("工具箱")
        page.keyboard.press("Escape")
        expect(node("[data-admin-tool]:not([hidden])")).to_have_count(0)
        expect(node(".study-actions .data-link")).to_be_visible()
        change_role("admin")
        expect(node(".quick-tools")).to_be_visible()
        guest = True
        page.evaluate("""document.dispatchEvent(new CustomEvent("interviewforge:auth-change",
            {detail:{status:"guest"}}))""")
        expect(node("#guestMode")).to_be_visible()
        expect(node("[data-admin-tool]:not([hidden])")).to_have_count(0)
        expect(node(".home-actions")).to_be_hidden()
        expect(node("#recentList a,.task,.ci-days button")).to_have_count(0)
        page.reload()
        expect(node("#guestMode")).to_be_visible()
        expect(node("#dataPage")).to_be_hidden()
        assert not errors, errors
        assert not writes, writes
        print(width,"cockpit, analytics, app pins, search, chat and guest isolation passed",flush=True)
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as runtime:
        chrome = runtime.chromium.launch(channel="chrome", headless=True)
        try:
            for size in (390, 1366, 320):
                check(chrome,size)
        finally:
            chrome.close()
