"""Offline Chrome playout probe. Run from the repo root with
python -B -X utf8 -m tests.coach_voice_latency_browser --job-dir output/learning-agent-p2/<fresh-job>

The labels below are authored against an artificial signal, not inferred from
ASR/TTS, timing receipts or the UI's "playing" indicator. No audio file input.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import secrets
from contextlib import ExitStack
from pathlib import Path

import numpy as np


RATE = 48000
MS = RATE // 1000
TILE = 10 * MS
FRONT, TOTAL = 40, 96  # Monotone tile IDs, 10 ms each, 40 ms per WS packet.
THRESHOLD = 150
EDGE_TOLERANCE = 2 * MS
FAKE_INPUT = "正方形边长加倍，面积怎么变？"
FILLER = "我先想一想。"
FACT = "面积变为原来的四倍。"
REASON = "两条边都加倍。"
TAIL = "两个二相乘等于四。"
# External annotation, half-open intervals in the signal, excluding padding.
# With the non-informative opening, only the first 240 ms of the expert
# segment represent the first fact. These boundaries are not sent to IF.
ANNOTATIONS = {False: (0, FRONT), True: (FRONT, FRONT + 24)}


def signal():
    """Distinct reproducible noise codes survive Chrome's 24 -> 48 kHz resampling."""
    chips = np.random.default_rng(62109).integers(0, 2, size=(TOTAL, 60)) * 2 - 1
    gain = np.full(TOTAL, 4100)
    gain[[0, FRONT]] = 540  # Keep the two quiet onsets, too.
    return np.repeat(chips * gain[:, None], 4, axis=1).astype("<i2")


