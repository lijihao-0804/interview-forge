// Local 16 kHz WebRTC VAD. 40 ms microphone frames, two 20 ms decisions.
// Never fetch a model or send microphone data outside the local audio path.
(function (root) {
  "use strict";
  const FRAME = 640, PREROLL = 12;
  function energy(x) {
    let sum = 0;
    for (const v of x) sum += v * v;
    return Math.sqrt(sum / x.length);
  }

  async function create(binary) {
    if (!binary) {
      const response = await fetch("/assets/vendor/libfvad-2.0.7.wasm", {
        credentials:"omit", redirect:"error", signal:AbortSignal.timeout(5000)
      });
      if (!response.ok) throw new Error("local VAD unavailable");
      binary = await response.arrayBuffer();
    }
    const {instance} = await WebAssembly.instantiate(binary);
    const lib = instance.exports;
    lib._initialize();
    const handle = lib.fvad_new(), address = lib.malloc(FRAME * 2);
    if (!handle || !address || lib.fvad_set_mode(handle, 2) || lib.fvad_set_sample_rate(handle, 16000)) {
      throw new Error("local VAD initialization failed");
    }
    const scratch = new Int16Array(lib.memory.buffer, address, FRAME);
    // The second worklet input is the signal *after* our speaker gate.
    // A short delay search complements the browser's echo cancellation.
    const speaker = new Int16Array(10 * FRAME);
    let tail = 0, noise = 70, closed = false, delay = -1, gain = 0;
    const recent = [], onset = [];
    function echo(frame, ref, rms) {
      speaker.copyWithin(0, FRAME);
      speaker.set(ref, speaker.length - FRAME);
      tail = energy(ref) > 80 ? 10 : Math.max(0, tail - 1);
      if (!tail) { delay = -1; return; }
      if (rms < 120) return;
      let power = 0;
      for (let i=0; i<FRAME; i+=8) power += frame[i] * frame[i];
      let score = 0, best = -1, scale = 0;
      for (let k=0; k<=speaker.length-FRAME; k+=2) {
        let dot = 0, base = 0;
        for (let i=0; i<FRAME; i+=8) {
          dot += frame[i] * speaker[k+i];
          base += speaker[k+i] * speaker[k+i];
        }
        if (base > 100000 && dot * dot > score * power * base) {
          score = dot * dot / (power * base);
          best = k;
          scale = dot/base;
        }
      }
      // Learn the acoustic path on far-end-only frames. During double talk
      // remove that component instead of erasing the user's quieter syllables.
      if (score > .88 && Math.abs(scale) < 2) { delay = best; gain = scale; }
      if (delay >= 0) {
        let residual = 0;
        for (let i=0; i<FRAME; i+=8) residual += (frame[i] - speaker[delay+i] * gain) ** 2;
        if (residual <= power) {
          for (let i=0; i<FRAME; i++) {
            frame[i] = Math.max(-32768, Math.min(32767, frame[i] - speaker[delay+i] * gain));
          }
        }
      } else if (score > .65) frame.fill(0);
    }
    function clear() {
      for (const f of recent) f.fill(0);
      recent.length = onset.length = 0;
    }
    function detect(frame, ref, recording, interrupt) {
      if (closed || frame.length !== FRAME || ref.length !== FRAME) throw new Error("invalid VAD frame");
      echo(frame, ref, energy(frame));
      const rms = energy(frame);
      scratch.set(frame);
      const a = lib.fvad_process(handle, address, FRAME / 2);
      const b = lib.fvad_process(handle, address + FRAME, FRAME / 2);
      scratch.fill(0);
      if (a < 0 || b < 0) throw new Error("VAD failed");
      if (!tail && !a && !b && !recording) noise += .08 * (Math.min(rms, 1200) - noise);
      const strict = interrupt || tail > 0;
      const voiced = !!(a || b) &&
        rms >= Math.max(recording ? 140 : strict ? 440 : 240, noise * (recording ? 1.5 : 2.6));
      if (recording) return {voiced};
      recent.push(frame);
      if (recent.length > PREROLL) recent.shift().fill(0);
      onset.push(voiced ? rms : 0);
      const needed = strict ? 6 : 5;
      while (onset.length > needed+2) onset.shift();
      const hits = onset.filter(Boolean);
      // Ignore clicks, isolated pulses, steady tones and far-end speech.
      if (!voiced || hits.length < needed || Math.max(...hits) < 1.24 * Math.min(...hits)) return {};
      const head = recent.splice(0);
      onset.length = 0;
      return {head};
    }
    return {
      detect, clear,
      close() {
        if (closed) return;
        closed = true;
        clear();
        speaker.fill(0);
        lib.fvad_free(handle);
        lib.free(address);
      }
    };
  }
  root.ForgeVoiceVAD = {create};
})(globalThis);
