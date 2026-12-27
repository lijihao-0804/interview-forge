"""Local Chrome, genuine loopback WebSockets, synthetic user and Chrome fake microphone only."""
from __future__ import annotations

import argparse
import hmac
import json
import math
import os
import re
import secrets
import socket
import struct
import threading
import time
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import uvicorn
from fastapi import FastAPI, Request, Response, WebSocket
from playwright.sync_api import expect, sync_playwright

from interview_forge.api.app import app
from interview_forge.services.auth import connect_auth
from tests.test_ai_chat import AIChatContractTests

SHOTS = Path("output/playwright/coach-voice")
INTERVIEWS = {
    1280: (
        ("请考我数据库的事务隔离级别。", "在读已提交级别，同一事务两次读同一行，结果可能不同吗？"),
        ("可能，另一个事务在两次读取之间提交了修改。", "对，这就是不可重复读。怎样让两次快照读看到相同的值？"),
    ),
    390: (
        ("请追问我如何防止订单重复提交。", "模拟订单项目里，两个请求同时到达，你怎么防止重复下单？"),
        ("我给请求分配幂等键，再用唯一索引防重。", "如果订单已创建但响应丢失，重试时怎样返回原订单？"),
    ),
}
CONTROLS = {"commit": {"type"}, "cancel": {"type"}, "playback": {"type", "first_sound_ms"},
            "mute": {"type", "local_silence_ms"}}
TRANSCRIPTS = {
    1280: (
        ("口语", "HTTP/2 复用 TCP 连接，丢包会不会影响别的流？", "同一 TCP 连接上的流可能一起等待重传。"),
        ("前提", "volatile 能保证 i++ 原子性，对吧？", "不能。可见性不能保证复合操作的原子性。"),
    ),
    390: (
        ("跨行业", "请深挖冷链仓储项目，先问我药箱温控告警怎么做。", "传感器断网后补报，你怎么识别重复告警？"),
        ("纠正", "刚才说错了，不是每秒 50 次，是每分钟 15 次。", "按每分钟 15 次算，需要允许突发吗？"),
    ),
}


@contextmanager
def serve(application):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        config = uvicorn.Config(application, lifespan="off", access_log=False,
                                log_level="critical", ws_max_size=65536)
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(.025)
            assert server.started
            yield sock.getsockname()[1]
        finally:
            server.should_exit = True
            thread.join(5)
            assert not thread.is_alive()


