"""Local synthetic Chrome check. Requires the two Windows voice_lab synthetic inputs.
Always uses the test Hub on a random loopback port. No real microphone or provider.
"""
import base64
import json
import math
import os
import secrets
import struct
import wave
from contextlib import ExitStack, closing
from pathlib import Path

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

# Inject only the synthetic source. The actual capture, echo reference,
# WebRTC detector, IPC, playback graph, HTTP and WebSockets remain unmodified.
PROBE = """() => {
  const Context = window.AudioContext, Processor = window.AudioWorkletNode;
  let ctx, dest, echo, gate;
  const m=window.trace={ref:0,echoFrames:0,near:0,gate:0,silent:0};
  window.AudioContext=class extends Context {
    constructor(...args) { super(...args);ctx=this; }
    createGain() {
      const node=super.createGain();
      const off=node.disconnect.bind(node);
      node.disconnect=(...args)=>{
        if(m.near && !m.gate && node.gain.value===0) m.gate=performance.now();
        return off(...args);
      };
      return node;
    }
  };
  navigator.mediaDevices.getUserMedia=async()=>{
    dest=ctx.createMediaStreamDestination();
    dest.channelCount=1;
    echo=ctx.createDelay(1); echo.delayTime.value=.12;
    gate=ctx.createGain(); gate.gain.value=.38;
    echo.connect(gate).connect(dest);
    voiceTracks.push(...dest.stream.getTracks());
    return dest.stream;
  };
  window.AudioWorkletNode=class extends Processor {
    constructor(c,name,opts) {
      super(c,name,opts);
      if(name==="forge-voice-output" && echo && c===echo.context) this.connect(echo);
      if(name!=="forge-voice-mic" || !opts.processorOptions?.continuous) return;
      this.port.addEventListener("message",e=>{
        if(!e.data?.reference) return;
        const vol=Math.max(...e.data.reference.map(Math.abs));
        if(vol>400) {
          m.ref++;
          if(!m.near && e.data.level>.01) m.echoFrames++;
        }
        if(m.speak && !m.near && e.data.level>.11) m.near=performance.now();
        if(m.gate && !m.silent && vol<20) m.silent=performance.now();
      });
      this.port.start();
    }
  };
  window.feed=async ({audio,interrupt})=>{
    const buf=await ctx.decodeAudioData(Uint8Array.from(atob(audio),c=>c.charCodeAt(0)).buffer);
    const s=ctx.createBufferSource();s.buffer=buf;s.connect(dest);
    if(interrupt) m.speak=true;
    await new Promise(resolve=>{s.onended=resolve;s.start()});
    s.disconnect();
  };
  window.released=()=>voiceTracks.every(t=>t.readyState==="ended");
}"""


def clips():
    import io
    def encoded(pcm):
        data = io.BytesIO()
        with wave.open(data, "wb") as out:
            out.setparams((1,2,16000,0,"NONE","not compressed"))
            out.writeframes(pcm)
        return base64.b64encode(data.getvalue()).decode("ascii")

    def synthetic(name):
        with wave.open(str(Path("output/voice-lab/inputs")/(name+".wav"))) as src:
            assert (src.getnchannels(), src.getsampwidth(), src.getframerate()) == (1,2,16000)
            return src.readframes(src.getnframes())
    first, barge = synthetic("detail"), synthetic("barge")
    # A 1.24 s intra-sentence gap, followed by a spoken correction.
    phrase = first[3200:27840] + bytes(39680) + barge[3200:26240]
    noise = b"".join(struct.pack("<h", ((i*1357)%240)-120) for i in range(12000))
    impulse = barge[5500:8060]
    return (encoded(noise + impulse + bytes(16000)), encoded(phrase), encoded(barge[3200:29000]))


