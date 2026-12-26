"""Synthetic GitHub + Chrome. Local by default; an explicit joint mode permits one synthetic interview."""
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from interview_forge.ai.chat import repository_choice
from interview_forge.services import github_app
from tests import test_github_app as base
from tests.coach_materials_browser import main
from tests.test_github_connections import persistent_fixture

FACT = "同一张预约单退订两次，接口都返回受理成功。等两个退订任务执行完，再查场次的剩余名额，断言余量从四个变为五个。"
LABEL = "【S1】待确认：测试："
SAMPLE = b"""def test_cancel_booking_twice(booking, inventory):
    assert inventory.remaining('morning') == 4
    jobs = [booking.cancel('r7'), booking.cancel('r7')]
    assert all(job.accepted for job in jobs)
    for job in jobs:
        job.wait_until_finished()
    assert inventory.remaining('morning') == 5
"""


def workflow(page, out, width, info, stream, voices, shot):
    with ExitStack() as stack:
        fx = base.GithubAppTests()
        fx.setUp()
        stack.callback(fx.doCleanups)
        stack.enter_context(persistent_fixture(fx))
        fx.repo.update(pushed_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        fx.routes[base.REPOS]["repositories"].append(
            {"id": 67, "full_name": "Synthetic/Archive", "language": "Java", "size": 8,
             "pushed_at": "2018-04-09T10:35:12Z"}
        )
        fx.routes[base.REPOS]["total_count"] = 2
        fx.add("tests/test_booking.py", SAMPLE)
        if not info:
            fx.add("tests/test_blocked.py", b"assert 1\n" + b"\n" * 92 + b"password = 'synthetic_only'\n")

        async def fake(login, body, guard):
            guard()
            assert len(body["candidates"]) == 2
            assert body["tie_break"] == "latest_push"
            assert sorted(row["push_rank"] for row in body["candidates"]) == [1, 2]
            code = next(c["code"] for c in body["candidates"] if c["language"] == "python")
            assert next(c for c in body["candidates"] if c["code"] == code)["push_rank"] == 1
            reason = "latest_push" if width == 390 else "evidence"
            return {"decision": "recommend", "candidate": code, "reason": reason}

        if not info:
            stack.enter_context(patch.object(repository_choice, "_choose", fake))
        modal = page.locator("#materialsPanel")
        source = modal.locator("#materialsSource")
        repo = modal.locator("[data-tab=repo]")
        repo.click()
        def get(title):
            return modal.get_by_text(title, exact=True)

        consent = source.get_by_role("checkbox", name="同意本站只读访问", exact=False)
        remember = source.get_by_role("checkbox", name="保持关联", exact=False)
        expect(consent).not_to_be_checked()
        expect(remember).not_to_be_checked()
        expect(source.get_by_role("checkbox", name="All repositories", exact=False)).not_to_be_checked()
        remember.check()
        expect(get("连接 GitHub App")).to_be_disabled()
        consent.check()
        shot("connection")
        get("连接 GitHub App").click()
        link = source.locator("a[href^='https://github.com/login/oauth/authorize']")
        state = parse_qs(urlsplit(link.get_attribute("href")).query)["state"][0]
        home = page.url.split("/pages/")[0]
        assert home.startswith("http://127.0.0.1:")
        page.goto(home + "/api/chat/github/callback?state=" + state + "&code=" + base.CODE)
        expect(source).to_contain_text("已保持关联")
        # Model a process cache expiry, then read with the still logged-in browser.
        # Advance only the monotonic browser cache, not the Unix clock shared
        # with the real recommendation service for the 90-second snapshot.
        github_app.time.time.side_effect = time.time
        fx.expiry += 901
        page.reload()
        if not modal.is_visible():
            page.click("#materialsOpen")
        repo.click()
        expect(source).to_contain_text("已保持关联")
        shot("picker")
        get("让 AI 选仓并打开目录").click()
        expect(source).to_contain_text("AI 已选出这个项目", timeout=22000)
        expect(source).to_contain_text(base.REPO)
        if not info:
            assert ("优先打开了最近推送的项目" in source.inner_text()) == (width == 390)
        assert len(fx.exchanges) == 1 and not voices and not stream
        assert all("Archive" not in path and "/git/blobs/" not in path for path in fx.urls)
        shot("recommended")
        if width == 1280 or not info:
            source.locator(".pm-files label").filter(has_text="tests/test_booking.py").locator("input").check()
            if not info:
                blocked = source.locator(".pm-files label").filter(has_text="tests/test_blocked.py").locator("input")
                blocked.check()
                click_read = get("读取所选片段")
                click_read.click()
                expect(blocked).to_be_disabled()
                expect(blocked).not_to_be_checked()
                expect(modal).to_contain_text("其余选择已保留")
                expect(source.locator(".pm-files label").filter(has_text="tests/test_booking.py").locator("input")).to_be_checked()
                expect(source.locator(".pm-select")).to_have_count(0)
                assert "synthetic_only" not in modal.inner_text() and not voices and not stream
                shot("blocked")
            get("读取所选片段").click()
            source.locator(".pm-select").click()
            modal.locator("[data-tab=review]").click()
            field = modal.locator("#materialsReview > article textarea")
            if not info:
                full = "测" * (3200-len(LABEL+FACT)) + FACT
                field.fill(full)
                expect(modal.locator(".pm-summary")).to_have_text(LABEL + full)
                expect(modal.locator("#materialsReview")).to_contain_text("3200 / 3200")
                modal.locator("#projectConsent").check()
                expect(get("请用文字追问")).to_be_enabled()
                expect(get("进入语音面试")).to_be_enabled()
                field.fill(full + "字")
                expect(modal.locator("#projectConsent")).not_to_be_checked()
                expect(get("请用文字追问")).to_be_disabled()
                expect(get("进入语音面试")).to_be_disabled()
            field.fill(FACT)
            expect(modal.locator(".pm-summary")).to_have_text(LABEL + FACT)
            expect(modal.locator("#projectConsent")).not_to_be_checked()
            if info:
                modal.locator("#projectConsent").check()
                get("请用文字追问").click()
                expect(page.locator(".project-citation")).to_be_visible(timeout=108000)
                expect(page.locator("#send")).to_be_enabled()
                assert len(stream) == 1 and stream[0]["project"]["material"] == LABEL + FACT
                response = page.locator(".message.assistant .bubble").last.inner_text()
                assert "【S1】" in response and base.REPO not in response and "test_booking.py" not in response
                shot("answer")
                print("Synthetic interview:", response[:420], flush=True)
                page.click(".project-citation")
                expect(modal).to_contain_text("tests/test_booking.py")
                get("重新核对后再问").click()
            repo.click()
        if not info:
            from interview_forge.services import github_mcp
            from tests.test_github_history import populate, REV
            stack.enter_context(patch.object(github_mcp, "enabled", return_value=True))
            data = populate(fx)
            fx.routes[base.ROOT + "/commits?sha=" + base.SHA + "&path=src%2Fcache.py&per_page=2"] = data["list_commits"]
            fx.routes[base.ROOT + "/commits/" + REV + "/pulls?per_page=1"] = data["list_pull_requests"]
            modal.locator("#materialsClear").click()
            msg = page.locator("#messageInput")
            msg.fill("用 Project 深挖缓存过期")
            page.locator("#send").click()
            expect(modal.locator(".pm-summary")).to_contain_text("【S2】待确认：提交：")
            expect(modal.locator(".pm-summary")).to_contain_text("【S1】待确认：代码：")
            expect(modal.locator("#projectConsent")).not_to_be_checked()
            expect(get("请用文字追问")).to_be_disabled()
            expect(msg).to_have_value("")
            assert not stream and not voices
            assert modal.locator("#materialsScroll").evaluate("(el)=>el.scrollWidth<=el.clientWidth+1")
            shot("prepared")
            modal.locator("#projectConsent").check()
            expect(get("请用文字追问")).to_be_enabled()
            modal.locator("#materialsReview > article textarea").first.fill("缓存过期边界")
            expect(modal.locator("#projectConsent")).not_to_be_checked()
            repo.click()
        get("断开本站授权").click()
        expect(modal).not_to_be_visible()
        assert not voices and len(stream) == int(width == 1280 and bool(info))
        assert page.evaluate("!JSON.stringify([localStorage,sessionStorage]).includes('Synthetic/Project')")
        print({"width": width, "picker": True, "reauthorized": False, "disconnect": True,
               "live": bool(info), "stream": len(stream)}, flush=True)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        if len(sys.argv) != 4 or sys.argv[1:3] != ["--allow-one-synthetic-interview", "--synthetic-loopback"]:
            raise SystemExit("Joint mode needs one explicit synthetic interview and a loopback configuration")
        sys.argv.pop(1)
    main(workflow, stage=4)
