"""Local Chrome + real IF + pinned official GitHub MCP. GitHub and its OAuth grant are synthetic."""

import json
import os
import re
import threading
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from tests import test_github_app as base
from tests.coach_materials_browser import main, voice
from tests.test_github_history import populate
from tests.test_github_mcp import loopback

FACTS = (
    "只负责缓存过期的回归验证，未参与底层实现。",
    "缓存过期时检查到期时间，当前时间大于等于到期时间时删除条目。",
    "缓存过期判断从大于改为大于等于。",
    "缓存过期评审要求补充恰好到期时的读取测试，断言读不到旧值。",
)
LABELS = ("本人：", "团队：代码：", "团队：提交：", "团队：PR：")
APPROVED = "".join(f"【S{i}】{label}{fact}" for i, (label, fact) in enumerate(zip(LABELS, FACTS), 1))


@contextmanager
def github_fixture():
    fx = base.GithubAppTests()
    with ExitStack() as stack:
        fx.setUp()
        stack.callback(fx.doCleanups)
        items = populate(fx)
        calls = []

        class API(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                url = urlsplit(self.path)
                assert self.headers["Authorization"].split(" ")[-1] == base.TOKEN
                assert url.path.startswith("/api/v3/repos/" + base.REPO + "/")
                endpoint = url.path.rsplit("/", 1)[1]
                rows = items[{"commits": "list_commits", "pulls": "list_pull_requests"}[endpoint]]
                calls.append(endpoint)
                data = json.dumps(rows).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        srv = stack.enter_context(HTTPServer(("127.0.0.1", 0), API))
        stack.enter_context(loopback(srv.server_port, base.TOKEN))
        stack.enter_context(patch.dict(os.environ, IF_GITHUB_APP_SLUG="synthetic-interview"))
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        stack.callback(worker.join, 3)
        stack.callback(srv.shutdown)
        yield calls


def workflow(page, out, width, info, stream, voices, shot):
    modal = page.locator("#materialsPanel")
    source = modal.locator("#materialsSource")
    tab = modal.locator("[data-tab=repo]")

    def click(text):
        modal.get_by_text(text, exact=True).click()

    tab.click()
    expect(source.locator("a[href*='/installations/new']")).to_have_count(1)
    connect = source.get_by_text("连接 GitHub App", exact=True)
    expect(connect).to_be_disabled()
    source.get_by_role("checkbox", name=re.compile("^同意本站只读访问")).check()
    connect.click()
    link = source.locator("a[href^='https://github.com/login/oauth/authorize']")
    state = parse_qs(urlsplit(link.get_attribute("href")).query)["state"][0]
    # Navigate back as if the owner approved on github.com. No external navigation.
    home = page.url.split("/pages/")[0]
    assert home.startswith("http://127.0.0.1:")
    page.goto(home + "/api/chat/github/callback?state=" + state + "&code=" + base.CODE)
    expect(modal).to_be_visible()
    expect(source).to_contain_text("已连接 GitHub")
    assert state not in page.url and base.CODE not in page.url
    click("查看已授权仓库")
    click(base.REPO)
    source.locator(".pm-files label").filter(has_text="src/cache.py").locator("input").check()
    for button, title in (("查看提交", "Correct expiration"), ("查看 PR", "Test expiration")):
        click(button)
        source.locator(".pm-history label").filter(has_text=title).locator("input").check()
    shot("history")
    click("读取所选片段")
    expect(source.locator(".pm-select")).to_have_count(3)
    expect(source).to_contain_text("未合并")
    assert "secret@example.invalid" not in source.text_content()
    modal.locator("[data-tab=pdf]").click()
    temp = page.context.browser.new_page()
    try:
        temp.set_content("<p style='font:18px Microsoft YaHei'>负责缓存过期的回归验证，未参与底层实现。</p>")
        pdf = temp.pdf(format="A4")
    finally:
        temp.close()
    page.locator("#projectPDF").set_input_files(
        {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": pdf}
    )
    source.locator(".pm-select").filter(has_text="回归验证").first.click()
    tab.click()
    for i in range(3):
        source.locator(".pm-select").nth(i).click()
    modal.locator("[data-tab=review]").click()
    cards = modal.locator("#materialsReview > article")
    expect(cards).to_have_count(4)
    modal.locator(".forge-evidence-map .em-node").nth(1).click()
    expect(modal.locator(".forge-evidence-map")).to_contain_text("相同新增行")
    shot("overlap")
    for i, fact in enumerate(FACTS):
        card = cards.nth(i)
        card.locator("select").first.select_option("本人" if not i else "团队")
        card.locator("textarea").fill(fact)
    consent = modal.locator("#projectConsent")
    expect(modal.locator(".pm-summary")).to_have_text(APPROVED)
    expect(consent).not_to_be_checked()
    assert not stream
    consent.check()
    shot("approved")
    click("请用文字追问")
    expect(page.locator(".project-citation")).to_be_visible(timeout=22000)
    expect(page.locator("#send")).to_be_enabled()
    assert len(stream) == 1 and stream[0]["project"]["material"] == APPROVED
    ref = stream[0]["project"]["repository_ref"]
    assert re.fullmatch("[a-f0-9]{48}", ref)
    for value in (base.REPO, base.CODE, base.TOKEN, base.SHA, "src/cache", "read(expiry)", "PR #8"):
        assert value not in json.dumps(stream)
    if info:
        answer = page.locator(".message.assistant .bubble").last.inner_text()
        assert "过期" in answer and "到期瞬间" in answer and "严格大于" in answer
        assert all(f"【S{n}】" in answer for n in (1, 2, 3, 4))
    shot("text")
    page.click(".project-citation")
    expect(modal).to_contain_text("未合并")
    expect(modal).to_contain_text("src/cache.py")
    click("重新核对后再问")
    if info:
        consent.check()
        voice(page, out, width, APPROVED)
        assert len(voices) == 3 and all(
            m["repository_ref"] == ref and m["material"] == APPROVED for m in voices
        )
        # After the first message, the welcome panel is replaced by the composer menu.
        page.click("#coachCommands summary")
        page.click("#materialsMenu")
    tab.click()
    modal.get_by_text("断开本站授权", exact=True).click()
    expect(modal).not_to_be_visible()
    expect(page.locator(".project-citation")).to_have_count(0)
    assert page.evaluate(
        "!JSON.stringify([sessionStorage,localStorage]).includes('Synthetic/Project')"
    )
    print({"width": width, "facts": 4, "text": len(stream), "voice": len(voices),
           "released": True, "mcp": "official"}, flush=True)


if __name__ == "__main__":
    with github_fixture() as calls:
        main(workflow, stage=3)
        assert calls == ["commits", "pulls"] * 2
