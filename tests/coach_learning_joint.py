"""Manual integration check for an operator's isolated, synthetic AgentHub fixture only."""

import argparse
import json
import os
import re
import tempfile
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

from tests.coach_voice_browser import (
    AIChatContractTests,
    app,
    connect_auth,
    expect,
    open_browser_context,
    serve,
    sync_playwright,
)


def check(browser, origin, test, width, shots):
    ctx = open_browser_context(browser, origin, test, width)
    page = ctx.new_page()
    page.set_default_timeout(16000)
    errors, terms, sent = [], [], []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))

    def observe(ws):
        def received(event):
            if isinstance(event, bytes):
                return
            data = json.loads(event)
            if data.get("type") in ("done", "error", "cancelled"):
                terms.append(data.get("practice", {}).get("review") or data["type"])

        ws.on("framereceived", received)

    page.on("websocket", observe)
    page.on("request", lambda r: sent.append(1) if r.url.endswith("/stream") and r.method == "POST" else None)
    try:
        page.goto(origin + "/pages/ai-assistant.html")
        button = page.locator("#send")
        basis = page.locator(".assistant .coach-basis")
        for i, (message, status) in enumerate(
            [
                ("请用柱状图展示库存：东区9，西区2。", "delivered"),
                ("请用饼图展示甲乙的占比。", "unsupported"),
            ],
            1,
        ):
            expect(button).to_be_enabled()
            page.fill("#messageInput", message)
            button.click()
            expect(basis).to_have_count(i, timeout=16000)
            expect(basis.last).to_have_attribute("data-delivery", status)
            expect(button).to_be_enabled()
            if i == 1:
                page.locator(".teach-reply [aria-pressed]").last.click()
                expect(basis.last).to_have_attribute("data-changed", "true")
            else:
                expect(page.locator(".coach-view-note")).to_be_visible()
            print(width, status, flush=True)
        page.reload()
        expect(basis).to_have_count(2)
        expect(basis.first).to_have_attribute("data-origin", "history")
        expect(page.locator(".coach-view-note")).to_have_count(1)
        assert len(sent) == 2
        page.screenshot(path=shots / f"joint-chat-{width}.png")
        page.click("#voiceOpen")
        page.check("#voiceInterview")
        page.fill("#voiceRole", "后端开发")
        page.select_option("#voiceStyle", "project")
        page.fill("#voiceMaterial", "合成项目。参与测试环境的通知系统改造。")
        page.check("#voicePracticeConsent")
        action = page.locator("#voiceAction")
        for i in range(3):
            action.click()
            expect(page.locator("#voiceState")).to_have_text("正在听", timeout=12000)
            page.wait_for_timeout(540)
            action.click()
            for _ in range(100):
                if len(terms) > i:
                    break
                page.wait_for_timeout(100)
            assert len(terms) == i + 1 and terms[i] not in ("error", "cancelled"), (i, terms)
            expect(page.locator("#voiceState")).to_have_text(
                "面试结束" if i == 2 else re.compile("回答结束|已收到文字回答"), timeout=14000
            )
            assert page.locator("#voiceTranscript").inner_text() and page.locator("#voiceAnswer").inner_text()
        assert terms[-1] in (
            {"scope": scope, "answered": 1, "rounds": [1]} for scope in ("latest", "session")
        ), terms
        expect(page.locator("#voiceFocus")).to_contain_text("第 1 题")
        page.screenshot(path=shots / f"joint-review-{width}.png")
        page.click("#voiceClose")
        expect(page.locator("#voicePanel")).not_to_be_visible()
        assert page.evaluate("voiceTracks.every(t=>t.readyState==='ended')")
        assert not page.locator("#voiceAnswer").text_content()
        for _ in range(80):
            with closing(connect_auth()) as db:
                if (
                    not db.execute("SELECT 1 FROM coach_voice_panels").fetchone()
                    and not db.execute(
                        "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
                    ).fetchone()
                ):
                    break
            page.wait_for_timeout(60)
        else:
            raise AssertionError("outstanding revocation")
        assert not errors
        print(width, "unchanged history, practice, scope, cleanup OK", terms, flush=True)
    finally:
        ctx.close()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--synthetic-loopback", required=True, type=Path)
    info = json.loads(cli.parse_args().synthetic_loopback.read_text("utf-8-sig"))
    if info.get("base_url") != "http://127.0.0.1:18184" or not info.get("token"):
        raise ValueError("Only the isolated synthetic fixture is permitted")
    dest = Path("output/learning-agent-p0")
    dest.mkdir(parents=True, exist_ok=True)
    shots = Path(tempfile.mkdtemp(prefix="joint-", dir=dest))
    print(shots, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--mute-audio",
                "--disable-background-networking",
                "--no-proxy-server",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ],
        )
        for width in (1280, 390):
            with ExitStack() as stack:
                test = AIChatContractTests()
                test.setUp()
                stack.callback(test.tearDown)
                stack.enter_context(
                    patch.dict(
                        os.environ,
                        IF_CHAT_BACKEND="agenthub",
                        IF_VOICE_ENABLED="1",
                        IF_COACH_TOKEN=info["token"],
                        IF_COACH_LOOPBACK_PORT="18184",
                    )
                )
                port = stack.enter_context(serve(app))
                check(browser, f"http://127.0.0.1:{port}", test, width, shots)
            assert not test.auth_db.exists()
        browser.close()


if __name__ == "__main__":
    main()
