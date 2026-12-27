"""Local Chrome only: distinguish a rejected project check from a dispatched turn."""

import sys
from urllib.parse import urlsplit

from playwright.sync_api import expect

from interview_forge.services import auth
from tests.coach_materials_browser import main

NOTICE = "本轮未发送，材料暂时无法核对，请重新选择并确认。"
FACT = "设备巡检分两个班次，交接时由后一个班次核对记录。"


def workflow(page, out, width, info, stream, voices, shot):
    assert info is None and urlsplit(page.url).hostname == "127.0.0.1"
    modal = page.locator("#materialsPanel")
    consent = modal.locator("#projectConsent")
    submit = modal.get_by_text("请用文字追问", exact=True)
    error = page.locator("#error")
    follow = page.locator(".pm-supplement")
    check = "**/api/chat/materials"
    page.evaluate(
        """() => {
          window.notices = 0;
          const error = document.getElementById('error');
          new MutationObserver(() => {
            if (error.textContent.includes('本轮未发送')) window.notices++;
          }).observe(error, {childList:true, characterData:true, subtree:true});
        }"""
    )

    def prepare():
        if not modal.is_visible():
            page.click("#coachCommands > summary")
            page.click("#materialsMenu")
        modal.get_by_text("手动补充事实", exact=True).click()
        box = modal.locator("#materialsReview > article")
        expect(box.locator("textarea")).to_be_empty()
        box.locator("textarea").fill(FACT)
        box.locator("select").select_option("团队")
        expect(consent).not_to_be_checked()
        expect(submit).to_be_disabled()
        consent.check()

    def success(n):
        with page.expect_response(lambda r: r.url.endswith("/stream")) as reply:
            submit.click()
        assert reply.value.ok
        expect(page.locator("#send")).to_be_enabled()
        expect(follow).to_be_visible()
        expect(error).to_be_empty()
        assert len(stream) == n and stream[-1]["project"]["consent"] is True
        assert not voices

    def fail_check(status):
        def reject(route):
            assert route.request.method == "GET"
            route.fulfill(status=status, json={})

        page.route(check, reject, times=1)
        with page.expect_response(
            lambda r: r.url.endswith("/materials") and r.status == status
        ):
            submit.click()
        expect(modal).not_to_be_visible()
        expect(consent).to_have_count(0)
        expect(follow).to_have_count(0)
        assert FACT not in modal.text_content()

    expect(modal).to_be_visible()
    prepare()
    success(1)
    follow.click()
    extra = modal.locator("#materialsReview > article").last
    extra.locator("textarea").fill("本轮已完成交接。")
    extra.locator("select").select_option("团队")
    expect(consent).not_to_be_checked()
    consent.check()
    fail_check(503)
    expect(error).to_have_text(NOTICE)
    expect(error).to_be_in_viewport(ratio=0.95)
    assert len(stream) == 1
    page.screenshot(path=out / f"feedback-{width}.png")

    prepare()
    success(2)
    # A later background access failure can clear evidence, never undo delivery.
    page.route(check, lambda route: route.fulfill(status=503, json={}), times=1)
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(follow).to_have_count(0)
    expect(error).to_be_empty()
    prepare()
    fail_check(401)
    expect(page.locator("#ai-auth-gate")).to_be_visible()
    expect(error).not_to_have_text(NOTICE)
    assert page.evaluate("window.notices") == 1
    assert len(stream) == 2 and not voices
    print(
        width,
        "success, supplement 503, fresh selection, poll and 401 passed",
        flush=True,
    )


def stale(page, out, width, info, stream, voices, shot):
    origin = page.url.split("/pages/")[0]
    assert info is None and urlsplit(origin).hostname == "127.0.0.1"
    modal = page.locator("#materialsPanel")
    error = page.locator("#error")
    other = auth.create_user("OtherFeedback", "temp-only-fixture")
    token = auth.create_session(other["id"])
    notices = []
    page.expose_function("unexpectedNotice", lambda: notices.append(True))
    page.evaluate(
        """() => {
          const error = document.getElementById('error');
          new MutationObserver(() => {
            if (error.textContent.includes('本轮未发送')) window.unexpectedNotice();
          }).observe(error, {childList:true, characterData:true, subtree:true});
        }"""
    )
    pending = []

    def hold(route):
        pending.append(route)
        page.evaluate("window.checkHeld = true")

    try:
        for switch in (False, True):
            if switch:
                page.click("#materialsOpen")
            modal.get_by_text("手动补充事实", exact=True).click()
            modal.locator("article textarea").fill(FACT)
            modal.locator("#projectConsent").check()
            pending.clear()
            page.evaluate("window.checkHeld = false")
            page.route("**/api/chat/materials", hold, times=1)
            modal.get_by_text("请用文字追问", exact=True).click()
            page.wait_for_function("window.checkHeld")
            assert len(pending) == 1
            if switch:
                page.context.add_cookies(
                    [
                        {
                            "url": origin,
                            "name": "forge_session",
                            "value": token,
                            "httpOnly": True,
                        }
                    ]
                )
                with page.expect_event("domcontentloaded"):
                    pending[0].fulfill(status=503, json={})
                expect(page.locator("#send")).to_be_enabled()
            else:
                modal.locator("#materialsClear").click()
                with page.expect_response(lambda r: r.url.endswith("/me")):
                    pending[0].fulfill(status=503, json={})
                expect(page.locator("#materialsOpen")).to_be_visible()
            expect(modal).not_to_be_visible()
            expect(error).not_to_have_text(NOTICE)
            assert FACT not in modal.text_content()
            assert not stream and not voices and not notices
        print(width, "cancel and account switch ignore late 503", flush=True)
    finally:
        auth.destroy_session(token)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Local fixture only")
    for scenario in (workflow, stale):
        main(scenario, stage=31)
