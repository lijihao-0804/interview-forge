"""Local project interview from a pinned, public IF change. No real account or GitHub API.

python -m tests.coach_project_delivery_browser [--synthetic-loopback CONNECTION_JSON]
The optional fixture must be the disposable local Coach with synthetic providers.
"""

import hashlib
import json
import os
import re
import subprocess
import time
from contextlib import ExitStack, asynccontextmanager
from functools import cache
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from httpx import AsyncClient
from playwright.sync_api import expect

from interview_forge.ai.chat import project_context, voice_relay
from interview_forge.services import github_app, github_mcp
from tests import test_github_app as git_app
from tests.coach_materials_browser import main
from tests.coach_voice_practice import synthetic_pcm
from tests.test_ai_chat import parse_sse
from tests.test_coach_turns import Hub
from tests.test_coach_voice import PROGRESS, Echo
from tests.test_github_connections import persistent_fixture

PUBLIC_VERSION = "602a6117aa1e47caabee52c78041c899536fcdc7"
PUBLIC_CHANGE = "b8b3b561e01d8fa73fa3d3cd61ccc889081ce6c7"
SOURCE = "assets/coach-voice-worklet.js"
QUESTION = "如何验证一次短暂停顿前后，有声帧的间隔恰好为 180 毫秒时是否会通知恢复播放？"
CODE = "输出端对音频帧计算均方根。超过150/32768才视为有声，距上一次有声帧至少180毫秒才报告起声。"
CHANGE = "这次变更新增了恢复播报事件，首次起声和恢复播报用不同信号。未验证线上听感。"


@cache
def public_objects():
    # Both immutable objects are from the public project. Never read HEAD or a user file.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
    content = subprocess.check_output(
        ["git", "show", PUBLIC_VERSION + ":" + SOURCE], env=env
    )
    delta = subprocess.check_output(
        ["git", "show", "--format=", "--unified=1", PUBLIC_CHANGE, "--", SOURCE],
        env=env,
    ).decode("utf-8")
    assert b"level > 150/32768" in content and b"this.lastSound >= .18" in content
    assert "+      this.port.postMessage(this.started ? {resumed:true,level}" in delta
    return content, delta


def public_sample(fx):
    content, delta = public_objects()
    fx.add(SOURCE, content)
    item = {
        "sha": PUBLIC_CHANGE,
        "html_url": f"https://github.com/{git_app.REPO}/commit/{PUBLIC_CHANGE}",
        "commit": {"message": "Public audio change"},
        "files": [{"filename": SOURCE, "patch": delta[delta.index("@@ ") :]}],
    }
    root = git_app.ROOT
    fx.routes[
        root
        + f"/commits?sha={git_app.SHA}&path=assets%2Fcoach-voice-worklet.js&per_page=2"
    ] = [item]
    fx.routes[root + f"/commits/{PUBLIC_CHANGE}?per_page=12"] = item


def stub(binding):
    socket = Echo(binding)
    socket.response = [
        {"type": "transcript", "text": "开始面试。"},
        {"type": "answer", "text": QUESTION},
        synthetic_pcm(24000, 0.4),
        {"type": "done", "text": QUESTION, "intent": "tech", "practice": PROGRESS},
    ]
    return socket


