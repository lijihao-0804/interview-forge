"""Developer-only, short-lived loopback page for a manual voice device check."""
from __future__ import annotations

import argparse
import base64
import hashlib
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_ASSETS = {
    "/assets/coach-voice-vad.js": "application/javascript",
    "/assets/coach-voice-worklet.js": "application/javascript",
    "/assets/vendor/libfvad-2.0.7.wasm": "application/wasm",
}
_SESSION_SECONDS = 600

_CSS = """
* {box-sizing:border-box}
body {margin:0;background:#f5f6fb;color:#172033;font:15px/1.55 system-ui,"Microsoft YaHei",sans-serif}
main {max-width:620px;margin:auto;padding:clamp(14px,4vw,24px)}
h1 {font-size:24px;margin:0}
header,.status,label,section,dt,dd,footer {display:flex;align-items:center;gap:10px}
header,.status,section {justify-content:space-between}
p {margin:8px 0 14px}
p,dt,small {color:#535e76;font-size:14px}
strong,output {color:#4843bc}
article {border:1px solid #d6dded;background:white;padding:16px;border-radius:16px}
.status {font-size:17px;font-weight:600}
output,dd {font-variant-numeric:tabular-nums}
meter {width:100%;height:14px;display:block;margin:6px 0 12px;accent-color:#5654d4}
label {align-items:flex-start}
input {flex:none;width:20px;height:20px;margin:2px 0;accent-color:#5654d4}
button,select {font:inherit;min-height:44px;border:1px solid #cccde9;border-radius:10px;
  background:#fff;color:#35328d;padding:7px 10px}
button {flex:1;cursor:pointer;font-weight:600}
button:disabled,select:disabled {cursor:default;background:#f3f4f9;color:#73798c;border-color:#eaebf2}
button:enabled#start {background:#5654d4;color:white}
button:enabled#stop {color:#a12036;border-color:#bf334a}
:focus-visible {outline:3px solid #5654d4;outline-offset:2px}
section,footer {margin:12px 0}
dl {margin:14px 0 0}
dl div {border-top:1px solid #e4e6f0;display:flex;justify-content:space-between;gap:10px;padding:9px 0}
dt {flex-shrink:0}
dd {margin:0;text-align:right;justify-content:flex-end}
small {display:block;margin-top:10px}
"""

