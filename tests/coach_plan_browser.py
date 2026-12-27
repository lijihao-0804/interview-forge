"""Disposable accounts and a mock-only Coach transport. No connection file or external calls."""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from contextlib import ExitStack, closing
from pathlib import Path
from threading import Event
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from playwright.sync_api import expect, sync_playwright

from interview_forge.services.auth import connect_auth
from tests.coach_materials_browser import retire_fixture
from tests.coach_voice_browser import (
    AIChatContractTests,
    app,
    open_browser_context,
    serve,
)
from tests.test_coach_turns import Hub

GOALS = {
    1280: [
        (
            "我要面试后端开发，帮我模拟一轮基础知识面试",
            "interview",
            "后端开发",
            "fundamentals",
            None,
        ),
        ("我想用 GitHub 仓库准备材料，先打开选材页", "materials", None, None, "github"),
    ],
    390: [
        (
            "给我安排一轮数据分析师的项目深挖面试",
            "interview",
            "数据分析师",
            "project",
            None,
        ),
        ("我想从 PDF 简历中选择材料", "materials", None, None, "pdf"),
    ],
}


def exercise(browser, root, width, follow_up, journey=None):
    cases = (
        [
            ("只想了解缓存中的最近最少使用是什么意思", "chat", None, None, None),
            ("我想再答一次刚才的题", "review", None, None, None),
            ("我想准备一下", "clarify", None, None, None),
        ]
        if follow_up
        else GOALS[width]
        + [
            ("我想做个动手练习，试着换一个条件", "practice", None, None, None),
            ("想通过语音问几个问题", "voice", None, None, None),
        ]
    ) + [("模拟一轮运维岗位面试", "interview", "运维", "mixed", None)]
    if journey:
        cases = journey.cases
    hub = Hub()
    errors, posts, upstream, sockets, seen, matched = [], [], [], [], [], []
    waiting, release = Event(), Event()
    original = httpx.AsyncClient
    url = "http://127.0.0.1:18084/api/v1/coach/intent/plan"

    async def guard(request):
        if follow_up and "/conversations/" in request.url.path:
            return
        i = len(upstream)
        if request.method != "POST" or str(request.url) != url or i >= len(cases):
            errors.append("unexpected upstream")
            raise RuntimeError("outside the synthetic fixture")
        expected = {"text": cases[i][0], "model_consent": True}
        if json.loads(request.content) != expected or not request.headers.get(
            "x-coach-subject"
        ):
            errors.append("unexpected body or subject")
            raise ValueError("invalid fixture")
        upstream.append(True)

    async def mock(request):
        if "/conversations/" in request.url.path:
            return hub(request)
        i = len(upstream) - 1
        if i == len(cases) - 1 and (journey is None or journey.late):
            waiting.set()
            await asyncio.to_thread(release.wait, 10)
        _, action, role, style, source = cases[i]
        return httpx.Response(
            200, json=dict(action=action, role=role, style=style, source=source)
        )

    def client(**kw):
        kw["event_hooks"] = {"request": [guard]}
        kw["transport"] = httpx.MockTransport(mock)
        return original(**kw)

    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        stack.enter_context(
            patch.dict(
                os.environ,
                IF_CHAT_BACKEND="agenthub",
                IF_COACH_INTENT_ENABLED="1",
                IF_VOICE_ENABLED="1",
                IF_COACH_LOOPBACK_PORT="18084",
                IF_COACH_TOKEN="synthetic" * 5,
            )
        )
        stack.enter_context(patch.object(httpx, "AsyncClient", client))
        stack.callback(retire_fixture, site)
        origin = "http://127.0.0.1:" + str(stack.enter_context(serve(app)))
        ctx = open_browser_context(browser, origin, site, width)
        stack.callback(ctx.close)
        stack.callback(release.set)
        page = ctx.new_page()
        page.set_default_timeout(22000)
        page.on("pageerror", lambda exc: errors.append(exc.name))
        page.on(
            "request",
            lambda r: (
                posts.append(urlsplit(r.url).path.split("/")[-1])
                if r.method == "POST"
                else None
            ),
        )
        page.on("websocket", lambda ws: sockets.append(True))
        page.goto(origin + "/pages/ai-assistant.html")
        page.evaluate("""() => {
            window.micRequests=0;
            navigator.mediaDevices.getUserMedia=()=>{window.micRequests++; return Promise.reject(new Error("denied"));};
        }""")
        loc = lambda name: page.locator("#" + name)
        expect(loc("planOpen")).to_be_visible()
        expect(loc("voiceOpen")).to_be_visible()
        posts.clear()

        def shot(name):
            assert page.evaluate("""() => document.documentElement.scrollWidth<=innerWidth+1 &&
              [...document.querySelectorAll("dialog[open]")].every(d=>d.scrollWidth<=d.clientWidth+1)""")
            page.screenshot(path=root / f"{name}-{width}.png")

        def open_plan(text):
            loc("messageInput").fill(text)
            loc("planOpen").click()
            expect(loc("planQuota")).to_contain_text("每日 5 次")
            expect(loc("planGoal")).to_have_value(text)

        def clear_profile():
            page.evaluate("""() => window.dispatchEvent(new StorageEvent("storage",
                {key:"forge.auth.snapshot.v1",newValue:null}))""")
            expect(loc("planPanel")).not_to_be_visible()
            expect(loc("planGoal")).to_have_value("")
            expect(loc("planRole")).to_have_value("")
            expect(loc("messageInput")).to_have_value("")

        try:
            if journey:
                journey.run(page, shot, hub, posts, sockets, waiting, release, site)
                assert not sockets and not errors and not page.evaluate("window.micRequests")
                assert len(upstream) == len(cases) and posts == journey.expected_posts
                with closing(connect_auth()) as db:
                    assert db.execute("SELECT count(*) FROM coach_voice_panels").fetchone()[0] == 0
                    assert db.execute("SELECT count(*) FROM coach_runs").fetchone()[0] == len(hub.sent)
                    states = [
                        row[0] for row in db.execute(
                            "SELECT status FROM coach_intent_attempts ORDER BY rowid"
                        )
                    ]
                    assert states == journey.expected_states, states
                return
            loc("messageInput").fill("面试的时候如何介绍计划？")
            expect(loc("send")).to_be_enabled()
            shot("composer")
            loc("planOpen").click()
            loc("planClose").click()
            expect(loc("messageInput")).to_have_value("面试的时候如何介绍计划？")
            expect(loc("planGoal")).to_have_value("")
            loc("planOpen").click()
            loc("planManual").click()
            loc("planAction").select_option("review")
            expect(loc("planApply")).to_be_disabled()
            loc("planAction").select_option("voice")
            loc("planApply").click()
            expect(loc("voicePanel")).to_be_visible()
            loc("voiceClose").click()
            assert not posts and not upstream
            for i, (text, action, role, style, source) in enumerate(cases):
                open_plan(text)
                assert not sockets and len(upstream) == i
                expect(loc("planQuota")).to_contain_text(f"还可用 {5 - i} 次")
                expect(loc("planConfirm")).to_be_enabled()
                if not i:
                    shot("cost")
                if i == len(cases) - 1:
                    loc("planConfirm").evaluate("b=>{ b.click(); b.click(); }")
                    # Pump Playwright's origin guard while the site checks /me.
                    for _ in range(100):
                        if waiting.is_set():
                            break
                        page.wait_for_timeout(50)
                    assert waiting.is_set()
                    if follow_up:
                        clear_profile()
                    else:
                        loc("planClose").click()
                        expect(loc("messageInput")).to_have_value(text)
                        expect(loc("planGoal")).to_have_value("")
                    release.set()
                    for _ in range(100):
                        with closing(connect_auth()) as gate:
                            if not gate.execute(
                                "SELECT 1 FROM coach_intent_attempts WHERE status='reserved'"
                            ).fetchone():
                                break
                        page.wait_for_timeout(50)
                    else:
                        raise AssertionError("fixture did not settle")
                    if not follow_up:
                        open_plan(text)
                        expect(loc("planQuota")).to_contain_text("还可用 0 次")
                        expect(loc("planConfirm")).to_be_disabled()
                        page.keyboard.press("Escape")
                        expect(loc("planPanel")).not_to_be_visible()
                    break
                with page.expect_response(
                    lambda r: r.request.method == "POST" and r.url.endswith("/intent")
                ) as result:
                    loc("planConfirm").evaluate("b=>{ b.click(); b.click(); }")
                reply = result.value
                if reply.status != 200:
                    raise RuntimeError(
                        f"planning stopped at {width}/{i}, status {reply.status}, no retry"
                    )
                expect(loc("planPreview")).to_be_visible()
                actual = reply.json()["plan"]
                expected = dict(action=action, role=role, style=style, source=source)
                assert actual == expected
                seen.append(actual["action"])
                matched.append({k: actual[k] == v for k, v in expected.items()})
                expect(loc("planAction")).to_have_value(actual["action"])
                assert (
                    len(upstream) == i + 1
                    and not sockets
                    and not page.evaluate("window.micRequests")
                )
                if action == "interview":
                    expect(loc("planRole")).to_have_value(role)
                    expect(loc("planStyle")).to_have_value(style)
                    shot("proposal")
                    loc("planRole").fill("测试开发")
                    loc("planStyle").select_option("mixed")
                    loc("planApply").click()
                    expect(loc("voiceSetup")).to_be_visible()
                    expect(loc("voiceRole")).to_have_value("测试开发")
                    expect(loc("voiceStyle")).to_have_value("mixed")
                    expect(loc("voicePracticeConsent")).not_to_be_checked()
                    expect(loc("voiceMaterial")).to_have_value("")
                    expect(loc("voiceAction")).to_be_disabled()
                    shot("corrected")
                    loc("voiceClose").click()
                elif action == "materials":
                    expect(loc("planSource")).to_have_value(source)
                    loc("planApply").click()
                    tab = "repo" if source == "github" else source
                    expect(
                        page.locator(
                            f'#materialsPanel [data-tab="{tab}"][aria-pressed="true"]'
                        )
                    ).to_be_visible()
                    loc("materialsClose").click()
                elif action == "voice":
                    loc("planApply").click()
                    expect(loc("voicePanel")).to_be_visible()
                    loc("voiceClose").click()
                elif action == "chat":
                    loc("planApply").click()
                    expect(loc("messageInput")).to_have_value(text)
                    assert not hub.sent and posts == ["intent"]
                    # Only this explicit click opens an ordinary mock conversation.
                    loc("send").click()
                    expect(
                        page.locator("#messages .message.assistant .bubble").last
                    ).to_contain_text("访问顺序")
                    expect(loc("send")).to_be_enabled()
                    assert len(hub.sent) == 1
                elif action in ("practice", "review"):
                    loc("planApply").click()
                    expect(loc("retrainTitle")).to_contain_text(
                        "动手实验" if action == "practice" else "练一次"
                    )
                    shot(action)
                    loc("retrainClose").click()
                elif action == "clarify":
                    expect(loc("planApply")).to_be_disabled()
                    loc("planAction").select_option("materials")
                    expect(loc("planApply")).to_be_disabled()
                    loc("planSource").select_option("library")
                    expect(loc("planApply")).to_be_enabled()
                    page.keyboard.press("Escape")
                    expect(loc("messageInput")).to_have_value(text)
            expect(loc("planPanel")).not_to_be_visible()
            assert not loc("planRole").input_value()
            assert (
                not sockets and not errors and not page.evaluate("window.micRequests")
            )
            expected_posts = ["intent"] * len(cases)
            if follow_up:
                expected_posts.insert(1, "stream")
            assert posts == expected_posts and len(upstream) == len(cases), posts
            assert not page.evaluate("""() => [sessionStorage,localStorage].some(s =>
                Object.values(s).some(v => v.includes("测试开发")||v.includes("深挖面试")))""")
            with closing(connect_auth()) as db:
                rows = [
                    list(r)
                    for r in db.execute(
                        "SELECT status,input_tokens,output_tokens FROM coach_intent_attempts"
                    )
                ]
                assert len(rows) == len(cases)
                for table in ("coach_voice_panels", "coach_requests", "coach_runs"):
                    expected_count = int(follow_up and table != "coach_voice_panels")
                    assert (
                        db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                        == expected_count
                    )
            report = dict(
                width=width,
                mock_only=True,
                attempts=len(upstream),
                observed=seen,
                match=matched,
                ledger=rows,
                mic_requests=0,
                sockets=0,
                explicit_chat_posts=posts.count("stream"),
                automatic_chat_or_material_posts=0,
                corrections=1,
                late_discard="account" if follow_up else "cancel",
                account_reset=follow_up,
            )
            (root / f"plan-{width}.json").write_text(
                json.dumps(report, indent=2), encoding="utf8"
            )
            print(report, flush=True)
        except BaseException:
            page.screenshot(path=root / f"failed-{width}.png")
            raise
    assert not site.auth_db.exists()


def main():
    output = Path("output/intent9")
    output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="chrome-", dir=output))
    print(root, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--no-proxy-server",
                "--disable-background-networking",
                "--mute-audio",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ],
        )
        try:
            for follow_up in (False, True):
                folder = root / ("follow-up" if follow_up else "setup")
                folder.mkdir()
                for width in (1280, 390):
                    exercise(browser, folder, width, follow_up)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
