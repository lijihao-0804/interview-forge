"""Touch navigation and layout smoke checks using local HTML and guest responses.

Run python tests/mobile_reader_browser.py [chrome|msedge] from the repository.
"""
from pathlib import Path
import sys
from urllib.parse import urlsplit, unquote

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from interview_forge.api.routers.static import _inject_html

BASE = "https://reader.test"
HOT = "/" + next((ROOT / "books/hot100/03-题解").rglob("0001-*.html")).relative_to(ROOT).as_posix()
EXTRA = "/library/hot200-extra/chapter-01.html"
HAND = "/library/ai-handwriting/chapter-9001.html?track=algo"
BOOK = "/library/transformer-rag-engineering/chapter-03.html"


def serve(route):
    url = urlsplit(route.request.url)
    path = unquote(url.path)
    if url.netloc != "reader.test" or route.request.method not in ("GET", "HEAD"):
        return route.abort()
    if path.startswith("/api/"):
        return route.fulfill(status=401, json={"error": "未登录"})
    f = (ROOT / path.lstrip("/")).resolve()
    if not f.is_file() or not f.is_relative_to(ROOT):
        return route.fulfill(status=404, body="")
    if f.suffix == ".html":
        return route.fulfill(content_type="text/html;charset=utf-8", body=_inject_html(path, f.read_bytes()))
    return route.fulfill(path=f)


def run(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                            has_touch=True, reduced_motion="reduce")
    page.set_default_timeout(12000)
    page.route("**/*", serve)
    page.add_init_script("""Object.defineProperty(navigator, 'clipboard',
        {value: {writeText: async text => window.localCopy = text}})""")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    loc = page.locator
    dock = loc("#mobileReaderDock")
    sheet = loc("#mrPanel")
    directory = loc(".mr-directory")

    def fit():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), page.url
        assert dock.evaluate("""el => [...el.children].every(child => {
          const r=child.getBoundingClientRect();
          return r.height>=44 && r.left>=0 && r.right<=innerWidth+1 &&
            el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        })"""), page.url

    for path in (HOT, EXTRA, HAND, BOOK):
        page.goto(BASE + path, wait_until="domcontentloaded")
        expect(dock).to_be_visible()
        for w, h in ((320, 568), (844, 390), (390, 844)):
            page.set_viewport_size({"width": w, "height": h})
            fit()
        directory.tap()
        expect(sheet).to_be_visible()
        expect(sheet.locator(".mr-jump[aria-current]")).to_have_count(1)
        sheet.locator(".mr-tabs button").nth(1).tap()
        expect(sheet.locator("a[aria-current=page]")).to_have_count(1)
        expect(sheet.locator("a").first).to_be_visible()
        if path == HAND:
            assert "track=algo" in loc(".mr-step").last.get_attribute("href")
            assert "track=algo" in sheet.locator("a").first.get_attribute("href")
        page.keyboard.press("Escape")
        expect(sheet).not_to_be_visible()
        loc(".mr-status").tap()
        expect(loc(".chapter-status" if path == BOOK else "#solutionProgress")).to_be_visible()
        loc(".mr-status").tap()
        loc(".mr-tools").tap()
        sheet.locator("[data-reading-size='18']").tap()
        sheet.locator(".mr-close").tap()
        expect(loc(".reader-body" if path == BOOK else ".hot100-solution")).to_have_css("font-size", "18px")
        if path != BOOK:
            loc(".mr-shortcut").filter(has_text="看代码").tap()
            expect(loc(".codehilite .mr-code:visible").first).to_be_in_viewport()
            if path != HAND:
                loc(".mr-shortcut").filter(has_text="看演示").tap()
                expect(loc("#interactive-demo-title")).to_be_in_viewport()
        block = loc(".mr-code:visible").first
        pre = block.locator("pre")
        expect(pre).to_have_css("white-space", "pre")
        expect(pre).to_have_css("overflow-x", "auto")
        original = pre.locator("code").text_content()
        controls = block.locator(".mr-codebar")
        controls.get_by_text("换行", exact=True).tap()
        expect(pre).to_have_css("white-space", "pre-wrap")
        controls.get_by_text("复制", exact=True).tap()
        assert page.evaluate("window.localCopy") == original
        controls.get_by_text("原样", exact=True).tap()
        controls.get_by_text("全屏", exact=True).tap()
        full = loc(".mr-full")
        expect(full).to_be_visible()
        full.get_by_label("增大代码字号").tap()
        expect(full.locator("pre")).to_have_css("font-size", "15px")
        assert full.locator("pre code").text_content() == original
        full.get_by_text("退出", exact=True).tap()
        expect(full).not_to_be_visible()
        if path == HOT:
            assert "\n    " in original
            assert pre.evaluate("el=>{el.scrollLeft=120;return el.scrollLeft>0}")
            loc(".forge-lang-chip[data-lang=python]").tap()
            directory.tap()
            assert "Java 实现" not in sheet.inner_text()
            sheet.locator(".mr-jump").filter(has_text="Python 实现").first.tap()
            expect(sheet).not_to_be_visible()
            expect(loc("h3:target,h2:target")).to_be_in_viewport()
            loc("#selftestToggle").tap()
            directory.tap()
            assert "Python 实现" not in sheet.inner_text()
            sheet.locator(".mr-close").tap()
            loc("#selftestToggle").tap()
            page.set_viewport_size({"width": 1500, "height": 900})
            expect(dock).to_be_hidden()
            expect(loc(".sol-rail-right .toc")).to_be_visible()
            expect(loc(".mr-code")).to_have_count(0)
            page.set_viewport_size({"width": 390, "height": 844})
            expect(dock).to_be_visible()
            expect(loc(".mr-code:visible").first).to_be_visible()
            loc(".mr-step").last.tap()
            page.wait_for_url("**/0049-*.html*")
            expect(dock).to_be_visible()
        if path == HAND:
            directory.tap()
            sheet.locator("[data-anchor=editor]").tap()
            expect(loc("details#editor")).to_have_attribute("open", "")
            expect(loc("#code")).to_be_visible()
        if path == BOOK:
            directory.tap()
            sheet.locator(".mr-search").fill("随机初始化")
            sheet.locator(".mr-jump").first.tap()
            expect(loc("h3:target,h2:target,h4:target")).to_be_in_viewport()
            loc(".mr-step").last.tap()
            page.wait_for_url("**/chapter-04.html")
            expect(dock).to_be_visible()
        print("Reader", path, flush=True)

    for path in ("/index.html", "/library/hot200-extra/index.html", "/library/ai-handwriting/index.html"):
        page.goto(BASE + path, wait_until="domcontentloaded")
        expect(loc(".topic-bar")).to_be_visible()
        select = loc("#category")
        loc(".topic-options button").nth(1).tap()
        assert select.input_value()
        expect(loc(".topic-options button").nth(1)).to_have_attribute("aria-pressed", "true")
        loc(".topic-options button").first.tap()
        assert not select.input_value()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        print("Catalog", path, flush=True)
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(channel=sys.argv[1] if len(sys.argv)>1 else "chrome") as browser:
            run(browser)
