"""Local-only Chrome comparison with synthetic spoken PCM and an instrumented output tap."""

import argparse
import asyncio
import json
import os
import secrets
import subprocess
from contextlib import ExitStack
from pathlib import Path

from starlette.responses import Response

from tests.coach_voice_browser import (
    INTERVIEWS,
    SHOTS,
    AIChatContractTests,
    Hub,
    app,
    expect,
    open_browser_context,
    serve,
    sync_playwright,
)
from tests.coach_voice_continuous import PROBE, clips
from tests.coach_voice_latency import released, spoken_pcm

OUT = SHOTS / "v6"
BASE = "4b38a41714717b50bfdf67a3dafc315e40eeaa85"
WAIT = 0.92
LEAD = "先比较两个条件。"
FINAL = LEAD + "即使总量相同，分布也可以不同。"


async def respond(ws, result, pcm):
    await ws.send_json({"type": "transcript", "text": "本地双段合成输入"})
    await ws.send_json({"type": "answer", "text": LEAD})
    await asyncio.sleep(.10)
    # 320 ms of actual voiced samples, no start chime.
    await ws.send_bytes(pcm[7680:23040])
    receipt = await asyncio.wait_for(ws.receive_json(), 3)
    assert receipt["type"] == "playback"
    result["first"] = receipt["first_sound_ms"]
    await asyncio.sleep(WAIT)
    await ws.send_json({"type": "answer", "text": FINAL})
    # The next burst starts with a full packet of silence and a quiet onset.
    # Arrival of packets must not masquerade as audible resumption.
    await ws.send_bytes(bytes(3840))
    for offset in range(0, len(pcm), 3840):
        await ws.send_bytes(pcm[offset:offset+3840])
    await ws.send_json({"type": "done", "intent": "tech", "text": FINAL})


# Observe the production audio output in a parallel branch with silent output.
# No captured audio, login handles, conversation IDs or text leave the page.
TAP = """
registerProcessor("measure-speech", class extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0][0];
    if (!channel) return true;
    let sum = 0;
    for (const x of channel) sum += x*x;
    if (Math.sqrt(sum/channel.length) > 150/32768) {
      const gap = (currentFrame - this.end) / sampleRate;
      if (this.end == null || gap >= .25)
        this.port.postMessage({gap: this.end == null ? null : gap*1000});
      this.end = currentFrame + channel.length;
    }
    return true;
  }
});
"""

OBSERVE = """() => {
  const Node = AudioWorkletNode, WS = WebSocket;
  const m=window.gapMetrics={sound:[],indicators:[],packets:[],reports:0,slots:[],outputSamples:0};
  const elapsed=()=>performance.now()-m.commit;
  window.WebSocket=class extends WS {
    constructor(...a) {
      super(...a);
      const send=this.send.bind(this);
      this.send=data=>{
        if (typeof data==="string") {
          const event=JSON.parse(data);
          if (event.type==="commit") m.commit=performance.now();
          if (event.type==="playback") m.reports++;
        }
        return send(data);
      };
      this.addEventListener("message",({data})=>{
        if (data instanceof ArrayBuffer) m.packets.push(elapsed());
        else if (JSON.parse(data).type==="answer") m.answer=elapsed();
      });
    }
  };
  window.AudioWorkletNode=class extends Node {
    constructor(c,n,o) {
      super(c,n,o);
      if(n!=="forge-voice-output")return;
      const tap=new Node(c,"measure-speech",{outputChannelCount:[1]});
      this.connect(tap).connect(c.destination);
      this.tap=tap;
      tap.port.onmessage=({data})=>m.sound.push({time:elapsed(),gap:data.gap});
    }
  };
  const start=AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start=function(at,...rest) {
    if (m.commit && this.buffer?.sampleRate===24000) {
      const lead=(at-this.context.currentTime)*1000;
      m.slots.push({lead,gap:m.end===undefined?null:1000*(at-m.end)});
      m.end=at+this.buffer.duration;
      m.outputSamples+=this.buffer.length;
    }
    return start.call(this,at,...rest);
  };
  addEventListener("DOMContentLoaded",()=>{
    const title=document.getElementById("voiceState");
    new MutationObserver(()=>{
      if (title.textContent==="正在回答") m.indicators.push(elapsed());
      if (title.textContent==="等待后续回答") m.waiting=elapsed();
    }).observe(title,{childList:true});
  });
}"""


