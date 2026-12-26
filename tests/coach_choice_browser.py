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

FACT = "冷链告警测试提交同一超温事件两次，两次响应均为已接收。等后台处理完成后，单独查隔离清单，断言只生成一条待检记录。"
SAMPLE = b"""def test_duplicate_alert(scan, worker, inspection):
    assert scan('hot-7').accepted
    assert scan('hot-7').accepted
    worker.wait_for_completion()
    assert len(inspection.pending('hot-7')) == 1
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
        fx.add("tests/test_alarm.py", SAMPLE)

        async def fake(login, body, guard):
            guard()
            assert len(body["candidates"]) == 2
            code = next(c["code"] for c in body["candidates"] if c["language"] == "python")
            return {"decision": "recommend", "candidate": code, "reason": "evidence"}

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
        assert len(fx.exchanges) == 1 and not voices and not stream
        assert all("Archive" not in path and "/git/blobs/" not in path for path in fx.urls)
        shot("recommended")
        if width == 1280:
            source.locator(".pm-files label").filter(has_text="tests/test_alarm.py").locator("input").check()
            get("读取所选片段").click()
            source.locator(".pm-select").click()
            modal.locator("[data-tab=review]").click()
            modal.locator("#materialsReview > article textarea").fill(FACT)
            expect(modal.locator(".pm-summary")).to_have_text("【S1】待确认：" + FACT)
            expect(modal.locator("#projectConsent")).not_to_be_checked()
            if info:
                modal.locator("#projectConsent").check()
                get("请用文字追问").click()
                expect(page.locator(".project-citation")).to_be_visible(timeout=108000)
                expect(page.locator("#send")).to_be_enabled()
                assert len(stream) == 1 and stream[0]["project"]["material"] == "【S1】待确认：" + FACT
                response = page.locator(".message.assistant .bubble").last.inner_text()
                assert "【S1】" in response and base.REPO not in response and "test_alarm.py" not in response
                shot("answer")
                print("Synthetic interview:", response[:420], flush=True)
                page.click(".project-citation")
                expect(modal).to_contain_text("tests/test_alarm.py")
                get("重新核对后再问").click()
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
