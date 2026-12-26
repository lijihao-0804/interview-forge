// One script, two contexts. Loading the UI creates no worker and fetches no
// recognition assets. Only pixels from the requested rectangle leave the canvas.
(function () {
  "use strict";
  const maxSide = 4096, maxPixels = 4194304;
  const unavailable = "本机识别暂不可用，请对照原页手动补充。";

  if (typeof window !== "undefined") {
    let running = false;
    const cancelled = () => new DOMException("已取消识别。", "AbortError");
    async function recognize(canvas, {signal, onProgress, region} = {}) {
      if (signal != null && !(signal instanceof AbortSignal)) throw new Error(unavailable);
      if (signal?.aborted) throw cancelled();
      if (running) throw new Error("请先完成或取消正在进行的识别。");
      if (!(canvas instanceof HTMLCanvasElement)) throw new Error("请先打开要识别的原页。");
      if (region === null) throw new Error("请选择原页内的有效像素区域。");
      const {x, y, width, height} = region ?? {x:0, y:0, width:canvas.width, height:canvas.height};
      if (![x,y,width,height].every(Number.isSafeInteger) || x < 0 || y < 0 || width < 1 || height < 1 ||
          x + width > canvas.width || y + height > canvas.height) {
        throw new Error("请选择原页内的有效像素区域。");
      }
      if (width > maxSide || height > maxSide || width * height > maxPixels) {
        throw new Error("区域过大，请缩小范围后分段识别。");
      }
      if (!window.Worker || !window.WebAssembly || !window.DecompressionStream || !window.crypto?.subtle) {
        throw new Error(unavailable);
      }

      return new Promise((resolve, reject) => {
        let worker, timeout, finished = false, last = -1;
        function progress(value) {
          if (finished || value <= last || !Number.isFinite(value)) return;
          last = value;
          try { onProgress?.(value); } catch { /* Display callbacks cannot prolong a job. */ }
        }
        function finish(error, result) {
          if (finished) return;
          finished = true;
          clearTimeout(timeout);
          signal?.removeEventListener("abort", abort);
          if (worker) {
            worker.onmessage = worker.onerror = worker.onmessageerror = null;
            worker.terminate();
          }
          running = false;
          if (error) reject(error);
          else resolve(result);
        }
        function abort() { finish(cancelled()); }
        running = true;
        try {
          const pixels = canvas.getContext("2d").getImageData(x, y, width, height).data.buffer;
          const src = new URL("/assets/coach-ocr.js?v=1", location.origin);
          worker = new Worker(src, {name:"forge-local-ocr"});
          signal?.addEventListener("abort", abort, {once:true});
          timeout = setTimeout(() => finish(new Error("本机识别超时，请缩小范围再试。")), 45000);
          worker.onerror = worker.onmessageerror = event => {
            event.preventDefault();
            finish(new Error(unavailable));
          };
          worker.onmessage = ({data}) => {
            if (finished) return;
            if (typeof data?.progress === "number" && data.progress < 1) return progress(data.progress);
            if (typeof data?.text !== "string" || !Number.isFinite(data.confidence)) {
              return finish(new Error(unavailable));
            }
            progress(1);
            finish(null, {text:data.text, confidence:data.confidence});
          };
          progress(0);
          if (!finished) worker.postMessage({pixels, width, height, block:region != null}, [pixels]);
        } catch { finish(new Error(unavailable)); }
      });
    }
    window.ForgeOCR = Object.freeze({recognize});
    return;
  }

  // Dedicated worker only. Nothing supplied by a caller is a path or a URL.
  const base = "/assets/vendor/ocr/";
  const assets = [
    ["tesseract-core-simd-lstm.wasm.gz?v=6.1.2", 2871377, "187d76742dfc0d8929f0b49a619f145bb6370730776c7bd0d3e20c6b2098808d"],
    ["chi_sim.traineddata.gz?v=4.1.0", 2469156, "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730"],
    ["eng.traineddata.gz?v=4.1.0", 4113088, "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"]
  ];
  async function read(stream, max) {
    const buffer = new Uint8Array(max);
    const reader = stream.getReader();
    let offset = 0;
    while (true) {
      const {done, value} = await reader.read();
      if (done) return buffer.subarray(0, offset);
      if (offset + value.byteLength > max) throw new Error();
      buffer.set(value, offset);
      offset += value.byteLength;
    }
  }
  async function load([name, size, hash]) {
    const response = await fetch(base + name, {
      mode:"same-origin", credentials:"omit", redirect:"error", referrerPolicy:"no-referrer"
    });
    if (!response.ok) throw new Error();
    let bytes = await read(response.body, size);
    // Some static servers have already applied Content-Encoding: gzip.
    if (bytes[0] === 31 && bytes[1] === 139) {
      bytes = await read(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip")), size);
    }
    if (bytes.byteLength !== size) throw new Error();
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    if (Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("") !== hash) throw new Error();
    return bytes;
  }

  function prepare(pixels, width, height) {
    // Pad tightly cropped lines and enlarge small crops without resampling
    // from neighbouring text outside the selection. Flatten alpha over white.
    if (Math.max(width, height) < 1150 && self.OffscreenCanvas) {
      const input = new OffscreenCanvas(width, height);
      const rgba = new Uint8ClampedArray(pixels);
      input.getContext("2d").putImageData(new ImageData(rgba, width, height), 0, 0);
      rgba.fill(0);
      width = Math.round(width * 1.5);
      height = Math.round(height * 1.5);
      const output = new OffscreenCanvas(width, height);
      const ctx = output.getContext("2d");
      ctx.drawImage(input, 0, 0, width, height);
      pixels = ctx.getImageData(0, 0, width, height).data.buffer;
      input.width = output.width = 0;
    }
    const border = 16, w = width + 2 * border, h = height + 2 * border;
    const gray = new Uint8Array(w * h).fill(255);
    const src = new Uint8Array(pixels);
    let i = 0;
    for (let y = 0; y < height; y++) {
      let offset = (border + y) * w + border;
      for (let x = 0; x < width; x++, i += 4) {
        const light = (src[i]*77 + src[i+1]*150 + src[i+2]*29) >> 8;
        gray[offset++] = 255 - Math.round((255-light) * src[i+3] / 255);
      }
    }
    src.fill(0);
    return {gray, w, h};
  }

  async function run({pixels, width, height, block}) {
    if (![width,height].every(n => Number.isSafeInteger(n) && n > 0 && n <= maxSide) ||
        width * height > maxPixels || !(pixels instanceof ArrayBuffer) ||
        pixels.byteLength !== width * height * 4) throw new Error();
    let last = 0;
    function report(progress) {
      const value = Math.round(progress * 1000) / 1000;
      if (value > last && value < 1) {
        last = value;
        self.postMessage({progress:value});
      }
    }
    importScripts(base + "tesseract-core-simd-lstm.js?v=6.1.2");
    report(.05);
    let loaded = 0;
    const [wasmBinary, chinese, english] = await Promise.all(assets.map(async asset => {
      const bytes = await load(asset);
      report(.05 + .10 * ++loaded);
      return bytes;
    }));
    const core = await self.TesseractCore({
      wasmBinary, print() {}, printErr() {},
      TesseractProgress:percent => report(.55 + .004 * Math.max(0, Math.min(100, percent)))
    });
    report(.40);
    // Only the temporary Emscripten memory filesystem is used.
    core.FS.writeFile("/chi_sim.traineddata", chinese);
    core.FS.writeFile("/eng.traineddata", english);
    const api = new core.TessBaseAPI();
    let ptr;
    try {
      if (api.Init("/", "chi_sim+eng", core.OEM_LSTM_ONLY) !== 0) throw new Error();
      report(.50);
      const {gray, w, h} = prepare(pixels, width, height);
      ptr = core._malloc(gray.length);
      if (!ptr) throw new Error();
      core.HEAPU8.set(gray, ptr);
      gray.fill(0);
      api.SetPageSegMode(block || width > height * 4 ? core.PSM_SINGLE_BLOCK : core.PSM_AUTO);
      api.SetImage(ptr, w, h, 1, w);
      api.SetSourceResolution(240);
      report(.55);
      if (api.Recognize(null) !== 0) throw new Error();
      // Remove the recognizer's short intra-word spacing, preserving larger
      // column gaps, Latin word boundaries, punctuation and line breaks.
      const text = api.GetUTF8Text().replace(/\r\n?/g, "\n")
        .replace(/[\u0000-\u0008\u000b-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, "")
        .replace(/(\p{Script=Han}) {1,2}(?=\p{Script=Han})/gu, "$1").trim();
      if (text.length > 60000) throw new Error();
      return {text, confidence:text ? Math.max(0, Math.min(100, api.MeanTextConf())) : 0};
    } finally {
      api.End();
      core.destroy(api);
      if (ptr) core._free(ptr);
    }
  }
  self.onmessage = async ({data}) => {
    self.onmessage = null;
    try { self.postMessage(await run(data)); }
    catch { self.postMessage({error:true}); }
    finally { self.close(); }
  };
})();
