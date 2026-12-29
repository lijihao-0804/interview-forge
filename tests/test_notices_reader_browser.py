"""Offline browser checks for notice switching, pending and error states."""
from pathlib import Path
from urllib.parse import urlsplit

import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]
SITE = "https://notices.test"
FIRST = "南京大学第74期入党积极分子培训班 · 结业必做清单"
SECOND = "智能体岗位面经 · 外部资源索引（GitHub）"
FIRST_PATH = "/pages/notices/nju-party-training.html"
SECOND_PATH = "/pages/notices/agent-interview-resources.html"


def notice_document(marker):
    return (
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<title>notice fixture</title>"
        "<link rel='stylesheet' href='../../assets/workspace-layout.css?v=fixture'>"
        "</head><body><main><h1>Fixture</h1><p>" + marker + "</p></main></body></html>"
    )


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
def reader(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 820}, service_workers="block")
    held = {FIRST_PATH: [], SECOND_PATH: []}
    hold = {FIRST_PATH: False, SECOND_PATH: False}

    def respond(route):
        url = urlsplit(route.request.url)
        if url.hostname != "notices.test":
            return route.abort()
        if url.path.startswith("/api/"):
            return route.fulfill(json={})
        if url.path in held and hold[url.path]:
            hold[url.path] = False
            held[url.path].append(route)
            return
        asset = (ROOT / url.path.lstrip("/")).resolve()
        if url.path == "/pages/notices.html":
            return route.fulfill(path=ROOT / "pages" / "notices.html")
        if asset.is_relative_to(ROOT) and asset.is_file():
            return route.fulfill(path=asset)
        return route.fulfill(status=404, body="")

    page = context.new_page()
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    context.route("**/*", respond)
    yield page, held, hold
    context.close()
    assert not errors


def wait_held(page, held, path):
    for _ in range(150):
        if held[path]:
            return held[path].pop(0)
        page.wait_for_timeout(20)
    raise AssertionError("notice request was not held")


def frame_visibility(page):
    return page.locator("#noticeFrame").evaluate("el => getComputedStyle(el).visibility")


def frame_text(page):
    return page.locator("#noticeFrame").evaluate("el => el.contentDocument.body ? el.contentDocument.body.innerText : ''")


@pytest.mark.parametrize("width", [1536, 400, 320])
def test_notice_switching_hides_old_body_and_shows_pending_and_error(reader, width):
    page, held, hold = reader
    page.set_viewport_size({"width": width, "height": 864})
    hold[FIRST_PATH] = True
    page.goto(SITE + "/pages/notices.html")
    initial = wait_held(page, held, FIRST_PATH)
    pw.expect(page.locator("#frameTitle")).to_have_text(FIRST)
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "loading")
    pw.expect(page.locator("#framePending")).to_be_visible()
    pw.expect(page.locator("#framePending")).to_contain_text("正在载入通知")
    pw.expect(page.locator("#frameFallback")).to_be_hidden()
    assert frame_visibility(page) == "hidden"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    initial.fulfill(status=200, content_type="text/html; charset=utf-8", body=notice_document("FIRST NOTICE BODY"))
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    pw.expect(page.locator("#framePending")).to_be_hidden()
    assert frame_visibility(page) == "visible"
    assert "FIRST NOTICE BODY" in frame_text(page)

    hold[SECOND_PATH] = True
    page.locator('.notice-item[data-id="agent-interview-resources"]').click()
    second = wait_held(page, held, SECOND_PATH)
    pw.expect(page.locator("#frameTitle")).to_have_text(SECOND)
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "loading")
    pw.expect(page.locator("#framePending")).to_be_visible()
    pw.expect(page.locator("#frameFallback")).to_be_hidden()
    assert frame_visibility(page) == "hidden"
    assert "FIRST NOTICE BODY" not in frame_text(page)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    second.fulfill(status=404, content_type="text/html; charset=utf-8", body="missing notice")
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "error")
    pw.expect(page.locator("#frameFallback")).to_be_visible()
    pw.expect(page.locator("#frameFallback")).to_contain_text("不存在或已移除")
    pw.expect(page.locator("#framePending")).to_be_hidden()
    pw.expect(page.locator("#frameTitle")).to_have_text(SECOND)
    assert frame_visibility(page) == "hidden"
    assert "FIRST NOTICE BODY" not in frame_text(page)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for selector in ("#frameFallback", "#btnReload", "#btnNew"):
        box = page.locator(selector).bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= width + 1

    hold[SECOND_PATH] = True
    page.locator("#btnReload").click()
    retry = wait_held(page, held, SECOND_PATH)
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "loading")
    pw.expect(page.locator("#frameFallback")).to_be_hidden()
    assert frame_visibility(page) == "hidden"
    retry.fulfill(status=200, content_type="text/html; charset=utf-8", body=notice_document("SECOND NOTICE BODY"))
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    assert frame_visibility(page) == "visible"
    assert "SECOND NOTICE BODY" in frame_text(page)
    assert "FIRST NOTICE BODY" not in frame_text(page)


