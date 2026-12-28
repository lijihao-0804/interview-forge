"""Offline cockpit integration. Run python tests/annual_launch_browser.py [chrome|msedge|chromium]."""
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://cockpit.test"
AUTH = """
window.sessionChange = (name, reason) => {
  window.session = name ? {status:'authenticated', user:{id:name}, reason} : {status:'guest'};
  document.dispatchEvent(new CustomEvent('interviewforge:auth-change', {detail:session}));
};
sessionChange('alice', 'cached');
window.InterviewForgeAuth = {ready:Promise.resolve(session), getState:()=>session};
"""
COMMON = """
const originalFetch = window.fetch;
window.fetch = (url, options) => {
  if (!String(url).startsWith('/api/report/annual')) return originalFetch(url, options);
  window.previewRequest = options;
  return originalFetch(url, options).finally(() => window.requestFinished=true);
};
window.ForgeAnnual = {
  year:()=>localStorage.year || '2025',
  seen:(u,y)=>!!localStorage[u.id+y],
  markSeen:(u,y)=>localStorage[u.id+y]='1',
  hasData:d=>d.count>0
};
"""
REPORT = """
<button onclick="parent.postMessage({type:'forge-annual-close'},location.origin)">关闭</button>
<script>
function send(type) {parent.postMessage({type:'forge-annual-'+type}, location.origin)}
function ready() {
  parent.ForgeAnnual.markSeen(parent.session.user, parent.ForgeAnnual.year());
  send('ready');
}
</script>
"""


