"""Replay A/B/C PCM deliveries through client.js in an offline, visible Chrome tab.

Usage: E:/python/python.exe -B -X utf8 tools/voice_lab/interrupt_player.py <folder>
Times start at first delivery. Feed starts at ~350 ms. The barge clock starts
at the first |sample| > 500 in that input, as in client.js. Silence is the
exclusive end of the last post-gate sample above one PCM16 count. Both are
on the AudioContext render clock. The VAD decision is also timed on the JS
clock. Neither speaker latency nor remote cancellation is measured. A late
40 ms probe follows the recorded deliveries and is excluded from their count.
A silent or already drained player yields null latency and a nonzero exit.
"""

import argparse
import base64
import json
import math
import os
import tempfile
import wave
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1] / "output" / "voice-lab"
WORK = LAB / "local-interrupt"


def read_pcm(path, rate):
    with wave.open(str(path), "rb") as audio:
        if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, rate):
            raise ValueError(f"{path.name}: expected mono {rate} Hz PCM16")
        data = audio.readframes(audio.getnframes())
        if not data or len(data) != audio.getnframes() * 2:
            raise ValueError(f"{path.name}: empty or incomplete WAV")
    return base64.b64encode(data).decode("ascii"), len(data)


def read_case(folder, name):
    audio, size = read_pcm(folder / f"{name}.wav", 24000)
    packets = json.loads((folder / f"{name}.json").read_text(encoding="utf-8-sig"))["packets"]
    previous = total = 0
    for ms, count in packets:
        if (type(ms) not in (int, float) or not math.isfinite(ms) or ms < previous
                or type(count) is not int or count <= 0 or count % 2):
            raise ValueError(f"{name}: expected ordered [ms, even positive byte count] packets")
        previous = ms
        total += count
    if not packets or packets[0][0] != 0 or total != size:
        raise ValueError(f"{name}: expected first packet at 0 ms and exactly {size} PCM bytes")
    return {"audio": audio, "packets": packets}


# Render-thread timestamps avoid counting ScriptProcessor / UI callback delivery lag.
# The output stays zero. Only frame indices cross back to the page.
METER = """
class Meter extends AudioWorkletProcessor {
  first = null;
  end = null;
  count = 0;
  gapStart = null;
  process(inputs, outputs) {
    const x = inputs[0][0], quantum = outputs[0][0].length;
    if (x) for (let i = 0; i < x.length; i++) {
      if (Math.abs(x[i]) > 1/32768) {
        // A continuous render tail after mute is latency, not a restart.
        if (this.end !== null && currentFrame+i-this.end >= quantum) this.gapStart = this.end;
        this.first ??= currentFrame + i;
        this.end = currentFrame + i + 1;
      }
    }
    if (++this.count % 8 === 0)
      this.port.postMessage({first:this.first, end:this.end, gapStart:this.gapStart,
                             through:currentFrame+quantum, quantum});
    return true;
  }
}
registerProcessor('meter', Meter);
"""


