"""Local Chrome, genuine loopback WebSockets, synthetic user and Chrome fake microphone only."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import re
import secrets
import socket
import struct
import threading
import time
from contextlib import closing, contextmanager, ExitStack
from pathlib import Path
from uuid import UUID, uuid4

import uvicorn
from fastapi import FastAPI, Request, Response, WebSocket
from playwright.sync_api import sync_playwright, expect

from interview_forge.api.app import app
from interview_forge.services.auth import connect_auth
from tests.test_ai_chat import AIChatContractTests

SHOTS = Path("output/playwright/coach-voice")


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
        path = "/api/v1/coach/conversations/{cid}"

        def check(req, cid):
            assert not req.query_params and "origin" not in req.headers and "cookie" not in req.headers
            assert req.headers["authorization"] == "Bearer " + key
            return UUID(req.headers["x-coach-subject"]), UUID(cid)

        @self.app.put(path)
        async def bind(request: Request, cid: str):
            assert not await request.body()
            tid = self.threads.setdefault(check(request, cid), str(uuid4()))
            return {"conversation_id":cid, "thread_id":tid}

        @self.app.delete(path)
        async def revoke(request: Request, cid: str):
            self.threads.pop(check(request, cid), None)
            return Response(status_code=204)

        @self.app.websocket(path + "/voice")
        async def turn(ws: WebSocket, cid: str):
            assert check(ws, cid) in self.threads
            token = ws.headers["x-voice-request"]
            assert re.fullmatch("[0-9a-f]{32}", token) and token not in self.requests
            self.requests.add(token)
            result = {"samples":0, "commit":0, "cancel":0}
            self.turns.append(result)
            await ws.accept()
            await ws.send_json({"type":"ready","input_rate":16000,"output_rate":24000})
            while True:
                frame = await ws.receive()
                if frame["type"] == "websocket.disconnect":
                    return
                pcm = frame.get("bytes")
                if pcm:
                    assert 0 < len(pcm) <= 3200 and len(pcm) % 2 == 0
                    result["samples"] += len(pcm) // 2
                    continue
                control = json.loads(frame["text"])
                if control["type"] == "commit":
                    result["commit"] += 1
                    assert result["commit"] == 1 and result["samples"] > 0
                    await ws.send_json({"type":"transcript","text":"怎样按层遍历一棵树？"})
                    await ws.send_json({"type":"answer","text":"可以用队列。"})
                    tone = b"".join(struct.pack("<h", int(3100 * math.sin(i * .12))) for i in range(4800))
                    for _ in range(6):
                        await ws.send_bytes(tone)
                elif control["type"] == "cancel":
                    result["cancel"] += 1
                    return
                elif control["type"] == "playback":
                    assert "first" not in result
                    result["first"] = control["first_sound_ms"]
                    if len(self.turns) % 2 == 0:
                        await ws.send_json({"type":"done","intent":"tech",
                                            "text":"可以用队列。每一轮先记下队列长度，再依次取出这一层的节点。"})
                        return


def run(browser, origin, site, width, hub):
    ctx = browser.new_context(viewport={"width":width,"height":840}, locale="zh-CN")
    ctx.add_cookies([dict(url=origin, name="forge_session", value=site.token, httpOnly=True)])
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
    page = ctx.new_page()
    page.set_default_timeout(8500)
    errors = []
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
        page.screenshot(path=SHOTS/f"{name}-{width}.png")
    page.locator("#voiceOpen").click()
    expect(action).to_have_text("同意并开始说话")
    assert page.evaluate("voiceTracks.length===0")
    shot("consent")
    for i in range(2 if hub else 1):
        action.click()
        expect(state).to_have_text("正在听", timeout=15000)
        assert active()==1
        page.wait_for_timeout(480 if hub else 4200)
        shot("record")
        action.click()
        expect(state).to_have_text("正在思考")
        assert active()==0
        if hub and i==0:
            expect(state).to_have_text("正在回答")
            page.wait_for_function("document.querySelector('.voice-wave').style.getPropertyValue('--volume') > 0")
            shot("play")
            action.click()
            expect(state).to_have_text("已打断")
            assert active()==0
            page.wait_for_timeout(300)
            assert hub.turns[-1]["cancel"]==1 and "first" in hub.turns[-1]
        else:
            expect(state).to_have_text("回答结束",timeout=60000)
            assert page.locator("#voiceAnswer").inner_text().strip()
            assert page.locator("#voiceTranscript").inner_text().strip()
            shot("done")
    if hub:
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
    ctx.close()
    print("Chrome", width, "ok, no live mic or pending consent",flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int)
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--width", type=int, choices=(390,1280))
    args = parser.parse_args()
    assert bool(args.port)==bool(args.token_file)
    SHOTS.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = args.token_file.read_text().strip() if args.token_file else secrets.token_hex(32)
        assert re.fullmatch("[a-zA-Z0-9_./+=~-]{32,512}",key)
        hub = None if args.port else Hub(key)
        port = args.port or stack.enter_context(serve(hub.app))
        os.environ.update(IF_CHAT_BACKEND="agenthub",IF_VOICE_ENABLED="1",IF_COACH_TOKEN=key,
                          IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        pw = stack.enter_context(sync_playwright())
        flags = ["--use-fake-ui-for-media-stream","--use-fake-device-for-media-stream","--mute-audio"]
        if not hub:
            clip = Path("output/voice-lab/inputs/detail.wav").resolve()
            assert clip.is_file()
            flags.append("--use-file-for-fake-audio-capture="+str(clip)+"%noloop")
        browser = pw.chromium.launch(channel="chrome",headless=True,args=flags)
        stack.callback(browser.close)
        for width in ([args.width] if args.width else [1280,390]):
            run(browser, origin, site, width, hub)
        if hub:
            print("synthetic observations",hub.turns)


if __name__ == "__main__":
    main()
