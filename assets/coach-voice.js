// One explicit voice panel, one use per ticket. Never attach the current chat or page.
(function () {
  "use strict";
  const endpoint = "/api/chat/voice";
  const change = "forge-ai:voice-withdraw";
  const stopTracks = stream => stream?.getTracks().forEach(track => track.stop());

  async function control(body) {
    const options = {credentials:"same-origin", cache:"no-store", redirect:"error", signal:AbortSignal.timeout(9000)};
    if (body) Object.assign(options, {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body),
      keepalive:body.op === "close" || body.op === "revoke"
    });
    const response = await fetch(endpoint, options);
    if (!response.ok) throw Object.assign(new Error("voice"), {status:response.status});
    return response.json();
  }

  function mount(checkAccount) {
    const byId = id => document.getElementById(id);
    const open = byId("voiceOpen"), dialog = byId("voicePanel");
    if (!open || !dialog || !["localhost","127.0.0.1"].includes(location.hostname)) return;
    const title = byId("voiceState"), help = byId("voiceHelp"), action = byId("voiceAction");
    const revoke = byId("voiceRevoke"), transcript = byId("voiceTranscript"), answer = byId("voiceAnswer");
    const wave = dialog.querySelector(".voice-wave"), lines = dialog.querySelector(".voice-lines");
    let account = "", ready = false, panel = null, turn = null, phase = "", serial = 0;
    function show(state, label, detail, button) {
      phase = dialog.dataset.phase = state;
      byId("voiceIntro").hidden = state !== "consent";
      if (state === "consent") action.setAttribute("aria-describedby","voicePrivacy voiceContext");
      else action.removeAttribute("aria-describedby");
      title.textContent = label;
      help.textContent = detail;
      action.textContent = button || "";
      action.hidden = !button;
      revoke.hidden = !panel?.id;
      wave.style.setProperty("--volume", "0");
    }
    function level(v) { wave.style.setProperty("--volume", String(Math.min(.62, v * 3))); }
    function clear() {
      for (const node of [transcript, answer]) {node.textContent = ""; node.hidden = true;}
      lines.hidden = true;
    }
    function render(node, text) {
      const follow = lines.scrollHeight - lines.clientHeight - lines.scrollTop < 36;
      node.textContent = text;
      node.hidden = lines.hidden = false;
      if (follow) lines.scrollTop = lines.scrollHeight;
    }
    function send(t, value) {
      if (t.socket?.readyState === WebSocket.OPEN) t.socket.send(JSON.stringify(value));
    }
    function releaseMic(t) {
      clearInterval(t.clock);
      stopTracks(t.stream);
      t.stream = null;
      t.source?.disconnect();
      t.source = null;
    }
    function stop(t, cancel) {
      if (!t || t !== turn) return;
      turn = null;
      // Mirror the lab PCM gate. Silence the graph before any WS operation.
      if (t.gate) {
        t.gate.gain.value = 0;
        t.gate.disconnect();
      }
      for (const node of t.sources) {node.stop(); node.disconnect();}
      t.sources.clear();
      releaseMic(t);
      t.mic?.disconnect();
      t.monitor?.disconnect();
      t.ctx?.close().catch(() => {});
      clearTimeout(t.timeout);
      if (cancel && !t.done) send(t, {type:"cancel"});
      t.socket?.close();
    }
    function leave(id) { return control({op:"close", panel:id}).catch(() => null); }
    function withdraw(p) {
      clearTimeout(p.expire);
      if (p.id) leave(p.id);
      p.id = null;
      p.completed = false;
    }
    function close() {
      const old = panel;
      panel = null;
      stop(turn, true);
      clear();
      if (dialog.open) dialog.close();
      if (old) withdraw(old);
    }
    async function stillActive(p) {
      // A revoked panel may be idle, without a socket to announce the change.
      const status = await control().catch(() => null);
      if (panel !== p || !p.id) return false;
      if (!status?.available || !status.active || status.scope !== p.scope) {
        close();
        return false;
      }
      return true;
    }
    function sync(owner, canOpen) {
      if (account !== owner || !canOpen) close();
      account = owner;
      ready = canOpen;
      const key = ++serial;
      open.hidden = true;
      if (!account || !ready) return;
      control().then(status => {
        if (key === serial) open.hidden = !(status.available || status.active);
      }).catch(() => {});
    }
    async function inspect() {
      const p = panel = {};
      clear();
      show("checking","语音对话","正在确认登录状态…");
      dialog.showModal();
      try {
        const status = await control();
        await checkAccount();
        if (panel !== p) return;
        p.scope = status.scope;
        if (status.active) {
          show("revoke","已有语音会话","可在原窗口继续，或撤销本账号当前的语音授权。","撤销语音授权");
        } else if (!status.available) {
          show("dismiss","语音暂不可用","请关闭后稍后再试。","关闭");
        } else if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) {
          show("dismiss","浏览器无法录音","请在支持麦克风的本机浏览器中打开。","关闭");
        } else {
          show("consent","想练什么？","点下方按钮开始，说完点「说完了」。","同意并开始说话");
        }
        action.focus();
      } catch (_) {
        if (panel === p) show("dismiss","无法确认语音权限","请检查登录状态后再试。","关闭");
      }
    }

    function failed(t, detail) {
      if (t !== turn) return;
      stop(t, true);
      clear();
      withdraw(panel);
      show("dismiss","本轮已停止",detail,"关闭");
    }
    function complete(t) {
      if (t !== turn || !t.done || t.sources.size) return;
      stop(t, false);
      panel.completed = true;
      if (!t.sounded || t.playbackFailed) {
        show("idle","已收到文字回答","语音未完整播放，请查看下方文字。","继续回答");
        return;
      }
      show("idle","回答结束","麦克风已关闭。点「继续回答」作答或换题。","继续回答");
    }
    // Port of tools/voice_lab/client.js output scheduling. Each source is
    // detached when it finishes. Only the current turn may fill the queue.
    function play(t, bytes) {
      const pcm = new Int16Array(bytes);
      const audio = t.ctx.createBuffer(1, pcm.length, 24000);
      audio.copyToChannel(Float32Array.from(pcm, x => x / 32768), 0);
      const node = t.ctx.createBufferSource();
      node.buffer = audio;
      node.connect(t.gate);
      const at = Math.max(t.ctx.currentTime + .02, t.next);
      node.onended = () => { node.disconnect(); t.sources.delete(node); complete(t); };
      node.start(at);
      t.next = at + audio.duration;
      t.sources.add(node);
      if (phase !== "playing") show("playing","正在回答","随时可以停止播放。","打断");
    }
    function commit(t) {
      if (t !== turn || t.commit || !t.samples) return;
      t.mic.disconnect();
      answer.hidden = true;
      answer.textContent = "";
      lines.hidden = transcript.hidden;
      t.commit = performance.now();
      send(t, {type:"commit"});
      show("waiting","正在思考","已关闭麦克风。","打断");
    }
    function finishInput(t) {
      if (t !== turn || phase !== "recording") return;
      releaseMic(t);
      show("finishing","结束录音","已关闭麦克风。","打断");
      t.mic.port.postMessage("finish");
    }
    function record(t) {
      t.source = t.ctx.createMediaStreamSource(t.stream);
      t.mic = new AudioWorkletNode(t.ctx,"forge-voice-mic",{outputChannelCount:[1]});
      t.mic.port.onmessage = e => {
        if (turn !== t || t.commit) return;
        if (!e.data) {
          if (t.samples < 1600) return failed(t,"录音太短，请重新打开后再试。");
          return commit(t);
        }
        if (t.socket.readyState !== WebSocket.OPEN || t.socket.bufferedAmount > 64000) {
          return failed(t,"音频发送中断，本轮不会自动重发。");
        }
        const frame = e.data.frame.subarray(0, 480000 - t.samples);
        if (frame.length) t.socket.send(frame);
        level(e.data.level);
        t.samples += frame.length;
        if (t.samples >= 480000) finishInput(t);
      };
      t.source.connect(t.mic);
      t.mic.connect(t.ctx.destination); // worklet outputs silence
      const since = performance.now();
      show("recording","正在听","还可说 30 秒，点击下方按钮结束录音。","说完了");
      t.clock = setInterval(() => {
        const seconds = Math.ceil(30 - (performance.now() - since) / 1000);
        if (seconds <= 0) return finishInput(t);
        help.textContent = "还可说 " + seconds + " 秒，点击下方按钮结束录音。";
      }, 250);
    }

    function connect(t, ticket) {
      const socket = t.socket = new WebSocket(location.origin.replace(/^http/, "ws") + endpoint + "/stream");
      socket.binaryType = "arraybuffer";
      socket.onopen = () => { if (turn === t) send(t, {type:"start",ticket}); };
      socket.onmessage = ({data}) => {
        if (turn !== t || t.done) return;
        try {
          if (data instanceof ArrayBuffer) {
            if (!t.playbackFailed) {
              try { play(t, data); }
              catch (_) {
                // Never retry synthesis. Only a confirmed done can finish in text.
                t.playbackFailed = true;
                t.gate.gain.value = 0;
                for (const node of t.sources) { node.disconnect(); }
                t.sources.clear();
                show("waiting","等待文字回答","播放中断，正在等待完整文字。","打断");
              }
            }
            return;
          }
          const event = JSON.parse(data);
          switch (event.type) {
            case "ready":
              if (event.input_rate !== 16000 || event.output_rate !== 24000 || t.mic) throw new Error();
              return record(t);
            case "transcript": return render(transcript, event.text);
            case "answer": return render(answer, event.text);
            case "done":
              render(answer, event.text);
              t.done = true;
              return complete(t);
            case "cancelled":
              stop(t, false);
              clear();
              return show("idle","已打断","麦克风已关闭。","再说一句");
            case "error":
              if (event.code === "revoked") return close();
          }
        } catch (_) { /* Unusable upstream data must never become HTML or actions. */ }
        failed(t,"未能完成识别或回答，本轮不会自动重发。可关闭后重试或手动输入文字。");
      };
      socket.onclose = () => {
        if (!t.done) failed(t,"连接已中断，本轮不会自动重发。可关闭后重试或手动输入文字。");
      };
    }

    async function start(p) {
      // Leave the completed prompt visible while speaking. It never enters the next request.
      if (p.completed) {
        transcript.textContent = "";
        transcript.hidden = true;
      } else clear();
      p.completed = false;
      const t = turn = {sources:new Set(), samples:0, next:0, done:false};
      show("opening","连接语音","请允许浏览器使用麦克风。","取消");
      t.timeout = setTimeout(() => failed(t,"语音连接超时，请重新打开。"), 150000);
      try {
        t.ctx = new AudioContext({sampleRate:48000});
        await t.ctx.resume();
        if (turn !== t) return;
        await checkAccount();
        if (turn !== t) return;
        if (p.id) {
          if (!await stillActive(p) || turn !== t) return;
        } else {
          const opened = await control({op:"open",scope:p.scope,consent:true});
          if (turn !== t) return leave(opened.panel);
          p.id = opened.panel;
          p.expire = setTimeout(close, opened.expires_in * 1000);
          revoke.hidden = false;
        }
        await t.ctx.audioWorklet.addModule("/assets/coach-voice-worklet.js?v=1");
        if (turn !== t) return;
        const stream = await navigator.mediaDevices.getUserMedia({
          video:false, audio:{channelCount:1, echoCancellation:true, noiseSuppression:true}
        });
        if (turn !== t) return stopTracks(stream);
        t.stream = stream;
        for (const track of stream.getAudioTracks()) track.onended = () => {
          if (turn === t && t.stream) failed(t,"麦克风已断开。");
        };
        const result = await control({op:"ticket",panel:p.id});
        if (turn !== t) return;
        t.gate = t.ctx.createGain();
        t.monitor = new AudioWorkletNode(t.ctx,"forge-voice-output",{outputChannelCount:[1]});
        t.gate.connect(t.monitor).connect(t.ctx.destination);
        t.monitor.port.onmessage = ({data}) => {
          if (turn !== t || !t.commit) return;
          if (phase === "playing") level(data.level);
          if (data.sound) t.sounded = true;
          if (data.sound && !t.done) {
            const ms = Math.round(performance.now() - t.commit);
            if (ms >= 0 && ms <= 120000) send(t, {type:"playback", first_sound_ms:ms});
          }
        };
        connect(t, result.ticket);
      } catch (e) {
        failed(t, e.name === "NotAllowedError" ? "未获得麦克风权限。请在浏览器中允许后再试。" :
          e.status === 409 ? "已有语音会话，请先结束或撤销。" : "无法连接麦克风或语音服务，请关闭后再试。");
      }
    }

    open.onclick = () => { if (ready && account && !panel) inspect(); };
    byId("voiceClose").onclick = close;
    revoke.onclick = close;
    dialog.oncancel = e => { e.preventDefault(); close(); };
    action.onclick = async () => {
      const p = panel;
      if (!p) return;
      if (phase === "revoke") {
        show("closing","正在撤销","已停止本地播放。");
        try {
          await control({op:"revoke", scope:p.scope});
          try {localStorage.setItem(change, String(Date.now()));} catch (_) {}
          if (p === panel) close();
        } catch (_) {
          if (p === panel) show("dismiss","撤销未确认","请检查网络并重新打开语音对话核对。","关闭");
        }
      } else if (phase === "consent" || phase === "idle") {
        start(p);
      } else if (phase === "recording") {
        finishInput(turn);
      } else if (phase === "waiting" || phase === "playing" || phase === "finishing") {
        stop(turn, true);
        clear();
        show("idle","已打断","麦克风已关闭。","再说一句");
      } else close();
    };
    window.addEventListener("storage", e => {
      if (!e.key || e.key === change || e.key === "forge-ai:access-change" || e.key === "forge.auth.snapshot.v1") close();
    });
    window.addEventListener("pagehide", close);
    window.addEventListener("focus", () => { if (panel?.id) stillActive(panel); });
    window.addEventListener("offline", () => {
      if (turn && !turn.done) failed(turn,"网络已断开，本轮不会自动重发。请恢复连接后核对语音授权。");
      else close();
    });
    document.addEventListener("visibilitychange", () => { if (document.hidden) close(); });
    window.addEventListener("message", e => {
      if (e.source === window.parent && e.origin === location.origin && e.data?.type === "interviewforge:voice-close") close();
    });
    return {sync, close};
  }

  window.ForgeVoice = Object.freeze({mount});
})();
