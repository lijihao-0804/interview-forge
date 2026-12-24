// Only loaded by the synthetic Chrome driver. No microphone permission or raw WS frames.
(() => {
  if (window !== top) return;
  const socket = WebSocket.prototype.send;
  const wire = AudioNode.prototype.connect;
  const schedule = AudioBufferSourceNode.prototype.start;
  const outputs = new WeakSet();
  window.AudioWorkletNode = class extends AudioWorkletNode {
    constructor(context, processor, options) {
      super(context, processor, options);
      if (processor === "forge-voice-output") outputs.add(this);
    }
  };
  let stream, mic, capture, encoder, started, first, commit, part = [];
  // Inspect only the synthetic response graph. Keep the microphone and
  // recorder separate. A scheduled sample is not proof of audible output.
  const buffers = [];
  let ended = 0, previousEnd, largestGap = 0;
  AudioBufferSourceNode.prototype.start = function(...args) {
    if (!started || this.context !== capture?.context || this.buffer?.sampleRate !== 24000) {
      return schedule.apply(this,args);
    }
    const pcm = Int16Array.from(this.buffer.getChannelData(0), v => Math.round(v * 32768));
    const result = schedule.apply(this,args);
    buffers.push(pcm);
    const start = Math.max(args[0] || 0, this.context.currentTime);
    if (previousEnd !== undefined) largestGap = Math.max(largestGap, start - previousEnd);
    previousEnd = start + this.buffer.duration;
    this.addEventListener("ended", () => { ended++; }, {once:true});
    return result;
  };
  navigator.mediaDevices.getUserMedia = async () => {
    if (mic) throw new Error("one recording only");
    mic = new AudioContext({sampleRate: 48000});
    await mic.resume();
    const dest = mic.createMediaStreamDestination();
    stream = dest.stream;
    window.feedClip = async raw => {
      const bytes = Uint8Array.from(atob(raw), c => c.charCodeAt(0));
      const src = mic.createBufferSource();
      const samples = new Int16Array(bytes.buffer);
      src.buffer = mic.createBuffer(1, samples.length, 16000);
      src.buffer.copyToChannel(Float32Array.from(samples, n => n / 32768), 0);
      src.connect(dest);
      await new Promise(done => {src.onended = done; src.start(mic.currentTime + .08);});
    };
    return stream;
  };
  AudioNode.prototype.connect = function(target, ...args) {
    const result = wire.call(this, target, ...args);
    if (!capture && outputs.has(this) && target === this.context.destination) {
      capture = this.context.createMediaStreamDestination();
      wire.call(this, capture);
      encoder = new MediaRecorder(capture.stream,{mimeType:"audio/webm;codecs=opus"});
      encoder.ondataavailable = e => { if(e.data.size) part.push(e.data); };
      this.port.addEventListener("message", e => {
        if (e.data?.sound && commit !== undefined) first ??= performance.now();
      });
    }
    return result;
  };
  WebSocket.prototype.send = function(data) {
    if (typeof data === "string" && JSON.parse(data).type === "commit" && encoder) {
      if (started) throw new Error("one commit only");
      started = true;
      encoder.start(250);
      commit = performance.now();
    }
    return socket.call(this,data);
  };
  window.finishClip = async () => {
    if (encoder?.state === "recording") {
      await new Promise(done => {encoder.onstop = done; encoder.stop();});
    }
    const released = stream && stream.getTracks().every(t => t.readyState === "ended");
    capture?.stream.getTracks().forEach(t => t.stop());
    stream?.getTracks().forEach(t => t.stop());
    await mic?.close();
    const bytes = new Uint8Array(await new Blob(part).arrayBuffer());
    let encoded = "";
    for (let i=0;i<bytes.length;i+=16384) encoded += String.fromCharCode(...bytes.subarray(i,i+16384));
    const scheduled = await new Blob(buffers).arrayBuffer();
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256",scheduled));
    const queue = {
      sources:buffers.length, ended, max_schedule_gap_ms:Math.round(largestGap * 1000),
      pcm_sha256:Array.from(hash, n => n.toString(16).padStart(2,"0")).join(""),
      bytes:scheduled.byteLength
    };
    buffers.length = 0;
    return {queue, first_sound_ms:first === undefined ? null : Math.round(first-commit),
      released:!!released, playback:btoa(encoded)};
  };
})();
