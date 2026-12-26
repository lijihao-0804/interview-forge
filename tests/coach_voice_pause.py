"""Synthetic Chrome check for a brief interjection and a deliberate thinking pause."""

import asyncio
import base64
import io
import math
import os
import secrets
import struct
import tempfile
import wave
from contextlib import ExitStack, closing
from pathlib import Path

from tests.coach_voice_continuous import PROBE, clips
from tests.coach_voice_browser import (
    AIChatContractTests,
    Hub,
    app,
    connect_auth,
    expect,
    open_browser_context,
    serve,
    sync_playwright,
)


def short_clip(value):
    with wave.open(io.BytesIO(base64.b64decode(value))) as src:
        pcm = src.readframes(5360)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        out.writeframes(pcm)
    return base64.b64encode(buf.getvalue()).decode("ascii")


async def play(ws, result):
    await ws.send_json({"type": "transcript", "text": "合成开发录音"})
    await ws.send_json({"type": "answer", "text": "这是第一段。"})
    pcm = b"".join(
        struct.pack("<h", int(3700 * math.sin(0.082 * i))) for i in range(24000)
    )
    await ws.send_bytes(pcm)
    await ws.send_bytes(pcm)
    event = await ws.receive_json()
    assert event["type"] == "playback"
    result["first"] = event["first_sound_ms"]
    await asyncio.sleep(1.18)
    await ws.send_bytes(pcm)
    await ws.send_json(
        {"type": "done", "intent": "tech", "text": "这是第一段。随后还有一段。"}
    )


def exercise(browser, site, hub, origin, width, voice, shots):
    ctx = open_browser_context(browser, origin, site, width)
    page = ctx.new_page()
    page.set_default_timeout(9000)
    page.add_init_script("(" + PROBE + ")()")
    page.add_init_script("""{
      window.offsets = [];
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        if (this.buffer?.sampleRate === 24000) offsets.push(args[1] || 0);
        return start.apply(this,args);
      };
    }""")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(type(exc))))
    base = len(hub.turns)
    page.goto(origin + "/pages/ai-assistant.html")
    page.click("#voiceOpen")
    page.check("#voiceContinuous")
    page.select_option("#voicePace", "19")
    page.click("#voiceAction")
    state, action = page.locator("#voiceState"), page.locator("#voiceAction")
    expect(state).to_have_text("等你开口")
    page.evaluate("audio=>feed({audio})", voice)
    expect(state).to_have_text("正在听")
    page.click("#voiceHold")
    page.wait_for_timeout(1110)
    assert not hub.turns[-1]["commit"]
    expect(state).to_have_text("正在听")
    action.click()
    expect(state).to_have_text("正在回答")
    page.wait_for_timeout(155)
    page.evaluate("audio=>feed({audio,interrupt:true})", short_clip(voice))
    expect(state).to_have_text("刚才想插话吗？")
    expect(page.locator("#voiceAnswer")).to_contain_text("随后还有一段")
    page.wait_for_timeout(260)
    trace = page.evaluate("trace")
    assert trace["near"] <= trace["gate"] <= trace["silent"] and trace["near"] > 0
    assert len(hub.turns) == base + 1 and hub.turns[-1]["commit"] == 1
    assert "endpoint_ms" not in hub.turns[-1]
    assert page.evaluate("voiceTracks.every(t=>!t.enabled)")
    assert page.evaluate("offsets") == [0, 0]
    assert page.locator("#voicePanel").evaluate("e=>e.scrollWidth<=e.clientWidth")
    page.screenshot(path=shots / f"pause-{width}.png")
    if width == 1280:
        page.click("#voiceResume")
        expect(state).to_have_text("正在回答")
        expect(state).to_have_text("等你开口")
        offsets = page.evaluate("offsets")
        assert len(offsets) == 5 and 0 < offsets[2] < 1 and offsets[3:] == [0, 0], (
            offsets
        )
        assert page.evaluate("trace.ref") > trace["ref"]
        print("verified resume offset (s)", round(offsets[2], 3), flush=True)
        page.click("#voiceRevoke")
    else:
        page.evaluate(
            """window.dispatchEvent(new StorageEvent("storage", {key:"forge.auth.snapshot.v1"}))"""
        )
    expect(page.locator("#voicePanel")).not_to_be_visible()
    assert page.evaluate("released() && !voiceAnswer.textContent")
    stopped = page.evaluate("offsets.length")
    page.wait_for_timeout(550)
    assert page.evaluate("offsets.length") == stopped
    assert len(hub.turns) == base + 1 and not errors, errors
    for _ in range(100):
        with closing(connect_auth()) as db:
            if (
                not hub.threads
                and not db.execute("SELECT 1 FROM coach_voice_panels").fetchone()
            ):
                break
        page.wait_for_timeout(60)
    else:
        raise AssertionError("pending panel")
    ctx.close()
    print(
        width,
        "manual finish; short interjection; no duplicate turn; revoked",
        flush=True,
    )


def main():
    root = Path("output/learning-agent-p2")
    root.mkdir(parents=True, exist_ok=True)
    shots = Path(tempfile.mkdtemp(prefix="interjection-", dir=root))
    print(shots, flush=True)
    voice = clips()[2]
    with ExitStack() as stack:
        site = AIChatContractTests()
        site.setUp()
        stack.callback(site.tearDown)
        key = secrets.token_hex(32)
        hub = Hub(key)
        hub.continuous_audio = []
        hub.on_commit = play
        port = stack.enter_context(serve(hub.app))
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--mute-audio", "--use-fake-device-for-media-stream"],
        )
        stack.callback(browser.close)
        os.environ.update(
            IF_CHAT_BACKEND="agenthub",
            IF_VOICE_ENABLED="1",
            IF_COACH_TOKEN=key,
            IF_COACH_LOOPBACK_PORT=str(port),
        )
        origin = f"http://127.0.0.1:{stack.enter_context(serve(app))}"
        for width in (1280, 390):
            exercise(browser, site, hub, origin, width, voice, shots)


if __name__ == "__main__":
    main()
