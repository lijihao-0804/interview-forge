"""Synthetic browser coverage for the private interview QA mock flow."""
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from scripts.build import build_interview_qa_study as qa


def build_synthetic_mock(tmp_path, monkeypatch):
    monkeypatch.setattr(qa, "load_title_map", lambda: {})
    source = tmp_path / "source.md"
    questions = ["## 合成章节", ""]
    for number in range(1, 6):
        questions.extend(
            [f"#### Q{number:02d}｜合成题目 {number}", "", f"合成答案 {number}", ""]
        )
    source.write_text("\n".join(questions), encoding="utf-8")
    output = tmp_path / "site"
    qa.build(source, output)
    return output


def test_mock_confirmation_reports_all_states_and_hands_focus_to_result(tmp_path, monkeypatch):
    pw = pytest.importorskip("playwright.sync_api")
    expect = pw.expect
    output = build_synthetic_mock(tmp_path, monkeypatch)
    errors = []

    def respond(route):
        path = urlsplit(route.request.url).path
        if path.startswith("/api/"):
            return route.fulfill(status=503, json={"error": "synthetic offline test"})
        if path == "/library/assets/library.css":
            return route.fulfill(path=qa.ROOT / path[1:])
        file = output / Path(path).name
        if path.startswith("/library/interview-qa-study/") and file.is_file():
            return route.fulfill(path=file)
        route.abort()

    with pw.sync_playwright() as playwright:
        chromium = playwright.chromium
        options = {}
        if not Path(chromium.executable_path).exists():
            if not Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists():
                pytest.skip("Chromium or Chrome required")
            options["channel"] = "chrome"
        browser = chromium.launch(**options)
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        context.route("**/*", respond)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(4000)
        url = "https://study.test/library/interview-qa-study/mock.html"

        def start(target, minutes="5"):
            target.goto(url)
            target.wait_for_selector("#mkModules button")
            target.select_option("#mkCount", "5")
            target.select_option("#mkTime", minutes)
            target.click("#mkStart")
            expect(target.locator("#mkProg")).to_have_text("第 1 / 5 题")

        start(page)
        page.click("#mkSkip")
        expect(page.locator("#mkProg")).to_have_text("第 2 / 5 题")
        current_question = page.locator(".mk-q .qid").inner_text()
        page.click("#mkEnd")
        dialog = page.get_by_role("dialog", name="提前结束本次模拟？")
        expect(dialog).to_be_visible()
        expect(dialog).to_have_attribute("aria-modal", "true")
        expect(page.locator("#mkEndDesc")).to_contain_text(
            "已完成 0 题，已跳过 1 题，还有 4 题未作答"
        )
        expect(page.locator("#mkContinue")).to_be_focused()

        # Escape and Continue both preserve the running mock and return focus to its trigger.
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(page.locator("#mkProg")).to_have_text("第 2 / 5 题")
        assert page.locator(".mk-q .qid").inner_text() == current_question
        assert page.evaluate("document.activeElement.id") == "mkEnd"
        before_timer = page.locator("#mkTimer").inner_text()
        page.wait_for_timeout(1100)
        assert page.locator("#mkTimer").inner_text() != before_timer

        page.click("#mkEnd")
        page.click("#mkContinue")
        expect(dialog).to_be_hidden()
        expect(page.locator("#mkProg")).to_have_text("第 2 / 5 题")
        assert page.evaluate("document.activeElement.id") == "mkEnd"

        page.click("#mkEnd")
        page.click("#mkEndConfirm")
        expect(page.locator("#mkReport")).to_be_visible()
        expect(page.locator(".mk-summary")).to_contain_text(
            "完成 0 题 · 跳过 1 题 · 未作答 4 题"
        )
        assert page.locator(".mk-report-group.done").count() == 0
        assert page.locator(".mk-report-group.skipped li").count() == 1
        assert page.locator(".mk-report-group.unanswered li").count() == 4
        assert page.evaluate("document.activeElement.id") == "mkReportTitle"

        # Mixed progress keeps each status distinct; natural completion needs no confirmation.
        page.click("#mkAgain")
        start(page)
        page.click("#mkDone")
        page.click("#mkDone")
        page.click("#mkSkip")
        page.click("#mkEnd")
        expect(page.locator("#mkEndDesc")).to_contain_text(
            "已完成 2 题，已跳过 1 题，还有 2 题未作答"
        )
        page.click("#mkEndConfirm")
        expect(page.locator(".mk-summary")).to_contain_text(
            "完成 2 题 · 跳过 1 题 · 未作答 2 题"
        )
        assert page.locator(".mk-report-group.done li").count() == 2
        assert page.locator(".mk-report-group.skipped li").count() == 1
        assert page.locator(".mk-report-group.unanswered li").count() == 2

        page.click("#mkAgain")
        start(page)
        for action in ("#mkDone", "#mkSkip", "#mkDone", "#mkSkip", "#mkDone"):
            page.click(action)
        expect(page.locator("#mkReportTitle")).to_have_text("模拟完成")
        expect(page.locator(".mk-summary")).to_contain_text(
            "完成 3 题 · 跳过 2 题 · 未作答 0 题"
        )
        assert not page.locator("#mkEndDialog").evaluate("(dialog) => dialog.open")
        assert page.evaluate("document.activeElement.id") == "mkReportTitle"

        # At 320px, a zero/zero early end still states that all five questions are unanswered.
        page.set_viewport_size({"width": 320, "height": 800})
        page.click("#mkAgain")
        start(page)
        page.click("#mkEnd")
        expect(dialog).to_be_visible()
        box = dialog.bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= 320.5
        page.click("#mkEndConfirm")
        expect(page.locator(".mk-summary")).to_contain_text(
            "完成 0 题 · 跳过 0 题 · 未作答 5 题"
        )
        assert page.locator(".mk-report-group.unanswered li").count() == 5
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("document.activeElement.id") == "mkReportTitle"

        # The countdown still expires while confirmation is open and hands focus to the report.
        timed = context.new_page()
        timed.on("pageerror", lambda error: errors.append(str(error)))
        timed.clock.install()
        start(timed)
        timed.click("#mkDone")
        timed.click("#mkSkip")
        timed.click("#mkEnd")
        expect(timed.get_by_role("dialog", name="提前结束本次模拟？")).to_be_visible()
        timed.clock.run_for(300_100)
        expect(timed.locator("#mkReportTitle")).to_have_text("模拟结束")
        expect(timed.locator(".mk-report-reason")).to_contain_text("时间到")
        expect(timed.locator(".mk-summary")).to_contain_text(
            "完成 1 题 · 跳过 1 题 · 未作答 3 题"
        )
        assert not timed.locator("#mkEndDialog").evaluate("(dialog) => dialog.open")
        assert timed.locator(".mk-report-group.done li").count() == 1
        assert timed.locator(".mk-report-group.skipped li").count() == 1
        assert timed.locator(".mk-report-group.unanswered li").count() == 3
        assert timed.evaluate("document.activeElement.id") == "mkReportTitle"
        assert not errors, errors
        browser.close()
