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
        assert not get("Evidence").text_content() and get("Progress").is_hidden()
        assert not get("Transcript").text_content() and not get("Advice").text_content()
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

    def remote_revoke():
        # No window focus, visibility or localStorage notice to the open tab.
        url = origin + "/api/chat/voice"
        headers = {"origin": origin}
        status = ctx.request.get(url, headers=headers).json()
        assert status["active"]
        response = ctx.request.post(
            url, headers=headers, data={"op": "revoke", "scope": status["scope"]}
        )
        assert response.ok and response.json()["closed"]

    get("Open").click()
    expect(get("Interview")).not_to_be_checked()
    get("Interview").check()
    expect(action).to_be_disabled()
    get("Role").fill(" 后端开发 ")
    get("Style").select_option("project")
    for bad in (
        "密钥是sample123",
        "家庭住址\n合成地址",
        "姓名\n合成姓名",
        "密码为sample",
        "Home address\nTest Street",
    ):
        material.fill(bad)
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
                "刚才说按设备合并不准确。更正，是设备和时间窗口一起判断，不按设备单独去重。",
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
        assert get("Transcript").text_content() == prompt
        assert get("Answer").text_content() == reply
        assert not get("Role").input_value() and not material.input_value()
        expect(get("Progress")).to_be_visible()
        expect(get("Focus")).to_contain_text(["第 1 题", "第 2 题", "复盘范围未知"][i])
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
    expect(get("Focus")).to_have_text("作答反馈 · 复盘范围未知")
    expect(get("Evidence")).not_to_contain_text("已回答")
    expect(get("Advice")).to_contain_text("备选方案")
    expect(action).to_be_hidden()
    expect(get("ReviewCue")).to_be_hidden()
    shot("review")
    if auto:
        remote_revoke()
    else:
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

    def open_manual():
        get("Open").click()
        get("Interview").check()
        get("Role").fill("后端开发")
        get("Style").select_option("project")
        material.fill(brief)
        get("PracticeConsent").check()
        expect(get("Progress")).to_be_hidden()
        assert not get("Focus").text_content() and not get("Evidence").text_content()

    def say(prompt, reply, progress):
        hub.script = ("text-only", prompt, reply)
        hub.progress = progress
        action.click()
        expect(get("State")).to_have_text("正在听")
        page.wait_for_timeout(320)
        action.click()
        expect(get("State")).to_have_text("面试结束" if progress["finished"] else "已收到文字回答")
        expect(get("Transcript")).to_have_text(prompt)
        expect(get("Answer")).to_have_text(reply)

    # A correction replaces the first answer, question 2 was skipped and
    # question 4 has not been answered. Only the final frame names the sources.
    questions = (
        ("开始面试。", "你负责什么？", 1, 0),
        ("我负责设备告警去重。", "怎么验证漏报？", 2, 1),
        ("更正，去重由同事负责，我只做了回退开关。跳过验证题。", "如何决定是否回退？", 3, 1),
        ("我会参考漏报风险。", "能举个例子吗？", 4, 1),
    )
    summary = {"round":4, "finished":True, "focus":"summary", "evidence":1, "advice":"verify"}
    for scope, rounds, title in (
        ("latest", [3], "最近一答反馈 · 仅依据第 3 题"),
        ("session", [1, 3], "全部已答题反馈 · 依据第 1、3 题"),
    ):
        first_turn = len(hub.turns)
        open_manual()
        for prompt, reply, number, clues in questions:
            say(prompt, reply, {"round":number, "evidence":clues, "finished":False,
                                "focus":"risk", "advice":"continue"})
            expect(get("Focus")).to_have_text(f"第 {number} 题 · 风险与边界")
        review = {"scope":scope, "answered":2, "rounds":rounds}
        feedback = "你提到了漏报风险，可以补充触发回退的条件。"
        if scope == "session":
            feedback = "你负责回退开关，去重由同事负责。" + feedback
        say("结束面试并复盘。", feedback, {**summary, "review":review})
        expect(get("Focus")).to_have_text(title)
        expect(get("Evidence")).to_have_text("已回答 2 题 · 累计 1 轮有实践线索（仅供参考）")
        expect(get("Advice")).to_contain_text("验证方法")
        expect(get("Focus")).to_be_in_viewport(ratio=1)
        expect(get("Evidence")).to_be_in_viewport(ratio=1)
        expect(get("ReviewCue")).to_be_hidden()
        expect(action).to_be_hidden()
        assert page.evaluate("released()")
        assert len(hub.turns) == first_turn + 5 and len(set(hub.bindings[first_turn:])) == 1
        assert hub.bindings[first_turn] != hub.bindings[first_turn - 1]
        assert page.evaluate(
            "values=>[localStorage,sessionStorage].every(s=>values.every(v=>!JSON.stringify(s).includes(v)))",
            [marker, title, feedback, "已回答 2 题"],
        )
        shot(scope)
        if scope == "latest":
            remote_revoke()
        else:
            get("Revoke").click()
        cleared()

    # Even an immediate exit uses round=1. Neither protocol implies question 1 was answered.
    empty = {**summary, "round":1, "evidence":0}
    for legacy in (False, True):
        open_manual()
        result = empty if legacy else {**empty, "review":{"scope":"none", "answered":0, "rounds":[]}}
        say("结束面试并复盘。", "本次没有开始作答。", result)
        if legacy:
            expect(get("Focus")).to_have_text("作答反馈 · 复盘范围未知")
            expect(get("Evidence")).not_to_contain_text("已回答")
        else:
            expect(get("Focus")).to_have_text("复盘依据不足")
            expect(get("Evidence")).to_contain_text("已回答 0 题")
            expect(get("Advice")).not_to_contain_text("验证方法")
            shot("none")
        expect(get("Progress")).not_to_contain_text("第 1 题")
        get("Close").click()
        cleared()

    if not auto:
        # A completed manual question has neither a live socket nor a microphone.
        open_manual()
        say("开始面试。", "你负责什么？", {**empty, "finished":False, "focus":"risk"})
        remote_revoke()
        cleared()
    else:
        # Exercise the actual final automatic withdrawal, not just hidden DOM.
        hub.practice_brief = hub.progress = None
        get("Open").click()
        get("Continuous").check()
        action.click()
        for n in range(6):
            expect(get("State")).to_have_text("等你开口")
            page.evaluate("d=>feed(d)", {"audio": voice})
            expect(get("State")).to_have_text("正在听")
            action.click()
        expect(get("State")).to_have_text("本次对话已结束")
        assert not get("Transcript").text_content() and not get("Answer").text_content()
        assert page.evaluate("released()")
        get("Close").click()
        cleared()

    # Revoke while the OS permission prompt is outstanding. The late
    # permission must never create a capture graph or trigger a ticket.
    before = len(hub.turns)
    page.evaluate("""() => {
      const get = navigator.mediaDevices.getUserMedia;
      window.captureCount=0;
      const make = AudioContext.prototype.createMediaStreamSource;
      AudioContext.prototype.createMediaStreamSource=function(...args) {
        captureCount++;
        return make.apply(this,args);
      };
      navigator.mediaDevices.getUserMedia=async (...args)=>{
        const stream=await get(...args);
        await new Promise(resolve=>window.permissionGranted=resolve);
        return stream;
      };
    }""")
    get("Open").click()
    if auto:
        get("Continuous").check()
    action.click()
    page.wait_for_function("!!window.permissionGranted")
    remote_revoke()
    page.evaluate("permissionGranted()")
    cleared()
    assert not page.evaluate("captureCount") and len(hub.turns) == before and not errors
    print(
        "Chrome",
        width,
        "opt-in, legacy/latest/session/none, correction, withdrawal, late microphone and cleanup passed",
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