_SCRIPT = """
(() => {
  "use strict";
  const by = id => document.getElementById(id);
  const consent = by("consent"), start = by("start"), stop = by("stop");
  const play = by("play"), mute = by("mute"), pause = by("pause");
  const limit = 45000;
  let active = null;

  function controls() {
    consent.disabled = pause.disabled = !!active;
    start.disabled = !!active || !consent.checked;
    stop.disabled = !active;
    play.disabled = !active?.live || !!active.tone || active.recording;
    mute.disabled = !active?.tone;
  }
  function silence(s) {
    const tone = s.tone;
    if (!tone) return;
    s.tone = null;
    tone.gate.gain.value = 0;
    tone.gate.disconnect();
    tone.osc.onended = null;
    if (tone.started) tone.osc.stop();
    tone.osc.disconnect();
  }
  function release(s, message) {
    if (!s || s !== active) return;
    active = null;
    clearTimeout(s.expiry);
    clearInterval(s.clock);
    if (s.tone) by("interruption").textContent = "自测已停止";
    if (s.cutAt != null) by("silence").textContent = "未测得";
    silence(s);
    for (const track of s.stream?.getTracks() || []) {
      track.onended = null;
      track.stop();
    }
    s.source?.disconnect();
    for (const node of [s.mic, s.monitor]) {
      if (!node) continue;
      node.onprocessorerror = node.port.onmessage = null;
      node.port.close();
      node.disconnect();
    }
    if (s.ctx) {
      s.ctx.onstatechange = null;
      s.ctx.close().catch(() => {});
    }
    s.vad?.close();
    by("level").value = 0;
    by("phase").textContent = message;
    by("remaining").textContent = "已停止";
    consent.checked = false;
    controls();
  }
  function leave() {
    release(active,"页面已离开，请重新授权");
    consent.checked = false;
    controls();
  }
  function current(s) {
    if (s !== active) return false;
    if (document.hidden || !document.hasFocus()) leave();
    else if (performance.now() >= s.until) release(s,"45 秒自测结束");
    return s === active;
  }
  function cut(s, reason) {
    const heard = s.tone.reference;
    const now = performance.now();
    silence(s);
    s.cutAt = heard ? now : null;
    by("silence").textContent = heard ? "等待静音参考帧" : "未测得有效参考帧";
    by("interruption").textContent = reason;
    controls();
  }
  function observe(s, {frame, reference, level}) {
    if (!current(s)) return;
    const now = performance.now();
    by("level").value = level;
    if (s.tone && reference.some(v => Math.abs(v) > 150)) s.tone.reference = true;
    if (s.cutAt != null && reference.every(v => v === 0)) {
      by("silence").textContent = Math.round(now - s.cutAt) + " ms";
      s.cutAt = null;
    }
    // Use the site's two-input worklet and strict onset while output is playing.
    // No preview, upload queue or recording. Wipe the pre-roll too.
    const detected = s.vad.detect(frame, reference, s.recording, !!s.tone);
    frame.fill(0);
    reference.fill(0);
    if (!s.recording) {
      if (!detected.head) return;
      if (s.tone) cut(s,"检测到插话，测试音已关");
      s.recording = true;
      s.last = now;
      s.quiet = 0;
      s.frames = detected.head.length;
      by("phase").textContent = "检测到讲话";
      controls();
      return;
    }
    s.frames++;
    if (detected.voiced) { s.last = now; s.quiet = 0; }
    else s.quiet++;
    if (s.quiet < s.pause && s.frames < 750) return;
    by("endpoint").textContent = s.quiet >= s.pause ?
      Math.round(now - s.last) + " ms" : "已达 30 秒，未判停";
    s.vad.clear();
    s.recording = false;
    by("phase").textContent = "等待开口";
    controls();
  }
  async function begin(event) {
    if (!event.isTrusted || active || !consent.checked || document.hidden || !document.hasFocus()) return;
    const s = active = {until:performance.now()+limit, pause:pause.value === "19" ? 19 : 45, recording:false};
    const failed = () => release(s,"音频不可用，请检查权限和浏览器");
    by("phase").textContent = "等待麦克风许可";
    for (const id of ["endpoint","silence","interruption"]) by(id).textContent = "未测";
    by("remaining").textContent = "45 秒";
    controls();
    s.expiry = setTimeout(() => release(s,"45 秒自测结束"),limit);
    s.clock = setInterval(() => {
      if (current(s)) by("remaining").textContent = Math.ceil((s.until-performance.now())/1000)+" 秒";
    },250);
    try {
      if (!isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) return failed();
      const ctx = s.ctx = new AudioContext({sampleRate:48000, latencyHint:"interactive"});
      if (ctx.sampleRate !== 48000) return failed();
      await Promise.all([ctx.resume(),ctx.audioWorklet.addModule("/assets/coach-voice-worklet.js")]);
      if (!current(s)) return;
      const vad = await ForgeVoiceVAD.create();
      if (!current(s)) return vad.close();
      s.vad = vad;
      const stream = await navigator.mediaDevices.getUserMedia({
        video:false, audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}
      });
      if (!current(s)) {
        for (const track of stream.getTracks()) track.stop();
        return;
      }
      s.stream = stream;
      if (!stream.active || !stream.getAudioTracks().length || ctx.state !== "running") return failed();
      for (const track of stream.getAudioTracks()) track.onended = failed;
      ctx.onstatechange = () => { if (ctx.state !== "running") failed(); };
      s.mic = new AudioWorkletNode(ctx,"forge-voice-mic",{
        numberOfInputs:2,outputChannelCount:[1],processorOptions:{continuous:true}
      });
      s.monitor = new AudioWorkletNode(ctx,"forge-voice-output",{outputChannelCount:[1]});
      s.mic.onprocessorerror = s.monitor.onprocessorerror = failed;
      s.mic.port.onmessage = e => {
        try { observe(s,e.data); } catch { failed(); }
      };
      s.source = ctx.createMediaStreamSource(stream);
      s.source.connect(s.mic);
      s.mic.connect(ctx.destination); // The capture worklet outputs only silence.
      s.monitor.connect(ctx.destination);
      s.monitor.connect(s.mic,0,1);
      s.live = true;
      by("phase").textContent = "等待开口";
      controls();
    } catch { failed(); }
  }
  play.onclick = event => {
    const s = active;
    if (!event.isTrusted || !s || !current(s) || play.disabled) return;
    try {
      const tone = s.tone = {osc:s.ctx.createOscillator(), gate:s.ctx.createGain(), reference:false};
      s.cutAt = null;
      tone.osc.frequency.value = 440;
      tone.gate.gain.value = .04;
      tone.osc.connect(tone.gate).connect(s.monitor);
      tone.osc.onended = () => {
        if (active !== s || s.tone !== tone) return;
        tone.osc.disconnect();
        tone.gate.disconnect();
        s.tone = null;
        by("interruption").textContent = "测试音结束，未触发打断";
        controls();
      };
      by("interruption").textContent = "请短促插话或手动关音";
      by("silence").textContent = "未测";
      tone.osc.start();
      tone.started = true;
      tone.osc.stop(s.ctx.currentTime+4);
      controls();
    } catch { release(s,"无法播放测试音"); }
  };
  mute.onclick = () => { if (active?.tone) cut(active,"已手动关音"); };
  consent.onchange = controls;
  consent.checked = false;
  start.onclick = begin;
  stop.onclick = () => release(active,"自测已停止");
  for (const name of ["blur","pagehide"]) window.addEventListener(name, leave);
  document.addEventListener("visibilitychange", () => { if (document.hidden) leave(); });
  document.addEventListener("freeze", leave);
  document.addEventListener("keydown", e => { if (e.key === "Escape") stop.click(); });
  controls();
})();
"""

