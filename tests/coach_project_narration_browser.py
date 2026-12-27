"""Chrome, disposable IF and mock Coach. No external connections or real materials."""

from __future__ import annotations

import hmac
import json
import os
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import expect

from interview_forge.ai.chat import coach_learning, project_context
from interview_forge.services import auth
from tests import coach_materials_browser as site
from tests.test_coach_turns import Hub

CASES = {
    1280: (
        "我们团队的分拣项目共到货 92 箱，抽查 24 箱。约好当班合格至少 21 箱，返工最多 2 箱。",
        "我们当班最后一张表上，合格的实际是二十一箱，返工的有三箱。",
        "我只核对了签收时间，没有参与返工。",
    ),
    390: (
        "我们团队在归档项目抽了二十卷。原定当天上架不少于十八卷，缺页至多一卷。",
        "我们复核了当天记录，上架的是十八卷。刚才说缺页两卷不对，实际缺页一卷。",
        "我负责抽样，补页工作由其他同事完成。",
    ),
}
ANSWERS = (
    "【S1】怎样核对当班的两项实测？",
    "【S2】哪份记录能确认第二项？",
    "【S3】你负责哪一步，怎么验证？",
)


def workflow(manual):
    def flow(page, out, width, info, stream, voices, shot):
        assert info is None and urlsplit(page.url).hostname == "127.0.0.1"
        origin = page.url.split("/pages/")[0]
        page.set_default_timeout(16000)
        modal = page.locator("#materialsPanel")
        approve = modal.locator("#projectConsent")
        send = modal.get_by_text("请用文字追问", exact=True)
        field = page.locator("#messageInput")
        follow = page.locator(".pm-supplement")
        articles = modal.locator("#materialsReview > article")
        facts = CASES[width]
        grants = []
        targets = []
        counts = []
        denied = []
        tag = "manual" if manual else "spoken"
        expect(modal).to_be_visible()
        page.locator("#materialsClose").click()
        page.on(
            "request",
            lambda r: (
                denied.append(True)
                if not (r.method == "GET" and r.url.endswith("/intent"))
                and any(
                    s in r.url
                    for s in (
                        "/api/chat/github",
                        "/api/chat/documents",
                        "/api/chat/space",
                        "/intent",
                        "/api/chat/voice/panel",
                    )
                )
                else None
            ),
        )
        page.evaluate("""() => {
          window.presses = [0,0,0];
          document.addEventListener('click',e=>{
            if (!e.isTrusted) return;
            if (e.target.closest('button')) presses[0]++;
            if (e.target.id==='projectConsent') presses[1]++;
          },true);
          document.addEventListener('change',e=>{
            if(e.target.closest('#materialsReview > article select')) presses[2]++;
          },true);
        }""")

        def packet(i):
            return "".join(
                f"【S{j + 1}】{'团队' if j < 2 else '本人'}：{s}"
                for j, s in enumerate(facts[: i + 1])
            )

        def frames(hub):
            i = len(grants)
            body = hub.sent[-1]
            assert set(body) == {"client_token", "learning_context", "input_text"}
            assert body["input_text"] == project_context.PROMPT
            grant = dict(body["learning_context"])
            signature = grant.pop("signature")
            assert hmac.compare_digest(
                signature,
                hmac.digest(
                    b"learning-fixture-" * 3,
                    b"coach-learning-v1\n" + coach_learning._json(grant),
                    "sha256",
                ).hex(),
            )
            assert grant["facts"] == {"project": {"material": packet(i)}}
            assert [(str(s), c) for s, c in hub.threads] == [
                (grant["subject_id"], grant["conversation_id"])
            ]
            assert (
                grant["client_token"] == body["client_token"]
                and grant["expires_at"] - grant["issued_at"] == 60
            )
            grants.append(grant)
            return [(3, "message.delta", {"delta": ANSWERS[i]})]

        def complete(hub, rid):
            hub.runs[rid].update(
                status="SUCCEEDED", final_output=ANSWERS[len(grants) - 1]
            )

        def submit(text):
            field.fill(text)
            page.locator("#send").click()

        if not manual:
            expect(page.locator("#planOpen")).to_be_visible()
            # Even the explicit planning dialog must not copy a narration.
            for draft in (facts[0], "项目口述：" + facts[0]):
                field.fill(draft)
                page.locator("#planOpen").click()
                expect(page.locator("#planPanel")).to_be_visible()
                expect(page.locator("#planGoal")).to_be_empty()
                expect(page.locator("#planQuick")).to_be_hidden()
                expect(page.locator("#planConfirm")).to_be_disabled()
                page.locator("#planClose").click()
                expect(field).to_have_value(draft)
            field.fill("我负责测试，怎么说明自己的贡献？")
            expect(page.locator("#projectDraft")).to_be_hidden()
            # Numeric spelling must not switch from manual facts to GitHub or
            # send a prompt without showing the per-turn consent controls.
            for sample in (
                "我们团队的验收项目要求复核至少 18 件，遗漏最多 2 件。请根据这段经历追问我。",
                "我们团队的验收项目要求复核至少十八件，遗漏最多两件。请根据这段经历追问我。",
                "不要读取我的仓库，用我口述的这段项目经历追问我：我们团队核验了 30 件。",
                "项目口述：团队在当天完成了八份回访。",
            ):
                submit(sample)
                expect(articles).to_have_count(1)
                expect(articles.first.locator("select")).to_have_value("团队")
                expect(approve).not_to_be_checked()
                expect(send).to_be_disabled()
                page.locator("#materialsClear").click()
                expect(modal).not_to_be_visible()
                assert not stream and not voices and not denied
            # A supplement cannot silently start a project or fall back to chat.
            submit("项目补充：我们提交了本轮汇总。")
            expect(field).to_have_value("项目补充：我们提交了本轮汇总。")
            assert not stream and not voices
            # An edit during the material-scope check must neither be lost nor submitted.
            held = []
            page.route(
                "**/api/chat/materials",
                lambda route: (held.append(route), page.evaluate("window.held=true")),
                times=1,
            )
            submit("项目口述：" + facts[0])
            page.wait_for_function("window.held")
            field.fill("修改后的本地草稿")
            with page.expect_response(lambda r: r.url.endswith("/materials")):
                held[0].continue_()
            expect(field).to_have_value("修改后的本地草稿")
            expect(modal).not_to_be_visible()
            # A refusal to read any source uses the local fact panel only.
            submit("不要读我的仓库，用我口述的这段项目经历追问我：" + facts[0])
            expect(articles).to_have_count(1)
            expect(articles.last.locator("select")).to_have_value("团队")
            approve.check()
            articles.last.locator("textarea").fill(facts[2])
            expect(approve).not_to_be_checked()
            expect(articles.last.locator("select")).to_have_value("待确认")
            page.locator("#materialsClear").click()
            assert not stream and not voices and not denied
            expect(modal).not_to_be_visible()
        with (
            patch.object(Hub, "message_frames", frames),
            patch.object(Hub, "complete", complete),
        ):
            for i, s in enumerate(facts):
                page.evaluate("window.presses=[0,0,0]")
                if manual:
                    expect(page.locator("#projectDraft")).to_be_hidden()
                    if not i:
                        page.locator("#materialsOpen").click()
                        modal.get_by_text("手动补充事实", exact=True).click()
                    else:
                        follow.click()
                    expect(articles).to_have_count(i + 1)
                    articles.last.locator("textarea").fill(s)
                else:
                    if i == 1 or (width == 390 and not i):
                        field.fill(s)
                        action = page.locator("#projectDraft")
                        expect(action).to_have_text(
                            "用这段补充上轮" if i else "用这段练面试"
                        )
                        expect(action).to_be_visible()
                        shot(tag + "-offer-" + str(i + 1))
                        action.click()
                    else:
                        submit(
                            ("项目补充：" + s) if i else s + "请根据这段经历追问我。"
                        )
                    expect(articles).to_have_count(i + 1)
                    expect(field).to_be_empty()
                box = articles.last
                expect(box.locator("textarea")).to_have_value(s)
                if i:
                    expect(box.locator("blockquote")).to_contain_text(ANSWERS[i - 1])
                who = box.locator("select")
                if manual or i == 2:
                    expect(who).to_have_value("待确认")
                    who.select_option("团队" if i < 2 else "本人")
                expect(approve).not_to_be_checked()
                expect(send).to_be_disabled()
                assert modal.locator(".pm-summary").inner_text() == packet(i)
                assert len(stream) == i and not voices and not denied
                approve.check()
                expect(send).to_be_enabled()
                shot(tag + "-approved-" + str(i + 1))
                with page.expect_response(lambda r: r.url.endswith("/stream")) as resp:
                    send.click()
                assert resp.value.ok
                targets.append(resp.value.url)
                expect(page.locator(".message.assistant .bubble").last).to_have_text(
                    ANSWERS[i]
                )
                expect(page.locator("#send")).to_be_enabled()
                expect(follow).to_have_count(1)
                expect(follow).to_be_in_viewport(ratio=0.95)
                assert stream[i]["project"]["consent"] is True and stream[i]["project"][
                    "material"
                ] == packet(i)
                counts.append(page.evaluate("window.presses.slice()"))
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                )
            assert len(grants) == 3 and len({g["conversation_id"] for g in grants}) == 1
            assert (
                len({g["client_token"] for g in grants}) == 3 and len(set(targets)) == 1
            )
            url = targets[-1]
            api = page.context.request
            hist = url.removesuffix("/stream") + "/messages"
            items = api.get(hist).json()["items"]
            assert [r["content"] for r in items[1::2]] == list(ANSWERS)
            assert not any(t in json.dumps(items, ensure_ascii=False) for t in facts)
            assert (
                api.post(url, headers={"Origin": origin}, data=stream[2]).ok
                and len(grants) == 3
            )
            assert api.get(hist).json()["items"] == items
            if not manual:
                # Switch real synthetic login with the next review in flight.
                held = []
                page.route(
                    "**/api/chat/materials",
                    lambda r: (held.append(r), page.evaluate("window.held2=true")),
                    times=1,
                )
                submit("项目补充：我们需要再核对一次记录。")
                page.wait_for_function("window.held2")
            other = auth.create_user("NarrationPeer", "only-the-local-fixture")
            peer = auth.create_session(other["id"])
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
                if not manual:
                    held[0].continue_()
                    expect(follow).to_have_count(0)
                    expect(field).to_be_empty()
                    expect(modal).not_to_be_visible()
                assert api.get(hist).status == 404
                assert api.post(
                    url, headers={"Origin": origin}, data=stream[0]
                ).status in {403, 404}
                assert len(grants) == 3
                page.reload()
                expect(page.locator("#send")).to_be_enabled(timeout=24000)
                assert not any(t in page.locator("body").text_content() for t in facts)
                assert not page.evaluate(
                    "facts=>facts.some(x=>JSON.stringify([localStorage,sessionStorage]).includes(x))",
                    facts,
                )
                assert not denied and not voices
            finally:
                auth.destroy_session(peer)
            assert api.get(hist).status == 401
        assert counts == (
            [[3, 1, 1], [2, 1, 1], [2, 1, 1]]
            if manual
            else [[2, 1, 0], [2, 1, 0], [2, 1, 1]]
        ), counts
        print(width, tag, counts, flush=True)
        with (out / f"{tag}-{width}.json").open("x", encoding="utf8") as f:
            json.dump(
                dict(
                    clicks=counts,
                    steps=[
                        {
                            "input_text": project_context.PROMPT,
                            "material": g["facts"]["project"]["material"],
                        }
                        for g in grants
                    ],
                ),
                f,
                ensure_ascii=False,
            )

    return flow


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 1:
        raise SystemExit("Local fixtures only.")
    for manual in (False, True):
        with patch.dict(
            os.environ,
            IF_COACH_PROJECT_NARRATION="0" if manual else "1",
            IF_COACH_INTENT_ENABLED="1",
        ):
            site.main(workflow(manual), stage=28)