def matches(samples, codes):
    """Normalized, positive cross-correlation. Each code can occur 0, 1 or more times."""
    if len(samples) < TILE:
        return []
    wave = samples.astype(np.float32)
    energy = np.r_[0., np.cumsum(wave ** 2, dtype=np.float64)]
    scale = np.sqrt(np.maximum(energy[TILE:] - energy[:-TILE], 1))
    found = []
    for label, code in enumerate(codes):
        ref = np.repeat(code, 2).astype(np.float32)
        score = np.correlate(wave, ref, mode="valid") / (scale * np.linalg.norm(ref))
        hits = np.flatnonzero(score > .84)
        if hits.size:
            for group in np.split(hits, np.flatnonzero(np.diff(hits) > TILE // 2) + 1):
                found.append((int(group[score[group].argmax()]), label))
    return sorted(found)


def elapsed(frame):
    return round(frame / MS, 2) if frame is not None else None


def quiet_after(samples, click):
    """Find sustained quiet *after* the click, then check the remaining graph for any return."""
    tail = np.abs(samples[click:].astype(np.int32)) > THRESHOLD
    windows = np.diff(np.r_[0, np.cumsum(tail)][::128])
    zeros = windows == 0
    runs = np.flatnonzero(zeros[:-2] & zeros[1:-1] & zeros[2:])
    if not runs.size:
        return {"silence_ms": None, "late_audio": None}
    at = int(runs[0]) * 128
    return {
        "silence_ms": elapsed(at), "late_audio": bool(tail[at:].any()),
        "observed_after_click_ms": elapsed(len(tail)),
        "active_before_click": bool(np.any(np.abs(samples[max(0, click-8*MS):click].astype(np.int32)) > THRESHOLD)),
    }


def measure(samples, codes, filler, *, click=None):
    """Report the decoded prefix separately from any intentional interruption."""
    found = matches(samples, codes)
    labels = [label for _, label in found]
    first = {}
    for at, label in found:
        first.setdefault(label, at)
    active = np.flatnonzero(np.abs(samples.astype(np.int32)) > THRESHOLD)
    a, b = ANNOTATIONS[filler]

    # Refine the correlation peaks with the actual above-threshold edges.
    # A missing or repeated boundary cannot establish a reliable handoff.
    def boundary(label, *, end=False):
        if labels.count(label) != 1:
            return None
        anchor = first[label] + (TILE if end else 0)
        region = active[np.abs(active - anchor) <= EDGE_TOLERANCE]
        if not region.size:
            return None
        return int(region[-1]) + 1 if end else int(region[0])

    front_end = boundary(FRONT - 1, end=True)
    expert_first = boundary(FRONT)
    gap = None
    if front_end is not None and expert_first is not None and front_end <= expert_first:
        if not np.any((active >= front_end) & (active < expert_first)):
            gap = expert_first - front_end

    start = expert_first if filler else boundary(0)
    intact = (start is not None and all(labels.count(i) == 1 and
              abs(first[i] - start - (i-a)*TILE) <= EDGE_TOLERANCE for i in range(a, b)))
    # The expert's first clause is directly followed by more speech. Its
    # internal end is given by the external annotation, not a silence gate.
    stop = (start + (b-a)*TILE if filler else front_end) if intact else None
    expected = TOTAL if click is None else max(labels, default=-1) + 1
    missing = sorted(set(range(expected)) - first.keys())
    duplicates = len(labels) - len(first)
    in_order = labels == sorted(labels)
    first_sound = int(active[0]) if active.size else None
    last_sound = int(active[-1]) + 1 if active.size else None
    # Detect even a sub-tile cut at the beginning/end or an internal playout hole.
    deviations = [abs(t - u - TILE) for (u, i), (t, j) in zip(found, found[1:])
                  if j == i + 1 and j != FRONT]
    if found and active.size:
        deviations.append(abs(found[0][0] - first_sound))
        if click is None:
            deviations.append(abs(found[-1][0] + TILE - last_sound))
    maximum = max(deviations, default=0)
    result = {
        "web_audio_first_ms": elapsed(first_sound),
        "front_end_ms": elapsed(front_end), "expert_first_ms": elapsed(expert_first),
        "handoff_gap_ms": elapsed(gap), "first_info_audio_ms": [elapsed(start), elapsed(stop)],
        "first_info_complete": stop is not None,
        "last_sound_ms": elapsed(last_sound), "decoded_tiles": len(found), "missing_tiles": missing,
        "repeated_tiles": duplicates, "ordered": in_order, "max_edge_error_ms": elapsed(maximum),
        "truncated": bool(missing or maximum > EDGE_TOLERANCE) if click is None else None,
        "intentionally_interrupted": click is not None,
    }
    if click is not None:
        result.update(quiet_after(samples, click))
    return result


async def respond(ws, result, codes, filler, interrupt):
    async def burst(start, end):
        for pos in range(start, end, 4):
            await ws.send_bytes(codes[pos:pos + 4].tobytes())

    async def cancel():
        while True:
            event = await asyncio.wait_for(ws.receive_json(), 5)
            if event["type"] == "cancel":
                result["cancel"] += 1
                return
            assert event["type"] in {"playback", "mute"}

    await asyncio.sleep(.12)
    await ws.send_json({"type": "transcript", "text": FAKE_INPUT})
    text = FILLER if filler else FACT
    await ws.send_json({"type": "answer", "text": text})
    await ws.send_bytes(bytes(3840))  # 80 ms exact silence, never counted as sound.
    await burst(0, FRONT)
    if interrupt == "front":
        return await cancel()
    await asyncio.sleep(.78)
    text += FACT if filler else REASON
    await ws.send_json({"type": "answer", "text": text})
    await ws.send_bytes(bytes(3840))
    await burst(FRONT, FRONT + 24)
    await asyncio.sleep(.12)
    text += REASON if filler else TAIL
    await ws.send_json({"type": "answer", "text": text})
    await burst(FRONT + 24, TOTAL)
    if interrupt:
        return await cancel()
    # An early done must not truncate audio queued by either side.
    await ws.send_json({"type": "done", "text": text, "intent": "tech"})


# The meter is a silent parallel sink. It remains alive in continuous mode
# after the production output node disconnects, so quiet is directly observed.
TAP = """
registerProcessor("p2-output", class extends AudioWorkletProcessor {
  seq=0;
  process(inputs) {
    const x=inputs[0][0], y=new Int16Array(128);
    if (x) for (let i=0;i<x.length;i++) y[i]=Math.round(x[i]*32768);
    this.port.postMessage([this.seq++,currentFrame,y],[y.buffer]);
    return true;
  }
});
"""

# All identifiers, audio buffers and captions stay inside the ephemeral fixture.
OBSERVE = r"""(fact => {
  const Context=AudioContext, Socket=WebSocket, connect=AudioNode.prototype.connect;
  const m=window.p2={commits:0,cancels:0,answers:0,cumulative:true,lateText:false,clockOffsets:[],wire:0};
  let ctx, tap, dest, socket, previous="", base, click, start;
  const frame=()=>Math.round(ctx.currentTime*ctx.sampleRate);
  const elapsed=()=>performance.now()-start;
  const buf=new Int16Array(48000*6);
  window.AudioContext=class extends Context {
    constructor(options) {
      super({...options,sinkId:{type:"none"}});
      m.sink=this.sinkId?.type || "default";
      if (ctx || this.sampleRate!==48000) throw Error("Unexpected audio graph");
      ctx=this;
      const add=this.audioWorklet.addModule.bind(this.audioWorklet);
      this.audioWorklet.addModule=async (...args)=>{
        await add(...args);
        if(tap) return;
        await add("/__p2_monitor.js");
        tap=new AudioWorkletNode(ctx,"p2-output",{outputChannelCount:[1]});
        connect.call(tap,ctx.destination);
        let next;
        tap.port.onmessage=({data:[seq,f,y]})=>{
          if(base===undefined || (m.frames===undefined && f<base)) return;
          // currentFrame sometimes repeats once, then catches up. Never
          // overwrite a delivered render quantum with a duplicate timestamp.
          const i=m.frames??(f-base);
          if(i+y.length>buf.length) {m.overflow=true;return;}
          if(next!==undefined && seq!==next) m.missingQuantum=true;
          next=seq+1;
          m.drift=f-base-i;
          if(m.drift) m.clockOffsets.push([i,m.drift]);
          buf.set(y,i); m.frames=i+y.length;
          if(y.some(v=>Math.abs(v)>150)) {
            m.firstObserved??=elapsed();
            if(m.firstFrame===undefined) m.firstFrame=i;
            if(i-m.lastFrame>4800) m.resumedFrame??=i;
            m.lastFrame=i;
          } else if(click!==undefined && i>=click) m.quietObserved??=elapsed()-m.interrupt;
        };
      };
    }
  };
  AudioNode.prototype.connect=function(...args) {
    const result=connect.apply(this,args);
    if(tap && this!==tap && args[0]===ctx.destination) connect.call(this,tap,args[1]||0,0);
    return result;
  };
  navigator.mediaDevices.getUserMedia=async ()=>{
    dest=ctx.createMediaStreamDestination();
    dest.channelCount=1;
    voiceTracks.push(...dest.stream.getTracks());
    return dest.stream;
  };
  window.syntheticInput=async ()=>{
    // Deterministic modulated harmonics drive the real microphone graph and VAD.
    const source=ctx.createBufferSource(), audio=ctx.createBuffer(1,28800,48000);
    const x=audio.getChannelData(0);
    let angle=0;
    for(let i=0;i<x.length;i++){
      const t=i/48000;
      angle+=2*Math.PI*(185+38*Math.sin(t*27))/48000;
      x[i]=(.14+.09*Math.sin(t*42))*(Math.sin(angle)+.5*Math.sin(3*angle)+.4*Math.sin(7*angle));
    }
    source.buffer=audio; source.connect(dest);
    await new Promise(resolve=>{source.onended=resolve; source.start()});
    source.disconnect();
  };
  function visible(el, phrase) {
    if(!el || el.hidden || !el.checkVisibility({opacityProperty:true,visibilityProperty:true})) return false;
    const str=el.textContent, i=str.indexOf(phrase);
    if(i<0 || !phrase) return false;
    const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT), range=document.createRange();
    let n, offset=0;
    while((n=walker.nextNode())) {
      const end=offset+n.length;
      if(i>=offset && i<end) range.setStart(n,i-offset);
      if(i+phrase.length<=end){range.setEnd(n,i+phrase.length-offset);break;}
      offset=end;
    }
    const rects=Array.from(range.getClientRects()).filter(r=>r.width>0 && r.height>0);
    return rects.length>0 && rects.every(r=>r.left>=0 && r.top>=0 && r.right<=innerWidth && r.bottom<=innerHeight &&
      el.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)));
  }
  function paint(){
    const el=document.getElementById("voiceAnswer");
    if(m.visible==null && visible(el,el?.textContent.trim()[0])) m.visible=elapsed();
    if(m.useful==null && visible(el,fact)) m.useful=elapsed();
    if(click!==undefined && el.textContent.trim() && !el.hidden) m.lateText=true;
    requestAnimationFrame(paint);
  }
  window.WebSocket=class extends Socket {
    constructor(url,...rest) {
      if(url!=="ws://"+location.host+"/api/chat/voice/stream" || socket) throw Error("Unexpected socket");
      super(url,...rest);
      socket=this;
      this.addEventListener("message",e=>{
        if(start===undefined || click!==undefined) return;
        if(e.data instanceof ArrayBuffer) {m.firstPacket??=elapsed();m.wire+=e.data.byteLength/2;return;}
        const msg=JSON.parse(e.data);
        if(msg.type==="answer"){
          m.answers++;
          m.cumulative&&=msg.text.startsWith(previous);
          previous=msg.text;
          if(msg.text.includes(fact)) m.usefulWire??=elapsed();
        }
        if(msg.type==="done") {m.done=elapsed();m.matchesFinal=msg.text===previous;}
      });
    }
    send(data){
      if(typeof data==="string"){
        const event=JSON.parse(data);
        if(event.type==="commit") {
          m.commits++; base=frame(); start=performance.now();
          requestAnimationFrame(paint);
        }
        if(event.type==="playback") m.reported=event.first_sound_ms;
        if(event.type==="cancel") m.cancels++;
      }
      return super.send(data);
    }
  };
  document.addEventListener("click",e=>{
    if(start!==undefined && e.target.closest("#voiceAction")) {
      m.interrupt=elapsed(); click=m.clickFrame=frame()-base;
    }
  },true);
  window.injectLate=()=>{
    // Synthetic receive-side events after actual WS cancellation, not a second send.
    m.injectedAt=elapsed();
    m.injectedFrame=frame()-base;
    const text="过期测试字幕";
    for(const data of [JSON.stringify({type:"answer",text}),new Int16Array(1920).fill(3200).buffer,
                       JSON.stringify({type:"done",text,intent:"tech"})]){
      socket.dispatchEvent(new MessageEvent("message",{data}));
    }
  };
  window.readP2=()=>{
    if(m.injectedFrame!==undefined) m.afterInjection=(m.frames-m.injectedFrame)/48;
    const bytes=new Uint8Array(buf.buffer,0,m.frames*2);
    let binary="";
    for(let i=0;i<bytes.length;i+=8192) binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
    return [m,btoa(binary),voiceTracks.length===1 && voiceTracks.every(t=>t.readyState==="ended")];
  };
})"""


def accepted(row):
    checks = {
        "device_release": row["released"], "no_js_error": not row["errors"],
        "once": row["commits"] == 1 and row["cancels"] == int(bool(row["interrupt"])),
        "capture": (not row["capture_error"] and row["web_audio_first_ms"] is not None and
                    row["final_clock_offset"] == 0 and all(abs(d) <= 128 for _, d in row["clock_offsets"])),
        "caption": (row["first_info_visible_ms"] is not None and row["first_info_wire_ms"] is not None and row["cumulative"] and
                    row["first_info_visible_ms"] >= row["first_info_wire_ms"]),
        "audio_prefix": (not row["missing_tiles"] and not row["repeated_tiles"] and
                         row["ordered"] and row["max_edge_error_ms"] <= elapsed(EDGE_TOLERANCE)),
    }
    if row["interrupt"]:
        checks["local_silence"] = (row.get("active_before_click") and row["silence_ms"] <= 40
                                   and row["silent_callback_ms"] is not None
                                   and row["observed_after_click_ms"] >= 450)
        checks["late"] = (row["late_audio"] is False and not row["late_text"] and
                          row["late_injected_ms"] is not None and row["observed_after_injection_ms"] >= 250)
        checks["correct_segment"] = ((row["expert_first_ms"] is not None) == (row["interrupt"] == "expert"))
    else:
        checks["final"] = row["answers"] == 3 and row["final_matches"] and row["done_ms"] is not None
        checks["wire"] = row["wire_samples"] == TOTAL*TILE//2 + 2*1920
        checks["playout"] = (row["first_info_complete"] and row["handoff_gap_ms"] is not None
                             and row["decoded_tiles"] == TOTAL)
    return [key for key, ok in checks.items() if not ok]


def check(browser, origin, site, hub, codes, width, filler, interrupt):
    from tests.coach_voice_browser import expect, open_browser_context
    from tests.coach_voice_latency import released

    hub.on_commit = lambda ws, result: respond(ws, result, codes, filler, interrupt)
    before = len(hub.turns)
    ctx = open_browser_context(browser, origin, site, width)
    errors = []
    try:
        page = ctx.new_page()
        page.set_default_timeout(9000)
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        page.add_init_script(OBSERVE + "(" + json.dumps(FACT) + ")")
        page.goto(origin + "/pages/ai-assistant.html")
        state, button = page.locator("#voiceState"), page.locator("#voiceAction")
        page.locator("#voiceOpen").click()
        expect(state).to_have_text("想练什么？")
        if interrupt:
            page.locator("#voiceContinuous").check()
        button.click()
        expect(state).to_have_text("等你开口" if interrupt else "正在听")
        page.evaluate("syntheticInput()")
        expect(state).to_have_text("正在听")
        button.click()
        answer = page.locator("#voiceAnswer")
        if interrupt:
            # Let the probe, not the product's playback report, trigger the click.
            marker = "firstFrame" if interrupt == "front" else "resumedFrame"
            page.wait_for_function("key => p2.lastFrame - p2[key] >= 4800", arg=marker)
            expect(button).to_have_text("打断")
            button.click()
            expect(state).to_have_text("等你开口")
            page.wait_for_function("p2.frames - p2.clickFrame >= 7200")
            page.evaluate("injectLate()")
            page.wait_for_function("p2.frames - p2.clickFrame >= 28800")
            expect(answer).to_be_empty()
        else:
            expect(state).to_have_text("回答结束")
            expect(answer).to_have_text((FILLER if filler else "") + FACT + REASON + ("" if filler else TAIL))
            expect(page.locator("#voiceTranscript")).to_have_text(FAKE_INPUT)
            # Let the last render quantum cross the worklet's message port.
            page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))")
        page.locator("#voiceClose").click()
        expect(page.locator("#voicePanel")).not_to_be_visible()
        info, payload, tracks_ended = page.evaluate("readP2()")
        released(hub)
    finally:
        ctx.close()
    assert len(hub.turns) == before + 1
    result = hub.turns[-1]
    assert result["samples"] >= 1600 and result["commit"] == info["commits"] and result["cancel"] == info["cancels"]
    samples = np.frombuffer(base64.b64decode(payload), dtype="<i2")
    timings = measure(samples, codes, filler, click=info.get("clickFrame"))
    row = {
        "width": width, "filler": filler, "interrupt": interrupt, "web_audio_sink": info["sink"],
        "clock_offsets": info["clockOffsets"], "final_clock_offset": info.get("drift"), "wire_samples": info["wire"],
        "first_text_visible_ms": info.get("visible"), "first_info_visible_ms": info.get("useful"),
        "first_info_wire_ms": info.get("usefulWire"), "first_packet_ms": info.get("firstPacket"),
        "first_worklet_callback_ms": info.get("firstObserved"), "product_report_ms": info.get("reported"),
        "done_ms": info.get("done"), "click_ms": info.get("interrupt"),
        "click_graph_ms": elapsed(info.get("clickFrame")),
        "silent_callback_ms": info.get("quietObserved"), "late_text": info["lateText"],
        "observed_after_injection_ms": info.get("afterInjection"),
        "late_injected_ms": info.get("injectedAt"), "capture_error": bool(info.get("overflow") or info.get("missingQuantum")),
        "released": tracks_ended, "errors": errors, "final_matches": info.get("matchesFinal"),
        **{key: info[key] for key in ("commits", "cancels", "answers", "cumulative")}, **timings,
    }
    row = {key: round(value, 2) if isinstance(value, float) else value for key, value in row.items()}
    row["failed_checks"] = accepted(row)
    return row