# Appended inside the client's closure, before its signaling and transport code.
# Use the actual buffer(), utter(), mute(), output(), gate and scheduled queue.
REPLAY = """
  const {audio, packets, meter} = argumentsForReplay;
  refs.ws = {readyState: 0};  // utter processes every block locally, no socket
  const url = URL.createObjectURL(new Blob([meter], {type:'text/javascript'}));
  try {
    if (document.visibilityState !== 'visible') throw Error('background tab');
    await ctx.audioWorklet.addModule(url);
    const tap = new AudioWorkletNode(ctx, 'meter');
    let read;
    tap.port.onmessage = ({data}) => { read = data; };
    gate.connect(tap);
    tap.connect(ctx.destination);
    const rate = ctx.sampleRate, frame = () => Math.round(ctx.currentTime*rate);
    const ms = frames => frames * 1000/rate;
    const round = n => Math.round(n * 1000)/1000;
    async function observe(target) {
      const until = performance.now()+3000;
      while (!read || read.through < target) {
        if (performance.now()>until) throw Error('PCM observer stalled');
        await delay(10);
      }
    }
    const speech = pcm(interrupt), bytes = pcm(audio).buffer;
    const onset = speech.findIndex(x=>Math.abs(x)>500);
    if (onset < 0) throw Error('no barge onset');
    let offset = 0;
    const events = packets.map(([at,n]) => {
      const chunk = bytes.slice(offset, offset+n);
      offset += n;
      return [at, chunk];
    });
    events.push([350, null]);
    events.sort((a,b)=>a[0]-b[0]);
    let cut, pending, inputFrame, inputTask, feedTime, late = 0, jitter = 0;
    const cleared = () => !scheduled.length && next === 0 && gate.gain.value === 0;
    let stayedClear = true;
    const clientMute = mute;
    mute = () => {
      cut = frame();
      pending = Math.max(0, next*rate-cut);
      clientMute();
      stayedClear = cleared();
    };
    await observe(frame()+rate/20);
    const origin = frame(), start = performance.now();
    for (const [at,chunk] of events) {
      const wait = start + at - performance.now();
      if (wait > 0) await delay(wait);
      if (chunk) {
        jitter = Math.max(jitter, Math.abs(performance.now()-start-at));
        output(chunk);
        if (r.mute !== undefined) {
          late++;
          stayedClear &&= cleared();
        }
      } else {
        feedTime = performance.now()-start;
        inputFrame = frame();
        inputTask = utter(speech, true);
      }
    }
    await inputTask;
    if (cut === undefined) throw Error('client did not detect barge');
    // Even for a single prebuffered delivery, test a nonzero 40 ms stale packet.
    await observe(cut + rate/10);
    const probe = frame();
    output(new Int16Array(960).fill(8192).buffer);
    await observe(probe + rate/4);
    const {first, end, gapStart, through, quantum} = read;
    const voice = inputFrame + onset*rate/16000;
    const restarted = gapStart !== null && gapStart >= cut;
    const blocked = stayedClear && cleared() && !restarted && (end === null || end <= probe);
    const reason = !blocked ? 'late_audio_or_queue' :
        first === null || first > voice || !pending || end < cut-quantum
          ? 'no_active_playback_at_interrupt' : null;
    return {
      ok: !reason, ...(reason ? {reason} : {}),
      feed_js_ms: round(feedTime), feed_ms: round(ms(inputFrame-origin)),
      barge_ms: round(ms(voice-origin)),
      barge_to_mute_js_ms: round(r.mute-r.barge),
      queued_at_mute_ms: round(ms(pending)),
      mute_ms: round(ms(cut-origin)), pcm_end_ms: end === null ? null : round(ms(end-origin)),
      feed_to_silence_ms: reason ? null : round(ms(end-inputFrame)),
      barge_to_silence_ms: reason ? null : round(ms(end-voice)),
      packets: packets.length, late_packets: late, late_blocked: blocked,
      probe_window_ms: round(ms(through-probe)),
      max_packet_error_ms: round(jitter)
    };
  } finally {
    URL.revokeObjectURL(url);
    await ctx.close();
  }
}
"""


def player_source():
    client = (HERE / "client.js").read_text(encoding="utf-8")
    prefix, marker, _ = client.partition("  async function event(e){")
    if not marker or "function output(bytes)" not in prefix:
        raise ValueError("client.js playback boundary changed")
    return "async argumentsForReplay => (" + prefix + REPLAY + ")(argumentsForReplay)"


def measure(cases, interrupt):
    # Playwright's temporary profile, driver files and downloads stay under WORK.
    WORK.mkdir(parents=True, exist_ok=True)
    source = player_source()
    with tempfile.TemporaryDirectory(dir=WORK) as scratch, ExitStack() as restore:
        for key in ("TEMP", "TMP", "TMPDIR"):
            if key in os.environ:
                restore.callback(os.environ.__setitem__, key, os.environ[key])
            else:
                restore.callback(os.environ.pop, key, None)
            os.environ[key] = scratch
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True, args=[
                "--disable-background-networking", "--disable-component-update",
                "--host-resolver-rules=MAP * ~NOTFOUND", "--autoplay-policy=no-user-gesture-required",
            ])
            try:
                ctx = browser.new_context(offline=True, service_workers="block")
                # Secure context for AudioWorklet. Fulfilled in memory, no HTTP server.
                url = "https://localhost/"
                policy = "default-src 'none'; script-src blob:; worker-src blob:; connect-src 'none'"
                ctx.route("**/*", lambda route: route.fulfill(
                    content_type="text/html", body="<!doctype html>",
                    headers={"Content-Security-Policy": policy}
                ) if route.request.url == url else route.abort())
                page = ctx.new_page()
                page.goto(url)
                page.bring_to_front()
                results = {name: page.evaluate(source, {
                    **case, "mode": "pcm", "interrupt": interrupt, "meter": METER,
                }) for name, case in cases.items()}
                return {"chrome": browser.version, "scope": "local post-gate PCM, 48000 Hz",
                        "barge": "first abs(input)>500", "silence": "after last abs(PCM)>1/32768",
                        "results": results}
            finally:
                browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    cases = {name: read_case(folder, name) for name in "ABC"}
    interrupt, _ = read_pcm(LAB / "inputs" / "barge.wav", 16000)
    report = measure(cases, interrupt)
    print(json.dumps(report, separators=(",", ":")))
    return 0 if all(row["ok"] for row in report["results"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
