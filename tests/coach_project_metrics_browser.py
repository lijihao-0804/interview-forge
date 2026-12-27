"""Local, synthetic browser contract: numbered facts are user input, not inferred metrics."""

import hmac
import json
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect

from interview_forge.ai.chat import coach_learning, project_context
from interview_forge.services import auth
from tests.coach_materials_browser import main
from tests.test_coach_turns import Hub

DRAFT = "周四 08:30 收到 72 份样品，其中  16 份需要复测。\n  预计 11:45 前完成 13 份复测，误差不高于 0.65%。"
GOAL = DRAFT.replace("13 份", "12 份")
ANCHOR = GOAL.replace("\n  ", " ")
SEEN = "同一天 11:40 查了复测台账，已完成十二份。这个数不包含初检。"
RESULT = "当晚 18:05 补录，午前同批复测的误差是 0.78%，不是整批样品的误差。"
OTHER = "前一周周四的午前记录也有十二份，未查到本次的实测数。"
FACTS = ((ANCHOR,), (ANCHOR, SEEN), (ANCHOR, SEEN, RESULT), (ANCHOR, OTHER))
REPLIES = (
    "【S1】凭什么核对第一项？",
    "【S1】【S2】第二项的依据在哪里？",
    "【S1】【S3】请说明第二项的差异。",
    "【S1】【S2】如何核对第一项所属的批次？",
)


def packet(i):
    return "".join(f"【S{n}】团队：{text}" for n, text in enumerate(FACTS[i], 1))


def journey(page, width, stream, voices, shot, submit_once, *, fault=False):
    """Shared browser actions. Injection is opt-in and limited to the local fixture."""
    assert not fault or urlsplit(page.url).hostname == "127.0.0.1"
    modal = page.locator("#materialsPanel")
    consent = modal.locator("#projectConsent")
    boxes = modal.locator("#materialsReview > article")
    send = modal.get_by_text("请用文字追问", exact=True)
    follow = page.locator(".pm-supplement")
    summary = modal.locator(".pm-summary")
    references = page.locator(".project-citation")

    def selected():
        return page.locator("#sessionList [aria-current=true]").get_attribute(
            "data-session"
        )

    def append(text):
        field = boxes.last.locator("textarea")
        owner = boxes.last.locator("select")
        expect(field).to_be_empty()
        expect(owner).to_have_value("待确认")
        field.fill(text)
        owner.select_option("团队")
        return field

    def confirm(i):
        expect(consent).not_to_be_checked()
        expect(send).to_be_disabled()
        assert summary.inner_text() == packet(i)
        assert len(stream) == i and not voices
        shot("preview-" + str(i + 1))
        consent.check()
        expect(send).to_be_enabled()
        submit_once(i, send)
        assert len(stream) == i + 1
        expect(follow).to_be_in_viewport(ratio=0.95, timeout=15000)

    expect(modal).to_be_visible()
    old = selected()
    modal.get_by_text("手动补充事实", exact=True).click()
    first = append(DRAFT)
    consent.check()
    first.fill(GOAL)
    expect(consent).not_to_be_checked()
    if fault:
        # Simulate a restored field which did not deliver an input event.
        consent.check()
        first.evaluate("(el,t)=>{el.value=t}", DRAFT)
        send.click()
        expect(consent).not_to_be_checked()
        expect(send).to_be_disabled()
        expect(summary).to_contain_text("13 份")
        assert not stream
        first.fill(GOAL)
        # Simulate a change during the asynchronous same-login check, too.
        pending = []

        def hold(route):
            pending.append(route)
            page.evaluate("window.checkHeld=true")

        consent.check()
        page.route("**/api/chat/materials", hold, times=1)
        send.click()
        page.wait_for_function("window.checkHeld")
        expect(consent).to_be_disabled()
        first.evaluate("(el,t)=>{el.value=t}", DRAFT)
        pending[0].continue_()
        expect(consent).to_be_enabled(timeout=15000)
        expect(consent).not_to_be_checked()
        expect(summary).to_contain_text("13 份")
        assert not stream
        first.fill(GOAL)
    confirm(0)
    for i in (1, 2):
        follow.click()
        expect(boxes).to_have_count(i + 1)
        expect(boxes.first.locator("textarea")).to_have_value(GOAL)
        expect(boxes.last.locator("textarea")).to_be_focused()
        expect(modal.locator(".pm-question")).to_be_visible()
        append(FACTS[i][-1])
        confirm(i)
        assert selected() == old

    # A later edit must not change the first turn's receipt.
    references.first.click()
    expect(modal.get_by_text("这次发送的事实", exact=True)).to_be_visible()
    assert modal.locator(".pm-sent").all_inner_texts() == list(FACTS[0])
    modal.locator("#materialsClose").click()
    expect(references).to_have_count(0)
    page.locator(
        "#quickNew" if page.locator("#quickNew").is_visible() else "#newSession"
    ).click()
    expect(page.locator("#materialsOpen")).to_be_visible()
    assert selected() != old
    page.locator("#materialsOpen").click()
    modal.get_by_text("手动补充事实", exact=True).click()
    append(GOAL)
    modal.get_by_text("补充一条事实", exact=True).click()
    append(OTHER)
    confirm(3)
    references.last.click()
    expect(modal.locator(".pm-sent")).to_have_count(2)
    assert modal.locator(".pm-sent").all_inner_texts() == list(FACTS[3])
    assert SEEN not in modal.text_content() and RESULT not in modal.text_content()
    modal.locator("#materialsClear").click()
    expect(references).to_have_count(0)
    if page.locator("#historyToggle").is_visible():
        page.locator("#historyToggle").click()
    page.locator('#sessionList [data-session="' + old + '"]').click()
    expect(page.locator(".message.assistant .bubble")).to_have_count(3)
    expect(page.locator("#send")).to_be_enabled()
    expect(references).to_have_count(0)
    assert not consent.count() and not voices and len(stream) == 4


