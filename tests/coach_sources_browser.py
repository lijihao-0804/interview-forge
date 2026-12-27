"""P2. Local Chrome, synthetic scan, two repository versions, no external GitHub requests."""

import base64
import json
import re
from contextlib import ExitStack
from threading import Event
from unittest.mock import patch

from playwright.sync_api import expect

from interview_forge.services import github_app
from tests.coach_materials_browser import main, voice
from tests.coach_ocr_browser import scan

REPO = "fixture/warehouse"
CODE = "consumer.py"
TEST = "tests/test_delivery.py"
CLAIMS = ("消息重投采用业务编号去重。", "负责消息重投的去重回归测试。")


def ocr(page, modal, shot):
    raw = base64.b64decode(scan(page.context.browser))
    file = {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": raw}
    modal.locator("#projectPDF").set_input_files(file)
    modal.locator("summary").first.click()
    pick = modal.get_by_label("识别区域")
    pick.select_option("左栏")
    modal.get_by_text("识别选区", exact=True).click()
    draft = modal.get_by_label("核对识别文字")
    expect(draft).to_be_visible(timeout=65000)
    assert (
        "城市公交服务平台" in draft.input_value() and "2026" not in draft.input_value()
    )
    expect(modal.locator(".pm-select")).to_have_count(0)
    shot("scan-preview")
    draft.fill("负责消息重投回归测试。")
    modal.get_by_text("加入本页候选", exact=True).click()
    expect(modal.locator(".pm-select")).to_have_count(1)
    expect(modal.locator(".pm-select")).to_have_attribute("aria-pressed", "false")
    modal.locator("[data-tab=library]").click()
    host = modal.locator("#projectLibrary")
    host.get_by_label("选择文档", exact=True).set_input_files(file)
    host.locator("summary").first.click()
    host.get_by_label("识别区域").select_option("右栏")
    host.get_by_text("识别选区", exact=True).click()
    expect(host.get_by_label("核对识别文字")).to_be_visible(timeout=65000)
    assert "Project API 2026" in host.get_by_label("核对识别文字").input_value()
    expect(host.get_by_label("待保存文字")).to_have_value("")
    host.get_by_text("追加到本页文字", exact=True).click()
    assert "2026" in host.get_by_label("待保存文字").input_value()
    assert host.get_by_text("确认保存", exact=True).is_disabled()
    shot("library-preview")
    # Cancel while the new job is being started, without writing a document.
    host.get_by_text("识别此页", exact=True).click()
    host.get_by_text("取消识别", exact=True).click()
    expect(host.get_by_label("核对识别文字")).to_be_hidden()
    modal.locator("[data-tab=repo]").click()


def workflow(page, out, width, info, stream, voices, shot):
    modal = page.locator("#materialsPanel")
    expect(modal).to_be_visible()

    def click(label):
        modal.get_by_text(label, exact=True).first.click()

    with ExitStack() as stack:

        def fake(name, **kw):
            return stack.enter_context(patch.object(github_app, name, **kw))

        def catalog(letter):
            return {
                "repo": REPO,
                "sha": letter * 40,
                "files": [
                    {"path": CODE, "kind": "code", "blob": "1" * 40, "size": 40},
                    {"path": TEST, "kind": "test", "blob": letter * 40, "size": 22},
                ],
            }

        def read(_, repo, sha, paths):
            assert repo == REPO and sha in {"a" * 40, "b" * 40}
            result = []
            for path in paths:
                f = path.split("#")[0]
                result.append(
                    {
                        "path": f,
                        "kind": "code" if f == CODE else "test",
                        "start": 1,
                        "end": 1,
                        "text": "def once(event): return unique(event)"
                        if f == CODE
                        else "assert once(retry())"
                        if sha[0] == "a"
                        else "assert once(redeliver())",
                    }
                )
            return {"repo": REPO, "sha": sha, "sources": result}, sha[0] * 64

        def revision(_, repo, sha):
            assert repo == REPO and sha in {"a" * 40, "b" * 40}
            return sha[0] * 64

        fake("repositories", return_value=[REPO])
        fake("catalog", side_effect=[catalog("a"), catalog("b"), catalog("c")])
        fetched = fake("read_bound", side_effect=read)
        gate = fake("check", side_effect=revision)
        ocr(page, modal, shot)
        assert modal.get_by_text("连接 GitHub App", exact=True).is_disabled()
        expect(modal.get_by_text("查看已授权仓库", exact=True)).to_have_count(0)
        # A real installation returns to a fresh picker. Simulate that change
        # in the provider only. IF must still bind and recheck the revision.
        modal.locator("#materialsClose").click()
        fake("connection_status", return_value={"authorized": True})
        page.click("#materialsOpen")
        modal.locator("[data-tab=repo]").click()
        click("查看已授权仓库")
        click(REPO)
        expect(modal.locator(".pm-files input[type=checkbox]")).to_have_count(2)
        for c in modal.locator(".pm-files input[type=checkbox]").all():
            c.check()
        click("读取所选片段")
        expect(modal.locator(".pm-select")).to_have_count(2)
        modal.locator(".pm-select").first.click()
        click("检查更新")
        expect(modal).to_contain_text("沿用 1 段，重读 1 段")
        shot("diff")
        click("更新并重新核对")
        expect(modal).to_contain_text("redeliver")
        assert not modal.locator(".pm-select[aria-pressed=true]").count()
        assert fetched.call_count == 2 and fetched.call_args.args[-1] == [TEST + "#L1"]
        for i in range(2):
            modal.locator(".pm-select").nth(i).click()
        modal.locator("[data-tab=review]").click()
        articles = modal.locator("#materialsReview > article")
        expect(articles).to_have_count(2)
        for i in range(2):
            articles.nth(i).locator("select").select_option(("团队", "本人")[i])
            articles.nth(i).locator("textarea").fill(CLAIMS[i])
        graph = modal.locator(".forge-evidence-map")
        graph.locator(".em-node").nth(1).click()
        graph.locator(".em-focus").click()
        expect(articles.last.locator("details")).to_have_attribute("open", "")
        modal.locator("#projectConsent").check()
        graph.locator(".em-prioritize").click()
        assert not modal.locator("#projectConsent").is_checked()
        expect(articles.first.locator("textarea")).to_have_value(CLAIMS[1])
        graph.locator(".em-node").nth(1).click()
        graph.locator(".em-prioritize").click()
        approved = modal.locator(".pm-summary").inner_text()
        assert approved == "【S1】团队：代码：" + CLAIMS[0] + "【S2】本人：测试：" + CLAIMS[1]
        if not info:
            # Editing a selected fact while the server revalidates the repo
            # must neither send a stale draft nor leave submit disabled.
            pending, resume = Event(), Event()

            def pause(*args):
                pending.set()
                assert resume.wait(8)
                return revision(*args)

            page.expose_function("verificationStarted", pending.is_set)
            gate.side_effect = pause
            try:
                modal.locator("#projectConsent").check()
                click("请用文字追问")
                # Keep Playwright's routed request dispatcher running.
                page.wait_for_function(
                    "async()=>await window.verificationStarted()", timeout=5000
                )
                articles.last.locator("textarea").fill("仅核对一条更正后的记录。")
                assert not modal.locator("#projectConsent").is_checked()
                assert modal.locator("#projectConsent").is_disabled()
            finally:
                gate.side_effect = revision
                resume.set()
            expect(modal.locator("#projectConsent")).to_be_enabled()
            assert not stream
            articles.last.locator("textarea").fill(CLAIMS[1])
        shot("evidence")
        modal.locator("#projectConsent").check()
        click("请用文字追问")
        expect(page.locator(".project-citation")).to_be_visible(timeout=18000)
        expect(page.locator("#send")).to_be_enabled()
        assert len(stream) == 1 and stream[0]["project"]["material"] == approved
        ref = stream[0]["project"]["repository_ref"]
        assert re.fullmatch("[a-f0-9]{48}", ref)
        for value in (REPO, TEST, CODE, "redeliver", "2026", "b" * 40):
            assert value not in json.dumps(stream)
        if info:
            expect(page.locator(".message.assistant .bubble").last).to_contain_text(
                "【S1】【S2】"
            )
        page.click(".project-citation")
        expect(modal.get_by_text("这次发送的事实", exact=True)).to_be_visible()
        expect(graph.locator(".em-prioritize")).to_have_count(0)
        expect(modal).to_contain_text("bbbbbbbbb")
        shot("read-back")
        if info:
            click("重新核对后再问")
            modal.locator("#projectConsent").check()
            voice(page, out, width, approved)
            assert len(voices) == 3 and all(m["repository_ref"] == ref for m in voices)
        else:
            click("重新核对后再问")
            gate.side_effect = ValueError("revoked")
            modal.locator("#projectConsent").check()
            click("请用文字追问")
            expect(modal).not_to_be_visible()
            assert len(stream) == 1
        expect(page.locator(".project-citation")).to_have_count(0)
        expect(page.locator(".pm-supplement")).to_have_count(0)
        assert page.evaluate("!materialsPanel.textContent.includes('redeliver')")
        assert page.evaluate(
            "!JSON.stringify([sessionStorage,localStorage]).includes('warehouse')"
        )
        page.wait_for_function("!document.querySelector('#voicePanel[open]')")
        assert gate.call_count >= 3
        print(
            width,
            "scan/library, changed-only, graph, text",
            len(stream),
            "voice",
            len(voices),
            "passed",
            flush=True,
        )


if __name__ == "__main__":
    with patch.object(github_app, "enabled", return_value=True):
        main(workflow, 2)
