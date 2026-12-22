// Offline detector checks only. No browser, paid provider or saved user audio.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
require("../assets/coach-voice-vad.js");
const wasm = fs.readFileSync(path.join(__dirname, "../assets/vendor/libfvad-2.0.7.wasm"));
const make = get => Int16Array.from({length:640}, (_, i) => get(i));
const far = i => (4600 + 2000 * Math.sin(i / 380)) * Math.sin(.093 * i + Math.sin(.003 * i));

async function check() {
  let seed = 71;
  const noise = () => (seed = seed * 16807 % 2147483647) / 2147483647 - .5;
  for (const kind of ["silence", "hum", "noise", "tap", "echo"]) {
    const detector = await ForgeVoiceVAD.create(wasm);
    for (let n = 0; n < 80; n++) {
      const t = n*640;
      const ref = make(i => kind === "echo" ? far(t+i) : 0);
      const frame = make(i => {
        if (kind === "hum") return 3000*Math.sin(2*Math.PI*150*(t+i)/16000);
        if (kind === "noise") return 5300 * noise();
        if (kind === "tap" && n%16===0) return 12000 * noise();
        if (kind === "echo" && n>=3) return .38 * far(t+i-1920);
        return 0;
      });
      assert.equal(detector.detect(frame,ref,false,kind==="echo").head,undefined,kind);
    }
    detector.close();
    assert.throws(()=>detector.detect(new Int16Array(640),new Int16Array(640),false,false));
  }
  console.log("Offline WebRTC VAD: silence, hum, noise, impulses, delayed echo and teardown passed");
}
check().catch(e=>{console.error(e);process.exitCode=1;});
