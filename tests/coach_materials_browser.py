"""Synthetic-only project interview. By default both upstream services are offline fixtures."""

import argparse
import asyncio
import json
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from interview_forge.ai.chat.coach_access import retry_revocations
from interview_forge.ai.chat.project_context import PROMPT
from interview_forge.services import auth, project_github
from tests.coach_voice_browser import (
    AIChatContractTests,
    app,
    connect_auth,
    open_browser_context,
    serve,
)
from tests.test_coach_turns import CoachTurnTests

SHA = "a" * 40
REPO = "example/delivery"
FILES = [
    {"path": "consumer.py", "kind": "code", "size": 135},
    {"path": "tests/test_delivery.py", "kind": "test", "size": 115},
]
SOURCES = [
    {
        "path": "consumer.py",
        "kind": "code",
        "start": 8,
        "end": 9,
        "text": "def process(event):\n    return unique(event)",
    },
    {
        "path": "tests/test_delivery.py",
        "kind": "test",
        "start": 1,
        "end": 1,
        "text": "assert once(retry())",
        "review_notes": [{"start":1, "end":1, "text":"公开测试片段：断言once（retry（））。"}],
    },
]


def resume(browser):
    temp = browser.new_page()
    temp.set_content("""<style>body{font:20px/2 'Microsoft YaHei',sans-serif}</style>
      <p>项目一：配送平台</p><p>负责消息消费去重，使用唯一索引。</p>
      <p>团队验证监控告警是否漏报。</p><p>邮箱：sample@example.invalid</p>
      <p>未参与支付模块开发。</p><p style="break-before:page">项目二：合成仓库</p>
      <p>团队参与缓存回填。</p>""")
    pdf = temp.pdf(format="A4")
    temp.close()
    return {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": pdf}


def voice(page, out, width, sent):
    page.get_by_text("进入语音面试", exact=True).click()
    expect(page.locator("#voiceMaterial")).to_have_value(sent)
    assert not page.is_checked("#voicePracticeConsent")
    assert page.evaluate("voiceTracks.length===0")
    page.check("#voicePracticeConsent")
    action = page.locator("#voiceAction")
    for i in range(3):
        action.click()
        expect(page.locator("#voiceState")).to_have_text("正在听", timeout=12000)
        page.wait_for_timeout(520)
        action.click()
        expect(page.locator("#voiceState")).to_have_text(
            "面试结束" if i == 2 else re.compile("回答结束|已收到文字回答"),
            timeout=15000,
        )
        answer = page.locator("#voiceAnswer").inner_text()
        assert answer and "【S" not in answer
        if i == 1:
            assert "告警" in answer
            page.screenshot(path=out / f"correction-{width}.png")
    with page.expect_response(
        lambda r: (
            r.url.endswith("/api/chat/voice")
            and r.request.method == "POST"
            and r.request.post_data_json.get("op") == "close"
        )
    ) as closed:
        page.click("#voiceClose")
    assert closed.value.ok
    expect(page.locator("#voicePanel")).not_to_be_visible()
    assert page.evaluate(
        "voiceTracks.every(t=>t.readyState==='ended') && !voiceMaterial.value"
    )
    with closing(connect_auth()) as gate:
        assert (
            gate.execute("select count(*) from coach_voice_panels").fetchone()[0] == 0
        )
        assert not gate.execute(
            "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
        ).fetchone()


def retire_fixture(site):
    """Release synthetic text threads before the disposable site loses its outbox."""
    owner = int(site.user["id"])
    expected = (Path(site.temp.name) / "auth.db").resolve(strict=True)
    with closing(connect_auth()) as db, db:
        actual = Path(db.execute("PRAGMA database_list").fetchone()[2]).resolve(strict=True)
        if actual != expected or site.auth_db.resolve(strict=True) != expected:
            raise RuntimeError("Refusing to clean a non-fixture database")
        if db.execute("SELECT 1 FROM coach_voice_panels").fetchone():
            raise RuntimeError("Close the voice panel before retiring a fixture")
        # The existing unbind trigger records each revocation for delivery.
        db.execute("DELETE FROM coach_conversations WHERE user_id=?", (owner,))
    auth.destroy_session(site.token)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(asyncio.run, retry_revocations(owner)).result()
    with closing(connect_auth()) as db:
        assert not db.execute("SELECT 1 FROM coach_conversations WHERE user_id=?", (owner,)).fetchone()
        assert not db.execute("SELECT 1 FROM sessions WHERE user_id=?", (owner,)).fetchone()
        assert not db.execute(
            "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
        ).fetchone()
        return db.execute("SELECT count(*) FROM coach_learning_sessions WHERE delivered_at IS NOT NULL").fetchone()[0]


def exercise(browser, width, out, info, workflow=None):
    with ExitStack() as stack:
        if info:
            site = AIChatContractTests()
            site.setUp()
            stack.callback(site.tearDown)
            stack.enter_context(
                patch.dict(
                    os.environ,
                    IF_CHAT_BACKEND="agenthub",
                    IF_VOICE_ENABLED="1",
                    IF_COACH_LOOPBACK_PORT="18184",
                    IF_COACH_TOKEN=info["token"],
                    IF_COACH_LEARNING_KEY=info["learning_key"],
                    IF_VOICE_SOURCE_KEY=info["voice_source_key"],
                )
            )
        else:
            fx = CoachTurnTests()
            fx.setUp()
            stack.callback(fx.doCleanups)
            site = fx.site
            if workflow is None:
                fx.hub.prefix = lambda: "【S1】【S3】【S4】"
        stack.callback(retire_fixture, site)
        catalog = stack.enter_context(
            patch.object(
                project_github,
                "catalog",
                return_value={
                    "repo": REPO,
                    "sha": SHA,
                    "files": FILES,
                    "truncated": True,
                },
            )
        )
        read = stack.enter_context(
            patch.object(
                project_github,
                "read",
                return_value={"repo": REPO, "sha": SHA, "sources": SOURCES},
            )
        )
        port = stack.enter_context(serve(app))
        origin = f"http://127.0.0.1:{port}"
        ctx = open_browser_context(browser, origin, site, width)
        stack.callback(ctx.close)
        page = ctx.new_page()
        page.set_default_timeout(9500)
        errors, stream, voices = [], [], []
        page.on("pageerror", lambda e: errors.append(e.name))
        page.on(
            "request",
            lambda r: (
                stream.append(r.post_data_json)
                if r.method == "POST" and r.url.endswith("/stream")
                else None
            ),
        )

        def capture(ws):
            def sent(event):
                if (
                    isinstance(event, str)
                    and json.loads(event).get("type") == "interview"
                ):
                    voices.append(json.loads(event))

            ws.on("framesent", sent)

        page.on("websocket", capture)
        page.goto(origin + "/pages/ai-assistant.html")
        modal = page.locator("#materialsPanel")

        def click(text):
            modal.get_by_text(text, exact=True).click()

        def shot(name):
            assert page.evaluate(
                "materialsScroll.scrollWidth<=materialsScroll.clientWidth+1"
            )
            page.screenshot(path=out / f"{name}-{width}.png")

        try:
            page.click("#materialsOpen")
            if workflow:
                workflow(page, out, width, info, stream, voices, shot)
                assert not errors, errors
                return
            expect(modal).to_be_visible()
            shot("start")
            page.locator("#projectPDF").set_input_files(resume(browser))
            expect(modal).to_contain_text("消息消费去重")
            assert "example.invalid" not in modal.inner_text()
            modal.get_by_text("对照第 1 页原件").click()
            page.wait_for_function(
                "document.querySelector('#materialsSource canvas').width>300"
            )
            shot("preview")
            modal.locator(".pm-select").filter(has_text="消息消费去重").click()
            modal.locator(".pm-select").filter(has_text="监控告警").click()
            click("公开仓库")
            modal.locator("#projectRepo").fill(REPO)
            with patch.object(project_github, "catalog", side_effect=project_github.PublicReadLimited) as busy:
                click("读取目录")
                expect(modal).to_contain_text("已达限额")
                expect(modal.locator("#projectRepo")).to_have_value(REPO)
                assert not stream
                busy.assert_called_once()
            click("读取目录")
            expect(modal).to_contain_text("目录不完整")
            for n in modal.locator(".pm-files input[type=checkbox]").all():
                n.check()
            modal.locator(".pm-files input[type=number]").first.fill("8")
            click("读取所选片段")
            expect(modal.locator(".pm-select")).to_have_count(2)
            modal.locator("summary").first.click()
            expect(modal.locator("pre").first).to_contain_text("8  def process")
            assert SHA + "/consumer.py#L8-L9" in modal.locator("a").first.get_attribute(
                "href"
            )
            shot("pinned")
            for n in (0, 1):
                modal.locator(".pm-select").nth(n).click()
            catalog.assert_called_once_with(REPO, with_blobs=True)
            read.assert_called_once_with(
                REPO, SHA, ["consumer.py#L8", "tests/test_delivery.py#L1"]
            )
            modal.locator("[data-tab=review]").click()
            boxes = modal.locator("article")
            expect(boxes).to_have_count(4)
            boxes.nth(0).locator("select").select_option("本人")
            boxes.nth(2).locator("textarea").fill("消费入口按消息去重。")
            boxes.nth(3).locator("textarea").fill("重复投递时只消费一次。")
            consent = modal.locator("#projectConsent")
            consent.check()
            boxes.nth(3).locator(".pm-code-facts").click()
            assert not consent.is_checked()
            assert "断言once" in boxes.nth(3).locator("textarea").input_value()
            boxes.nth(3).locator("textarea").fill("重复投递时只消费一次。")
            consent.check()
            boxes.nth(2).locator("select").select_option("团队")
            assert not consent.is_checked()
            consent.check()
            approved = modal.locator(".pm-summary").inner_text()
            assert (
                "【S1】本人：" in approved and "【S2】团队：" in approved and not stream
            )
            shot("review")
            click("请用文字追问")
            expect(page.locator(".project-citation")).to_be_visible(timeout=16000)
            expect(page.locator("#send")).to_be_enabled()
            assert len(stream) == 1 and set(stream[0]) == {
                "message",
                "client_request_id",
                "project",
            }
            assert (
                stream[0]["message"] == PROMPT
                and stream[0]["project"]["material"] == approved
            )
            if info:
                expect(page.locator(".message.assistant .bubble").last).to_contain_text(
                    "【S1】"
                )
            assert page.evaluate(
                "!JSON.stringify([sessionStorage,localStorage]).includes('消息消费去重')"
            )
            page.click(".project-citation")
            expect(modal).to_contain_text("L8–9")
            if not info:
                expect(modal.locator(".em-receipt")).to_have_text("本题引用 S1、S3、S4")
                expect(modal.locator("article.pm-cited")).to_have_count(3)
            shot("source")
            click("重新核对后再问")
            expect(modal.locator(".em-receipt")).to_have_count(0)
            if info:
                consent.check()
                voice(page, out, width, approved)
                assert len(voices) == 3 and all(
                    m["material"] == approved and m["consent"] for m in voices
                )
            else:
                modal.locator("#projectConsent").check()
                modal.get_by_text("请用文字追问", exact=True).click()
                expect(page.locator(".project-citation")).to_have_count(2)
                expect(page.locator("#send")).to_be_enabled()
                page.locator(".project-citation").last.click()
                modal.get_by_text("练习说明个人贡献", exact=True).click()
                expect(page.locator("#retrainTitle")).to_have_text("项目贡献与证据")
                assert "消息消费去重" not in page.locator("#retrainBody").inner_text()
                page.click("#retrainClose")
                assert page.evaluate(
                    "!materialsPanel.textContent.includes('消息消费去重')"
                )
            assert not errors, errors
            print(
                width, "text", len(stream), "voice", len(voices), "passed", flush=True
            )
        except Exception:
            page.screenshot(path=out / f"failure-{width}.png")
            print("browser errors", errors, "requests", len(stream), flush=True)
            raise
    assert not site.auth_db.exists()


def main(workflow=None, stage=0):
    cli = argparse.ArgumentParser()
    cli.add_argument("--synthetic-loopback", type=Path)
    args = cli.parse_args()
    info = None
    if args.synthetic_loopback:
        info = json.loads(args.synthetic_loopback.read_text("utf-8-sig"))
        if info.get("base_url") != "http://127.0.0.1:18184" or not info.get("token"):
            raise ValueError("Only the authorized synthetic fixture is allowed")
    root = Path(f"output/project-materials-p{stage}")
    root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="joint-" if info else "local-", dir=root))
    print(out, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--no-proxy-server",
                "--disable-background-networking",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--mute-audio",
            ],
        )
        for width in (1280, 390):
            exercise(browser, width, out, info, workflow)
        browser.close()


if __name__ == "__main__":
    main()
