"""Chrome checks for the real site stream and the original public player."""
import os
from contextlib import closing
from unittest.mock import patch

from playwright.sync_api import expect

from interview_forge.services.auth import connect_auth
from tests.test_coach_takeover import FIRST, NEXT, pin_legacy


def check(page, site, shot, width, posts):
    def session():
        return site.client.post("/api/chat/sessions",json={}).json()["id"]

    with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
        old = session()
    with closing(connect_auth()) as auth:
        uid = auth.execute("SELECT user_id FROM coach_conversations WHERE session_id=?",(site.sid,)).fetchone()[0]
    pin_legacy(uid,site.sid)
    key = "forge-ai:" + site.client.get("/api/me").json()["username"] + ":selected"
    for mode,sid in (("new",session()),("legacy",old),("pinned",site.sid),("drawer",session())):
        page.evaluate("([k,v])=>sessionStorage.setItem(k,v)", [key,sid])
        if mode == "drawer":
            drawer_url = "https://if-coach.invalid/synthetic-drawer.html"
            page.route(drawer_url, lambda route: route.fulfill(content_type="text/html; charset=utf-8", body="""<!doctype html><html><body>
              <link rel="stylesheet" href="/assets/ai-launcher.css">
              <button id="mobile-entry" onclick="window.dispatchEvent(new Event('interviewforge:open-ai'))">AI</button>
              <script>
                window.InterviewForgeAI={getPageContext:()=>({path:"/books/lru.html",title:"LRU",problem_id:146,page_type:"problem"})};
                window.InterviewForgeAuth={ready:true,requireUser:()=>Promise.resolve(true)};
              </script>
              <script src="/assets/ai-launcher.js"></script></body></html>"""))
            page.goto(drawer_url)
            page.locator("#mobile-entry" if width < 641 else "#if-ai-launcher").click()
            ui = page.frame_locator('iframe[title="AI 助手对话"]')
        else:
            page.reload()
            ui = page
        ui.locator("#send:enabled").wait_for()
        for prompt, label in (
            ("项目复盘和事故复盘有什么区别？", ""),
            ("代码审查和单元测试有什么区别？", ""),
            ("什么是故障复盘？", ""),
            ("请讲讲代码走查的流程。", ""),
            ("团队为何需要代码审查？", ""),
            ("请帮我复盘这道错题", "本轮复盘"),
            ("分析我的代码为什么超时", "代码走查"),
            ("请给我一点提示，最好用图解。", "本轮提示"),
            ("不要复盘，只讲原理。", ""),
            ("画一个步骤序列，最后一步叫复盘。", ""),
        ):
            ui.locator("#messageInput").fill(prompt)
            expect(ui.locator("#composeIntent")).to_have_text(label)
        for i, text in enumerate((FIRST,NEXT)):
            ui.locator("#send:enabled").wait_for()
            editor = ui.locator("#messageInput")
            editor.fill(text)
            with page.expect_request(lambda r:r.url.endswith("/"+sid+"/stream")):
                editor.press("Enter")
            card = ui.locator(".message.assistant").nth(i).locator(".coach-player")
            launch = card.locator(".teach-launch")
            launch.wait_for()
            assert "#1 " in launch.inner_text() and launch.get_attribute("aria-expanded")=="true"
            expect(card).to_have_attribute("aria-busy", "false")
            expect(card.locator("iframe")).to_be_visible()
            assert card.locator("iframe").get_attribute("sandbox")=="allow-scripts"
            child = card.frame_locator("iframe")
            seek = child.locator(".legacy-progress input:visible,.dk-seek:visible").first
            seek.wait_for()
            n = int(seek.input_value())
            child.get_by_role("button",name="下一步").first.click()
            assert int(seek.input_value())==n+1
            if mode == "drawer":
                assert posts[-1]["page_context"]["problem_id"]==146
            if i == 1:
                seek.scroll_into_view_if_needed()
                shot(mode + "-two-sum")
                card.locator(".coach-ask").click()
                assert editor.input_value().startswith("第1题（两数之和）")
                assert ui.locator("#coachQuestion").is_hidden()
        if mode != "drawer":
            page.reload()
            page.locator(".coach-player").nth(1).locator("iframe").wait_for()
            assert page.locator(".teach-launch").filter(has_text="#1 ").count()==2
        assert not site.hub.sent
    assert len(posts)==8 and site.counts()==(16,0,8)
    # The drawer still points at 146. A term in an unrelated question
    # cannot select a task or supply the background problem as evidence.
    for index, prompt in enumerate(("分析一下代码走查的作用", "项目复盘一般有哪些步骤？")):
        editor.fill(prompt)
        editor.press("Enter")
        ui.locator(".message.assistant").nth(2+index).get_by_text("考虑访问顺序。").wait_for()
        ui.locator("#send:enabled").wait_for()
        assert posts[-1]["page_context"]["problem_id"] == 146
        assert "study_mode" not in posts[-1] and site.hub.sent[-1]["input_text"] == prompt
        assert {"study_mode","page_context","learning_context","practice_snapshot"}.isdisjoint(site.hub.sent[-1])
    page.goto("https://if-coach.invalid/pages/ai-assistant.html")
    page.locator("#send:enabled").wait_for()
    editor = page.locator("#messageInput")
    editor.fill("演示一下三数之和怎么做的")
    editor.press("Enter")
    cards = page.locator(".coach-player")
    cards.nth(2).locator(".coach-ask").wait_for()
    editor.fill("为什么？")
    for i in (0,2,2):
        cards.nth(i).locator(".coach-ask").click()
    assert editor.input_value()=="第15题（三数之和）：为什么？"
    editor.press("Enter")
    page.locator(".message.assistant").last.get_by_text("考虑访问顺序。").wait_for()
    assert posts[-1]["message"] == site.hub.sent[-1]["input_text"] == "第15题（三数之和）：为什么？"
    assert len(site.hub.sent)==3 and "view_event" not in site.hub.sent[-1]
    print(width,"fresh, pre-Coach, pinned legacy, real launcher with foreign page, history, first click, free")
