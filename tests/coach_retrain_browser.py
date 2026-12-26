"""Offline Chrome exercising real trainer routes. Move the training calendar, never the auth clock."""

from __future__ import annotations

import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from interview_forge.ai.chat import coach_retrain
from tests.coach_voice_browser import app, open_browser_context, serve
from tests.test_coach_turns import CoachTurnTests


def exercise(browser, width, out):
    fixture = CoachTurnTests()
    fixture.setUp()
    runtime = coach_retrain.server_runtime
    today = runtime.business_now()
    errors, posted = [], []
    try:
        with (
            patch.object(coach_retrain, "server_runtime", wraps=runtime) as clock,
            serve(app) as port,
        ):
            clock.business_now.return_value = today
            origin = f"http://127.0.0.1:{port}"
            context = open_browser_context(browser, origin, fixture.site, width)
            page = context.new_page()
            page.set_default_timeout(9000)
            page.on("pageerror", lambda e: errors.append(e.name))
            page.on(
                "request",
                lambda req: (
                    posted.append(req.post_data_json)
                    if (req.method == "POST" and req.url.endswith("/retrain"))
                    else None
                ),
            )
            page.goto(origin + "/pages/ai-assistant.html")
            panel = page.locator("#retrainPanel")
            body = page.locator("#retrainBody")
            compose, send = page.locator("#messageInput"), page.locator("#send")

            def choose(name):
                panel.get_by_role("button", name=name, exact=True).click()

            def shot(name):
                expect(panel).to_be_visible()
                assert body.evaluate("x => x.scrollWidth <= x.clientWidth + 1")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                page.screenshot(path=out / f"{name}-{width}.png")

            def lab(op, value=None):
                key = f'[data-lab="{op}"]'
                if value is not None:
                    key += f'[data-value="{value}"]'
                return body.locator(key)

            def cards():
                page.click("#practiceOpen")
                choose("我的训练卡")
                body.get_by_text("线程池接纳任务", exact=True).click()

            expect(send).to_be_enabled()
            page.click("#practiceOpen")
            shot("entry")
            body.get_by_text("线程池接纳任务", exact=True).click()
            expect(lab("result")).to_have_count(0)
            lab("predict", "queue").click()
            page.keyboard.press("ArrowRight")
            expect(lab("prev")).to_be_enabled()
            page.keyboard.press("ArrowLeft")
            expect(lab("prev")).to_be_disabled()
            for _ in range(4):
                lab("next").click()
            expect(lab("result")).to_have_attribute("data-match", "wrong")
            shot("pool")
            lab("again").click()
            expect(lab("capacity", "3")).to_have_attribute("aria-pressed", "true")
            lab("predict", "queue").click()
            for _ in range(4):
                lab("next").click()
            expect(lab("result")).to_have_attribute("data-match", "right")
            lab("save").click()
            choose("暂不保存")
            expect(panel).not_to_be_visible()
            assert not posted and not fixture.hub.sent
            page.click("#practiceOpen")
            body.get_by_text("线程池接纳任务", exact=True).click()
            lab("skip").click()
            for _ in range(4):
                lab("next").click()
            lab("save").click()
            choose("确认保存")
            expect(body).to_contain_text("首次换题")
            assert len(posted) == 1 and set(posted[0]) == {
                "scope",
                "op",
                "topic",
                "days",
                "consent",
                "source",
            }
            body.get_by_text("线程池接纳任务", exact=True).click()
            expect(body).to_contain_text("下次练习")
            expect(body.locator("input")).to_have_count(0)
            choose("改期")
            body.locator("select").select_option("1")
            choose("确认改期")
            expect(body).to_contain_text("首次换题")
            choose("关闭练习")

            clock.business_now.return_value = today + timedelta(days=1)
            page.goto(origin + "/pages/ai-assistant.html#retrain")
            page.reload()
            body.get_by_text("线程池接纳任务", exact=True).click()
            expect(body).to_contain_text("图片服务")
            shot("next-day")
            choose("查看提示")
            expect(body.locator(".rt-tip")).to_be_visible()
            body.locator("input").nth(1).check()
            choose("提交首次选择")
            expect(body).to_contain_text("答对 · 看过提示")
            choose("完成")

            clock.business_now.return_value = today + timedelta(days=7)
            cards()
            expect(body).to_contain_text("报表服务")
            expect(body).not_to_contain_text("答对")
            expect(body).not_to_contain_text("图片服务")
            body.locator("input").nth(2).check()
            choose("提交首次选择")
            expect(body).to_contain_text("答对 · 未看站内提示")
            expect(body).to_contain_text("答对 · 看过提示")
            shot("week")
            choose("移除")
            choose("确认移除")
            expect(body).to_contain_text("还没有训练卡")
            choose("返回")
            body.get_by_text("事务隔离", exact=True).click()
            lab("predict", "new").click()
            page.keyboard.press("End")
            expect(lab("result")).to_have_attribute("data-match", "right")
            lab("again").click()
            lab("predict", "old").click()
            page.keyboard.press("End")
            expect(lab("result")).to_have_attribute("data-match", "right")
            shot("transaction")
            choose("返回")
            body.get_by_text("消息重投", exact=True).click()
            lab("skip").click()
            for _ in range(10):
                if lab("next").is_disabled():
                    break
                lab("next").click()
            expect(lab("result")).to_have_attribute("data-match", "skipped")
            shot("delivery")
            lab("draft").click()
            expect(panel).not_to_be_visible()
            assert compose.input_value() and not fixture.hub.sent
            first = compose.input_value()
            send.click()
            retry = page.locator(".assistant .try-again").last
            expect(retry).to_be_visible()
            assert (
                len(fixture.hub.sent) == 1
                and fixture.hub.sent[-1]["input_text"] == first
            )
            assert set(fixture.hub.sent[-1]) <= {
                "client_token",
                "input_text",
                "presentation",
            }
            retry.click()
            body.locator("textarea").fill("我会先检查确认时机。")
            choose("请教练看重答")
            assert "确认时机" in compose.input_value() and len(fixture.hub.sent) == 1
            send.click()
            expect(page.locator(".assistant .try-again")).to_have_count(2)
            expect(retry).to_be_visible()
            assert len(fixture.hub.sent) == 2
            retry.click()
            choose("换个情境")
            assert "换一个场景" in compose.input_value() and len(fixture.hub.sent) == 2
            page.locator("#coachCommands summary").click()
            page.click("#practiceMenu")
            body.get_by_text("项目贡献与证据", exact=True).click()
            body.locator("button.rt-item").nth(1).click()
            expect(body).to_contain_text("验证方法")
            shot("evidence")
            page.evaluate(
                """window.dispatchEvent(new StorageEvent('storage', {key:'forge.auth.snapshot.v1'}))"""
            )
            expect(panel).not_to_be_visible()
            expect(body).to_be_empty()
            assert not compose.input_value()
            assert not errors, errors
            print(
                width,
                "deterministic labs, consent, fresh day 1/7, draft, retry, change of owner OK",
                flush=True,
            )
            context.close()
    finally:
        fixture.doCleanups()


def main():
    root = Path("output/learning-agent-p1")
    root.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix="retrain-", dir=root))
    print(dest, flush=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--disable-background-networking",
                "--no-proxy-server",
                "--mute-audio",
            ],
        )
        for width in (1280, 390):
            exercise(browser, width, dest)
        browser.close()


if __name__ == "__main__":
    main()
