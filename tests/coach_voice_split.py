"""Local split playout checks. Chrome -> IF -> loopback fake; no model or hardware microphone."""
import asyncio
import json
import math
import os
import secrets
import struct
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing

from starlette.websockets import WebSocketDisconnect

from interview_forge.ai.chat.coach_access import retry_revocations
from interview_forge.services.auth import create_user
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

OUT = SHOTS / "v4"
LEAD = "先分别计算总用时和超时请求数。"
FULL = LEAD + "两个请求各用一百毫秒，其余九十八个合计一千八百毫秒。"
TONE = b"".join(struct.pack("<h", int(3200*math.sin(i*.13))) for i in range(4800))


async def respond(ws, result, case):
    await ws.send_json({"type": "transcript", "text": "平均值能保证百分之九十九的请求达标吗？"})
    await ws.send_json({"type": "answer", "text": LEAD})
    await ws.send_bytes(TONE * (5 if case == "front" else 1))
    first = await asyncio.wait_for(ws.receive_json(), 4)
    assert first["type"] == "playback"
    result["first_ms"] = first["first_sound_ms"]
    if case not in ("front", "gap", "revoke", "switch"):
        await asyncio.sleep(.76)
        await ws.send_json({"type": "answer", "text": FULL})
        await ws.send_bytes(TONE * (5 if case in ("continued", "tail") else 2))
        if case in ("tail", "finish"):
            await ws.send_json({"type": "done", "intent": "tech", "text": FULL})
            return
    try:
        stop = await asyncio.wait_for(ws.receive_json(), 6)
        assert stop == {"type": "cancel"}
        result["cancel"] += 1
        # Simulate a worker holding the binding briefly while stopping.
        await asyncio.sleep(.14)
    except WebSocketDisconnect:
        assert case in ("revoke", "switch")


# Observe the actual AudioWorklet's first non-silent frame and the next segment.
# Never collect the PCM, user text, tickets or socket addresses in the output.
MEASURE = """() => {
  const Processor=AudioWorkletNode, Socket=WebSocket, disconnect=GainNode.prototype.disconnect;
  window.played=[];
  let current;
  window.WebSocket=class extends Socket {
    constructor(...args) {
      super(...args);
      const item=current={};
      played.push(item);
      const state=document.getElementById("voiceState");
      const changes=new MutationObserver(()=>{
        if(item!==current || state.textContent!=='等待后续回答')return;
        item.waitStarted ??= performance.now();
        item.waitChars ??= document.getElementById('voiceAnswer').textContent.length;
      });
      changes.observe(state,{childList:true,subtree:true,characterData:true});
      this.addEventListener("close",()=>changes.disconnect(),{once:true});
      this.addEventListener('message',e=>{
        if(typeof e.data==='string' && JSON.parse(e.data).type==='done')item.done=true;
        if(e.data instanceof ArrayBuffer) {
          if(item.audio) item.more=performance.now(); else item.audio=performance.now();
        }
      });
      const post=this.send.bind(this);
      this.send=data=>{
        if(typeof data==='string' && JSON.parse(data).type==='commit') {
          item.commit=performance.now();
          const receiver=this.onmessage;
          window.previous=window.late;
          window.late=()=>{
            for (const type of ['answer','done']) receiver({data:JSON.stringify({type,text:'旧段不得出现',intent:'tech'})});
            receiver({data:new ArrayBuffer(6400)});
          };
        }
        return post(data);
      };
    }
  };
  window.AudioWorkletNode=class extends Processor {
    constructor(ctx,name,options){
      super(ctx,name,options);
      if(name!=='forge-voice-output') return;
      let item;
      this.port.addEventListener('message', e=>{
        if(!e.data || !(e.data.level>.005))return;
        item ??= current;
        const now=performance.now();
        item.first ??= now;
        if(item.more && now>=item.more) item.resume ??= now;
      });this.port.start();
    }
  };
  addEventListener('click',e=>{
    if(e.target.closest('#voiceAction') && e.target.textContent==='打断')current.interrupt=performance.now();
  },true);
  GainNode.prototype.disconnect=function(...args) {
    if(this.gain.value===0 && current?.interrupt)current.silenced ??= performance.now();
    return disconnect.apply(this,args);
  };
}"""


