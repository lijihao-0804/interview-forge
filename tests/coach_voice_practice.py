"""Opt-in practice through the site and a scripted local Coach, never a paid endpoint."""

import base64
import io
import json
import math
import os
import secrets
import struct
import wave
from contextlib import ExitStack, closing

from interview_forge.services.auth import create_session, create_user, destroy_session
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
from tests.coach_voice_continuous import PROBE
from tests.test_coach_voice import synthetic_voice_source


def synthetic_pcm(rate, duration):
    """Modulated test signal for the actual VAD and speaker graph. No recordings."""
    frames = bytearray()
    for sample in range(int(rate * duration)):
        t = sample / rate
        phase = math.tau * (155 * t + 80 * t * t)
        envelope = .3 + .7 * math.sin(math.tau * 3 * t) ** 2
        signal = math.sin(phase) + .45 * math.sin(3 * phase) + .25 * math.sin(7 * phase)
        frames.extend(struct.pack("<h", int(7600 * envelope * signal)))
    return bytes(frames)


def stimulus():
    data = io.BytesIO()
    with wave.open(data, "wb") as writer:
        writer.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        writer.writeframes(synthetic_pcm(16000, .64))
    return base64.b64encode(data.getvalue()).decode("ascii")


def run(browser, origin, site, hub, width, voice):
    auto = width == 390
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(7000)
    page.add_init_script("(" + PROBE + ")()")
    page.add_init_script("""{
      window.practiceOffers = [];
      window.projectEnds = [];
      window.openProject = input => {
        const accepted = window.ForgeProjectVoice.start({...input, onEnd(...args) {
          projectEnds.push({args:args.length, released:released(),
            cleared:!voiceMaterial.value && !voiceRole.value && !voicePracticeConsent.checked &&
              !document.getElementById("voiceProjectSources") && !document.getElementById("voiceProjectCorrection")});
        }});
        if (typeof accepted !== "boolean") throw new Error("project start must be synchronous");
        // The source picker can change its selection before the async check.
        if (accepted && input.refs) {
          input.refs[0].page = 9;
          input.refs.length = 0;
        }
        return accepted;
      };
      window.addEventListener("forge:practice-review", e => {
        // Isolate the voice handoff from any downstream training UI.
        e.stopImmediatePropagation();
        practiceOffers.push({detail:e.detail, closed:!voicePanel.open, released:released(),
          cleared:![voiceFocus,voiceEvidence,voiceAnswer,voiceTranscript].some(n=>n.textContent)});
      }, true);
    }""")
    errors, sequences, operations, ref_frames = [], [], [], []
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
                frame = json.loads(v)
                if "document_refs" in frame:
                    assert frame["type"] == "interview"
                    ref_frames.append(frame["document_refs"])
                sent.append(frame["type"])

        ws.on("framereceived", receive)
        ws.on("framesent", send)

    page.on("websocket", watch)
    page.on("request", lambda r: operations.append(r.post_data_json["op"])
            if r.url == origin + "/api/chat/voice" and r.method == "POST" else None)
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
    retry, hint, training = get("Reanswer"), get("ReanswerHint"), get("PracticeReview")
    continuation = get("ContinueCue")
    expected = []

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
        assert retry.is_hidden() and hint.is_hidden() and not hint.text_content() and training.is_hidden()
        assert continuation.is_hidden() and not continuation.text_content()
        assert not get("ProjectSources").count() and not get("ProjectCorrection").count()
        assert not get("Setup").evaluate("e=>e.inert")
        assert page.evaluate("practiceOffers") == expected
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
    assert not page.evaluate("ForgeProjectVoice.cancelProject()")
    expect(panel).to_be_visible()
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
    # A restored field can change without an input event. The previous
    # check must not approve different content or continuous recording.
    consent = get("PracticeConsent")
    consent.check()
    get("Continuous").check()
    expect(consent).not_to_be_checked()
    expect(action).to_be_disabled()
    get("Continuous").uncheck()
    for field, changed in (("Material", "新团队的演示说明。"), ("Role", "新岗位"), ("Style", "mixed")):
        box = get(field)
        old = box.input_value()
        consent.check()
        expect(action).to_be_enabled()
        box.evaluate("(el,v)=>el.value=v", changed)
        action.click()
        expect(consent).not_to_be_checked()
        expect(action).to_be_disabled()
        expect(panel).to_have_attribute("data-phase", "consent")
        box.evaluate("(el,v)=>el.value=v", old)
    assert not sequences and page.evaluate("voiceTracks.length===0")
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
        expect(training).to_be_hidden()
        if i < 2:
            expect(continuation).to_contain_text("我还没说完")
        else:
            expect(continuation).to_be_hidden()
        if i == 1:
            shot("question")
            before = (len(sequences), operations.count("ticket"), page.evaluate("voiceTracks.length"))
            retry.click()
            expect(continuation).to_be_hidden()
            expect(hint).to_contain_text("我想重答上一题")
            expect(hint).to_contain_text("更正一下")
            expect(retry).to_have_text("取消重答")
            if auto:
                expect(action).to_be_hidden()
                expect(hint).to_contain_text("连续收音")
            else:
                expect(action).to_have_text("开始录音")
            retry.click()
            expect(hint).to_be_hidden()
            expect(continuation).to_be_visible()
            if not auto:
                expect(action).to_have_text("继续回答")
            assert before == (len(sequences), operations.count("ticket"), page.evaluate("voiceTracks.length"))
        else:
            expect(retry).to_be_hidden()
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

    def open_practice(continuous=False):
        get("Open").click()
        get("Interview").check()
        get("Role").fill("后端开发")
        get("Style").select_option("project")
        material.fill(brief)
        if continuous:
            get("Continuous").check()
            get("Pace").select_option("19")
        get("PracticeConsent").check()
        expect(get("Progress")).to_be_hidden()
        assert not get("Focus").text_content() and not get("Evidence").text_content()

    def say(prompt, reply, progress, continuous=False, *, playback=False):
        hub.script = ("text-only", prompt, reply)
        hub.progress = progress
        if continuous:
            expect(get("State")).to_have_text("等你开口")
            page.evaluate("d=>feed(d)", {"audio": voice})
        else:
            retrying = hint.is_visible()
            action.click()
            expect(get("State")).to_have_text("正在听")
            if retrying:
                expect(hint).to_contain_text("我想重答上一题")
                expect(retry).to_be_hidden()
            page.wait_for_timeout(320)
            action.click()
        if playback:
            # The pending frame arrives before the speaker drains. The mic
            # stops immediately, even with automatic detection enabled.
            expect(get("Advice")).to_contain_text("仍在第 2 题")
            assert panel.get_attribute("data-phase") == "playing" and page.evaluate("released()")
            expect(action).to_have_text("打断")
            expect(get("Transcript")).to_have_text(prompt)
            expect(get("Answer")).to_have_text(reply)
            if not continuous:
                action.click()
        if progress.get("continuing"):
            expect(get("State")).to_have_text("等你继续")
            expect(action).to_have_text("继续作答")
            assert panel.get_attribute("data-continuous") is None and page.evaluate("released()")
        else:
            expect(get("State")).to_have_text(
                "面试结束" if progress["finished"] else "等你开口" if continuous else "已收到文字回答"
            )
        if not playback or continuous:
            expect(get("Transcript")).to_have_text(prompt)
            expect(get("Answer")).to_have_text(reply)
        expect(hint).to_be_hidden()

    def projects():
        project = {"role":"值班工程师", "material":f"【S1】本人：{marker}，负责压缩告警。\n【S2】团队：核对漏报样本。"}
        edited = f"【S1】本人：{marker}，负责抽样。\n【S2】本人：我核对误报率，阈值由团队制定。"
        consent, role, style = get("PracticeConsent"), get("Role"), get("Style")
        sources, excerpt = get("ProjectSources"), get("ProjectText")
        before = len(hub.turns), operations.count("open"), operations.count("ticket"), page.evaluate("voiceTracks.length")
        ends = []

        def ended():
            ends.append({"args":0, "cleared":True, "released":True})
            page.wait_for_function("n=>projectEnds.length>=n", arg=len(ends))
            assert page.evaluate("projectEnds") == ends
            assert page.evaluate("s=>![localStorage,sessionStorage].some(store=>JSON.stringify(store).includes(s))", marker)

        def prepare(data=project):
            assert page.evaluate("openProject", data)
            expect(get("Interview")).to_be_checked()
            expect(role).to_have_value(data["role"])
            expect(style).to_have_value("project")
            expect(material).to_have_value(data["material"])
            expect(panel.locator("label[for=voiceMaterial]")).to_contain_text("我的资料")
            expect(consent).not_to_be_checked()
            expect(get("Continuous")).not_to_be_checked()
            expect(action).to_be_disabled()
            assert not page.evaluate("openProject", {**project, "role":"另一岗位"})
            expect(role).to_have_value(data["role"])
            assert page.evaluate("projectEnds") == ends

        for invalid in (
            {"role":""}, {"role":"岗"*61}, {"material":" "}, {"material":"摘"*801},
            {"material":{"url":"/api/file/1"}}, {"file":"example.pdf"},
            {"material":"【S1】https://example.invalid/download"},
            {"material":"【S2】/files/example.pdf"}, {"material":"【S1】<a>链接</a>"},
            {"material":"【S1】密码是abcdef"},
            {"material":"【S1】只有编号没有归属。"},
            {"material":"【S1】本人：压缩告警。【S1】团队：处理告警。"},
            {"refs":None}, {"refs":[]}, {"refs":[{"id":"bad"}]},
            {"material":"未编号的短摘要", "repositoryRef":"a"*48},
        ):
            assert not page.evaluate("openProject", {**project, **invalid})
        assert not panel.is_visible() and not page.evaluate("projectEnds")

        # Cancelling a pending status check can't resurrect the old brief.
        page.evaluate("""() => {
          const original = window.fetch;
          window.fetch = async (url, opts) => {
            const reply = await original(url, opts);
            if (url === "/api/chat/voice" && !opts?.body) {
              window.fetch = original;
              await new Promise(resolve => window.releaseInspection = resolve);
            }
            return reply;
          };
        }""")
        assert page.evaluate("openProject", project)
        page.wait_for_function("!!window.releaseInspection")
        assert not role.input_value() and not material.input_value() and not sources.count()
        page.keyboard.press("Escape")
        ended()
        page.evaluate("releaseInspection()")
        cleared()

        full = "摘要" * 400
        prepare({**project, "material":full})
        sources.locator("summary").click()
        expect(get("Count")).to_have_text("800 / 800")
        assert excerpt.text_content() == project["role"] + "\n" + full
        assert excerpt.evaluate("e=>e.scrollHeight>e.clientHeight && e.scrollWidth<=e.clientWidth")
        panel.evaluate("d=>d.close()")
        ended()
        cleared()

        prefix = "【S1】待确认："
        tail = "【S2】团队：未验证故障恢复。"
        full = prefix + "🧑" * (3200-len(prefix+tail)) + tail
        prepare({**project, "material":full})
        expect(get("Count")).to_have_text("3200 / 3200")
        assert excerpt.text_content() == project["role"] + "\n" + full
        consent.check()
        expect(action).to_be_enabled()
        material.fill(full + "字")
        expect(consent).not_to_be_checked()
        expect(action).to_be_disabled()
        expect(get("Count")).to_have_text("3201 / 3200")
        panel.evaluate("d=>d.close()")
        ended()
        cleared()

        prepare()
        consent.check()
        style.select_option("fundamentals")
        ended()
        assert not page.evaluate("ForgeProjectVoice.cancelProject()")
        expect(action).to_be_disabled()
        expect(style).to_have_value("fundamentals")
        get("Close").click()
        cleared()
        prepare()
        consent.check()
        get("Interview").uncheck()
        ended()
        get("Close").click()
        cleared()

        # No storage event: exercise a new login and a different account.
        prepare()
        peer = create_user("ProjectPeer", "password-2") if auto else site.user
        replacement = create_session(int(peer["id"]))
        try:
            ctx.add_cookies([{"url":origin, "name":"forge_session", "value":replacement, "httpOnly":True}])
            ended()
            cleared()
        finally:
            ctx.add_cookies([{"url":origin, "name":"forge_session", "value":site.token, "httpOnly":True}])
            destroy_session(replacement)

        prepare()
        consent.evaluate("e=>e.click()")
        expect(consent).not_to_be_checked()
        consent.evaluate("e=>e.closest('label').click()")
        expect(consent).not_to_be_checked()
        consent.check()
        role.fill("测试工程师")
        expect(consent).not_to_be_checked()
        consent.check()
        material.fill("【S1】/files/example.pdf")
        expect(consent).not_to_be_checked()
        expect(get("Warning")).to_be_visible()
        assert not sources.count()
        material.fill("【S1】本人：抽样。【S1】待确认：记录。")
        expect(get("Warning")).to_contain_text("编号")
        expect(action).to_be_disabled()
        assert not sources.count()
        for unbound in ("只剩一段没有编号的摘要。", "【S1】团队：只剩一条。",
                        "【S2】本人：抽样。【S1】团队：核对。"):
            material.fill(unbound)
            expect(consent).not_to_be_checked()
            expect(get("Warning")).to_contain_text("编号")
            consent.click()
            expect(consent).not_to_be_checked()
            expect(action).to_be_disabled()
            assert not sources.count()
        material.fill(edited)
        expect(action).to_be_disabled()
        sources.locator("summary").click()
        expect(sources.locator("summary")).to_contain_text("【S1】【S2】")
        assert not sources.locator("a,img,iframe,object").count()
        consented = "测试工程师\n" + edited.replace("\n"," ")
        assert excerpt.text_content() == consented
        shot("project-confirm")
        consent.check()
        # A value replacement that bypasses input events must not reuse consent.
        material.evaluate("e=>{e.value+='改变';}")
        action.click()
        expect(consent).not_to_be_checked()
        expect(action).to_be_disabled()
        material.fill(edited)
        consent.check()
        if auto:
            get("Continuous").check()
            expect(consent).not_to_be_checked()
            consent.check()
            get("Pace").select_option("19")
        action.evaluate("e=>e.click()")
        expect(panel).to_have_attribute("data-phase", "consent")
        assert before == (len(hub.turns), operations.count("open"), operations.count("ticket"),
                          page.evaluate("voiceTracks.length"))
        old = hub.practice_brief
        hub.practice_brief = {**old, "role":"测试工程师", "material":edited.replace("\n", " ")}
        q = {"round":1, "evidence":0, "finished":False, "focus":"scope", "advice":"example"}
        if auto:
            action.click()
        say("开始面试。", "你负责什么？", q, auto)
        assert not role.input_value() and not material.input_value() and not consent.is_checked()
        assert get("Setup").is_hidden() and get("Setup").evaluate("e=>e.inert")
        expect(get("ProjectCorrection")).to_contain_text("更正一下")
        expect(sources.locator("summary")).to_contain_text("已锁定")
        sources.locator("summary").click()
        assert excerpt.text_content() == consented
        expect(excerpt).to_be_in_viewport(ratio=1)
        shot("project-locked")
        assert not page.evaluate("openProject", project)
        say("更正一下，我负责抽样方案。", "如何避免抽样偏差？", {**q, "round":2}, auto)
        assert excerpt.text_content() == consented
        assert page.evaluate("projectEnds") == ends
        if auto:
            remote_revoke()
        else:
            say("结束面试并复盘。", "请明确抽样范围。", {
                **q, "round":2, "focus":"summary", "finished":True,
                "review":{"scope":"latest", "answered":1, "rounds":[1]},
            })
            assert not sources.count() and marker not in panel.text_content()
            get("Close").click()
        ended()
        cleared()
        assert len(hub.turns) == before[0] + (2 if auto else 3)
        assert operations.count("open") == before[1] + 1
        assert operations.count("ticket") == before[2] + (2 if auto else 3)
        assert len(set(hub.bindings[before[0]:])) == 1
        assert not errors
        hub.practice_brief = old

        # The server may already have opened a panel when the user cancels.
        # A late response must revoke that panel without asking for the mic.
        prepare()
        consent.check()
        page.evaluate("""() => {
          const original = window.fetch;
          window.fetch = async (url, opts) => {
            const reply = await original(url, opts);
            if (url === "/api/chat/voice" && opts?.body && JSON.parse(opts.body).op === "open") {
              window.fetch = original;
              await new Promise(resolve => window.releaseOpen = resolve);
            }
            return reply;
          };
        }""")
        tickets, tracks = operations.count("ticket"), page.evaluate("voiceTracks.length")
        action.click()
        page.wait_for_function("!!window.releaseOpen")
        expect(action).to_have_text("取消")
        action.click()
        ended()
        page.evaluate("releaseOpen()")
        cleared()
        assert operations.count("ticket") == tickets and page.evaluate("voiceTracks.length") == tracks
        assert not ref_frames

        # The Hub verifies the server proof over the five consented fields.
        # Only IF receives the frozen document references.
        ref, change = synthetic_voice_source(site.user, site.token, f"语音面试样例{width}")
        for refs in ([ref, ref], [{**ref,"page":False}], [{**ref,"text":"多余原文"}]):
            assert not page.evaluate("openProject", {**project, "refs":refs})
        prepare({**project, "refs":[ref]})
        assert page.evaluate("""values => values.every(value =>
          !voicePanel.outerHTML.includes(value) && !JSON.stringify(localStorage).includes(value) &&
          !JSON.stringify(sessionStorage).includes(value))""", [ref["id"], ref["revision"]])
        hub.practice_brief = {**old, "role":project["role"], "material":project["material"].replace("\n"," ")}
        consent.check()
        say("开始面试。", "你负责哪个环节？", q)
        assert ref_frames == [[ref]]
        next_turn = len(hub.turns)
        action.click()
        expect(get("State")).to_have_text("正在听")
        # The recording indicator is local. Wait for the new server turn to
        # receive its signed brief and PCM before measuring revocation.
        for _ in range(100):
            if len(hub.turns) > next_turn and hub.turns[next_turn]["samples"] > 0:
                break
            page.wait_for_timeout(25)
        assert len(hub.turns) == next_turn + 1
        assert ref_frames == [[ref], [ref]]
        assert hub.turns[-1].get("opt_in") == 1 and hub.turns[-1]["samples"] > 0
        assert hub.bindings[-1] == hub.bindings[-2]
        if auto:
            # The library's invalidation handler is able to mute immediately.
            assert page.evaluate("ForgeProjectVoice.cancelProject() && released() && !voicePanel.open")
            change("drop")
        else:
            # No frontend notification. The socket monitor must discover it.
            change("revoke")
        ended()
        cleared()
        assert not page.evaluate("ForgeProjectVoice.cancelProject()")
        assert not hub.turns[-1]["commit"] and not errors
        hub.practice_brief = old
        print("Chrome", width, "project preview, locked brief, document binding, revocation and cleanup passed", flush=True)

    projects()

    # Use the same panel to continue. Each explicit submission still needs
    # its own ticket. Even a former continuous panel must wait for a click.
    pending = {"round":2, "evidence":1, "finished":False, "focus":"risk", "advice":"continue"}
    first_turn, tickets = len(hub.turns), operations.count("ticket")
    open_practice(auto)
    if auto:
        action.click()
    say("开始面试。", "你负责什么？", {**pending, "round":1, "evidence":0}, auto)
    say("我负责识别误报。", "怎么验证？", pending, auto)
    expect(retry).to_be_visible()
    audio = synthetic_pcm(24000, 1.2)

    async def pause_answer(ws, _turn):
        _, prompt, reply = hub.script
        await ws.send_json({"type":"transcript", "text":prompt})
        await ws.send_json({"type":"answer", "text":reply})
        await ws.send_bytes(audio)
        await ws.send_json({"type":"done", "intent":"control", "text":reply, "practice":hub.progress})

    hub.on_commit = pause_answer
    try:
        say("我还没说完。", "请接着说。", {**pending, "continuing":True}, auto, playback=True)
    finally:
        hub.on_commit = None
    expect(get("Advice")).to_have_text("仍在第 2 题，继续作答会使用新一轮。")
    expect(continuation).to_contain_text("我接着说，……")
    expect(continuation).to_contain_text("只说「继续」不会合并")
    expect(continuation).to_be_in_viewport(ratio=1)
    expect(action).to_be_in_viewport(ratio=1)
    expect(retry).to_be_hidden()
    expect(training).to_be_hidden()
    tracks = page.evaluate("voiceTracks.length")
    shot("continuing")
    page.wait_for_timeout(400)
    assert page.evaluate("voiceTracks.length") == tracks and page.evaluate("released()")
    assert len(hub.turns) == first_turn + 3 and operations.count("ticket") == tickets + 3
    if not auto:
        # A cancelled attempt uses one ticket but provides no new question.
        async def cancel_attempt(ws, _turn):
            await ws.send_json({"type":"cancelled"})

        hub.on_commit = cancel_attempt
        try:
            action.click()
            expect(get("State")).to_have_text("正在听")
            expect(continuation).to_contain_text("我接着说，……")
            page.wait_for_timeout(320)
            action.click()
            expect(get("State")).to_have_text("等你继续")
            expect(action).to_have_text("继续作答")
            expect(get("Advice")).to_contain_text("仍在第 2 题")
            expect(continuation).to_contain_text("只说「继续」不会合并")
            expect(retry).to_be_hidden()
            assert page.evaluate("released()") and operations.count("ticket") == tickets + 4
        finally:
            hub.on_commit = None
    say("我接着说，按告警类型抽样核对。", "如何选样？", {**pending, "round":3})
    expect(get("Advice")).not_to_contain_text("仍在")
    expect(continuation).to_contain_text("我还没说完")
    expect(continuation).not_to_contain_text("我接着说")
    expect(retry).to_be_visible()
    say("我还没说完。", "请继续。", {**pending, "round":3, "continuing":True})
    expect(get("Advice")).to_contain_text("仍在第 3 题")
    expect(retry).to_be_hidden()
    if auto:
        expect(get("ReviewCue")).to_contain_text("仅剩一轮")
        shot("continuing-last")
        say("结束面试并复盘。", "建议补充抽样标准。", {
            **pending, "round":3, "finished":True, "focus":"summary",
            "review":{"scope":"session", "answered":2, "rounds":[1, 2]},
        })
        expect(get("Focus")).to_have_text("全部已答题反馈 · 依据第 1、2 题")
        expect(continuation).to_be_hidden()
        assert not continuation.text_content()
        get("Close").click()
    else:
        expect(get("ReviewCue")).not_to_contain_text("仅剩一轮")
        remote_revoke()
    cleared()
    assert len(hub.turns) == first_turn + 6 and operations.count("ticket") == tickets + 6
    assert len(set(hub.bindings[first_turn:])) == 1
    for i, turn in enumerate(hub.turns[first_turn:]):
        assert turn["opt_in"] == turn["commit"] == 1
        assert ("endpoint_ms" in turn) == (auto and i < 3)
        assert sequences[first_turn - start + i][:5] == ["start", "ready", "interview", "audio", "commit"]

    # A correction replaces the first answer, question 2 was skipped and
    # question 4 has not been answered. Only the final frame names the sources.
    questions = (
        ("开始面试。", "你负责什么？", 1, 0),
        ("我负责设备告警去重。", "怎么验证漏报？", 2, 0),
        ("我想重答上一题。更正，去重由同事负责，我只做了回退开关。跳过验证题。", "如何决定是否回退？", 3, 1),
        ("我会参考漏报风险。", "能举个例子吗？", 4, 1),
    )
    summary = {"round":4, "finished":True, "focus":"summary", "evidence":1, "advice":"verify"}
    for scope, rounds, title in (
        ("latest", [3], "最近一答反馈 · 仅依据第 3 题"),
        ("session", [1, 3], "全部已答题反馈 · 依据第 1、3 题"),
    ):
        first_turn = len(hub.turns)
        looping = auto and scope == "latest"
        open_practice(looping)
        if looping:
            action.click()
        for prompt, reply, number, clues in questions:
            if number == 3:
                # The previous reply had no heuristic clue. It still counts
                # as an answer, and opening the cue cannot consume a ticket.
                retry.click()
                expect(hint).to_be_in_viewport(ratio=1)
                assert len(hub.turns) == first_turn + 2
                shot("reanswer" if not looping else "reanswer-continuous")
            say(prompt, reply, {"round":number, "evidence":clues, "finished":False,
                                "focus":"risk", "advice":"continue"}, looping)
            expect(get("Focus")).to_have_text(f"第 {number} 题 · 风险与边界")
        if looping:
            say("请再说一遍。", "能再举个例子吗？", {**summary, "finished":False, "focus":"risk"}, True)
            expect(get("ReviewCue")).to_contain_text("最后一轮")
            expect(retry).to_be_hidden()
        review = {"scope":scope, "answered":2, "rounds":rounds}
        feedback = "你提到了漏报风险，可以补充触发回退的条件。"
        if scope == "session":
            feedback = "你负责回退开关，去重由同事负责。" + feedback
        say("结束面试并复盘。", feedback, {**summary, "review":review}, looping)
        expect(get("Focus")).to_have_text(title)
        expect(get("Evidence")).to_have_text("已回答 2 题 · 累计 1 轮有实践线索（仅供参考）")
        expect(get("Advice")).to_contain_text("验证方法")
        expect(get("Focus")).to_be_in_viewport(ratio=1)
        expect(get("Evidence")).to_be_in_viewport(ratio=1)
        expect(get("ReviewCue")).to_be_hidden()
        expect(action).to_be_hidden()
        assert page.evaluate("released()")
        assert len(hub.turns) == first_turn + (6 if looping else 5)
        assert len(set(hub.bindings[first_turn:])) == 1
        assert all(t["opt_in"] == t["commit"] == 1 for t in hub.turns[first_turn:])
        assert hub.bindings[first_turn] != hub.bindings[first_turn - 1]
        assert page.evaluate(
            "values=>[localStorage,sessionStorage].every(s=>values.every(v=>!JSON.stringify(s).includes(v)))",
            [marker, title, feedback, "已回答 2 题"],
        )
        expect(retry).to_be_hidden()
        expect(training).to_have_text("练习验证方法")
        expect(training).to_be_in_viewport(ratio=1)
        expect(get("PracticeNotice")).to_be_visible()
        shot(scope)
        training.evaluate("e=>e.click()")  # A script click cannot request training.
        assert page.evaluate("practiceOffers") == expected and panel.is_visible()
        if (scope == "latest") == auto:
            tickets, closes = operations.count("ticket"), operations.count("close")
            training.click()
            expected.append({"detail":{"topic":"evidence","skill":"verify"}, "closed":True, "released":True, "cleared":True})
            page.wait_for_function("practiceOffers.length === 1")
            assert operations.count("ticket") == tickets and operations.count("close") == closes + 1
            assert not hub.threads
        elif scope == "latest":
            remote_revoke()
        else:
            get("Revoke").click()
        cleared()

    # Even an immediate exit uses round=1. Neither protocol implies question 1 was answered.
    empty = {**summary, "round":1, "evidence":0}
    for legacy in (False, True):
        open_practice()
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
        expect(training).to_be_hidden()
        expect(retry).to_be_hidden()
        get("Close").click()
        cleared()

    def intercept_close(delay):
        page.evaluate("""delay => {
          delete window.acknowledgeClose;
          const original = window.fetch;
          window.fetch = async (url, options) => {
            const response = await original(url, options);
            if (url === "/api/chat/voice" && options?.body && JSON.parse(options.body).op === "close") {
              window.fetch = original;
              if (!delay) return Response.json({closed:false});
              await new Promise(resolve => window.acknowledgeClose = resolve);
            }
            return response;
          };
        }""", delay)

    # Hold the real close acknowledgement after the server has revoked the
    # panel. Neither dismissing the dialog nor a new login for the very same
    # account may allow a late callback to open the training UI.
    open_practice()
    say("开始面试。", "你负责什么？", {**empty, "finished":False, "focus":"scope"})
    say("我负责回退。结束面试并复盘。", "请补充回退条件。", {
        **empty, "review":{"scope":"latest", "answered":1, "rounds":[1]},
    })
    intercept_close(delay=True)
    closes = operations.count("close")
    training.click()
    page.wait_for_function("!!window.acknowledgeClose")
    expect(training).to_be_hidden()
    assert not get("Answer").text_content() and not get("Evidence").text_content()
    assert not hub.threads and page.evaluate("practiceOffers") == expected
    if auto:
        replacement = create_session(int(site.user["id"]))
        try:
            ctx.add_cookies([{"url":origin, "name":"forge_session", "value":replacement, "httpOnly":True}])
            page.evaluate("acknowledgeClose()")
            cleared()
        finally:
            ctx.add_cookies([{"url":origin, "name":"forge_session", "value":site.token, "httpOnly":True}])
            destroy_session(replacement)
    else:
        get("Close").click()
        page.evaluate("acknowledgeClose()")
        cleared()
    assert operations.count("close") == closes + 1

    if not auto:
        # A control can advance the asked number without an answer. Only
        # the later scoped review allows training, and close must confirm.
        async def skip(ws, _turn):
            await ws.send_json({"type":"transcript", "text":"跳过这道题。"})
            await ws.send_json({"type":"done", "intent":"control", "text":"怎么验证？", "practice":hub.progress})

        open_practice()
        say("开始面试。", "你负责什么？", {**empty, "finished":False, "focus":"scope"})
        hub.on_commit = skip
        try:
            say("跳过这道题。", "怎么验证？", {**empty, "round":2, "finished":False, "focus":"risk"})
        finally:
            hub.on_commit = None
        expect(retry).to_be_hidden()
        say("我抽样核对。结束面试并复盘。", "请补充抽样条件。", {
            **empty, "round":2, "review":{"scope":"latest", "answered":1, "rounds":[2]},
        })
        intercept_close(delay=False)
        training.click()
        expect(get("State")).to_have_text("未打开练习")
        expect(training).to_be_hidden()
        get("Close").click()
        cleared()

        # A completed manual question has neither a live socket nor a microphone.
        open_practice()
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
      window.beforeDelay = get;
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
    if not auto:
        # A login change announced by a different tab cancels a pending
        # handoff even after close has already succeeded on the server.
        # Returning a function from evaluate's expression invokes it in
        # Playwright. Restore without creating an extra synthetic track.
        page.evaluate("() => { navigator.mediaDevices.getUserMedia = beforeDelay; }")
        assert page.evaluate("released()")
        open_practice()
        say("开始面试。", "你负责什么？", {**empty, "finished":False, "focus":"scope"})
        say("我负责回退。结束面试并复盘。", "请补充回退条件。", {
            **empty, "review":{"scope":"session", "answered":1, "rounds":[1]},
        })
        intercept_close(delay=True)
        training.click()
        page.wait_for_function("!!window.acknowledgeClose")
        other = create_user("PracticePeer", "password-2")
        token = create_session(int(other["id"]))
        try:
            ctx.add_cookies([{"url":origin, "name":"forge_session", "value":token, "httpOnly":True}])
            page.evaluate("""() => {
              dispatchEvent(new StorageEvent("storage", {key:"forge.auth.snapshot.v1",
                newValue:JSON.stringify({user:{username:"PracticePeer"}})}));
              acknowledgeClose();
            }""")
            cleared()
            assert not errors
        finally:
            destroy_session(token)
    print(
        "Chrome",
        width,
        "opt-in, continuation/manual resume, reanswer/cancel, review scopes, training handoff/race, withdrawal and cleanup passed",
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
            run(browser, origin, site, hub, width, stimulus())


if __name__ == "__main__":
    main()