def observe(stack, live, text, voice, events):
    original = AsyncClient.send
    upstream = voice_relay.upstream if live else stub

    async def monitor(client, request, *args, **kwargs):
        assert request.url.host == "127.0.0.1" and request.url.port == (
            18184 if live else 18084
        )
        if request.method == "POST" and request.url.path.endswith("/turns/stream"):
            assert not text
            payload = json.loads(request.content)
            assert set(payload) == {"input_text", "client_token", "learning_context"}
            assert payload["input_text"] == project_context.PROMPT
            grant = payload["learning_context"]
            assert len(grant["signature"]) == 64 and set(grant["facts"]) == {"project"}
            text.append(grant["facts"]["project"])
        return await original(client, request, *args, **kwargs)

    @asynccontextmanager
    async def watch(binding):
        async with upstream(binding) as ws:

            class Observer:
                async def recv(self):
                    packet = await ws.recv()
                    if isinstance(packet, str):
                        kind = json.loads(packet)["type"]
                        events.append(
                            kind
                            if kind
                            in {
                                "ready",
                                "transcript",
                                "answer",
                                "done",
                                "error",
                                "cancelled",
                            }
                            else "other"
                        )
                    return packet

                async def send(self, packet):
                    if (
                        isinstance(packet, str)
                        and json.loads(packet)["type"] == "interview"
                    ):
                        assert not voice
                        frame = json.loads(packet)
                        proof = frame.pop("proof")
                        assert proof["expires_at"] - proof["issued_at"] == 60
                        assert len(proof["signature"]) == 64
                        assert set(frame) == {
                            "type",
                            "consent",
                            "role",
                            "style",
                            "material",
                        }
                        assert frame["consent"] is True and frame["style"] == "project"
                        voice.append(
                            {
                                "material": frame["material"],
                                "scope_digest": proof["scope_digest"],
                            }
                        )
                    return await ws.send(packet)

            yield Observer()

    stack.enter_context(patch.object(AsyncClient, "send", monitor))
    stack.enter_context(patch.object(voice_relay, "upstream", watch))
    if not live:
        stack.enter_context(
            patch.object(Hub, "prefix", return_value="【S1】" + QUESTION)
        )
        stack.enter_context(
            patch.object(
                Hub,
                "complete",
                lambda self, rid: self.runs[rid].update(
                    status="SUCCEEDED", final_output=self.prefix()
                ),
            )
        )


def approve(page, modal, fx, width, shot):
    modal.locator("[data-tab=repo]").click()
    for label in ("保持关联", "同意本站只读访问"):
        check = modal.get_by_role("checkbox", name=label, exact=False)
        expect(check).not_to_be_checked()
        check.check()
    modal.get_by_text("连接 GitHub App", exact=True).click()
    link = modal.locator("a[href^='https://github.com/login/oauth/authorize']")
    state = parse_qs(urlsplit(link.get_attribute("href")).query)["state"][0]
    origin = page.url.split("/pages/")[0]
    assert origin.startswith("http://127.0.0.1:")
    page.goto(
        origin + "/api/chat/github/callback?state=" + state + "&code=" + git_app.CODE
    )
    expect(modal).to_contain_text("已保持关联")
    modal.locator("#materialsClose").click()
    page.reload()
    command = "读一下 Project，重点问语音播放和续播" if width == 1280 else "请先核验项目 Project 的语音播放和续播"
    if width == 390:
        command += "，岗位：音频开发"
    page.locator("#messageInput").fill(command)
    page.locator("#send").click()
    summary = modal.locator(".pm-summary")
    expect(summary).to_contain_text("【S2】待确认：提交：")
    if width == 390:
        expect(modal.get_by_role("textbox", name="语音面试岗位")).to_have_value("音频开发")
    draft = summary.inner_text()
    assert all(t in draft for t in ("0.18", "150/32768", "未验证上线效果"))
    assert len(fx.exchanges) == 1
    assert not any(
        t in draft for t in (SOURCE, PUBLIC_CHANGE[:9], git_app.REPO, "postMessage")
    )
    shot("prepared")
    # A synthetic reviewer checks both displayed excerpts before describing them.
    articles = modal.locator("#materialsReview > article")
    expect(articles).to_have_count(2)
    for i, (match, value) in enumerate(
        (("level > 150/32768", CODE), ("resumed:true", CHANGE))
    ):
        article = articles.nth(i)
        article.locator("summary").first.click()
        expect(article.locator("pre")).to_contain_text(match)
        article.locator("textarea").fill(value)
    consent = modal.locator("#projectConsent")
    expect(consent).not_to_be_checked()
    consent.check()
    priority = modal.get_by_role("combobox", name="优先核验的依据")
    priority.select_option("1")
    expect(summary).to_contain_text("【S1】待确认：提交：" + CHANGE)
    expect(consent).not_to_be_checked()
    expect(modal.get_by_text("请用文字追问", exact=True)).to_be_disabled()
    if width == 1280:
        priority.select_option("1")
    kind = "代码" if width == 1280 else "提交"
    expect(priority.locator("option:checked")).to_have_text("S1 · " + kind)
    approved = summary.inner_text()
    assert approved.startswith("【S1】待确认：" + kind + "：") and all(
        t in approved for t in [CODE, CHANGE]
    )
    consent.check()
    shot("approved")
    return approved