def check(browser, origin, site, hub, width):
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(8500)
    errors = []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.add_init_script("("+PROBE+")();("+MEASURE+")()")
    url = origin+"/pages/ai-assistant.html"
    page.goto(url)
    state = page.locator("#voiceState")
    action = page.locator("#voiceAction")
    answer = page.locator("#voiceAnswer")
    panel = page.locator("#voicePanel")
    auto = width == 390
    sample = clips()[2] if auto else None
    page.locator("#voiceOpen").click()
    if auto:
        page.locator("#voiceContinuous").check()
        page.locator("#voicePace").select_option("19")
        action.click()
        expect(state).to_have_text("等你开口")
    stages = ("gap", "finish", "switch") if auto else ("front", "gap", "continued", "tail", "finish", "revoke")
    rows = []
    start = len(hub.turns)
    for i, case in enumerate(stages):
        hub.on_commit = lambda ws, result, case=case: respond(ws, result, case)
        if auto:
            page.evaluate("audio=>feed({audio})", sample)
        else:
            action.click()
            expect(state).to_have_text("正在听")
            page.wait_for_timeout(250)
            action.click()
        page.wait_for_function("i=>played[i]?.first != null", arg=i)
        if i:
            # Even an old callback delivered during the next audio must be inert.
            page.evaluate("previous()")
            assert "旧段" not in answer.text_content()
        if case != "front":
            page.wait_for_function("i=>played[i]?.waitStarted != null", arg=i)
            assert page.evaluate("i=>played[i].waitChars", i) == len(LEAD)
            if case == "gap":
                expect(state).to_have_text("等待后续回答")
                expect(answer).to_have_text(LEAD)
                page.screenshot(path=OUT/f"voice-wait-{width}.png")
        if case in ("continued", "finish", "tail"):
            page.wait_for_function("i=>played[i]?.resume != null", arg=i)
            expect(answer).to_have_text(FULL)
        if case == "tail":
            page.wait_for_function("i=>played[i]?.done", arg=i)
        if case == "finish":
            expect(state).to_have_text("等你开口" if auto else "回答结束")
            expect(answer).to_have_text(FULL)
            page.screenshot(path=OUT/f"voice-finish-{width}.png")
        elif case == "revoke":
            other = ctx.new_page()
            other.goto(url)
            other.locator("#voiceOpen").click()
            expect(other.locator("#voiceAction")).to_have_text("撤销语音授权")
            other.locator("#voiceAction").click()
            expect(panel).not_to_be_visible()
            page.evaluate("late()")
            assert page.evaluate("released()")
            expect(answer).to_be_empty()
            other.close()
        elif case == "switch":
            swapped = create_user("SplitOther", "password-2")
            login = ctx.request.post(origin + "/api/login", headers={"origin": origin},
                                     data={"username": swapped["username"], "password": "password-2"})
            assert login.status == 201
            expect(panel).not_to_be_visible()
            page.evaluate("late()")
            assert page.evaluate("released()")
            expect(answer).to_be_empty()
            expect(page.locator("#voiceTranscript")).to_be_empty()
        else:
            expect(action).to_have_text("打断")
            action.click()
            expect(state).to_have_text("等你开口" if auto else "已打断")
            page.evaluate("late()")
            expect(answer).to_be_empty()
            expect(page.locator("#voiceTranscript")).to_be_empty()
        sample_times = page.evaluate("i=>played[i]", i)
        obs = {"width": width, "phase": case, "first_ms": round(sample_times["first"]-sample_times["commit"])}
        if "resume" in sample_times:
            obs.update(continuation_ms=round(sample_times["resume"]-sample_times["commit"]),
                       continuation_relay_ms=round(sample_times["resume"]-sample_times["more"]))
        if "interrupt" in sample_times:
            obs["local_gate_ms"] = round(sample_times["silenced"]-sample_times["interrupt"], 2)
            assert 0 <= obs["local_gate_ms"] < 80
        rows.append(obs)
        print(obs, flush=True)
    if panel.is_visible():
        page.locator("#voiceClose").click()
    expect(panel).not_to_be_visible()
    assert page.evaluate("released()") and not errors, errors
    if auto:
        # Switching logins revokes locally in the cookie replacement transaction.
        # The fixture disables ASGI lifespan, so explicitly run the normal outbox
        # worker once after proving that the previous panel is already gone.
        with closing(connect_auth()) as db:
            assert not db.execute("SELECT 1 FROM coach_voice_panels").fetchone()
            pending = db.execute("SELECT count(*) FROM coach_learning_sessions "
                                 "WHERE revoked_at IS NOT NULL AND delivered_at IS NULL").fetchone()[0]
            assert pending in (0, 1)
        rows[-1]["queued_on_switch"] = pending
        if pending:
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(asyncio.run, retry_revocations()).result(timeout=5)
    for _ in range(60):
        with closing(connect_auth()) as db:
            if not hub.threads and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone() and not db.execute(
                "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
            ).fetchone():
                break
        page.wait_for_timeout(50)
    else:
        raise AssertionError("unreleased voice session")
    assert len(hub.turns)-start == len(stages)
    assert len(set(hub.bindings[start:])) == 1
    for turn, case in zip(hub.turns[start:], stages):
        assert turn["commit"] == 1 and "first_ms" in turn
        if case not in ("revoke", "switch"):
            assert turn["cancel"] == int(case not in ("finish", "tail"))
    ctx.close()
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = secrets.token_hex(32)
        hub = Hub(key)
        hub.continuous_audio = []
        port = stack.enter_context(serve(hub.app))
        os.environ.update(IF_CHAT_BACKEND="agenthub", IF_VOICE_ENABLED="1", IF_COACH_TOKEN=key,
                          IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        browser = stack.enter_context(sync_playwright()).chromium.launch(
            channel="chrome", headless=True, args=["--mute-audio", "--use-fake-ui-for-media-stream",
                                                  "--use-fake-device-for-media-stream"])
        stack.callback(browser.close)
        rows = []
        for width in (1280, 390):
            hub.interview = INTERVIEWS[width]
            rows.extend(check(browser, origin, site, hub, width))
        (OUT/"split.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