def run(browser):
    page = browser.new_page(service_workers="block")
    page.set_default_timeout(3000)
    calls, held, errors = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    mode = "ok"

    def route_request(route):
        url = urlsplit(route.request.url)
        path = url.path
        if url.netloc != "cockpit.test":
            return route.abort()
        if path == "/cockpit.html":
            html = (ROOT / "cockpit.html").read_text(encoding="utf-8")
            html = html.replace("<head>", "<head><script>" + AUTH + "</script>")
            html = html.replace("</body>", '<script src="/assets/navigation-policy.js"></script></body>')
            return route.fulfill(content_type="text/html", body=html)
        if path == "/assets/annual-common.js":
            return route.fulfill(content_type="text/javascript", body=COMMON)
        if path == "/pages/annual-report.html":
            return route.fulfill(content_type="text/html", body=REPORT)
        if path == "/api/report/annual":
            calls.append(url.query)
            if mode == "hold":
                held.append(route)
                return
            if mode == "fail":
                return route.abort()
            return route.fulfill(json={"count": int(mode == "ok")})
        if path.startswith("/assets/") and (ROOT / path[1:]).is_file():
            return route.fulfill(path=ROOT / path[1:])
        return route.fulfill(status=401, json={})

    page.route("**/*", route_request)
    modal = page.locator("#annual-dialog")
    entry = page.locator("#entry-annual-report")
    exit_button = page.locator("#annual-exit")
    frame = page.frame_locator("#annual-dialog iframe")

    def start(name):
        page.goto(BASE + "/cockpit.html")
        page.evaluate("name=>sessionChange(name)", name)

    def opened():
        expect(modal).to_be_visible()
        expect(frame.get_by_role("button")).to_be_visible()
        assert modal.bounding_box() == dict(x=0, y=0, **page.viewport_size)

    def closed():
        expect(modal).to_be_hidden()
        page.wait_for_function("!history.state?.forgeAnnualOpen && !window.forgeAnnualPreview")
        expect(modal.locator("iframe")).to_have_count(0)

    start(None)
    expect(entry).to_be_visible()
    expect(entry).to_have_attribute("href", "pages/annual-report.html")
    page.evaluate("ForgeNavigationPolicy.setPreference('new-tab')")
    assert not entry.get_attribute("target")
    closed()
    assert not calls

    start("alice")
    opened()
    assert calls == ["year=2025"]
    assert page.evaluate("previewRequest.credentials === 'same-origin' && previewRequest.cache === 'no-store'")
    assert page.frames[1].url == BASE + "/pages/annual-report.html?embedded=1&year=2025"
    assert page.evaluate("forgeAnnualPreview") == dict(year="2025", userId="alice", data={"count": 1})
    expect(exit_button).to_be_visible()
    page.evaluate("""() => {
        const data={type:'forge-annual-close'};
        dispatchEvent(new MessageEvent('message',{origin:location.origin,source:window,data}));
        dispatchEvent(new MessageEvent('message',{origin:'https://other.test',source:document.querySelector('#annual-dialog iframe').contentWindow,data}));
    }""")
    opened()
    assert not page.evaluate("localStorage.alice2025")
    page.frames[1].evaluate("ready()")
    expect(exit_button).to_be_hidden()
    frame.get_by_role("button").click()
    closed()

    start("alice")
    page.set_viewport_size({"width": 375, "height": 720})
    entry.scroll_into_view_if_needed()
    entry.focus()
    y = page.evaluate("scrollY")
    entry.click()
    opened()
    assert len(calls) == 1
    page.frames[1].evaluate("send('empty')")
    frame.get_by_role("button").focus()
    page.keyboard.press("Escape")
    closed()
    expect(entry).to_be_focused()
    assert page.evaluate("scrollY") == y

    entry.click()
    opened()
    page.go_back()
    closed()
    page.evaluate("localStorage.year='2026'")
    start("alice")
    opened()
    assert calls[-1] == "year=2026"
    page.frames[1].evaluate("send('empty')")
    closed()
    assert not page.evaluate("localStorage.alice2026")

    start("bob")
    opened()
    page.evaluate("sessionChange('carol')")
    closed()
    start("bob")
    opened()
    page.evaluate("sessionChange(null)")
    closed()
    start("bob")
    opened()
    exit_button.click()
    closed()
    for mode in ("empty", "fail"):
        with page.expect_request("**/api/report/annual?*"):
            start("bob")
        page.wait_for_function("window.requestFinished")
        closed()
        assert not page.evaluate("localStorage.bob2026")

    mode = "hold"
    for action in ("logout", "switch", "manual", "widget"):
        with page.expect_request("**/api/report/annual?*"):
            start("bob")
        if action == "manual":
            entry.click()
            opened()
            exit_button.click()
        elif action == "widget":
            page.evaluate("""() => {
                const pill = document.createElement('div');
                pill.id = 'forge-auth-pill';
                pill.innerHTML = '<button>退出</button>';
                document.body.append(pill);
                pill.firstChild.click();
            }""")
        else:
            page.evaluate("sessionChange", None if action == "logout" else "alice")
        assert page.evaluate("previewRequest.signal.aborted")
        held.pop().fulfill(json={"count": 1})
        page.wait_for_function("window.requestFinished")
        closed()
        assert not page.evaluate("localStorage.bob2026")

    page.evaluate("() => { HTMLDialogElement.prototype.showModal = () => { throw Error() } }")
    entry.click()
    expect(page).to_have_url(BASE + "/pages/annual-report.html")
    assert not errors, errors
    print("Annual launch browser checks passed")


