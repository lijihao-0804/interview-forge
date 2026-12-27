"""Offline project dialogue. The upstream questions are scripted, never model scores."""

import hmac
import json
import sys
from unittest.mock import patch

from playwright.sync_api import expect

from interview_forge.ai.chat import coach_learning, project_context
from interview_forge.services import auth
from tests.coach_materials_browser import main
from tests.test_coach_turns import Hub

ANCHOR = "库房盘点，本轮预计入库 17 箱，待核对 3 箱。"
NOTES = (
    "",
    "本轮交班记录显示实际入库 17 箱。",
    "更正，本轮交班记录显示实际入库 16 箱。",
    "上一批次的交班记录显示入库 17 箱。",
)
QUESTIONS = (
    "【S1】第一项指标以哪份记录为准？",
    "【S1】【S2】第二项指标有对应的记录吗？",
    "【S1】【S2】第一项指标与记录有差异，如何核对？",
    "【S1】【S2】第一项指标对应的是同一批次吗？",
)


def material(i):
    return "【S1】团队：" + ANCHOR + ("【S2】团队：" + NOTES[i] if i else "")


def workflow(page, out, width, info, stream, voices, shot):
    assert info is None
    modal = page.locator("#materialsPanel")
    consent = modal.locator("#projectConsent")
    boxes = modal.locator("#materialsReview > article")
    send = modal.get_by_text("请用文字追问", exact=True)
    follow = page.locator(".pm-supplement")
    received = []
    urls = []
    origin = page.url.split("/pages/")[0]

    def frames(hub):
        body = hub.sent[-1]
        assert set(body) == {"input_text", "client_token", "learning_context"}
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
        i = len(received)
        assert grant["facts"] == {"project": {"material": material(i)}}
        received.append(grant)
        return [(3, "message.delta", {"delta": QUESTIONS[i]})]

    def complete(hub, rid):
        hub.runs[rid].update(
            status="SUCCEEDED", final_output=QUESTIONS[len(received) - 1]
        )

    def submit(i):
        expect(consent).not_to_be_checked()
        expect(send).to_be_disabled()
        assert modal.locator(".pm-summary").inner_text() == material(i)
        assert len(stream) == len(received) == i
        consent.check()
        with page.expect_response(
            lambda r: r.url.endswith("/stream"), timeout=20000
        ) as response:
            send.click()
        assert response.value.ok
        urls.append(response.value.url)
        expect(page.locator(".project-citation")).to_have_count(i + 1, timeout=20000)
        expect(page.locator("#send")).to_be_enabled()
        expect(follow).to_have_count(1)
        expect(page.locator(".message.assistant .bubble").last).to_have_text(
            QUESTIONS[i]
        )
        expect(page.locator(".message.assistant .bubble").last).to_be_in_viewport(
            ratio=0.99
        )
        expect(follow).to_be_in_viewport(ratio=0.99)
        assert len(stream) == len(received) == i + 1
        assert stream[i]["project"]["consent"] is True
        assert stream[i]["project"]["material"] == material(i)

    with (
        patch.object(Hub, "message_frames", frames),
        patch.object(Hub, "complete", complete),
    ):
        modal.get_by_text("手动补充事实", exact=True).click()
        boxes.first.locator("textarea").fill(ANCHOR)
        boxes.first.locator("select").select_option("团队")
        submit(0)
        page.evaluate(
            "window.supplementClicks=0;document.addEventListener('click',()=>++window.supplementClicks,true)"
        )
        follow.click()
        expect(boxes).to_have_count(2)
        assert page.evaluate("window.supplementClicks") == 1
        expect(boxes.first.locator("textarea")).to_have_value(ANCHOR)
        expect(boxes.last.locator("textarea")).to_be_focused()
        expect(boxes.last.locator("select")).to_have_value("待确认")
        expect(modal.locator(".pm-question")).to_contain_text(QUESTIONS[0])
        expect(consent).to_be_disabled()
        boxes.last.locator("textarea").fill(NOTES[1].replace(" 17", "\n17"))
        boxes.last.locator("select").select_option("团队")
        shot("supplement")
        submit(1)
        # The menu must revalidate and enable a fresh grant without a dummy edit.
        page.click("#coachCommands > summary")
        page.click("#materialsMenu")
        expect(consent).to_be_enabled()
        expect(consent).not_to_be_checked()
        consent.check()
        boxes.last.locator("textarea").fill(NOTES[2])
        submit(2)
        page.locator(".project-citation").last.click()
        expect(modal.locator("article.pm-cited")).to_have_count(2)
        modal.get_by_text("重新核对后再问", exact=True).click()
        expect(boxes.last.locator("textarea")).to_have_value(NOTES[2])
        boxes.last.locator("textarea").fill(NOTES[3])
        shot("other-batch")
        submit(3)
        assert len(set(urls)) == 1
        assert len({item["client_token"] for item in received}) == 4
        page.screenshot(path=out / f"questions-{width}.png")
        api = page.context.request
        history = urls[0].removesuffix("/stream") + "/messages"
        messages = api.get(history).json()["items"]
        assert [m["content"] for m in messages[1::2]] == list(QUESTIONS)
        assert ANCHOR not in json.dumps(messages, ensure_ascii=False)
        replay = api.post(urls[0], headers={"Origin": origin}, data=stream[0])
        assert replay.ok and QUESTIONS[0] in replay.text()
        conflict = api.post(
            urls[0],
            headers={"Origin": origin},
            data={**stream[0], "project": stream[2]["project"]},
        )
        assert conflict.status == 409 and len(received) == 4
        # Account switches must reject a previously displayed shortcut.
        other = auth.create_user("OtherFixture", "synthetic-fixture")
        token = auth.create_session(other["id"])
        try:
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
            assert api.get(history).status == 404
            follow.click()
            expect(page.locator(".pm-follow")).to_have_count(0)
            expect(modal).not_to_be_visible()
            assert ANCHOR not in modal.text_content()
            assert not page.evaluate(
                "s => JSON.stringify([localStorage,sessionStorage]).includes(s)", ANCHOR
            )
        finally:
            auth.destroy_session(token)
        assert len(stream) == len(received) == 4 and not voices
        print(
            width,
            "4 confirmed and signed, scripted replies, replay, conflict, switch passed",
            flush=True,
        )


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Local fixture only")
    main(workflow, stage=31)
