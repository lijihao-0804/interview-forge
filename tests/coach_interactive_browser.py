"""python -m tests.coach_interactive_browser. Local Chrome + IF TestClient, isolated DB and fake Coach."""
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from tests.test_coach_turns import CoachTurnTests

ORIGIN = "https://if-coach.invalid"
COMBINED = "--blocks" in sys.argv
MOTION = "--motion" in sys.argv
QUESTIONS = "--questions" in sys.argv
AUDIT = "--audit" in sys.argv
TAKEOVER = "--takeover" in sys.argv
REPLAY = "--replay" in sys.argv
LAYOUT = "--layout" in sys.argv
DELIVERY = "--delivery" in sys.argv
SHOTS = Path("output/playwright") / ("coach-dynamic-p4" if QUESTIONS else "coach-dynamic-p3" if MOTION else "coach-dynamic-p2" if COMBINED else "coach-dynamic-p1")
if REPLAY:
    SHOTS = Path("output/playwright/coach-replay")
elif DELIVERY:
    SHOTS = Path("output/playwright/coach-voice/v3")
elif LAYOUT:
    SHOTS = Path("output/playwright/chat-layout")
elif AUDIT or TAKEOVER:
    SHOTS = Path("output/playwright/coach-dynamic-audit")


def verify(browser, width):
    site = CoachTurnTests()
    site.setUp()
    # Playwright's SW blocking shim itself reads navigator.serviceWorker inside
    # opaque frames. Use a fresh context with no SW registrations or SW scripts.
    context = browser.new_context(viewport={"width":width, "height":840 if REPLAY else 850},
                                  has_touch=REPLAY and width == 390)
    page = context.new_page()
    page.set_default_timeout(5500)
    errors, posts, frames = [], [], []
    page.on("pageerror", lambda exc: errors.append((str(exc)[:160],(exc.stack or "")[:160])))

    def intercept(route):
        request = route.request
        parts = urlsplit(request.url)
        if parts.netloc != "if-coach.invalid" or parts.path.endswith("service-worker.js"):
            errors.append("unexpected origin")
            return route.abort()
        player = "coach=1" in parts.query
        if request.method == "POST" and parts.path.endswith("/stream"):
            posts.append(request.post_data_json)
        headers = {k:v for k,v in request.all_headers().items()
                   if k in {"accept","content-type","sec-fetch-dest"}}
        response = site.client.request(request.method, parts.path + "?" + parts.query,
                                       headers=headers, content=request.post_data_buffer)
        if player:
            frames.append(parts.path)
            assert "sandbox allow-scripts" in response.headers["content-security-policy"]
            assert b"ai-launcher.js" not in response.content
        if response.status_code >= 400:
            errors.append((response.status_code,parts.path))
        return route.fulfill(status=response.status_code, body=response.content,
                             headers={k:v for k,v in response.headers.items()
                                      if k not in {"content-encoding","content-length","set-cookie","transfer-encoding"}})

    context.route("**/*", intercept)
    editor = page.locator("#messageInput")
    ready = page.locator("#send:enabled")
    def ask(text, block=None):
        count = len(posts)
        parts = block if isinstance(block,list) else [block]
        site.hub.complete_fields = {"interactive_view":{"v":1,"blocks":parts}} if block else {}
        editor.fill(text)
        editor.press("Enter")
        page.locator(".message.assistant").nth(count).locator(".bubble").get_by_text("考虑访问顺序。").wait_for()
        ready.wait_for()
        assert len(posts) == count + 1 and "presentation" not in posts[-1]
        return posts[-1]

    def shot(name):
        page.screenshot(path=SHOTS / f"{name}-{width}.png")

    try:
        page.goto(ORIGIN+"/pages/ai-assistant.html")
        ready.wait_for()
        assert not page.locator("#studyAuto,#studyHint,#studyReview,#studyCode,#teachingOpen").count()
        if REPLAY:
            from tests.coach_player_fixture import check
            check(page, site, shot, width, posts)
            assert not errors, errors
            return
        if DELIVERY:
            from tests.coach_delivery_fixture import check
            check(page, site, shot, width, posts)
            assert not errors, errors
            return
        if LAYOUT:
            from tests.coach_layout_fixture import check
            check(page, site, shot, width, posts)
            assert not errors, errors
            return
        if TAKEOVER:
            from tests.coach_takeover_fixture import check
            check(page, site, shot, width, posts)
            assert not errors, errors
            return
        if AUDIT:
            from tests.coach_audit_fixture import check
            check(page, site, ask, shot, width, posts)
            assert not errors, errors
            return
        if QUESTIONS:
            from tests.coach_question_fixture import check
            check(page,site,ask,shot,width,frames,posts)
            assert not errors, errors
            return
        if MOTION:
            from tests.coach_motion_fixture import check
            check(page,site,ask,shot,width,frames)
            assert not errors, errors
            return
        if COMBINED:
            from tests.coach_components_fixture import check
            check(page,site,ask,shot,width,frames)
            assert not errors, errors
            return
        shot("home")
        editor.fill("打开代码编辑器")
        editor.press("Enter")
        page.locator("#labUse").wait_for()
        page.locator("#labClose").click()
        assert not posts
        ask("请演示第460题 LFU 缓存，并解释原理", {"type":"animation","problem_id":460})
        assert site.hub.sent[-1]["presentation"] == "interactive-v1"
        launch = page.locator(".teach-launch").filter(has_text="#460")
        launch.wait_for()
        assert not frames
        launch.click()
        iframe = page.locator("iframe.teach-animation")
        assert iframe.get_attribute("sandbox") == "allow-scripts"
        inner = page.frame_locator(".teach-animation")
        seek = inner.locator(".dk-seek")
        seek.wait_for()
        seek.press("End")
        assert int(seek.input_value()) > 2
        assert "LFU" in inner.locator("body").inner_text()
        assert iframe.evaluate("n=>n.contentDocument===null")
        seek.scroll_into_view_if_needed()
        page.wait_for_function("document.fonts.status === 'loaded'")
        page.evaluate("()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))")
        print(width, "player layout", iframe.bounding_box(), "slider", seek.bounding_box())
        shot("lfu")
        launch.click()
        assert iframe.count() == 0
        ask("用有序数组 [-6,0,3,7] 二分查找 3", {"type":"example","kind":"binary_search",
                                             "input":[-6,0,3,7],"target":3})
        panel = page.locator(".teach[data-kind=binary_search]")
        panel.wait_for()
        assert "[-6, 0, 3, 7]" in panel.inner_text()
        panel.focus()
        page.keyboard.press("End")
        assert "返回 2" in panel.inner_text()
        shot("binary-custom")
        page.reload()
        panel.wait_for()
        ready.wait_for()
        assert "[-6, 0, 3, 7]" in panel.inner_text()
        assert launch.count() == 1 and not iframe.count()
        assert site.counts() == (4,2,2)
        ask("演示第186题的动画，并解释原理", {"type":"animation","problem_id":186})
        extra = page.locator(".teach-launch").filter(has_text="#186")
        extra.click()
        extra_seek = page.frame_locator(".teach-animation").locator(".dk-seek")
        extra_seek.press("End")
        assert int(extra_seek.input_value()) > 1
        extra.click()
        ask("播放第283题的原题动画，并解释原理", {"type":"animation","problem_id":283})
        legacy = page.locator(".teach-launch").filter(has_text="#283")
        legacy.click()
        timeline = page.frame_locator(".teach-animation").locator(".legacy-progress input:visible").first
        timeline.press("End")
        assert int(timeline.input_value()) > 0
        legacy.click()
        assert ask("请复盘这道错题的思路")["study_mode"] == "review"
        assert ask("给我一点提示")["study_mode"] == "hint"
        assert "study_mode" not in ask("只用文字讲讲原理", {"type":"animation","problem_id":146})
        assert "presentation" not in site.hub.sent[-1] and launch.count() == 1
        assert page.locator(".teach-launch").filter(has_text="#146").count() == 0
        assert ask("本题提示")["study_mode"] == "hint"
        assert all(not {"learning_context","practice_snapshot"}.intersection(t) for t in site.hub.sent)
        assert not errors, errors
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(width, "real IF routes, LFU slider, custom trace, history, natural language and isolation passed")
    except BaseException:
        shot("debug")
        print(width, "errors", errors, "requests",len(posts),"frames",len(frames),
              "status",page.locator("#error").all_text_contents())
        raise
    finally:
        context.close()
        site.doCleanups()


if __name__ == "__main__":
    SHOTS.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", headless=True)
        try:
            for size in (390, 1280):
                verify(chrome,size)
        finally:
            chrome.close()