def test_app_with_tap(before):
    assets = {}
    for filename in ("coach-voice.js", "coach-voice-worklet.js"):
        path = "assets/" + filename
        data = (
            subprocess.check_output(["git", "show", BASE + ":" + path])
            if before else Path(path).read_bytes()
        )
        if "worklet" in filename:
            data += TAP.encode()
        assets["/" + path] = data

    async def observed(scope, receive, send):
        if scope.get("path") in assets:
            return await Response(assets[scope["path"]], media_type="application/javascript")(scope, receive, send)
        return await app(scope, receive, send)

    return observed


def check(browser, origin, site, hub, width, before):
    label = "before" if before else "after"
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.set_default_timeout(6500)
    page.add_init_script("(" + PROBE + ")();(" + OBSERVE + ")()")
    page.goto(origin + "/pages/ai-assistant.html")
    state, action = page.locator("#voiceState"), page.locator("#voiceAction")
    hub.interview = INTERVIEWS[width]
    n = len(hub.turns)
    page.locator("#voiceOpen").click()
    expect(state).to_have_text("想练什么？")
    action.click()
    expect(state).to_have_text("正在听")
    page.evaluate("audio=>feed({audio})", clips()[2])
    action.click()
    expect(state).to_have_text("等待后续回答")
    page.screenshot(path=OUT / f"gap-{label}-{width}.png")
    expect(state).to_have_text("回答结束")
    expect(page.locator("#voiceAnswer")).to_have_text(FINAL)
    page.screenshot(path=OUT / f"complete-{label}-{width}.png")
    m = page.evaluate("gapMetrics")
    page.locator("#voiceClose").click()
    assert page.evaluate("released()") and not errors
    ctx.close()
    released(hub)
    assert len(hub.turns) == n + 1 and hub.turns[-1]["commit"] == m["reports"] == 1
    assert len(m["sound"]) == len(m["indicators"]) == 2 and len(m["packets"]) == len(m["slots"]) == 10, m
    assert m["outputSamples"] == 7680 + 1920 + 15360
    assert all(abs(x["gap"]) < .01 for x in m["slots"][2:])
    first, resume = m["sound"]
    offset = m["indicators"][1] - resume["time"]
    if not before:
        # The independent tap and product worklet can notify in either order.
        assert -15 <= offset < 80 and m["slots"][1]["lead"] <= 6.1, m
    return {
        "width": width, "commit_to_worklet_ms": round(first["time"]),
        "first_report_ms": hub.turns[-1]["first"],
        "actual_quiet_ms": round(resume["gap"], 2), "answer_update_ms": round(m["answer"]),
        "resume_worklet_ms": round(resume["time"]), "resume_label_ms": round(m["indicators"][1]),
        "label_minus_sound_ms": round(offset, 1), "resume_packet_ms": round(m["packets"][1]),
        "resume_headroom_ms": round(m["slots"][1]["lead"], 2),
        "samples": m["outputSamples"], "contiguous_tail": True, "released": True,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pcm = spoken_pcm()
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = secrets.token_hex(32)
        hub = Hub(key)
        hub.on_commit = lambda ws, result: respond(ws, result, pcm)
        port = stack.enter_context(serve(hub.app))
        os.environ.update(IF_CHAT_BACKEND="agenthub", IF_VOICE_ENABLED="1",
                          IF_COACH_TOKEN=key, IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(serve(test_app_with_tap(args.before)))}"
        browser = stack.enter_context(sync_playwright()).chromium.launch(
            channel="chrome", headless=True, args=["--mute-audio", "--use-fake-device-for-media-stream"])
        stack.callback(browser.close)
        rows = [check(browser, origin, site, hub, width, args.before) for width in (1280, 390)]
        report = {"baseline": BASE, "browser": browser.version, "before": args.before, "rows": rows}
        name = "gap-before.json" if args.before else "gap-after.json"
        (OUT / name).write_text(json.dumps(report, indent=2), encoding="utf8")
        print(rows)


if __name__ == "__main__":
    main()
