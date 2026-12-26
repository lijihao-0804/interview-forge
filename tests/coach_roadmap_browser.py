"""Chrome on a loopback IF instance. Only the training calendar is advanced."""
from datetime import timedelta
from pathlib import Path
from tempfile import mkdtemp
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from interview_forge.ai.chat import coach_retrain
from tests.coach_voice_browser import app, open_browser_context, serve
from tests.test_coach_profile import CoachProfileTests


def exercise(browser, width, out):
    fixture = CoachProfileTests()
    fixture.setUp()
    ctx = None
    try:
        runtime = coach_retrain.server_runtime
        today = runtime.business_now()
        with patch.object(coach_retrain, "server_runtime", wraps=runtime) as clock, serve(app) as port:
            origin = f"http://127.0.0.1:{port}"
            clock.business_now.return_value = today
            ctx = open_browser_context(browser, origin, fixture.site.site, width)
            page = ctx.new_page()
            page.set_default_timeout(9000)
            errors, traffic = [], []
            page.on("pageerror", lambda e: errors.append(e.name))
            page.on("request", lambda req: traffic.append((req.method, req.url.split("?")[0])))
            page.goto(origin + "/pages/ai-assistant.html")
            panel, body = page.locator("#retrainPanel"), page.locator("#retrainBody")
            route = body.locator(".rt-path")
            steps = route.locator("button")
            numbers = body.locator(".rt-numbers strong")

            def pick(title):
                panel.get_by_role("button", name=title, exact=True).click()

            def open_route():
                page.locator("#practiceOpen").click()
                body.get_by_text("能力画像与路线", exact=True).click()
                expect(route).to_be_visible()

            def shot(name):
                assert body.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=out / f"{name}-{width}.png")

            def answer(choice):
                body.locator("input[type=radio]").nth(choice).check()
                pick("提交首次选择")
                expect(body).to_contain_text("首次选择第")

            def save(topic):
                page.locator("#practiceOpen").click()
                body.get_by_text(topic, exact=True).click()
                body.locator('[data-lab="skip"]').click()
                page.keyboard.press("End")
                body.locator('[data-lab="save"]').click()
                pick("确认保存")
                expect(page.locator("#retrainTitle")).to_have_text("我的训练卡")
                pick("关闭练习")

            expect(page.locator("#send")).to_be_enabled()
            assert not any(path.endswith("/retrain") for _, path in traffic)
            open_route()
            expect(numbers).to_have_text(["待验证", "0 次", "待验证"])
            expect(steps).to_have_count(2)
            pick("15 分钟")
            expect(steps).to_have_count(3)
            pick("5 分钟")
            expect(steps).to_have_count(1)
            steps.first.focus()
            page.keyboard.press("Enter")
            expect(body.locator('[data-lab="skip"]')).to_be_visible()
            pick("返回")
            expect(steps).to_have_count(1)
            pick("关闭练习")
            assert not any(method == "POST" and path.endswith("/retrain") for method, path in traffic)
            save("线程池接纳任务")
            save("事务隔离")
            open_route()
            expect(steps).to_have_count(2)
            expect(route.locator('[data-step="pool"],[data-step="isolation"]')).to_have_count(0)
            expect(body).not_to_contain_text("图片服务")
            pick("关闭练习")
            clock.business_now.return_value = today + timedelta(days=1)
            open_route()
            expect(steps.first).to_have_attribute("data-step", "pool")
            steps.first.click()
            pick("查看提示")
            expect(body.locator(".rt-tip")).to_be_visible()
            answer(1)
            pick("改为 7 天后复测")
            expect(body).to_contain_text((today.date() + timedelta(days=8)).isoformat())
            pick("能力画像与路线")
            expect(numbers).to_have_text(["待验证", "1 次", "待验证"])
            expect(steps.first).to_have_attribute("data-step", "isolation")
            steps.first.click()
            answer(1)
            pick("能力画像与路线")
            expect(numbers).to_have_text(["0 / 1", "1 次", "待验证"])
            expect(route.locator('[data-step="pool"],[data-step="isolation"]')).to_have_count(0)
            pick("关闭练习")

            clock.business_now.return_value = today + timedelta(days=7)
            open_route()
            expect(steps.first).to_have_attribute("data-step", "isolation")
            steps.first.click()
            answer(2)
            pick("能力画像与路线")
            expect(numbers).to_have_text(["1 / 2", "1 次", "待验证"])
            expect(body).to_contain_text("间隔 6 天")
            expect(body.get_by_text("跨主题自检", exact=True)).to_have_count(0)
            pick("关闭练习")

            clock.business_now.return_value = today + timedelta(days=8)
            open_route()
            expect(steps.first).to_have_attribute("data-step", "pool")
            shot("due")
            steps.first.click()
            answer(2)
            pick("能力画像与路线")
            expect(numbers).to_have_text(["2 / 3", "1 次", "1 / 1"])
            expect(body).to_contain_text("间隔 7 天")
            shot("route")
            body.locator(".rt-fact").last.scroll_into_view_if_needed()
            shot("evidence")
            writes = len([r for r in traffic if r[0] == "POST"])
            body.get_by_text("跨主题自检", exact=True).click()
            menus = body.locator("select")
            expect(menus).to_have_count(2)
            expect(menus.first.locator("option")).to_have_count(2)
            expect(body.locator(".rt-tip")).to_have_count(0)
            pick("查看两题的核对要点")
            expect(body.locator(".rt-tip")).to_have_count(2)
            shot("transfer")
            menus.first.select_option("isolation")
            expect(menus.last).to_have_value("pool")
            expect(body.locator(".rt-tip")).to_have_count(0)
            pick("返回")
            expect(steps.first).to_be_visible()
            assert writes == len([r for r in traffic if r[0] == "POST"])
            assert not any(path.endswith("/learning-profile") for _, path in traffic)

            # A stale suggestion must not open a deleted card or replay the old answer.
            url = origin + "/api/chat/retrain"
            scope = ctx.request.get(url).json()["scope"]
            result = ctx.request.post(url, headers={"Origin": origin},
                                      data={"op": "drop", "topic": "pool", "scope": scope})
            assert result.status == 200, result.status
            steps.first.click()
            expect(page.locator("#retrainNote")).to_contain_text("已更新路线")
            expect(numbers).to_have_text(["1 / 2", "0 次", "待验证"])
            expect(body.locator('[data-topic="pool"]')).to_contain_text("未开始")
            expect(body.get_by_text("跨主题自检", exact=True)).to_have_count(0)
            page.evaluate("""() => {
                const b = new BroadcastChannel("forge-training-cards");
                b.postMessage("changed"); b.close();
            }""")
            expect(panel).not_to_be_visible()
            expect(body).to_be_empty()
            open_route()
            page.evaluate("document.querySelector('#retrainPanel').close()")
            expect(body).to_be_empty()
            expect(page.locator("#retrainTitle")).to_have_text("动手实验与重练")
            open_route()
            page.evaluate("""() => {
                Object.defineProperty(document, "hidden", {configurable: true, value: true});
                document.dispatchEvent(new Event("visibilitychange"));
                delete document.hidden;
            }""")
            expect(panel).not_to_be_visible()
            expect(body).to_be_empty()

            fixture.grant()
            fixture.seed()
            page.locator("#memoryButton").click()
            page.locator("#profileOpen").click()
            expect(page.locator("#profileOverview")).to_contain_text("自报独立")
            page.locator("#profileRoadmap").click()
            expect(page.locator("#profileOverview")).to_be_empty()
            expect(numbers).to_have_text(["1 / 2", "0 次", "待验证"])
            page.evaluate("window.dispatchEvent(new StorageEvent('storage',{key:'forge.auth.snapshot.v1'}))")
            expect(panel).not_to_be_visible()
            expect(body).to_be_empty()
            assert not fixture.site.hub.sent
            assert not errors, errors
            print(width, "route, actual gaps 6/7, stale tab, profile, account cleanup, zero generations OK")
    finally:
        if ctx:
            ctx.close()
        fixture.doCleanups()


def main():
    base = Path("output/learning-agent-p2-routes")
    base.mkdir(exist_ok=True, parents=True)
    out = Path(mkdtemp(prefix="roadmap-", dir=base))
    print(out.as_posix(), flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-background-networking"])
        for width in (1280, 390):
            exercise(browser, width, out)
        browser.close()


if __name__ == "__main__":
    main()