_HTML = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>语音设备自测</title>
<style>{_CSS}</style>
</head>
<body>
<main>
  <header><h1>语音设备自测</h1><strong>仅限本机</strong></header>
  <p>只检测声音活动，不转写、不上传、不保存。请用虚构内容。切到后台、失焦或满 45 秒会停止。</p>
  <article>
    <div class="status"><span id="phase" role="status">麦克风未开启</span><output id="remaining">最长 45 秒</output></div>
    <meter id="level" aria-label="输入峰值" min="0" max="1" value="0"></meter>
    <section><label for="pause">判停间隔</label><select id="pause">
      <option value="45">面试 · 1.8 秒</option><option value="19">快问 · 0.76 秒</option>
    </select></section>
    <label><input type="checkbox" id="consent" autocomplete="off">我同意本次临时使用麦克风，声音只在此页处理。</label>
    <footer><button id="start" disabled>开启自测</button><button id="stop" disabled>停止并释放</button></footer>
    <p>说一句话后停顿，观察判停。可选测试音请先调低音量，播放时短说一句“等一下”，或手动关音。关音后仍会检测讲话。</p>
    <footer><button id="play" disabled>播放 4 秒测试音</button><button id="mute" disabled>仅关测试音</button></footer>
    <dl>
      <div><dt>末次语音帧至判停</dt><dd id="endpoint">未测</dd></div>
      <div><dt>打断</dt><dd id="interruption" role="status">未测</dd></div>
      <div><dt>关音至静音参考帧</dt><dd id="silence">未测</dd></div>
    </dl>
  </article>
  <small>时间仅表示浏览器处理帧的间隔。测试音不能证明模型首声时间。扬声器是否仍有尾音，请现场听辨。</small>
</main>
<script src="/assets/coach-voice-vad.js"></script>
<script>{_SCRIPT}</script>
</body></html>""".encode()


def _integrity(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode("ascii") + "'"


_POLICY = (
    "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; "
    f"script-src 'self' 'wasm-unsafe-eval' {_integrity(_SCRIPT)}; style-src {_integrity(_CSS)}; "
    "connect-src 'self'; worker-src 'self'"
)


class _Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *_args):
        # No request lines, referrers, device data or persistent access log.
        pass

    def send_error(self, code, message=None, explain=None):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True

    def do_GET(self):
        host = f"127.0.0.1:{self.server.server_port}"
        headers = self.headers
        if (headers.get_all("Host", []) != [host]
                or headers.get_all("Origin", []) not in ([], [f"http://{host}"])
                or any(not value.startswith(f"http://{host}/") for value in headers.get_all("Referer", []))
                or headers.get_all("Sec-Fetch-Site", []) not in ([], ["same-origin"], ["none"])
                or headers.get("Sec-Fetch-Dest") in ("iframe", "frame")
                or "Transfer-Encoding" in headers or headers.get_all("Content-Length", []) not in ([], ["0"])):
            return self.send_error(403)
        resource = self.server.resources.get(self.path)
        if resource is None or self.requestline.split()[1] != self.path:
            return self.send_error(404)
        mime, content = resource
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _POLICY)
        self.send_header("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)


def make_server() -> ThreadingHTTPServer:
    resources = {"/": ("text/html; charset=utf-8", _HTML)}
    for path, mime in _ASSETS.items():
        resources[path] = (mime, (_ROOT / path[1:]).read_bytes())
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.resources = resources
    server.timeout = 0.5
    return server


def main() -> None:
    argparse.ArgumentParser(description=__doc__).parse_args()
    with make_server() as server:
        print(f"仅本机自测 http://127.0.0.1:{server.server_port}/ （10 分钟后退出，Ctrl+C 可提前退出）", flush=True)
        deadline = time.monotonic() + _SESSION_SECONDS
        try:
            while time.monotonic() < deadline:
                server.handle_request()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