def main():
    # Keep Playwright optional for unit tests. No file, host or upstream argument.
    from starlette.responses import Response
    from tests.coach_voice_browser import AIChatContractTests, Hub, app, serve, sync_playwright

    parser = argparse.ArgumentParser()
    parser.add_argument("--job-dir", type=Path, required=True)
    folder = parser.parse_args().job_dir.resolve()
    base = Path("output/learning-agent-p2").resolve()
    if base not in folder.parents:
        parser.error("use a fresh job under output/learning-agent-p2")
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / "metrics.json"
    output.touch(exist_ok=False)
    codes = signal()
    rows = []
    report = {
        "passed": False, "scope": "loopback only; fake mic, labelled noise codes, no ASR/model/TTS",
        "clock": "WS commit to visible clause at rAF and callbacks via performance.now. "
                 "Audio uses ordered render quanta from commit at 48 kHz. clock_offsets are [frame, drift_frames]. "
                 "0 ms silence means quiet in the first post-click block, 2.67 ms resolution.",
        "limits": "Headless Chrome viewports, not devices. No DAC/acoustic or production latency. "
                  "UI stop via click, not acoustic barge-in. Late frames injected at browser WS receive boundary.",
        "setup": {"response_delay_ms": 120, "expert_delay_after_front_send_ms": 780,
                  "leading_silence_ms_each": 80, "tile_ms": 10, "threshold_pcm16": THRESHOLD,
                  "correlation_floor": .84, "quantum_frames": 128, "edge_tolerance_ms": elapsed(EDGE_TOLERANCE),
                  "first_info_tile_ranges": {"direct": ANNOTATIONS[False], "filler": ANNOTATIONS[True]},
                  "signal_sha256": hashlib.sha256(codes.tobytes()).hexdigest()},
        "rows": rows,
    }

    async def observed(scope, receive, send):
        if scope.get("path") == "/__p2_monitor.js":
            return await Response(TAP, media_type="application/javascript")(scope, receive, send)
        await app(scope, receive, send)

    def write():
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = secrets.token_hex(32)
        hub = Hub(key)
        port = stack.enter_context(serve(hub.app))
        os.environ.update(IF_CHAT_BACKEND="agenthub", IF_VOICE_ENABLED="1", IF_COACH_TOKEN=key,
                          IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(serve(observed))}"
        browser = stack.enter_context(sync_playwright()).chromium.launch(
            channel="chrome", headless=True, args=[
                "--mute-audio", "--use-fake-device-for-media-stream", "--disable-background-networking",
                "--disable-component-update", "--disable-sync", "--no-proxy-server",
                "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1",
            ])
        stack.callback(browser.close)
        report["browser"] = browser.version
        for width in (1280, 390):
            for filler, interrupt in ((False, None), (True, None), (False, "front"), (True, "expert")):
                try:
                    row = check(browser, origin, site, hub, codes, width, filler, interrupt)
                except Exception as error:
                    report["failure"] = {"width": width, "filler": filler, "interrupt": interrupt,
                                         "error": type(error).__name__}
                    write()
                    raise
                rows.append(row)
                write()
                print(width, filler, interrupt, row["first_info_visible_ms"], row["web_audio_first_ms"],
                      row["handoff_gap_ms"], row.get("silence_ms"), row["failed_checks"], flush=True)
        report["passed"] = len(rows) == 8 and all(not r["failed_checks"] for r in rows)
        write()
        if not report["passed"]:
            raise SystemExit("See metrics.json for failed checks")


if __name__ == "__main__":
    main()
