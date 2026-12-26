"""End to end from chat to an approved project interview. Only synthetic accounts and code."""
import json
import time
from contextlib import ExitStack
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from interview_forge.services import github_app, github_mcp
from tests import test_github_app as base
from tests.coach_materials_browser import main
from tests.test_github_connections import persistent_fixture


def setup_change(fx, width):
    if width == 1280:
        module, topic, subject, old, new = "retry", "重试次数", "retry_attempts", "> 5", ">= 5"
        action = "raise RuntimeError('synthetic')"
    else:
        module, topic, subject, old, new = "queue", "队列容量", "queue_count", ">= 80", ">= 120"
        action = "return False"
    before = f"    if {subject} {old}:"
    after = f"    if {subject} {new}:"
    path = f"src/{module}.py"
    fx.add(path, f"def guard({subject}):\n{after}\n        {action}\n    return True\n".encode())
    rev = "e" * 40
    item = {"sha": rev, "html_url": f"https://github.com/{base.REPO}/commit/{rev}",
            "commit": {"message": "Synthetic change record"},
            "files": [{"filename":path,"patch":f"@@ -2 +2 @@\n-{before}\n+{after}"}]}
    fx.routes[base.ROOT + f"/commits?sha={base.SHA}&path=src%2F{module}.py&per_page=2"] = [item]
    fx.routes[base.ROOT + f"/commits/{rev}?per_page=12"] = item
    return topic, subject


def workflow(page, out, width, info, stream, voices, shot):
    with ExitStack() as stack:
        fx = base.GithubAppTests()
        fx.setUp()
        stack.callback(fx.doCleanups)
        stack.enter_context(persistent_fixture(fx))
        stack.enter_context(patch.object(github_mcp, "enabled", return_value=True))
        topic, subject = setup_change(fx, width)
        modal = page.locator("#materialsPanel")
        modal.locator("[data-tab=repo]").click()
        modal.get_by_role("checkbox", name="保持关联", exact=False).check()
        modal.get_by_role("checkbox", name="同意本站只读访问", exact=False).check()
        modal.get_by_text("连接 GitHub App", exact=True).click()
        link = modal.locator("a[href^='https://github.com/login/oauth/authorize']")
        state = parse_qs(urlsplit(link.get_attribute("href")).query)["state"][0]
        home = page.url.split("/pages/")[0]
        assert home.startswith("http://127.0.0.1:")
        github_app.time.time.side_effect = time.time
        page.goto(home + "/api/chat/github/callback?state=" + state + "&code=" + base.CODE)
        expect(modal).to_contain_text("已保持关联")
        modal.locator("#materialsClose").click()
        page.locator("#messageInput").fill("用 Project 深挖" + topic)
        page.locator("#send").click()
        summary = modal.locator(".pm-summary")
        expect(summary).to_contain_text("【S2】待确认：提交：")
        draft = summary.inner_text()
        assert not stream and not voices and draft.count("待确认") == 2
        assert all(k not in draft for k in ("Synthetic", "Project", subject, ".py", base.SHA))
        assert ("大于5”改成“大于等于5" if width == 1280 else "大于等于80”改成“大于等于120") in draft
        shot("auto-brief")
        modal.locator("#projectConsent").check()
        modal.get_by_text("请用文字追问", exact=True).click()
        expect(page.locator(".project-citation")).to_be_visible(timeout=115000)
        expect(page.locator("#send")).to_be_enabled()
        assert len(stream) == 1 and stream[0]["project"]["material"] == draft
        assert set(stream[0]) == {"message", "project", "client_request_id"}
        response = page.locator(".message.assistant .bubble").last.inner_text()
        assert response.strip() and subject not in response and base.REPO not in response
        page.screenshot(path=out / f"answer-{width}.png")
        with (out / f"synthetic-{width}.json").open("x", encoding="utf8") as report:
            json.dump({"width":width,"draft":draft,"answer":response},report,ensure_ascii=False)
        page.locator(".project-citation").click()
        expect(modal).to_contain_text("这次发送的事实")
        modal.locator("#materialsClose").click()
        page.click("#coachCommands summary")
        page.click("#materialsMenu")
        modal.locator("[data-tab=repo]").click()
        modal.get_by_text("断开本站授权", exact=True).click()
        expect(modal).not_to_be_visible()
        assert len(stream) == 1 and not voices
        print({"width":width,"automatic":True,"edited":False,"turns":len(stream),"live":bool(info)},flush=True)


if __name__ == "__main__":
    main(workflow, 5)