def test_late_response_from_previous_notice_is_rejected(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 820}, service_workers="block")
    page = context.new_page()
    page.set_default_timeout(5000)

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname != "notices.test":
            return route.abort()
        if url.path.startswith("/api/"):
            return route.fulfill(json={})
        asset = (ROOT / url.path.lstrip("/")).resolve()
        if asset.is_relative_to(ROOT) and asset.is_file():
            return route.fulfill(path=asset)
        return route.abort()

    context.route("**/*", serve)
    page.add_init_script("""(() => {
        const realFetch = window.fetch.bind(window);
        const pending = new Map();
        window.fetch = (url, options) => {
            const match = String(url).match(/notices\\/([^?]+)\\?/);
            if (!match) return realFetch(url, options);
            return new Promise((resolve, reject) => {
                const queue = pending.get(match[1]) || [];
                queue.push({ resolve, reject });
                pending.set(match[1], queue);
            });
        };
        window.__resolveNotice = (name, html) => {
            const queue = pending.get(name) || [];
            const item = queue.shift();
            if (!item) throw new Error('no pending request for ' + name);
            item.resolve(new Response(html, {
                status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' }
            }));
        };
    })();""")
    page.goto(SITE + "/pages/notices.html")
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "loading")
    page.evaluate("html => window.__resolveNotice('nju-party-training.html', html)", notice_document("FIRST INITIAL"))
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    assert "FIRST INITIAL" in frame_text(page)

    page.locator('.notice-item[data-id="agent-interview-resources"]').click()
    page.locator('.notice-item[data-id="nju-party-training"]').click()
    page.evaluate("html => window.__resolveNotice('nju-party-training.html', html)", notice_document("FIRST NEW"))
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    pw.expect(page.locator("#frameTitle")).to_have_text(FIRST)
    assert "FIRST NEW" in frame_text(page)

    page.evaluate("html => window.__resolveNotice('agent-interview-resources.html', html)", notice_document("SECOND STALE"))
    page.wait_for_timeout(150)
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    pw.expect(page.locator("#frameTitle")).to_have_text(FIRST)
    assert "FIRST NEW" in frame_text(page)
    assert "SECOND STALE" not in frame_text(page)
    context.close()


def test_real_notice_content_renders_with_relative_assets_resolved(reader):
    page, _, _ = reader
    page.goto(SITE + "/pages/notices.html")
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    assert "南京大学第74期" in frame_text(page)
    styles = page.locator("#noticeFrame").evaluate(
        "el => Array.from(el.contentDocument.styleSheets).map(sheet => sheet.href || '')"
    )
    assert any("/assets/workspace-layout.css" in href for href in styles), styles
    page.locator('.notice-item[data-id="agent-interview-resources"]').click()
    pw.expect(page.locator("#frameTitle")).to_have_text(SECOND)
    pw.expect(page.locator("#frameWrap")).to_have_attribute("data-state", "ready")
    assert "Agent Interview Hub" in frame_text(page)
