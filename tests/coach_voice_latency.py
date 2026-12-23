"""Local Chrome timing probe. Uses only synthetic WAVs and a delayed loopback Coach.

Start each microphone exactly as the site does. Preserve the same ready and
generation delays on both sides of a revision comparison. Never use a provider.
"""

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import subprocess
import time
import wave
from array import array
from contextlib import ExitStack, closing
from pathlib import Path

from tests.coach_voice_browser import (
    INTERVIEWS,
    SHOTS,
    AIChatContractTests,
    Hub,
    app,
    connect_auth,
    expect,
    open_browser_context,
    serve,
    sync_playwright,
)
from tests.coach_voice_continuous import PROBE, clips

OUT = SHOTS / "v5"
BASELINE = "21a46b1e69dafbbb78b02e63b6a707cfe443c698"
READY_DELAY = 0.70
REPLY_DELAY = 0.12


def delayed(application, hub):
    async def route(scope, receive, send):
        async def forward(frame):
            if (
                frame["type"] == "websocket.send"
                and frame.get("text")
                and json.loads(frame["text"]).get("type") == "ready"
            ):
                await asyncio.sleep(hub.ready_delay)
            await send(frame)

        await application(scope, receive, forward)

    return route


def spoken_pcm():
    # Real synthesized speech from the offline VAD fixture, not a start chime.
    # 16 -> 24 kHz, 0.64 seconds. Keep the actual leading pause.
    with wave.open(str(Path("output/voice-lab/inputs/detail.wav"))) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (16000, 1, 2)
        src = array("h", f.readframes(10241))
    frames = array("h")
    for n in range(0, 10240, 2):
        a, b, c = src[n : n + 3]
        frames.extend((a, (a + b * 2) // 3, (b * 2 + c) // 3))
    assert max(frames) > 2500
    return frames.tobytes()


async def reply(ws, result, pcm, *, silence=False):
    await asyncio.sleep(REPLY_DELAY)
    await ws.send_json({"type": "transcript", "text": "合成输入"})
    await ws.send_json({"type": "answer", "text": "离线合成语音。"})
    # Separate pure-zero network packet and partial silence in actual speech.
    if silence:
        await ws.send_bytes(bytes(1920))
    for i in range(0, len(pcm), 3840):
        await ws.send_bytes(pcm[i : i + 3840])
    event = await asyncio.wait_for(ws.receive_json(), 3)
    assert event["type"] == "playback"
    result["playback"] = event["first_sound_ms"]
    await ws.send_json({"type": "done", "intent": "tech", "text": "离线合成语音。"})


# Only observe public UI, WS frame ordering and WebAudio. No microphone content,
# ticket, panel handle or text goes into the metrics file.
MONITOR = """() => {
  const WS=window.WebSocket, Node=window.AudioWorkletNode, m=window.m={packets:0,samples:0};
  const now=()=>performance.now();
  document.addEventListener('click', e=>{
    if(!e.target.closest('#voiceAction')) return;
    if(!m.start) m.start=now();
    else if(e.target.textContent==='说完了') m.stop=now();
  },true);
  window.WebSocket=class extends WS {
    constructor(...a){
      super(...a);
      m.socket=now();
      const send=this.send.bind(this);
      this.send=data=>{
        if(typeof data==='string'){
          const event=JSON.parse(data);
          if(event.type==='playback') m.playbacks=(m.playbacks||0)+1;
          if(event.type==='commit') {
            m.commit=now();m.endpoint=event.endpoint_ms;
            m.transportBuffered=this.bufferedAmount;
          }
        } else {
          if(!m.ready || m.commit) m.misordered=true;
          m.packets++; m.samples+=data.byteLength/2;
          m.firstSent??=now(); m.lastSent=now();
        }
        return send(data);
      };
      this.addEventListener('message', ({data})=>{
        if(typeof data==='string'){
          if(JSON.parse(data).type==='ready') m.ready=now();
        } else m.pcm??=now();
      });
    }
  };
  window.AudioWorkletNode=class extends Node {
    constructor(c,n,o){
      super(c,n,o);
      this.port.addEventListener('message', ({data})=>{
        if(n==='forge-voice-mic' && data?.frame){
          m.capture??=now();
          if(data.level>.02) m.input??=now();
        }
        if(n==='forge-voice-output' && data?.sound) {
          m.first??=now();
          m.soundCount=(m.soundCount||0)+1;
          m.above=data.level>150/32768;
        }
      });this.port.start();
    }
  };
  const orig=AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start=function(at,...args) {
    if (m.commit && this.buffer?.sampleRate===24000) {
      const offset=(at-this.context.currentTime)*1000;
      if(m.scheduled===undefined) m.scheduled=offset;
      const samples=this.buffer.getChannelData(0);
      let first=samples.findIndex(x=>x!==0);
      if(first>=0)m.signalDue??=now()+offset+first*1000/24000;
      if(m.end!=null)m.gap=Math.max(m.gap||0, (at-m.end)*1000);
      m.end=at+this.buffer.duration;
    }
    return orig.call(this,at,...args);
  };
  addEventListener('DOMContentLoaded',()=>{
    const el=document.querySelector('#voiceState');
    new MutationObserver(()=>{
      if(el.textContent==='正在听')m.hearing??=now();
      if(el.textContent==='等你开口')m.listening??=now();
      if(el.textContent==='正在回答')m.playing??=now();
    }).observe(el,{childList:true});
  });
}"""


def released(hub):
    with closing(connect_auth()) as db:
        for _ in range(90):
            if (
                not hub.threads
                and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone()
                and not db.execute(
                    "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
                ).fetchone()
            ):
                return
            time.sleep(0.04)
    raise AssertionError("panel not withdrawn")


def check(browser, origin, site, hub, width, auto, label, script):
    ctx = open_browser_context(browser, origin, site, width)
    script_url = origin + "/assets/coach-voice.js"
    if label.startswith("before"):
        ctx.route(
            script_url + "*",
            lambda r: r.fulfill(content_type="application/javascript", body=script),
        )
    page = ctx.new_page()
    page.set_default_timeout(7500)
    errors = []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.add_init_script("(" + PROBE + ")();(" + MONITOR + ")()")
    with page.expect_response(lambda r: r.url.split("?")[0] == script_url) as asset:
        page.goto(origin + "/pages/ai-assistant.html")
    assert asset.value.body() == script
    state, action = page.locator("#voiceState"), page.locator("#voiceAction")
    page.locator("#voiceOpen").click()
    expect(state).to_have_text("想练什么？")
    count = len(hub.turns)
    hub.interview = INTERVIEWS[width]
    if auto:
        page.locator("#voiceContinuous").check()
        page.locator("#voicePace").select_option("19")
    action.click()
    page.wait_for_function("() => !!(m.hearing || m.listening)")
    if auto:
        assert len(hub.turns) == count
    page.evaluate(
        "async a=>{m.feed=performance.now();await feed({audio:a}); m.fed=performance.now()}",
        clips()[2],
    )
    if not auto:
        action.click()
    page.wait_for_function("() => !!m.first")
    expect(state).to_have_text("等你开口" if auto else "回答结束")
    page.screenshot(path=OUT / f"{label}-{'auto' if auto else 'manual'}-{width}.png")
    m = page.evaluate("m")
    page.locator("#voiceClose").click()
    assert page.evaluate("released()") and not errors
    ctx.close()
    assert len(hub.turns) == count + 1
    result = hub.turns[-1]
    assert (
        result["commit"] == 1
        and not result["cancel"]
        and 0 < result["max_packet"] <= 3200
    )
    assert (
        m["samples"] == result["samples"]
        and result["head_peak"] > 800
        and not m.get("misordered")
    )
    assert m["above"] and m["soundCount"] == 1 and m["first"] >= m["signalDue"] - 12
    assert m["commit"] >= m["lastSent"] and m["ready"] <= m["firstSent"]
    assert abs(m["first"] - m["commit"] - result["playback"]) < 12
    assert m["gap"] < 1 and m["first"] > m["pcm"] > m["commit"]
    if label.startswith("after"):
        assert m["input"] < m["ready"] and m["playing"] >= m["first"]
    released(hub)
    return {
        "width": width,
        "mode": "continuous" if auto else "manual",
        "mic_prompt_ms": round(m.get("listening", m["hearing"]) - m["start"]),
        "click_to_capture_ms": round(m["capture"] - m["start"]),
        "ready_ms": round(m["ready"] - m["start"]),
        "input_before_ready_ms": round(m["ready"] - m["input"]),
        "first_sent_after_ready_ms": round(m["firstSent"] - m["ready"]),
        "commit_after_utterance_ms": round(m["commit"] - m["fed"]),
        "commit_after_button_ms": None if auto else round(m["commit"] - m["stop"]),
        "endpoint_ms": m.get("endpoint"),
        "samples": m["samples"],
        "packets": m["packets"],
        "max_packet": result["max_packet"],
        "commit_to_first_pcm_ms": round(m["pcm"] - m["commit"]),
        "pcm_to_sound_ms": round(m["first"] - m["pcm"]),
        "commit_to_sound_ms": result["playback"],
        "click_to_sound_ms": round(m["first"] - m["start"]),
        "initial_scheduling_ms": round(m["scheduled"], 1),
        "max_adjacent_gap_ms": round(m["gap"], 2),
        "pending_bytes_at_commit": m["transportBuffered"],
    }


async def silent_reply(ws, result):
    await ws.send_json({"type": "transcript", "text": "测试"})
    await ws.send_bytes(bytes(9600))
    await asyncio.sleep(0.3)
    await ws.send_json({"type": "done", "text": "仅收到文字", "intent": "tech"})


def boundary(browser, origin, site, hub, case, width):
    # Ready races a short finished recording, cancellation, server
    # revocation, or a buffer overflow. Count bytes, never keep the PCM.
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.add_init_script("(" + PROBE + ")();(" + MONITOR + ")()")
    page.goto(origin + "/pages/ai-assistant.html")
    panel = page.locator("#voicePanel")
    state, action = page.locator("#voiceState"), page.locator("#voiceAction")
    page.locator("#voiceOpen").click()
    expect(state).to_have_text("想练什么？")
    hub.ready_delay = 3.8 if case == "overflow" else 1.0
    before = len(hub.turns)
    action.click()
    page.wait_for_function("m.capture && m.socket")
    page.wait_for_function("performance.now()-m.capture>180")
    assert not page.evaluate("m.ready || m.packets")
    if case == "overflow":
        expect(state).to_have_text("本轮已停止", timeout=5000)
        expect(page.locator("#voiceHelp")).to_contain_text("已清除待发录音")
        page.locator("#voiceClose").click()
    elif case == "revoke":
        api = origin + "/api/chat/voice"
        scope = ctx.request.get(api).json()["scope"]
        response = ctx.request.post(
            api, headers={"origin": origin}, data={"op": "revoke", "scope": scope}
        )
        assert response.ok and response.json()["closed"]
        expect(panel).not_to_be_visible()
    else:
        action.click()
        expect(state).to_have_text("结束录音")
        assert page.evaluate("released()")
        if case == "cancel":
            action.click()
        else:
            assert case == "silent"
            expect(state).to_have_text("已收到文字回答")
            expect(page.locator("#voiceAnswer")).to_have_text("仅收到文字")
            page.locator("#voiceClose").click()
    expect(panel).not_to_be_visible()
    released(hub)
    assert page.evaluate("released()") and not errors
    m = page.evaluate("m")
    assert not any(m.get(k) for k in ("first", "playing", "playbacks", "misordered"))
    assert len(hub.turns) == before + 1
    result = hub.turns[-1]
    if case == "silent":
        assert m["commit"] >= m["lastSent"] >= m["ready"] and result["commit"] == 1
        assert result["samples"] == m["samples"] > 1600
    else:
        assert not m["packets"] and not result["commit"] and not result["samples"]
    ctx.close()
    return {
        "case": case,
        "width": width,
        "released": True,
        "packets": m["packets"],
        "commits": result["commit"],
        "sound_events": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", choices=["before", "after"], default="after")
    parser.add_argument(
        "--unprefixed",
        action="store_true",
        help="Use speech with no leading zero-valued samples",
    )
    args = parser.parse_args()
    label = args.label
    script = (
        subprocess.check_output(["git", "show", BASELINE + ":assets/coach-voice.js"])
        if label == "before"
        else Path("assets/coach-voice.js").read_bytes()
    )
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key, pcm = secrets.token_hex(32), spoken_pcm()
        hub = Hub(key)
        hub.ready_delay = READY_DELAY
        hub.continuous_audio = []
        if args.unprefixed:
            pcm = pcm[
                next(i for i in range(0, len(pcm), 2) if pcm[i : i + 2] != bytes(2)) :
            ]
        hub.on_commit = lambda ws, result: reply(
            ws, result, pcm, silence=not args.unprefixed
        )
        port = stack.enter_context(serve(delayed(hub.app, hub)))
        os.environ.update(
            IF_CHAT_BACKEND="agenthub",
            IF_VOICE_ENABLED="1",
            IF_COACH_TOKEN=key,
            IF_COACH_LOOPBACK_PORT=str(port),
        )
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        browser = stack.enter_context(sync_playwright()).chromium.launch(
            channel="chrome",
            headless=True,
            args=["--mute-audio", "--use-fake-device-for-media-stream"],
        )
        stack.callback(browser.close)
        rows, checks = [], []
        name = label + ("-plain" if args.unprefixed else "")
        for width in (1280, 390):
            for auto in (False,) if args.unprefixed else (False, True):
                row = check(browser, origin, site, hub, width, auto, name, script)
                print(row, flush=True)
                rows.append(row)
        if label == "after" and not args.unprefixed:
            hub.on_commit = silent_reply
            for case, width in (
                ("cancel", 390),
                ("silent", 1280),
                ("overflow", 390),
                ("revoke", 1280),
            ):
                checks.append(boundary(browser, origin, site, hub, case, width))
                print(checks[-1], flush=True)
        result = {
            "script_sha256": hashlib.sha256(script).hexdigest(),
            "speech_sha256": hashlib.sha256(pcm).hexdigest(),
            "ready_delay_ms": round(READY_DELAY * 1000),
            "response_delay_ms": round(REPLY_DELAY * 1000),
            "browser": browser.version,
            "cases": rows,
            "checks": checks,
        }
        (OUT / f"{name}.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