def speak(page, modal, approved, out, width, control):
    page.evaluate("""() => {
        const timer = window.onsetProbe = {};
        const send = WebSocket.prototype.send;
        WebSocket.prototype.send = function(packet) {
            if (typeof packet === 'string' && JSON.parse(packet).type === 'commit')
                timer.commit = performance.now();
            return send.call(this, packet);
        };
        window.AudioWorkletNode = class extends AudioWorkletNode {
            constructor(ctx, name, opts) {
                super(ctx, name, opts);
                if (name === 'forge-voice-output') this.port.addEventListener('message', e => {
                    if (e.data?.sound && !timer.first) timer.first = performance.now();
                });
            }
        };
    }""")
    modal.get_by_text("进入语音面试", exact=True).click()
    expect(page.locator("#voiceMaterial")).to_have_value(approved)
    if width == 390:
        expect(page.locator("#voiceRole")).to_have_value("音频开发")
    assert not page.is_checked("#voicePracticeConsent") and not control
    page.check("#voicePracticeConsent")
    page.click("#voiceAction")
    state = page.locator("#voiceState")
    expect(state).to_have_text("正在听", timeout=15000)
    page.wait_for_timeout(540)
    # Commit is a WebSocket frame. Wait for its outcome below, not for navigation.
    page.locator("#voiceAction").click(no_wait_after=True, timeout=18000)
    expect(state).to_have_text(
        re.compile("回答结束|本轮已停止|已收到文字回答"), timeout=26000
    )
    if state.inner_text().strip() != "回答结束":
        raise AssertionError("Voice first question did not play completely")
    answer = page.locator("#voiceAnswer").inner_text().strip()
    assert answer and "【S" not in answer
    assert page.locator("#voiceTranscript").inner_text().strip()
    page.screenshot(path=out / f"voice-{width}.png")
    with page.expect_response(
        lambda r: (
            r.url.endswith("/api/chat/voice")
            and r.request.method == "POST"
            and r.request.post_data_json.get("op") == "close"
        )
    ) as closed:
        page.click("#voiceClose")
    assert closed.value.ok
    expect(page.locator("#voicePanel")).not_to_be_visible()
    assert page.evaluate(
        "voiceTracks.length>0 && voiceTracks.every(t=>t.readyState==='ended') && !voiceMaterial.value"
    )
    onset = page.evaluate("Math.round(onsetProbe.first - onsetProbe.commit)")
    assert 0 <= onset < 120000
    return answer, onset