class Hub:
    def __init__(self, key):
        self.app = FastAPI()
        self.threads = {}
        self.requests = set()
        self.turns = []
        self.bindings = []
        self.binds = []
        self.script = None
        self.continuous_audio = None
        self.practice_brief = None
        self.progress = None
        self.on_commit = None
        path = "/api/v1/coach/conversations/{cid}"

        def check(req, cid):
            assert not req.query_params and "origin" not in req.headers and "cookie" not in req.headers
            assert req.headers["authorization"] == "Bearer " + key
            return UUID(req.headers["x-coach-subject"]), UUID(cid)

        @self.app.put(path)
        async def bind(request: Request, cid: str):
            assert not await request.body()
            pair = check(request, cid)
            self.binds.append(pair)
            tid = self.threads.setdefault(pair, str(uuid4()))
            return {"conversation_id":cid, "thread_id":tid}

        @self.app.delete(path)
        async def revoke(request: Request, cid: str):
            self.threads.pop(check(request, cid), None)
            return Response(status_code=204)

        @self.app.websocket(path + "/voice")
        async def turn(ws: WebSocket, cid: str):
            pair = check(ws, cid)
            binding = (*pair, self.threads[pair])
            index = self.bindings.count(binding)
            self.bindings.append(binding)
            script = self.script
            if not script and not self.on_commit:
                prompt, answer = self.interview[max(0, index - 1)]
            token = ws.headers["x-voice-request"]
            assert re.fullmatch("[0-9a-f]{32}", token) and token not in self.requests
            self.requests.add(token)
            result = {"samples":0, "commit":0, "cancel":0}
            self.turns.append(result)
            if script and script[0] == "budget":
                await ws.send_denial_response(Response("do-not-expose", status_code=429))
                return
            await ws.accept()
            await ws.send_json({"type":"ready","input_rate":16000,"output_rate":24000})
            if self.practice_brief is not None:
                submitted = await ws.receive_json()
                if self.practice_brief["material"].startswith("【S"):
                    proof = submitted.pop("proof")
                    signature = proof.pop("signature")
                    assert set(proof) == {"issued_at", "expires_at"}
                    assert proof["expires_at"] - proof["issued_at"] == 60
                    record = {**proof, "subject_id":str(pair[0]), "conversation_id":cid,
                              "request_key":token, "frame":submitted}
                    body = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                    expected = hmac.digest(b"voice-fixture-" * 3, b"coach-voice-material-v1\n" + body.encode(), "sha256")
                    assert hmac.compare_digest(signature, expected.hex())
                if submitted != self.practice_brief:
                    raise AssertionError("incorrect opt-in frame")
                del submitted
                result["opt_in"] = 1
            while True:
                frame = await ws.receive()
                if frame["type"] == "websocket.disconnect":
                    return
                pcm = frame.get("bytes")
                if pcm:
                    assert 0 < len(pcm) <= 3200 and len(pcm) % 2 == 0
                    if self.continuous_audio is not None:
                        result["max_packet"] = max(result.get("max_packet", 0), len(pcm))
                        if result["samples"] < 6400:
                            result["head_peak"] = max(result.get("head_peak", 0), max(map(abs, memoryview(pcm).cast("h"))))
                    result["samples"] += len(pcm) // 2
                    continue
                control = json.loads(frame["text"])
                if self.continuous_audio is not None and control["type"] == "commit" and "endpoint_ms" in control:
                    assert set(control) == {"type","endpoint_ms"}
                    result["endpoint_ms"] = control["endpoint_ms"]
                else:
                    assert set(control) == CONTROLS[control["type"]]
                if control["type"] == "commit":
                    result["commit"] += 1
                    assert result["commit"] == 1 and result["samples"] > 0
                    if self.on_commit:
                        return await self.on_commit(ws, result)
                    if script:
                        mode, prompt, answer = script
                        await ws.send_json({"type":"transcript","text":"初步转写"})
                        await ws.send_json({"type":"transcript","text":prompt})
                        await ws.send_json({"type":"answer","text":"尚未完成"})
                        if mode == "disconnect":
                            await ws.close(code=1011)
                        elif mode == "error":
                            await ws.send_json({"type":"error","code":"do-not-expose"})
                        else:
                            if mode == "broken-playback":
                                await ws.send_bytes(b"\x11\x01" * 1200)
                            done = {"type":"done","intent":"tech","text":answer}
                            if self.progress is not None:
                                done["practice"] = self.progress
                            await ws.send_json(done)
                        return
                    await ws.send_json({"type":"transcript","text":prompt})
                    await ws.send_json({"type":"answer","text":answer})
                    if self.continuous_audio is not None:
                        for chunk in self.continuous_audio:
                            await ws.send_bytes(chunk)
                        continue
                    tone = b"".join(struct.pack("<h", int(3100 * math.sin(i * .12))) for i in range(4800))
                    for _ in range(6):
                        await ws.send_bytes(tone)
                elif control["type"] == "cancel":
                    result["cancel"] += 1
                    return
                elif control["type"] == "playback":
                    assert "first" not in result
                    result["first"] = control["first_sound_ms"]
                    if index > 0:
                        await ws.send_json({"type":"done","intent":"tech","text":answer})
                        return


def open_browser_context(browser, origin, site, width):
    ctx = browser.new_context(viewport={"width":width,"height":840}, locale="zh-CN")
    ctx.add_cookies([{"url":origin, "name":"forge_session", "value":site.token, "httpOnly":True}])
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin+"/") else r.abort())
    ctx.add_init_script("""{
      const get = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      window.voiceTracks = [];
      navigator.mediaDevices.getUserMedia = async opts => {
        const s = await get(opts);
        voiceTracks.push(...s.getTracks());
        return s;
      };
    }""")
    return ctx


