// Manual turns stop the processor at commit. A continuous panel owns one
// processor until consent ends. Neither microphone path reaches the speakers.
class ForgeMic extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.continuous = options.processorOptions?.continuous;
    this.reference = new Int16Array(640);
    this.refSum = 0;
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
    const reference = this.continuous ? this.reference.slice(0, this.n) : null;
    this.port.postMessage({frame, reference, level:this.peak}, [frame.buffer]);
    this.n = this.peak = 0;
  }
  process(inputs) {
    if (this.closed) return false;
    const mic = inputs[0][0], ref = inputs[1]?.[0];
    if (!mic) return true;
    for (let i=0; i<mic.length; i++) {
      this.sum += mic[i];
      if (ref) this.refSum += ref[i];
      if (++this.count !== 3) continue; // context is fixed at 48 kHz
      if (this.continuous) this.reference[this.n] = Math.round(32767 * Math.min(1, Math.max(-1, this.refSum / 3)));
      this.refSum = 0;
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
    this.lastSound = -Infinity;
    this.last = 0;
  }
  process(inputs, outputs) {
    const data = inputs[0][0];
    if (!data) return true;
    outputs[0][0].set(data);
    let sum = 0;
    for (const value of data) sum += value * value;
    const level = Math.sqrt(sum / data.length);
    const audible = level > 150/32768;
    const onset = audible && currentTime - this.lastSound >= .18;
    if (audible) this.lastSound = currentTime;
    if (onset) {
      this.port.postMessage(this.started ? {resumed:true,level} : {sound:true,level});
      this.started = true;
      this.last = currentTime;
    } else if (currentTime - this.last >= .05) {
      this.last = currentTime;
      this.port.postMessage({level});
    }
    return true;
  }
}
registerProcessor("forge-voice-mic", ForgeMic);
registerProcessor("forge-voice-output", ForgeOutput);
