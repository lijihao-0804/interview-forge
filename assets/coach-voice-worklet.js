// This processor lives only for one turn. The input branch never reaches the speakers.
class ForgeMic extends AudioWorkletProcessor {
  constructor() {
    super();
    this.pcm = new Int16Array(640); // 40 ms of little-endian mono at 16 kHz
    this.n = this.count = this.peak = this.sum = 0;
    this.closed = false;
    this.port.onmessage = () => {
      this.closed = true;
      if (this.n) this.flush();
      this.port.postMessage(null);
    };
  }
  flush() {
    const frame = this.pcm.slice(0, this.n);
    this.port.postMessage({frame, level:this.peak}, [frame.buffer]);
    this.n = this.peak = 0;
  }
  process(inputs) {
    if (this.closed) return false;
    for (const x of inputs[0][0] || []) {
      this.sum += x;
      if (++this.count !== 3) continue; // context is fixed at 48 kHz
      const v = Math.min(1, Math.max(-1, this.sum / 3));
      this.peak = Math.max(this.peak, Math.abs(v));
      this.pcm[this.n++] = Math.round(v * (v < 0 ? 32768 : 32767));
      this.sum = this.count = 0;
      if (this.n === this.pcm.length) this.flush();
    }
    return true;
  }
}

class ForgeOutput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.started = false;
    this.last = 0;
  }
  process(inputs, outputs) {
    const data = inputs[0][0];
    if (!data) return true;
    outputs[0][0].set(data);
    let sum = 0;
    for (const value of data) sum += value * value;
    const level = Math.sqrt(sum / data.length);
    if (!this.started && level > 150/32768) {
      this.started = true;
      this.port.postMessage({sound:true,level});
    } else if (currentTime - this.last >= .05) {
      this.last = currentTime;
      this.port.postMessage({level});
    }
    return true;
  }
}
registerProcessor("forge-voice-mic", ForgeMic);
registerProcessor("forge-voice-output", ForgeOutput);