def workflow(page, out, width, info, stream, voices, shot):
    with ExitStack() as stack:
        fixture = git_app.GithubAppTests()
        fixture.setUp()
        stack.callback(fixture.doCleanups)
        stack.enter_context(persistent_fixture(fixture))
        stack.enter_context(patch.object(github_mcp, "enabled", return_value=True))
        github_app.time.time.side_effect = time.time
        public_sample(fixture)
        modal = page.locator("#materialsPanel")
        text, voice, urls, pcm, playback = [], [], [], [], []
        upstream_events = []
        observe(stack, bool(info), text, voice, upstream_events)
        page.on(
            "request",
            lambda r: (
                urls.append(r.url)
                if r.method == "POST" and r.url.endswith("/stream")
                else None
            ),
        )

        def listen(ws):
            ws.on(
                "framereceived",
                lambda f: pcm.append(len(f)) if isinstance(f, bytes) else None,
            )

            def sent(f):
                if isinstance(f, str) and json.loads(f)["type"] == "playback":
                    playback.append(json.loads(f)["first_sound_ms"])

            ws.on("framesent", sent)

        page.on("websocket", listen)
        approved = approve(page, modal, fixture, width, shot)
        assert not any((urls, stream, voices, text, voice))
        modal.get_by_text("请用文字追问", exact=True).click()
        citation = page.locator(".project-citation")
        expect(citation).to_be_visible(timeout=45000)
        expect(page.locator("#send")).to_be_enabled()
        assert len(stream) == len(text) == len(urls) == 1
        assert set(stream[0]) == {"message", "client_request_id", "project"}
        assert (
            stream[0]["project"]["consent"]
            and stream[0]["project"]["material"] == approved
        )
        assert (
            set(text[0]) == {"material", "scope_digest"}
            and text[0]["material"] == approved
        )
        assert re.fullmatch("[a-f0-9]{64}", text[0]["scope_digest"])
        api = page.context.request
        home = page.url.split("/pages/")[0]
        history = api.get(urls[0].removesuffix("/stream") + "/messages")
        assert history.ok
        messages = history.json()["items"]
        assert len(messages) == 2 and messages[0]["content"] == project_context.PROMPT
        answer = messages[1]["content"]
        bubble = page.locator(".message.assistant .bubble").last
        assert "【S1】" in answer and "【S1】" in bubble.inner_text()
        assert re.sub(r"\s+", "", answer) == re.sub(r"\s+", "", bubble.inner_text())
        page.screenshot(path=out / f"text-{width}.png")
        replay = api.post(urls[0], data=stream[0], headers={"Origin": home})
        assert replay.ok
        events = parse_sse(replay.text())
        assert events[-1][0] == "message.done"
        deltas = "".join(
            data["delta"] for event, data in events if event == "message.delta"
        )
        assert deltas == answer or answer in json.dumps(
            events[-1][1], ensure_ascii=False
        )
        assert approved not in history.text() and "scope_digest" not in replay.text()
        citation.click()
        expect(modal).to_contain_text("这次发送的事实")
        expect(modal.locator("article.pm-cited").first).to_contain_text("S1")
        shot("sources")
        modal.get_by_text("重新核对后再问", exact=True).click()
        expect(modal.locator("#projectConsent")).not_to_be_checked()
        modal.locator("#projectConsent").check()
        try:
            spoken, onset = speak(page, modal, approved, out, width, voices)
        except Exception:
            with (out / f"interrupted-{width}.json").open(
                "x", encoding="utf8"
            ) as report:
                json.dump(
                    {
                        "phase": "voice",
                        "width": width,
                        "upstream": upstream_events,
                        "same_scope": voice == text,
                        "pcm_bytes": sum(pcm),
                        "text_calls": len(text),
                        "voice_calls": len(voice),
                    },
                    report,
                )
            if page.locator("#voicePanel").is_visible():
                page.screenshot(path=out / f"interrupted-{width}.png")
                page.click("#voiceClose")
            raise
        assert upstream_events[-1] == "done"
        assert (
            len(voices) == 1
            and "proof" not in voices[0]
            and "scope_digest" not in voices[0]
        )
        assert voice == text and len(text) == 1 and sum(pcm) > 0
        expect(citation).to_have_count(0)
        page.click("#coachCommands summary")
        page.click("#materialsMenu")
        modal.locator("[data-tab=repo]").click()
        modal.get_by_text("断开本站授权", exact=True).click()
        expect(modal).not_to_be_visible()
        assert not page.locator("#materialsReview").inner_text()
        assert page.evaluate(
            "s=>![localStorage,sessionStorage].some(x=>JSON.stringify(x).includes(s))",
            CODE,
        )
        assert len(text) == len(voice) == len(stream) == 1
        for value in [answer, spoken]:
            assert not any(
                t in value for t in (SOURCE, PUBLIC_CHANGE[:9], git_app.REPO)
            )
        result = {
            "width": width,
            "mock_github": True,
            "mock_coach": not bool(info),
            "signed_text": True,
            "signed_voice": True,
            "first_fact": "code" if width == 1280 else "commit",
            "text_calls": len(text),
            "voice_calls": len(voice),
            "evidence_count": 2,
            "s1_cited": True,
            "same_scope": True,
            "replay": True,
            "disconnected": True,
            "output_bytes": sum(pcm),
            "first_sound_ms": onset,
            "reported_ms": playback[0] if playback else None,
            "upstream": upstream_events,
            "text_sha256": hashlib.sha256(answer.encode()).hexdigest(),
            "voice_sha256": hashlib.sha256(spoken.encode()).hexdigest(),
        }
        with (out / f"delivery-{width}.json").open("x", encoding="utf8") as report:
            json.dump(result, report, indent=2)
        print(result, flush=True)


if __name__ == "__main__":
    public_objects()
    with patch.dict(os.environ, IF_VOICE_ENABLED="1"):
        main(workflow, stage=7)
