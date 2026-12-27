"""Observe end states in real Chrome using the site's mock-only planning fixture.

The same goals and assertions are used for the original preview route and the
optional shortcut. A proposal, setup, a local result and a sent message are
distinct outcomes. No external account, API key or microphone is needed.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from interview_forge.services.auth import (
    connect_auth,
    create_session,
    create_user,
    destroy_session,
)
from tests.coach_plan_browser import exercise


class Journey:
    def __init__(self, directory, width, preview, late):
        self.width = width
        self.preview = preview
        self.directory = directory
        self.late = late
        self.rows = []
        self.cases = (
            [
                (
                    "今天练搜索工程师的综合面试，把岗位先填好",
                    "interview",
                    "搜索工程师",
                    "mixed",
                    None,
                ),
                ("打开普通语音设置，我想口头提问", "voice", None, None, None),
                ("找个能自己操作的实验让我试一试", "practice", None, None, None),
                ("我想回头再做刚才那一问", "review", None, None, None),
                (
                    "帮我设置移动开发的知识面试",
                    "interview",
                    "移动开发",
                    "fundamentals",
                    None,
                ),
            ]
            if not late
            else [
                ("复盘刚才的答案", "review", None, None, None),
                ("去选一份简历作为材料", "materials", None, None, "pdf"),
                ("我其实只想知道什么叫事务", "chat", None, None, None),
                ("有点拿不定主意要练什么", "clarify", None, None, None),
                ("帮我打开语音练习", "voice", None, None, None),
            ]
        )
        self.expected_posts = ["intent"] * 5
        self.expected_states = ["received"] * 5
        if late and width == 390:
            self.expected_states[-1] = "discarded"
        if not late:
            self.expected_posts.insert(3, "stream")

    def run(self, page, shot, hub, posts, sockets, waiting, release, site):
        def loc(name):
            return page.locator("#" + name)

        page.evaluate("""() => {
          window.taskClicks = 0;
          document.addEventListener("click",e=>{
            if (e.isTrusted && e.target.closest("button")) window.taskClicks++;
          },true);
        }""")

        def count():
            return page.evaluate("window.taskClicks")

        def no_permission():
            assert not sockets and not page.evaluate("window.micRequests")
            assert not hub.sent or (len(hub.sent) == 1 and not self.late)

        for i, (text, action, role, style, source) in enumerate(self.cases):
            if i == 3 and not self.late:
                loc("messageInput").fill("请讲一下缓存淘汰的访问顺序")
                loc("send").click()
                expect(
                    page.locator("#messages .message.assistant .bubble").last
                ).to_contain_text("访问顺序")
                expect(loc("send")).to_be_enabled()
                assert len(hub.sent) == 1
            if i == 4 and not self.late:
                # Simulate loss of service after the launcher was advertised.
                page.route(
                    "**/api/chat/voice",
                    lambda r: r.fulfill(
                        status=200, json={"available": False, "active": False}
                    ),
                )
            # A previous training draft remains protected until explicitly discarded.
            loc("messageInput").fill("")
            loc("messageInput").fill(text)
            start = count()
            loc("planOpen").click()
            expect(loc("planQuota")).to_contain_text(f"还可用 {5 - i} 次")
            expect(loc("planGoal")).to_have_value(text)
            trigger = loc("planConfirm" if self.preview else "planQuick")
            expect(trigger).to_be_enabled()
            assert posts.count("intent") == i
            if i == 0:
                shot("consent")
            t = monotonic()
            trigger.click()
            row = {"index": i + 1, "action": action, "width": self.width}
            self.rows.append(row)

            def observe(state, row=row, start=start, t=t):
                row.update(
                    state=state,
                    clicks=count() - start,
                    visible_ms=round((monotonic() - t) * 1000),
                )
                no_permission()

            if i == 4 and self.late:
                for _ in range(100):
                    if waiting.is_set():
                        break
                    page.wait_for_timeout(50)
                assert waiting.is_set()
                expect(trigger).to_be_disabled()
                trigger.evaluate("button=>button.click()")
                if self.width == 1280:
                    loc("planClose").click()
                    expect(loc("messageInput")).to_have_value(text)
                    observe("canceled")
                else:
                    # A real second ordinary login replaces the cookie before the
                    # held response settles. Neither account may replay the result.
                    here = urlsplit(page.url)
                    assert here.hostname == "127.0.0.1"
                    origin = f"{here.scheme}://{here.netloc}"
                    sid = page.locator(".session-item.active").get_attribute(
                        "data-session"
                    )
                    other = create_user("PlanPeer", "only-this-temporary-db")
                    peer = create_session(int(other["id"]))
                    try:
                        page.context.add_cookies(
                            [
                                {
                                    "url": origin,
                                    "name": "forge_session",
                                    "value": peer,
                                    "httpOnly": True,
                                }
                            ]
                        )
                        destroy_session(site.token)
                        for path in ("intent", "messages"):
                            assert (
                                page.context.request.get(
                                    f"{origin}/api/chat/sessions/{sid}/{path}",
                                    max_redirects=0,
                                ).status
                                == 404
                            )
                        row["peer_denials"] = 2
                    finally:
                        destroy_session(peer)
                    page.evaluate("""() => window.dispatchEvent(new StorageEvent("storage",
                        {key:"forge.auth.snapshot.v1",newValue:null}))""")
                    expect(loc("messageInput")).to_have_value("")
                    observe("account_reset")
                release.set()
                expect(loc("planPanel")).not_to_be_visible()
                expect(loc("planGoal")).to_have_value("")
                for _ in range(100):
                    with closing(connect_auth()) as db:
                        if not db.execute(
                            "SELECT count(*) FROM coach_intent_attempts WHERE status='reserved'"
                        ).fetchone()[0]:
                            break
                    page.wait_for_timeout(50)
                expect(loc("voicePanel")).not_to_be_visible()
                expect(loc("planPanel")).not_to_be_visible()
                continue
            if self.late or self.preview:
                expect(loc("planPreview")).to_be_visible()
                expect(loc("planAction")).to_have_value(action)
                if self.late and action in ("review", "clarify"):
                    expect(loc("planApply")).to_be_disabled()
                    observe("needs_history" if action == "review" else "unresolved")
                    if action == "clarify":
                        loc("planAction").select_option("practice")
                        loc("planApply").click()
                        expect(loc("retrainTitle")).to_have_text("动手实验与重练")
                        row["manual_resolution"] = "practice_visible"
                        loc("retrainClose").click()
                    else:
                        loc("planClose").click()
                    continue
                if action == "chat":
                    assert posts == ["intent"] * (i + 1)
                loc("planApply").click()
            if i == 4:
                expect(loc("voicePanel")).to_have_attribute("data-phase", "dismiss")
                expect(loc("voiceState")).to_contain_text("不可用")
                observe("unavailable")
                loc("voiceClose").click()
                row["draft_preserved"] = loc("messageInput").input_value() == text
                if not self.preview:
                    assert row["draft_preserved"]
            elif action in ("voice", "interview"):
                expect(loc("voicePanel")).to_have_attribute("data-phase", "consent")
                expect(loc("voiceIntro")).to_be_visible()
                if role:
                    expect(loc("voiceSetup")).to_be_visible()
                    expect(loc("voiceRole")).to_have_value(role)
                    expect(loc("voiceStyle")).to_have_value(style)
                    expect(loc("voicePracticeConsent")).not_to_be_checked()
                    expect(loc("voiceAction")).to_be_disabled()
                    expect(loc("voiceMaterial")).to_have_value("")
                    observe("interview_setup_only")
                    loc("voiceRole").fill("视觉开发")
                    loc("voiceStyle").select_option("fundamentals")
                    expect(loc("voiceRole")).to_have_value("视觉开发")
                    expect(loc("voicePracticeConsent")).not_to_be_checked()
                    row["corrected"] = True
                    shot("editable")
                else:
                    expect(loc("voiceInterview")).not_to_be_checked()
                    expect(loc("voiceAction")).to_be_enabled()
                    observe("voice_setup_only")
                loc("voiceClose").click()
                if not self.preview:
                    expect(loc("messageInput")).to_have_value(text)
            elif action == "materials":
                expect(
                    page.locator(
                        '#materialsPanel [data-tab="pdf"][aria-pressed="true"]'
                    )
                ).to_be_visible()
                observe("manual_source_tab")
                loc("materialsClose").click()
            elif action == "chat":
                expect(loc("planPanel")).not_to_be_visible()
                expect(loc("messageInput")).to_have_value(text)
                observe("draft_only")
            elif action == "practice":
                expect(loc("retrainTitle")).to_have_text("动手实验与重练")
                pool = page.locator("#retrainBody .rt-item").first
                expect(pool).to_be_visible()
                observe("practice_picker")
                pool.click()
                page.locator('[data-lab="predict"]').first.click()
                nxt = page.locator('[data-lab="next"]')
                for _ in range(20):
                    if not nxt.is_enabled():
                        break
                    nxt.click()
                expect(page.locator('[data-lab="result"]')).to_be_visible()
                row.update(local_result=True, to_result=count() - start)
                shot("result")
                loc("retrainClose").click()
            elif action == "review":
                answer = page.locator("#retrainBody textarea")
                expect(answer).to_be_visible()
                observe("review_editor")
                answer.fill("核对每次访问后顺序是否发生变化。")
                page.get_by_role("button", name="请教练看重答").click()
                expect(loc("retrainPanel")).not_to_be_visible()
                assert (
                    "核对每次访问" in loc("messageInput").input_value()
                    and len(hub.sent) == 1
                )
                row.update(reanswer_draft=True, to_draft=count() - start)
                if not self.preview:
                    loc("planOpen").click()
                    expect(loc("planGoal")).to_have_value("")
                    expect(loc("planQuick")).not_to_be_visible()
                    expect(loc("planConfirm")).to_be_disabled()
                    loc("planClose").click()
                    row["reanswer_excluded"] = True
            expect(loc("planPanel")).not_to_be_visible()
        no_permission()
        assert [r["clicks"] for r in self.rows[:4]] == (
            [3 if self.preview else 2] * 4 if not self.late else [2, 3, 3, 2]
        )
        (self.directory / f"outcomes-{self.width}.json").write_text(
            json.dumps(self.rows, indent=2), encoding="utf8"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    dest = Path("output/close30")
    dest.mkdir(parents=True, exist_ok=True)
    root = Path(
        tempfile.mkdtemp(dir=dest, prefix="preview-" if args.preview else "quick-")
    )
    print(root, flush=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=[
                "--no-proxy-server",
                "--disable-background-networking",
                "--mute-audio",
                "--use-fake-device-for-media-stream",
            ],
        )
        try:
            for late in (False, True):
                folder = root / ("guarded" if late else "destinations")
                folder.mkdir()
                for width in (1280, 390):
                    journey = Journey(folder, width, args.preview, late)
                    exercise(chrome, folder, width, not late, journey)
                    print(width, [r["state"] for r in journey.rows], flush=True)
        finally:
            chrome.close()


if __name__ == "__main__":
    main()
