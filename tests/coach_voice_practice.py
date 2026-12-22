"""Opt-in practice through the site and a scripted local Coach, never a paid endpoint."""

import json
import os
import secrets
from contextlib import ExitStack, closing

from tests.coach_voice_browser import (
    SHOTS,
    AIChatContractTests,
    Hub,
    app,
    connect_auth,
    expect,
    open_browser_context,
    serve,
    sync_playwright,
)
from tests.coach_voice_continuous import PROBE, clips


def run(browser, origin, site, hub, width, voice):
    auto = width == 390
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(7000)
    page.add_init_script("(" + PROBE + ")()")
    errors, sequences = [], []
    page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
    marker = "合成温控项目"
    brief = marker + "\n压缩告警，合并重复事件。"
    start = len(hub.turns)

    def watch(ws):
        sent = []
        sequences.append(sent)

        def receive(v):
            if not isinstance(v, bytes) and json.loads(v)["type"] == "ready":
                sent.append("ready")

        def send(v):
            if isinstance(v, bytes):
                if sent[-1] != "audio":
                    sent.append("audio")
            else:
                sent.append(json.loads(v)["type"])

        ws.on("framereceived", receive)
        ws.on("framesent", send)

    page.on("websocket", watch)
    page.on(
        "request",
        lambda r: (
            errors.append("unexpected disclosure")
            if marker in ((r.post_data or "") + r.url)
            else None
        ),
    )
    page.goto(origin + "/pages/ai-assistant.html")

    def get(name):
        return page.locator("#voice" + name)

    panel, action, material = get("Panel"), get("Action"), get("Material")

    def shot(name):
        assert panel.evaluate(
            "e=>e.scrollWidth<=e.clientWidth && document.documentElement.scrollWidth<=innerWidth"
        )
        page.screenshot(path=SHOTS / f"practice-{name}-{width}.png")

    def cleared():
        expect(panel).not_to_be_visible()
        assert not material.input_value() and not get("Role").input_value()
        assert not get("Answer").text_content() and not get("Focus").text_content()
        assert page.evaluate("released()")
        for _ in range(100):
            with closing(connect_auth()) as db:
                if (
                    not hub.threads
                    and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone()
                    and not db.execute(
                        "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
                    ).fetchone()
                ):
                    return
            page.wait_for_timeout(40)
        raise AssertionError("pending practice")

    get("Open").click()
    expect(get("Interview")).not_to_be_checked()
    get("Interview").check()
    expect(action).to_be_disabled()
    get("Role").fill(" 后端开发 ")
    get("Style").select_option("project")
    material.fill("密钥是sample123")
    expect(get("Warning")).to_be_visible()
    get("PracticeConsent").check()
    expect(action).to_be_disabled()
    material.fill("🧑" * 801)
    expect(get("Count")).to_have_text("801 / 800")
    expect(get("Warning")).to_be_visible()
    material.fill(brief)
    expect(get("PracticeConsent")).not_to_be_checked()
    if auto:
        get("Continuous").check()
        get("Pace").select_option("19")
    expect(action).to_be_disabled()
    assert not sequences and page.evaluate("voiceTracks.length===0")
    get("PracticeConsent").check()
    expect(action).to_be_enabled()
    expect(action).to_be_in_viewport(ratio=1)
    shot("setup")
    hub.continuous_audio = (
        () if auto else None
    )  # allow endpoint_ms on automatic commits
    hub.practice_brief = {
        "type": "interview",
        "consent": True,
        "role": "后端开发",
        "material": brief.replace("\n", " "),
        "style": "project",
    }
    for i, (prompt, reply, focus, advice) in enumerate(
        (
            ("开始面试。", "告警如何防止重复发送？", "scope", "example"),
            (
                "按设备和时间窗口聚合，对照回放记录。",
                "怎样验证漏报风险？",
                "risk",
                "verify",
            ),
            (
                "结束面试并复盘。",
                "你说明了聚合方法，下一步补充漏报对照结果。",
                "summary",
                "tradeoff",
            ),
        )
    ):
        hub.script = ("text-only", prompt, reply)
        hub.progress = {
            "round": min(2, i + 1),
            "focus": focus,
            "evidence": min(1, i),
            "advice": advice,
            "finished": i == 2,
        }
        if not auto or not i:
            action.click()
        if auto:
            expect(get("State")).to_have_text("等你开口")
            assert len(sequences) == i
            page.evaluate("d=>feed(d)", {"audio": voice})
        else:
            expect(get("State")).to_have_text("正在听")
            page.wait_for_timeout(320)
            action.click()
        expect(get("Answer")).to_have_text(reply)
        assert not get("Role").input_value() and not material.input_value()
        expect(get("Progress")).to_be_visible()
        expect(get("Focus")).to_contain_text(
            ["第 1 题", "第 2 题", "复盘 · 共 2 题"][i]
        )
        expect(get("Evidence")).to_contain_text("仅供参考")
        expect(get("State")).to_have_text(
            "面试结束" if i == 2 else "等你开口" if auto else "已收到文字回答"
        )
        assert page.evaluate(
            "s=>![localStorage, sessionStorage].some(store=>JSON.stringify(store).includes(s))",
            marker,
        )
        assert marker not in panel.inner_text()
        assert sequences[i] == ["start", "ready", "interview", "audio", "commit"]
        if i == 1:
            shot("question")
    assert page.evaluate("released()")
    expect(get("Advice")).to_contain_text("备选方案")
    expect(action).to_be_hidden()
    expect(get("ReviewCue")).to_be_hidden()
    shot("review")
    get("Revoke").click()
    cleared()
    get("Open").click()
    expect(get("Interview")).not_to_be_checked()
    expect(get("PracticeConsent")).not_to_be_checked()
    get("Interview").check()
    material.fill(brief)
    get("Close").click()
    cleared()
    assert len(hub.turns) == start + 3 and len(set(hub.bindings[start:])) == 1
    assert not errors and all(
        t["opt_in"] == t["commit"] == 1 for t in hub.turns[start:]
    )
    assert all(("endpoint_ms" in t) == auto for t in hub.turns[start:])
    print(
        "Chrome",
        width,
        "opt-in, 3 ordered turns, review, withdrawal and cleanup passed",
        flush=True,
    )
    ctx.close()


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = secrets.token_hex(32)
        hub = Hub(key)
        port = stack.enter_context(serve(hub.app))
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--mute-audio", "--use-fake-device-for-media-stream"],
        )
        stack.callback(browser.close)
        os.environ.update(
            IF_CHAT_BACKEND="agenthub",
            IF_VOICE_ENABLED="1",
            IF_COACH_TOKEN=key,
            IF_COACH_LOOPBACK_PORT=str(port),
        )
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        for width in (1280, 390):
            run(browser, origin, site, hub, width, clips()[2])


if __name__ == "__main__":
    main()