def run(browser, origin, site, width, hub):
    if hub:
        hub.interview = INTERVIEWS[width]
        offset = len(hub.bindings)
        bind_count = len(hub.binds)
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(8500)
    errors = []
    observations = []
    def socket_open(ws):
        assert ws.url.endswith("/api/chat/voice/stream")
        counts = {"audio":0, "commit":0, "cancel":0}
        observations.append(counts)

        def observe(frame):
            if isinstance(frame, bytes):
                assert 0 < len(frame) <= 3200 and len(frame) % 2 == 0
                counts["audio"] += len(frame)
                return
            msg = json.loads(frame)
            assert set(msg) == ({"type", "ticket"} if msg["type"] == "start" else CONTROLS[msg["type"]])
            if msg["type"] in ("commit", "cancel"):
                counts[msg["type"]] += 1
            if msg["type"] == "playback":
                assert "first" not in counts
                counts["first"] = msg["first_sound_ms"]
        ws.on("framesent", observe)
    page.on("websocket", socket_open)
    page.on("pageerror", lambda exc:errors.append(type(exc).__name__))
    url = origin + "/pages/ai-assistant.html"
    page.goto(url)
    voice = page.locator("#voicePanel")
    action = page.locator("#voiceAction")
    state = page.locator("#voiceState")
    active = lambda: page.evaluate("voiceTracks.filter(t=>t.readyState==='live').length")
    def shot(name):
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert voice.evaluate("e=>e.scrollWidth<=e.clientWidth")
        prefix = "" if hub else "integrated-"
        page.screenshot(path=SHOTS/f"{prefix}{name}-{width}.png")
    page.locator("#voiceOpen").wait_for()
    page.screenshot(path=SHOTS/f"entry-{width}.png")
    page.locator("#voiceOpen").click()
    expect(action).to_have_text("同意并开始说话")
    for term in ("八股问答", "项目深挖", "生产数据", "最近一道", "关闭面板即撤销"):
        expect(page.locator("#voiceIntro")).to_contain_text(term)
    expect(action).to_be_in_viewport(ratio=1)
    assert page.evaluate("voiceTracks.length===0")
    shot("consent")
    rounds = 3 if hub else 2
    for i in range(rounds):
        action.click()
        expect(state).to_have_text("正在听", timeout=15000)
        expect(page.locator("#voiceIntro")).to_be_hidden()
        if i == 2:
            expect(page.locator("#voiceAnswer")).to_have_text(hub.interview[0][1])
            expect(page.locator("#voiceTranscript")).to_be_hidden()
        else:
            expect(page.locator("#voiceAnswer")).to_be_hidden()
        assert active()==1
        page.wait_for_timeout(480)
        shot("respond" if i == 2 else "record")
        # The loopback answer can arrive between Playwright polls. Observe
        # actual DOM transitions rather than extending the fake response.
        state.evaluate("""el => {
          window.thinking = null;
          const changes = new MutationObserver(records => {
            for (const m of records) for (const node of m.addedNodes) {
              if (node.textContent !== '正在思考') continue;
              window.thinking = {live:voiceTracks.filter(t=>t.readyState==='live').length};
              changes.disconnect();
            }
          });
          changes.observe(el, {childList:true});
        }""")
        action.click()
        page.wait_for_function("window.thinking !== null", timeout=5000)
        assert page.evaluate("window.thinking.live") == 0
        assert active()==0
        if i==0:
            expect(state).to_have_text("正在回答")
            page.wait_for_function("document.querySelector('.voice-wave').style.getPropertyValue('--volume') > 0")
            if hub:
                shot("play")
            action.click()
            expect(state).to_have_text("已打断")
            assert active()==0
            page.wait_for_timeout(300)
            if hub:
                assert hub.turns[-1]["cancel"]==1 and "first" in hub.turns[-1]
        else:
            expect(state).to_have_text("回答结束",timeout=60000)
            assert page.locator("#voiceAnswer").inner_text().strip()
            assert page.locator("#voiceTranscript").inner_text().strip()
            expect(action).to_have_text("继续回答")
            if hub:
                prompt, answer = hub.interview[i-1]
                expect(page.locator("#voiceTranscript")).to_have_text(prompt)
                expect(page.locator("#voiceAnswer")).to_have_text(answer)
            else:
                assert page.locator("#voiceTranscript").inner_text().strip()=="什么是死锁？"
                assert "死锁" in page.locator("#voiceAnswer").inner_text()
            shot("followup" if i == 2 else "done")
    print("Chrome observations",width,observations,flush=True)
    assert len(observations)==rounds and all(c["audio"] >= 3200 and c["commit"] == 1 for c in observations)
    assert [c["cancel"] for c in observations] == [1] + [0] * (rounds - 1)
    if hub:
        current = hub.bindings[offset:]
        assert len(current) == rounds and len(set(current)) == 1
        assert hub.binds[bind_count:] == [current[0][:2]]
        assert len(hub.requests) == len(hub.bindings)
        for previous in hub.bindings[:offset]:
            assert current[0][0] == previous[0] and current[0][1] != previous[1] and current[0][2] != previous[2]
        print("Single subject, conversation and thread per panel, distinct requests", rounds, flush=True)
    if width == 1280:
        other=ctx.new_page()
        other.goto(url)
        other.locator("#voiceOpen").click()
        expect(other.locator("#voiceAction")).to_have_text("撤销语音授权")
        other.locator("#voiceAction").click()
        expect(voice).not_to_be_visible()
        expect(other.locator("#voicePanel")).not_to_be_visible()
        other.close()
    else:
        page.locator("#voiceRevoke").click()
    expect(voice).not_to_be_visible()
    assert not active() and not errors
    for _ in range(60):
        page.wait_for_timeout(50)
        with closing(connect_auth()) as db:
            if not db.execute("SELECT 1 FROM coach_voice_panels").fetchone() and not db.execute(
                    "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
            ).fetchone():
                break
    else:
        raise AssertionError("outstanding consent or revocation")
    assert not hub or not hub.threads
    page.locator("#voiceOpen").click()
    expect(action).to_have_text("同意并开始说话")
    assert not active() and not page.locator("#voiceAnswer").inner_text()
    assert not page.locator("#voiceTranscript").inner_text()
    page.locator("#voiceClose").click()
    expect(voice).not_to_be_visible()
    ctx.close()
    print("Chrome", width, "ok, no live mic or pending consent",flush=True)


