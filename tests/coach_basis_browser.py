"""Offline full-page Chrome checks for consent, delivery and immutable reply sources."""

from __future__ import annotations

import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

from tests.test_coach_profile import CoachProfileTests


def exercise(browser, width, out):
    test = CoachProfileTests()
    test.setUp()
    ctx = browser.new_context(viewport={"width": width, "height": 860}, service_workers="block")
    errors = []
    root = Path(__file__).resolve().parents[1]

    def answer(route):
        request = route.request
        u = urlsplit(request.url)
        if u.netloc != "fixture.invalid":
            errors.append("external")
            return route.abort()
        if u.path.startswith("/api/chat/") or u.path == "/api/me":
            params = {"json": request.post_data_json} if request.post_data else {}
            response = test.client.request(
                request.method, u.path + ("?" + u.query if u.query else ""), follow_redirects=False, **params
            )
            return route.fulfill(
                status=response.status_code,
                body=response.content,
                content_type=response.headers.get("content-type", "application/json"),
            )
        path = (root / unquote(u.path).lstrip("/")).resolve()
        if (
            path.is_relative_to(root)
            and path.is_file()
            and (u.path.startswith("/assets/") or u.path == "/pages/ai-assistant.html")
        ):
            return route.fulfill(path=path)
        return route.abort()

    try:
        test.grant()
        test.seed()
        ctx.route("**/*", answer)
        page = ctx.new_page()
        page.set_default_timeout(9000)
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        page.goto("https://fixture.invalid/pages/ai-assistant.html")
        send, field = page.locator("#send"), page.locator("#messageInput")
        hint = page.locator("#coachDraftGuide")
        hub = test.site.hub
        basis = page.locator(".assistant .coach-basis")
        expect(send).to_be_enabled()

        def ask(message, count):
            field.fill(message)
            send.click()
            expect(basis).to_have_count(count)
            expect(send).to_be_enabled()
            assert len(hub.sent) == count

        def preview(text, normalized):
            field.fill(text)
            send.click()
            expect(hint).to_be_visible()
            expect(hint).to_contain_text(normalized)
            expect(field).to_have_value(text)
            hint.get_by_text("填入草稿").click()
            expect(field).to_have_value(normalized)
            expect(hint).to_be_hidden()
            assert len(hub.sent) == 0

        preview("请把第23题加入明日学习计划。", "把第23题加入明日学习计划")
        preview("请看一下我的第23题进度，再出道同类变式题。", "请查询我的第23题进度")
        preview("你能看看我最近一周学得如何吗？我今天能练半小时。", test.question)
        ask(test.question + "。", 1)
        expect(basis.last).to_contain_text("近 7 天画像摘要")
        assert "learning_context" in hub.sent[-1]
        hub.complete_fields = {"presentation_status": "planned_missing"}
        ask("请画一张柱状图比较温度，甲地20，乙地16。", 2)
        expect(page.locator(".coach-view-note")).to_have_text("本轮未返回计划中的图解，已保留文字。")
        assert "learning_context" not in hub.sent[-1]
        page.screenshot(path=out / f"missing-{width}.png")
        hub.complete_fields = {
            "presentation_status": "delivered",
            "interactive_view": {
                "v": 1,
                "blocks": [
                    {
                        "type": "table",
                        "title": "站点气温",
                        "columns": ["站点", "温度"],
                        "rows": [["甲", 20], ["乙", 16]],
                    }
                ],
            },
        }
        ask("请用可点选的表格展示温度，甲地20，乙地16。", 3)
        panel = basis.last
        expect(panel).to_have_attribute("data-origin", "completion")
        choice = page.locator(".teach-reply [aria-pressed]").last
        choice.click()
        expect(choice).to_have_attribute("aria-pressed", "true")
        expect(panel).to_have_attribute("data-visible", "true")
        expect(panel).to_have_attribute("data-changed", "true")
        expect(page.locator(".coach-view-note")).to_have_count(1)
        page.screenshot(path=out / f"table-{width}.png")
        page.reload()
        expect(basis).to_have_count(3)
        expect(panel).to_have_attribute("data-origin", "history")
        expect(basis.first).to_contain_text("近 7 天画像摘要")
        expect(page.locator(".coach-view-note")).to_have_count(1)
        # Simulate an unavailable renderer for a valid component. Do not remove
        # the answer, write to history, or manufacture a second request.
        page.evaluate("""() => {
          const renderer = window.ForgeCoachComponents;
          window.ForgeCoachComponents = {...renderer, mount(){throw Error('fixture')}};
        }""")
        ask("请用一张表格展示温度，甲地 20，乙地 16。", 4)
        last = page.locator(".assistant").last
        expect(last.locator(".coach-view-note")).to_have_attribute("data-reason", "render_failed")
        assert last.locator(".bubble").inner_text().strip()
        page.reload()
        expect(basis).to_have_count(4)
        expect(page.locator(".coach-view-note")).to_have_count(1)
        expect(page.locator(".teach-reply")).to_have_count(2)
        assert len(hub.sent) == 4
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(width, "drafts, authorization, missing, delivered, changed, history OK", flush=True)
    finally:
        ctx.close()
        test.doCleanups()


def main():
    base = Path("output/learning-agent-p0")
    base.mkdir(exist_ok=True, parents=True)
    out = Path(tempfile.mkdtemp(prefix="basis-chrome-", dir=base))
    print(out.as_posix(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-background-networking"]
        )
        for width in (1280, 390):
            exercise(browser, width, out)
        browser.close()


if __name__ == "__main__":
    main()