def fixture(page, out, width, info, stream, voices, shot):
    assert info is None and urlsplit(page.url).hostname == "127.0.0.1"
    grants, urls = [], []

    def frames(hub):
        i = len(grants)
        body = hub.sent[-1]
        assert set(body) == {"learning_context", "input_text", "client_token"}
        assert body["input_text"] == project_context.PROMPT
        grant = dict(body["learning_context"])
        signature = grant.pop("signature")
        assert (
            signature
            == hmac.digest(
                b"learning-fixture-" * 3,
                b"coach-learning-v1\n" + coach_learning._json(grant),
                "sha256",
            ).hex()
        )
        assert grant["facts"] == {"project": {"material": packet(i)}}
        grants.append(grant)
        return [(3, "message.delta", {"delta": REPLIES[i]})]

    def complete(hub, rid):
        hub.runs[rid].update(status="SUCCEEDED", final_output=REPLIES[len(grants) - 1])

    def submit(i, send):
        with page.expect_response(lambda r: r.url.endswith("/stream")) as response:
            send.click()
        assert response.value.ok
        urls.append(response.value.url)
        expect(page.locator(".message.assistant .bubble").last).to_have_text(REPLIES[i])
        expect(page.locator("#send")).to_be_enabled()
        assert stream[i]["project"]["material"] == packet(i)
        assert stream[i]["project"]["consent"] is True
        assert len(stream) == len(grants) == i + 1

    with (
        patch.object(Hub, "message_frames", frames),
        patch.object(Hub, "complete", complete),
    ):
        journey(page, width, stream, voices, shot, submit, fault=True)
        assert len({g["subject_id"] for g in grants}) == 1
        assert len({g["conversation_id"] for g in grants[:3]}) == 1
        assert grants[0]["conversation_id"] != grants[3]["conversation_id"]
        assert len({g["client_token"] for g in grants}) == 4
        origin = page.url.split("/pages/")[0]
        api = page.context.request
        old = urls[0].removesuffix("/stream") + "/messages"
        history = api.get(old).json()["items"]
        assert [m["content"] for m in history[1::2]] == list(REPLIES[:3])
        assert all(
            x not in json.dumps(history, ensure_ascii=False)
            for x in (ANCHOR, SEEN, RESULT, OTHER)
        )
        replay = api.post(urls[2], headers={"Origin": origin}, data=stream[2])
        assert (
            replay.ok
            and REPLIES[2] in replay.text()
            and api.get(old).json()["items"] == history
        )
        conflict = api.post(
            urls[2],
            headers={"Origin": origin},
            data={**stream[2], "project": stream[1]["project"]},
        )
        assert conflict.status == 409 and len(grants) == 4
        other = auth.create_user("MetricPeer", "temporary-only")
        cookie = auth.create_session(other["id"])
        try:
            page.context.add_cookies(
                [
                    {
                        "url": origin,
                        "name": "forge_session",
                        "value": cookie,
                        "httpOnly": True,
                    }
                ]
            )
            assert api.get(old).status == 404
            page.reload()
            expect(page.locator("#send")).to_be_enabled(timeout=20000)
            expect(page.locator("#materialsOpen")).to_be_visible()
            page.click("#materialsOpen")
            expect(page.locator("#materialsPanel")).to_be_visible()
            assert not page.locator("#projectConsent").count()
            assert all(
                x not in page.locator("body").text_content()
                for x in (ANCHOR, SEEN, RESULT, OTHER)
            )
            assert not page.evaluate(
                "texts=>texts.some(x=>JSON.stringify([localStorage,sessionStorage]).includes(x))",
                [ANCHOR, SEEN, RESULT, OTHER],
            )
        finally:
            auth.destroy_session(cookie)
    print(
        width,
        "4 fresh previews, exact signed facts, stale edit denied, replay, conflict and switch passed",
        flush=True,
    )


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Offline fixtures only")
    main(fixture, stage=32)