def run_reader(browser):
    """Run the deployed HTML injection, reader and cockpit against an offline fixture."""
    sys.path.insert(0, str(ROOT))
    from interview_forge.api.routers.static import _inject_html

    page = browser.new_page(viewport={"width": 1366, "height": 768}, service_workers="block")
    page.set_default_timeout(6500)
    account = {"id": 17, "nickname": "小星", "username": "reader", "role": "user"}
    data = {
        "active_days": 2, "total_seconds": 3660, "longest_streak": 2, "total_problems": 2,
        "total_contents": 1, "total_reviews": 3, "total_submissions": 5, "mock_exams": 2,
        "favorites": 1, "hour_histogram": {"9": 2, "18": 5}, "module_distribution": {"hot100": 2},
        "module_titles": {"hot100": "Hot 100"}, "top_keywords": [{"keyword": "a<b>&", "count": 2}],
        "submission_stats": {"total": 5, "ac": 3, "ac_rate": 60, "fastest_ms": 0},
        "memory_stats": {"cards": 2, "avg_stability": 8.4}, "gym": {"total": 1, "venue": "129"},
        "persona": [{"key": "focused", "label": "专注型"}, {"key": "early_bird", "label": "早鸟"}],
    }
    calls, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    mode = "ok"

    def respond(route):
        url = urlsplit(route.request.url)
        if url.netloc != "cockpit.test":
            return route.abort()
        if url.path == "/api/me":
            return route.fulfill(json=account) if mode != "guest" else route.fulfill(status=401, json={})
        if url.path == "/api/report/annual":
            year = url.query[-4:]
            calls.append(year)
            if mode == "fail":
                return route.fulfill(status=503, json={})
            if mode == "empty":
                return route.fulfill(json={"year": year, "active_days": 0})
            first, second = year + "-02-14", year + "-02-15"
            return route.fulfill(json=dict(
                data, year=year, daily_calendar={first: 1, second: 2, str(int(year)-1)+"-02-03": 1},
                daily_seconds={second: 3660}, daily_reviews={second: 3},
                daily_submissions={second: {"total": 5, "ac": 3}},
                module_count=1, module_events=2, search_count=2, keyword_count=1,
                firsts={"first_view": first}, latest_activity={"date": first, "clock": "22:14:10", "title": "复习"},
            ))
        if url.path.startswith("/api/"):
            return route.fulfill(json={})
        path = ROOT / url.path[1:]
        if path.is_file() and path.resolve().is_relative_to(ROOT):
            if url.path.endswith(".html"):
                body = _inject_html(url.path, path.read_bytes(), embedded="embedded=1" in url.query)
                return route.fulfill(content_type="text/html;charset=utf-8", body=body)
            return route.fulfill(path=path)
        return route.abort()

    page.route("**/*", respond)
    page.goto(BASE + "/cockpit.html")
    dialog = page.locator("#annual-dialog")
    frame = page.frame_locator("#annual-dialog iframe")
    expect(dialog).to_be_visible()
    expect(frame.locator("h1")).to_contain_text("年度学习报告")
    expect(frame.locator("#pageSelect option")).to_have_count(13)
    expect(page.locator("#annual-exit")).to_be_hidden()
    assert len(calls) == 1
    year = calls[0]
    assert page.evaluate("y=>localStorage.getItem('if:annual:seen:'+y+':17')", year) == "1"
    assert page.evaluate("ForgeAnnual.year(new Date('2027-11-30T16:00:00Z'))") == "2027"
    assert page.evaluate("ForgeAnnual.year(new Date('2027-11-30T15:59:59Z'))") == "2026"
    frame.locator("[data-act=start]").click()
    expect(frame.locator(".overview")).to_have_class("scene overview here")
    frame.locator("[data-month='1']").click()
    expect(frame.locator("#monthDays")).to_have_text("2 天")
    expect(frame.locator(".orb-day.on")).to_have_count(2)
    frame.locator("[data-act=open-month]").click()
    expect(frame.locator("#zoomMonth")).to_have_text("2 月")
    expect(frame.locator("#dayDetail")).to_contain_text("未记录时长")
    frame.locator("[data-day$='02-15']").click()
    expect(frame.locator("#dayDetail")).to_contain_text("1 小时 1 分钟")
    expect(frame.locator("#dayDetail")).to_contain_text("提交 5 次，通过 3 次")
    expect(frame.locator("#dayDetail")).to_contain_text("复习 3 次")
    frame.locator("[data-act=overview]").click()
    expect(frame.locator(".mini .day.streak")).to_have_count(2)
    frame.locator("#pageSelect").select_option(label="提交战绩")
    frame.locator("[data-attempt='1']").click()
    expect(frame.locator("#attemptReadout")).to_have_text("2 月 提交 5 次，通过 3 次")
    frame.locator("#motionBtn").click()
    frame.locator("#pageSelect").select_option(label="学习时段")
    frame.locator("[data-hour='9']").click()
    expect(frame.locator("#hourReadout")).to_contain_text("2 次")
    frame.locator("#pageSelect").select_option(label="复习与收藏")
    frame.locator("[data-act=flip]").click()
    expect(frame.locator("[data-paper='1']")).to_have_attribute("aria-hidden", "false")
    frame.locator("#pageSelect").select_option(label="搜索足迹")
    assert "a<b>&" not in frame.locator(".keywords").inner_text()
    frame.locator("[data-word='0']").click()
    expect(frame.locator(".keywords")).to_contain_text("a<b>&")
    frame.locator("#pageSelect").select_option(label="学习画像")
    frame.locator("[data-tag='1']").click()
    expect(frame.locator(".seal [data-seal='1']")).to_be_visible()
    frame.locator("#pageNext").click()
    expect(frame.locator(".end.here h2")).to_have_text(year+" 年度成绩单")
    expect(frame.locator(".score-grid dt")).to_have_count(6)
    expect(frame.locator(".score-grid dd span")).to_have_text(["2", "1", "2", "5", "3", "3"])
    expect(frame.locator(".score-grid")).to_contain_text("60%")
    expect(frame.locator(".year-chart .bar")).to_have_count(12)
    expect(frame.locator(".year-chart .gold b")).to_have_text("2")
    for token in ("小星", "a<b>&", "22:14"):
        assert token not in frame.locator(".recap").inner_text()
    frame.locator("[data-act=replay]").click()
    expect(frame.locator("[data-word='0']")).to_have_attribute("aria-expanded", "false")
    frame.locator("#auto").click()
    expect(frame.locator("#auto")).to_have_attribute("aria-pressed", "true")
    frame.locator("#pageNext").click()
    expect(frame.locator("#auto")).to_have_attribute("aria-pressed", "false")
    frame.locator("#quit").click()
    expect(dialog).to_be_hidden()
    page.wait_for_function("!history.state?.forgeAnnualOpen")
    page.reload()
    page.wait_for_function("InterviewForgeGuestAuth.getState().reason === 'authenticated'")
    expect(dialog).to_be_hidden()
    assert len(calls) == 1
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#entry-annual-report").click()
    expect(frame.locator("h1")).to_be_visible()
    assert len(calls) == 2
    frame.locator("#summaryBtn").click()
    expect(frame.locator(".end.here")).to_be_visible()
    expect(frame.locator("#sheetBtn")).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    page.wait_for_function("!history.state?.forgeAnnualOpen")
    page.emulate_media(reduced_motion="reduce")
    for mode, title in (("empty", "没有学习记录"), ("fail", "暂时读不到"), ("guest", "登录后查看")):
        page.goto(BASE + "/pages/annual-report.html")
        expect(page.locator("h1")).to_contain_text(title)
    mode = "ok"
    page.goto(BASE + "/pages/annual-report.html")
    expect(page.locator("body")).to_have_class("still")
    expect(page.locator(".scene")).to_have_count(13)
    for width, height in ((320, 568), (390, 844), (1280, 800)):
        page.set_viewport_size({"width": width, "height": height})
        for n in range(13):
            page.select_option("#pageSelect", str(n))
            assert page.locator(".here").evaluate("el=>el.scrollWidth<=el.clientWidth+1"), (width, n)
    page.goto(BASE + "/pages/annual-report.html#summary")
    expect(page.locator(".end.here")).to_be_visible()
    for width, height in ((320, 568), (375, 667), (740, 360), (844, 390), (1366, 768)):
        page.set_viewport_size({"width": width, "height": height})
        assert page.locator(".end").evaluate("""el => {
            const scene = el.getBoundingClientRect();
            return [...el.querySelectorAll('.recap, #sheetBtn, #posterBtn')].every(node => {
                const r = node.getBoundingClientRect();
                return r.top >= scene.top && r.bottom <= scene.bottom+1 &&
                       r.left >= scene.left && r.right <= scene.right;
            });
        }"""), (width, height)
    page.evaluate("window.print=()=>{}")
    page.locator("#sheetBtn").click()
    page.emulate_media(media="print")
    expect(page.locator(".scene:visible")).to_have_count(1)
    expect(page.locator(".recap")).to_be_visible()
    expect(page.locator(".exports")).to_be_hidden()
    page.evaluate("dispatchEvent(new Event('afterprint'))")
    page.emulate_media(media="screen")
    page.locator("#printBtn").click()
    page.emulate_media(media="print")
    expect(page.locator(".scene:visible")).to_have_count(13)
    expect(page.locator("#wordRevealed")).to_be_hidden()
    assert not errors, errors
    page.close()
    print("Integrated cockpit + reader passed, including 13 scenes at 3 widths")


if __name__ == "__main__":
    with sync_playwright() as pw:
        channel = sys.argv[1] if len(sys.argv) > 1 else "chrome"
        with pw.chromium.launch(channel=channel, args=["--disable-background-networking"]) as browser:
            run(browser)
            run_reader(browser)
