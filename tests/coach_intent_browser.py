"""Local synthetic IF check. Compare both routes up to the same unapproved form.

Run python -m tests.coach_intent_browser. No model or microphone is needed.
"""
import json
import os
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect

from tests.coach_materials_browser import main


def workflow(page, out, width, info, stream, voices, shot):
    assert info is None
    page.set_default_timeout(20000)
    page.click("#materialsClose")
    launch = page.locator("#interviewOpen")
    expect(launch).to_be_visible()
    requests, sockets = [], []
    page.on("websocket", lambda ws: sockets.append(True))
    page.on("request", lambda r: requests.append(urlsplit(r.url).path) if r.method == "POST" else None)
    page.evaluate("""() => {
        window.micRequests = 0;
        navigator.mediaDevices.getUserMedia = () => {
            window.micRequests++;
            return Promise.reject(new Error("unexpected microphone request"));
        };
    }""")
    composer = page.locator("#messageInput")
    dialog = page.locator("#voicePanel")
    role = page.locator("#voiceRole")
    style = page.locator("#voiceStyle")
    consent = page.locator("#voicePracticeConsent")
    start = page.locator("#voiceAction")
    manual, spoken = [], []

    def capture(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.screenshot(path=out / f"{name}-{width}.png")

    def prepared(post, direction):
        expect(page.locator("#voiceSetup")).to_be_visible()
        expect(role).to_have_value(post)
        expect(style).to_have_value(direction)
        expect(page.locator("#voiceMaterial")).to_have_value("")
        expect(consent).not_to_be_checked()
        expect(start).to_be_disabled()
        assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth+1")

    def close():
        page.click("#voiceClose")
        expect(dialog).not_to_be_visible()
        expect(role).to_have_value("")
        expect(consent).not_to_be_checked()

    capture("home")
    page.click("#voiceOpen")
    manual.append("open")
    page.check("#voiceInterview")
    manual.append("enable")
    role.fill("Java 后端")
    manual.append("role")
    style.select_option("fundamentals")
    manual.append("direction")
    prepared("Java 后端", "fundamentals")
    close()
    launch.click()
    prepared("", "mixed")
    close()
    phrase = "帮我模拟一场 Java 后端的语音面试，重点练八股"
    composer.fill(phrase)
    spoken.append("compose")
    expect(page.locator("#composeIntent")).to_contain_text("确认后开麦")
    capture("preview")
    composer.press("Enter")
    spoken.append("submit")
    prepared("Java 后端", "fundamentals")
    expect(composer).to_have_value("")
    capture("review")
    consent.evaluate("el => el.closest('label').click()")
    expect(consent).not_to_be_checked()
    expect(start).to_be_disabled()
    consent.check()
    expect(start).to_be_enabled()
    start.evaluate("el => el.click()")
    expect(dialog).to_have_attribute("data-phase", "consent")
    role.fill("数据开发")
    expect(consent).not_to_be_checked()
    expect(start).to_be_disabled()
    close()

    for command, tab in (("打开我的资料空间", "library"), ("用简历做一次项目面试", "pdf")):
        composer.fill(command)
        page.click("#send")
        expect(page.locator(f"#materialsNav [data-tab={tab}]")).to_have_attribute("aria-pressed", "true")
        page.click("#materialsClose")
    composer.fill("帮我把第146题安排在明天复习")
    composer.press("Enter")
    page.click("#coachDraftGuide button:first-of-type")
    expect(composer).to_have_value("把第146题加入明日学习计划")
    composer.fill("")

    # Local consumer for the same enum-only handoff that the WS exercise
    # checks after revoke. A fabricated field must never become exercise text.
    for skill, title in (("verify", "验证方法"), ("boundary", "结论边界"),
                         ("tradeoff", "方案取舍"), ("unsupported", "项目贡献与证据")):
        page.evaluate("""skill => window.dispatchEvent(new CustomEvent(
            'forge:practice-review', {detail:{topic:'evidence', skill, material:'omit-me'}}))""", skill)
        expect(page.locator("#retrainTitle")).to_have_text(title)
        expect(page.locator("#retrainBody")).not_to_contain_text("omit-me")
        options = page.locator("#retrainBody .rt-item")
        expect(options).to_have_count(3)
        options.nth(1).click()
        expect(page.locator("#retrainBody .rt-tip")).to_be_visible()
        if skill == "boundary":
            capture("drill")
        page.click("#retrainClose")
    # Even a directly typed numbered paste requires source signing support.
    with patch.dict(os.environ, IF_VOICE_SOURCE_KEY=""):
        launch.click()
        prepared("", "mixed")
        role.fill("后端开发")
        style.select_option("project")
        page.fill("#voiceMaterial", "【S1】待确认：只使用合成数据。")
        consent.check()
        expect(page.locator("#voiceWarning")).to_contain_text("资料面试暂不可用")
        expect(start).to_be_disabled()
        close()
    composer.fill("请开始一次前端开发的模拟面试，项目深挖")
    page.click("#send")
    prepared("前端开发", "project")
    page.evaluate("""() => window.dispatchEvent(new StorageEvent("storage",
                     {key:"forge.auth.snapshot.v1", newValue:null}))""")
    expect(dialog).not_to_be_visible()
    expect(role).to_have_value("")
    expect(page.locator("#voiceMaterial")).to_have_value("")
    assert not page.evaluate("""() => [sessionStorage,localStorage].some(s =>
        Object.values(s).some(v => v.includes("Java 后端") || v.includes("前端开发")))""")
    assert not any((stream, voices, sockets, page.evaluate("window.micRequests")))
    assert not any(p.endswith(("/stream", "/voice", "/proposals", "/execute")) for p in requests)
    report = {
        "width": width,
        "unit": "one click, check, field fill, selection or Enter until editable review",
        "manual": manual, "composer": spoken, "blank_practice_clicks": 1,
        "privacy": "role cleared, opt-in invalidated on edit and account change",
        "pre_consent_streams": len(stream), "sockets": len(sockets),
        "mic_requests": page.evaluate("window.micRequests"),
        "materials_tabs": ["pdf", "library"], "plan": "draft only",
        "review_variants": 3, "unknown_skill_fallback": True, "missing_key_blocked": True,
    }
    with (out / f"intent-{width}.json").open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
    print(report, flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("This exercise uses only the local synthetic fixture")
    with patch.dict(os.environ, IF_VOICE_ENABLED="1"):
        main(workflow, stage=8)