def check_transcripts(browser, origin, site, width, hub):
    """Real local site. Only the upstream voice responses are scripted."""
    assert hub is not None
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(8000)
    errors, posts = [], []
    page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
    page.goto(origin+"/pages/ai-assistant.html")
    panel, action = page.locator("#voicePanel"), page.locator("#voiceAction")
    transcript, answer = page.locator("#voiceTranscript"), page.locator("#voiceAnswer")
    page.locator("#voiceOpen").wait_for()
    page.on("request", lambda r: posts.append(urlsplit(r.url).path) if r.method == "POST" else None)
    count = len(hub.requests)

    def start():
        page.locator("#voiceOpen").click()
        expect(action).to_have_text("同意并开始说话")
        assert not transcript.text_content() and not answer.text_content()

    def submit(script):
        hub.script = script
        action.click()
        expect(page.locator("#voiceState")).to_have_text("正在听")
        page.wait_for_timeout(330)
        action.click()
        assert page.evaluate("voiceTracks.every(t=>t.readyState==='ended')")

    def released():
        for _ in range(80):
            with closing(connect_auth()) as db:
                if not hub.threads and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone() and not db.execute(
                    "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
                ).fetchone():
                    return
            page.wait_for_timeout(50)
        raise AssertionError("voice consent not released")

    start()
    for index, (label, prompt, reply) in enumerate(TRANSCRIPTS[width]):
        if index:
            page.evaluate("() => { AudioBufferSourceNode.prototype.start = () => { throw Error('no playback'); }; }")
        submit(("broken-playback" if index else "text-only", prompt, reply))
        expect(page.locator("#voiceState")).to_have_text("已收到文字回答")
        assert transcript.text_content() == prompt and answer.text_content() == reply, label
        assert not transcript.locator("*").count() and not answer.locator("*").count()
        assert panel.evaluate("e=>e.scrollWidth<=e.clientWidth && document.documentElement.scrollWidth<=innerWidth")
        expect(action).to_be_in_viewport(ratio=1)
        page.screenshot(path=SHOTS/f"transcript-{width}-{index}.png")

    # Emulate a second device revoking without a local storage event.
    url = origin+"/api/chat/voice"
    scope = ctx.request.get(url).json()["scope"]
    assert ctx.request.post(url,headers={"origin":origin},data={"op":"revoke","scope":scope}).ok
    page.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(panel).not_to_be_visible()
    assert not transcript.text_content() and not answer.text_content()
    released()
    start()
    submit(("disconnect" if width == 390 else "error", "不要读取历史或学习数据。", "未确认"))
    expect(page.locator("#voiceState")).to_have_text("本轮已停止")
    assert not transcript.text_content() and not answer.text_content()
    assert "不会自动重发" in panel.inner_text() and "do-not-expose" not in panel.inner_text()
    released()
    assert len(hub.requests) == count+3 and not errors
    assert posts and set(posts) == {"/api/chat/voice"}
    page.screenshot(path=SHOTS/f"voice-error-{width}.png")
    action.click()
    expect(panel).not_to_be_visible()
    start()
    hub.script = ("budget", "", "")
    action.click()
    expect(page.locator("#voiceHelp")).to_contain_text("语音额度不足或上次打断正在核算")
    released()
    assert page.evaluate("voiceTracks.every(t=>t.readyState==='ended')")
    assert len(hub.requests) == count+4 and not errors
    assert "改用文字" in panel.inner_text() and "do-not-expose" not in panel.inner_text()
    assert not transcript.text_content() and not answer.text_content()
    assert panel.evaluate("e=>e.scrollWidth<=e.clientWidth && document.documentElement.scrollWidth<=innerWidth")
    expect(action).to_be_in_viewport(ratio=1)
    page.screenshot(path=SHOTS/f"voice-budget-{width}.png")
    action.click()
    expect(panel).not_to_be_visible()
    ctx.close()
    print("Chrome transcript, text fallback, withdrawal and failure", width, "passed", flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--connection", type=Path, help="Local AgentHub FakeProvider descriptor outside the repo")
    mode.add_argument("--transcripts", action="store_true", help="Offline display, withdrawal and error checks")
    parser.add_argument("--width", type=int, choices=(390,1280))
    args = parser.parse_args()
    SHOTS.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        if args.connection:
            connection = json.loads(args.connection.read_text(encoding="utf-8-sig"))
            address = urlsplit(connection["base_url"])
            assert (address.scheme == "http" and address.netloc == "127.0.0.1:18184"
                    and not address.query and not address.fragment)
            key = connection["token"]
            del connection
        else:
            key = secrets.token_hex(32)
        assert re.fullmatch("[a-zA-Z0-9_./+=~-]{32,512}",key)
        hub = None if args.connection else Hub(key)
        port = address.port if args.connection else stack.enter_context(serve(hub.app))
        pw = stack.enter_context(sync_playwright())
        flags = ["--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream","--mute-audio"]
        browser = pw.chromium.launch(channel="chrome",headless=True,args=flags)
        stack.callback(browser.close)
        os.environ.update(IF_CHAT_BACKEND="agenthub",IF_VOICE_ENABLED="1",IF_COACH_TOKEN=key,
                          IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        for width in ([args.width] if args.width else [1280,390]):
            check = check_transcripts if args.transcripts else run
            check(browser, origin, site, width, hub)
        if hub:
            print("synthetic observations",hub.turns)


if __name__ == "__main__":
    main()