def exercise(browser, origin, site, hub, width, inputs):
    noise, phrase, barge = inputs
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.add_init_script("("+PROBE+")()")
    errors, tickets = [], []
    page.on("pageerror",lambda exc: errors.append(type(exc).__name__))
    def observe(req):
        if req.method=="POST" and req.url==origin+"/api/chat/voice" and req.post_data_json["op"]=="ticket":
            tickets.append(1)
    page.on("request",observe)
    page.set_default_timeout(9500)
    url=origin+"/pages/ai-assistant.html"
    page.goto(url)
    voice=page.locator("#voicePanel")
    mode=page.locator("#voiceContinuous")
    action=page.locator("#voiceAction")
    state=page.locator("#voiceState")
    base=len(hub.turns)
    hub.interview=INTERVIEWS[width]
    def shot(name):
        assert voice.evaluate("e=>e.scrollWidth<=e.clientWidth && document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=SHOTS/f"continuous-{name}-{width}.png")
    def enter(fast=False):
        page.locator("#voiceOpen").click()
        expect(mode).not_to_be_checked()
        mode.check()
        pace = page.locator("#voicePace")
        expect(pace).to_have_value("45")
        if fast:
            pace.select_option("19")
        expect(action).to_have_text("同意并开启连续对话")
        expect(action).to_be_in_viewport(ratio=1)
        assert page.evaluate("released()")
        shot("quick-opt-in" if fast else "opt-in")
        action.click()
        expect(state).to_have_text("等你开口")
        expect(page.locator("#voiceRevoke")).to_be_visible()
    def cleared():
        expect(voice).not_to_be_visible()
        assert page.evaluate("released()")
        for _ in range(100):
            with closing(connect_auth()) as db:
                if not hub.threads and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone() and not db.execute(
                    "SELECT 1 FROM coach_learning_sessions WHERE revoked_at IS NOT NULL AND delivered_at IS NULL"
                ).fetchone():
                    return
            page.wait_for_timeout(50)
        raise AssertionError("stale panel")
    enter()
    page.evaluate("d=>feed(d)", {"audio":noise})
    expect(state).to_have_text("等你开口")
    assert not tickets and len(hub.turns)==base and not hub.threads
    shot("idle")
    page.evaluate("d=>feed(d)", {"audio":phrase})
    expect(state).to_have_text("正在听")
    expect(state).to_have_text("正在回答")
    page.wait_for_timeout(880)
    assert len(tickets)==1 and len(hub.turns)==base+1
    first=hub.turns[-1]
    assert first["commit"]==1 and 1650<=first["endpoint_ms"]<=2400 and first["samples"]>60000
    assert not first["cancel"] and first["max_packet"]==2560
    expect(page.locator("#voiceTiming")).to_have_text(
        f"判停 {first['endpoint_ms']} ms · 提交至首声 {first['first']} ms")
    assert page.evaluate("trace.echoFrames")>=10
    shot("speaking")
    page.evaluate("d=>feed(d)", {"audio":barge,"interrupt":True})
    m = page.evaluate("trace")
    print("probe",width,m,hub.turns[base:],flush=True)
    expect(state).to_have_text("正在听")
    assert 0<m["near"]<=m["gate"]<=m["silent"]
    assert m["silent"]-m["gate"]<240
    assert first["cancel"]==1 and len(tickets)==2
    shot("barge")
    action.click()
    expect(state).to_have_text("正在回答")
    second=hub.turns[-1]
    assert second["commit"]==1 and "endpoint_ms" not in second
    assert second["head_peak"]>2500 and second["max_packet"]==2560
    assert hub.bindings[base]==hub.bindings[base+1]
    if width == 1280:
        action.click()
    expect(state).to_have_text("等你开口")
    page.wait_for_timeout(410)
    assert len(hub.turns)==base+2
    if width==1280:
        other=ctx.new_page()
        other.goto(url)
        other.locator("#voiceOpen").click()
        expect(other.locator("#voiceAction")).to_have_text("撤销语音授权")
        other.locator("#voiceAction").click()
        cleared()
        other.close()
    else:
        page.locator("#voiceRevoke").click()
        cleared()
    page.locator("#voiceOpen").click()
    expect(mode).not_to_be_checked()
    expect(action).to_have_text("同意并开始说话")
    page.locator("#voiceClose").click()
    enter(fast=True)
    page.evaluate("d=>feed(d)", {"audio":barge})
    expect(state).to_have_text("正在回答")
    expect(page.locator("#voiceTiming")).to_contain_text("提交至首声")
    quick = hub.turns[-1]
    assert 620<=quick["endpoint_ms"]<=1050 and quick["commit"]==1
    shot("quick")
    page.evaluate("() => {Object.defineProperty(document,'hidden',{value:true,configurable:true}); document.dispatchEvent(new Event('visibilitychange'));}")
    cleared()
    page.evaluate("() => {delete document.hidden; document.dispatchEvent(new Event('visibilitychange'));}")
    enter()
    other = create_user(f"Switch{width}","password-2")
    login = ctx.request.post(origin+"/api/login",headers={"origin":origin},
                             data={"username":other["username"],"password":"password-2"})
    assert login.status == 201
    # The old idle panel has no socket and no storage signal. Its own
    # authenticated control probe must release capture on the next check.
    cleared()
    assert len(tickets)==3 and not errors
    evidence={"width":width,"quiet_tickets":0,"tickets":len(tickets),"turns":hub.turns[base:],
              "near_to_gate_ms":round(m["gate"]-m["near"],1),
              "gate_to_silent_frame_ms":round(m["silent"]-m["gate"],1),
              "echo_frames":m["echoFrames"],"released":True}
    print("verified",evidence,flush=True)
    (SHOTS/f"continuous-{width}.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
    ctx.close()


def main():
    SHOTS.mkdir(parents=True,exist_ok=True)
    inputs=clips()
    with ExitStack() as stack:
        site=AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key=secrets.token_hex(32)
        hub=Hub(key)
        # Modulated far-end audio, also injected at 38% gain with 120 ms delay.
        pcm=b"".join(struct.pack("<h",int((3700+1600*math.sin(i*.0009))*math.sin(.06*i+2*math.sin(.002*i))))
                    for i in range(24000))
        hub.continuous_audio=[pcm]*4
        port=stack.enter_context(serve(hub.app))
        pw=stack.enter_context(sync_playwright())
        browser=pw.chromium.launch(channel="chrome",headless=True,args=["--mute-audio","--use-fake-device-for-media-stream"])
        stack.callback(browser.close)
        os.environ.update(IF_CHAT_BACKEND="agenthub",IF_VOICE_ENABLED="1",IF_COACH_TOKEN=key,
                          IF_COACH_LOOPBACK_PORT=str(port))
        origin=f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        for width in (1280,390):
            exercise(browser,origin,site,hub,width,inputs)


if __name__=="__main__":
    main()
