// One explicit voice panel, one use per ticket. Never attach the current chat or page.
(function () {
  "use strict";
  const endpoint = "/api/chat/voice";
  const change = "forge-ai:voice-withdraw";
  const stopTracks = stream => stream?.getTracks().forEach(track => track.stop());

  // Copy just the locators. A later edit, deletion or reordering in the
  // library must never change the consented interview in this panel.
  function copyRefs(value) {
    if (!Array.isArray(value) || !value.length || value.length > 8) return null;
    const refs = [];
    const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
    for (const ref of value) {
      if (!ref || typeof ref !== "object" || Array.isArray(ref) || Object.keys(ref).length !== 5 ||
          !["id","revision","page","start","end"].every(k => Object.hasOwn(ref,k))) return null;
      const {id, revision, page, start, end} = ref;
      if (![id,revision].every(v => typeof v === "string" && uuid.test(v)) ||
          ![page,start,end].every(Number.isSafeInteger) || page < 1 || page > 60 ||
          start < 1 || end < start || end > 120000 ||
          refs.some(r => r.id === id && r.page === page && r.start === start && r.end === end)) return null;
      refs.push(Object.freeze({id,revision,page,start,end}));
    }
    return new Set(refs.map(r => r.id)).size <= 5 ? Object.freeze(refs) : null;
  }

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
    const interview = byId("interviewOpen");
    const local = ["localhost","127.0.0.1"].includes(location.hostname);
    if (!open || !dialog || !window.ForgeVoicePractice || (!local && location.origin !== "https://hot100.xyz")) return;
    const title = byId("voiceState"), help = byId("voiceHelp"), action = byId("voiceAction");
    const revoke = byId("voiceRevoke"), transcript = byId("voiceTranscript"), answer = byId("voiceAnswer");
    const wave = dialog.querySelector(".voice-wave"), lines = dialog.querySelector(".voice-lines");
    const continuous = byId("voiceContinuous"), modeHelp = byId("voiceModeHelp");
    const pace = byId("voicePace"), timing = byId("voiceTiming");
    const hold = byId("voiceHold"), resume = byId("voiceResume");
    const maxRounds = 6;
    const tailFrames = 16; // 16 x 40 ms, sent in at most 8 packets
    const practice = window.ForgeVoicePractice.mount(openTraining, () => endProject(panel));
    let account = "", ready = false, panel = null, turn = null, phase = "", serial = 0;
    let projectScope = "";
    const canRecord = () => window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && !!window.AudioWorkletNode;
    const available = status => status?.available === true && status.active === false &&
      typeof status.scope === "string" && !!status.scope;
    const sourceReady = status => available(status) && status.project_available === true;
    function endProject(p) {
      if (!p?.project) return;
      clearInterval(p.previewWatch);
      const notify = p.project.onEnd;
      p.project = null;
      // Notify once after cleanup. The caller receives neither voice data
      // nor an authorization receipt, and cannot interrupt withdrawal.
      if (notify) Promise.resolve().then(() => notify()).catch(() => {});
    }
    function show(state, label, detail, button) {
      phase = dialog.dataset.phase = state;
      byId("voiceIntro").hidden = state !== "consent";
      if (state === "consent") action.setAttribute("aria-describedby","voiceModeHelp voicePrivacy voiceContext");
      else action.removeAttribute("aria-describedby");
      title.textContent = label;
      help.textContent = detail;
      action.textContent = button || "";
      action.hidden = !button;
      hold.hidden = !(state === "recording" && turn?.loop && !turn.manualEnd);
      resume.hidden = state !== "paused";
      resume.disabled = false;
      revoke.hidden = !panel?.id;
      practice.display(panel,state);
      wave.style.setProperty("--volume", "0");
    }
    function level(v) { wave.style.setProperty("--volume", String(Math.min(.62, v * 3))); }
    function clear() {
      timing.hidden = true;
      timing.textContent = "";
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
      clearTimeout(t.gapTimer);
      discardPause(t);
      // Mirror the lab PCM gate. Silence the graph before any WS operation.
      if (t.gate) {
        t.gate.gain.value = 0;
        t.gate.disconnect();
      }
      for (const node of t.sources) {node.onended = null; node.stop(); node.disconnect();}
      t.sources.clear();
      if (t.monitor) t.monitor.port.onmessage = null;
      t.monitor?.disconnect();
      if (!t.loop) {
        t.vad?.close();
        releaseMic(t);
        if (t.mic) {
          t.mic.port.onmessage = null;
          t.mic.port.close();
        }
        t.mic?.disconnect();
        t.ctx?.close().catch(() => {});
      }
      clearTimeout(t.flushTimer);
      if (t.frames) {
        for (const frame of t.frames) frame.fill(0);
        t.frames.length = 0;
      }
      clearTimeout(t.timeout);
      if (cancel && !t.done && t.socket?.readyState === WebSocket.OPEN) {
        send(t, {type:"cancel"});
        if (panel) {
          // Release is acknowledged by the site's close, never by a repeated ticket request.
          const socket = t.socket;
          const deadline = setTimeout(() => socket.close(), 1800);
          socket.addEventListener("close", () => clearTimeout(deadline), {once:true});
          return;
        }
      }
      t.socket?.close();
    }
    function leave(id) { return control({op:"close", panel:id}).catch(() => null); }
    function releaseLoop(p) {
      if (p.loop) {
        const loop = p.loop;
        p.loop = null;
        releaseMic(loop);
        loop.mic.port.onmessage = null;
        loop.mic.port.close();
        loop.mic.disconnect();
        loop.vad.close();
        loop.ctx.close().catch(() => {});
      }
      dialog.removeAttribute("data-continuous");
    }
    function withdraw(p) {
      clearTimeout(p.expire);
      clearInterval(p.watch);
      clear();
      releaseLoop(p);
      p.interview = null;
      p.reviewSkill = null;
      p.hasReview = p.hasAnswer = false;
      p.continuing = false;
      p.lastQuestion = 0;
      practice.reset();
      endProject(p);
      const closing = p.id ? leave(p.id) : null;
      p.id = null;
      p.completed = false;
      return closing;
    }
    function close() {
      const old = panel;
      panel = null;
      stop(turn, true);
      clear();
      if (dialog.open) dialog.close();
      if (old) withdraw(old);
    }
    async function openTraining() {
      const p = panel, owner = account;
      if (!ready || !owner || !p?.id || !p.scope || !p.finished || !p.hasReview ||
          turn || phase !== "summary" || !dialog.open || document.hidden) return;
      // Claim this click once and erase the review immediately. Keep the dialog
      // cancellable while confirming the exact panel, then the same login scope.
      const skill = p.reviewSkill;
      p.hasReview = false;
      clear();
      practice.reset();
      show("closing","正在结束面试","确认撤销语音授权后打开练习。");
      if (!await stillActive(p) || p !== panel) return;
      const closing = withdraw(p);
      revoke.hidden = true;
      try {
        const result = await closing;
        if (p !== panel) return;
        if (result?.closed !== true) throw new Error();
        await checkAccount();
        if (p !== panel) return;
        const status = await control();
        if (p !== panel) return;
        if (!ready || account !== owner || !dialog.open || document.hidden ||
            status.scope !== p.scope || status.active !== false || status.available !== true) return close();
        close();
        const detail = {topic:"evidence"};
        if (skill) detail.skill = skill;
        window.dispatchEvent(new CustomEvent("forge:practice-review",{detail}));
      } catch (_) {
        if (p === panel) show("dismiss","未打开练习","请重新打开语音面板，核对登录和撤销状态。","关闭");
      }
    }
    async function stillActive(p) {
      // A revoked panel may be idle, without a socket to announce the change.
      const status = await control({op:"check",panel:p.id}).catch(() => null);
      if (panel !== p || !p.id) return false;
      if (status?.active !== true) {
        close();
        return false;
      }
      return true;
    }
    function watchPanel(p) {
      // Keep checking beyond the socket and the microphone lifetime. A
      // completed answer or review can still be open on a different device.
      p.watch = setInterval(async () => {
        if (p !== panel || !p.id) return;
        if (p.loop && !turn && performance.now() - p.loop.idleSince >= 45000) return close();
        if (p.checking) return;
        p.checking = true;
        await stillActive(p);
        p.checking = false;
      }, 2000);
    }
    function sync(owner, canOpen) {
      if (account !== owner || !canOpen) close();
      account = owner;
      ready = canOpen;
      const key = ++serial;
      projectScope = "";
      open.hidden = true;
      if (interview) interview.hidden = true;
      if (!account || !ready) return;
      control().then(status => {
        if (key !== serial) return;
        open.hidden = !(status.available || status.active);
        if (interview) interview.hidden = open.hidden;
        if (sourceReady(status)) projectScope = status.scope;
      }).catch(() => {});
    }
    // A synchronous true accepts only an opportunity to review the form.
    // Never put an excerpt in the DOM before checking the same login again.
    function startProject(input) {
      if (!account || !ready || !projectScope || open.hidden || open.disabled || panel || turn ||
          !dialog.isConnected || dialog.open || document.hidden || !canRecord() ||
          !input || typeof input !== "object" || Array.isArray(input) ||
          Object.keys(input).some(k => !["role","material","refs","repositoryRef","onEnd"].includes(k))) return false;
      const {role, material, onEnd} = input;
      if (!practice.validProject?.(role, material, Object.hasOwn(input,"refs") || Object.hasOwn(input,"repositoryRef")) ||
          (onEnd !== undefined && typeof onEnd !== "function")) return false;
      const refs = Object.hasOwn(input,"refs") ? copyRefs(input.refs) : undefined;
      if (refs === null) return false;
      let repositoryRef;
      if (Object.hasOwn(input,"repositoryRef")) {
        repositoryRef = input.repositoryRef;
        if (typeof repositoryRef !== "string" || !/^[a-f0-9]{48}$/.test(repositoryRef) ||
            role.includes(repositoryRef) || material.includes(repositoryRef)) return false;
      }
      // The opaque locator stays with the panel, never in the editable brief.
      inspect({scope:projectScope, project:{brief:{role, material}, refs, repositoryRef, onEnd}});
      return true;
    }
    function cancelProject() {
      if (!panel?.project) return false;
      close();
      return true;
    }
    async function checkPreview(p) {
      if (panel !== p || !p.project || phase !== "consent" || p.checking) return;
      p.checking = true;
      const status = await control().catch(() => null);
      p.checking = false;
      if (panel === p && p.project && phase === "consent" && (!sourceReady(status) || status.scope !== p.scope)) close();
    }
    // Only draft two editable fields. No source locator, consent, voice panel
    // token or microphone access is taken from a chat command.
    function canOffer() {
      return ready && account && !panel && !turn && !open.hidden && !open.disabled && !dialog.open && !document.hidden;
    }
    function validDraft({role, style}) {
      return typeof role === "string" && Array.from(role).length <= 60 &&
        ["fundamentals","project","mixed"].includes(style);
    }
    function offer({role = "", style = "mixed"} = {}) {
      if (!canOffer() || !validDraft({role, style})) return false;
      inspect({}, {role, style});
      return true;
    }
    // Unlike the synchronous launcher, wait for the actual editable surface.
    async function preview(draft = null) {
      if (!canOffer() || (draft && !validDraft(draft))) return false;
      const p = {};
      await inspect(p, draft);
      return panel === p && dialog.open && phase === "consent" && !document.hidden;
    }
    async function inspect(p = {}, draft = null) {
      panel = p;
      practice.reset();
      continuous.checked = false;
      pace.value = "45";
      modeHelp.hidden = pace.hidden = true;
      clear();
      show("checking","语音对话","正在确认登录状态…");
      try {
        dialog.showModal();
        const status = await control();
        if (panel !== p) return;
        await checkAccount();
        if (panel !== p) return;
        if (p.project && (!dialog.open || document.hidden || !ready || !canRecord() ||
            !sourceReady(status) || status.scope !== p.scope)) return close();
        projectScope = sourceReady(status) ? status.scope : "";
        p.scope = status.scope;
        if (status.active) {
          show("revoke","已有语音会话","可在原窗口继续，或撤销本账号当前的语音授权。","撤销语音授权");
        } else if (!status.available) {
          show("dismiss","语音暂不可用","请关闭后稍后再试。","关闭");
        } else if (!canRecord()) {
          show("dismiss","浏览器无法录音","请用支持麦克风的浏览器通过安全连接打开。","关闭");
        } else {
          show("consent","想练什么？","点下方按钮开始，说完点「说完了」。","同意并开始说话");
          practice.prepare(draft, sourceReady(status));
          if (draft) return;
          if (p.project) {
            practice.prefill(p.project.brief);
            p.project.brief = null;
            p.previewWatch = setInterval(() => checkPreview(p), 2000);
            return;
          }
        }
        action.focus();
      } catch (_) {
        if (panel !== p) return;
        if (p.project) return close();
        show("dismiss","无法确认语音权限","请检查登录状态后再试。","关闭");
      }
    }

    function failed(t, detail) {
      if (t !== turn) return;
      stop(t, true);
      clear();
      withdraw(panel);
      show("dismiss","本轮已停止",detail,"关闭");
    }
    function review(p, textOnly = false) {
      if (!p.finished && (!p.interview || p.sent < p.limit)) return false;
      releaseLoop(p);
      p.interview = null;
      byId("voiceReviewCue").hidden = true;
      show("summary",p.finished ? "面试结束" : "已达到轮次上限",
        p.finished ? (textOnly ? (answer.hidden ? "播放已打断。" : "语音未完整播放，请查看复盘文字。") : "") +
          "麦克风已关闭。关闭面板后清除本次复盘。" : "麦克风已关闭，本次未收到复盘。");
      return true;
    }
    function complete(t) {
      if (t !== turn || !t.done || t.sources.size || t.pause) return;
      stop(t, false);
      panel.completed = true;
      if (review(panel, !t.sounded || t.playbackFailed)) return;
      if (continuation(panel)) return;
      practice.cue(panel);
      if (t.loop) return listen(panel, !t.sounded || t.playbackFailed);
      if (!t.sounded || t.playbackFailed) {
        show("idle","已收到文字回答","语音未完整播放，请查看下方文字。","继续回答");
        return;
      }
      show("idle","回答结束","麦克风已关闭。点「继续回答」作答或换题。","继续回答");
    }
    function continuation(p) {
      if (!p.interview || !p.continuing) return false;
      releaseLoop(p);
      p.auto = false;
      show("idle","等你继续","麦克风已关闭。下一段仍限 30 秒。","继续作答");
      return true;
    }
    // Only discard exact digital zero at the start of a reply (at most
    // 60 ms). Do not threshold quiet consonants, pauses or later segments.
    function play(t, bytes) {
      clearTimeout(t.gapTimer);
      let pcm = new Int16Array(bytes);
      if (t.leading > 0) {
        let i = 0;
        while (i < pcm.length && i < t.leading && pcm[i] === 0) i++;
        t.leading = i === pcm.length ? t.leading - i : 0;
        if (i === pcm.length) return;
        pcm = pcm.subarray(i);
      }
      const audio = t.ctx.createBuffer(1, pcm.length, 24000);
      const channel = audio.getChannelData(0);
      for (let i = 0; i < pcm.length; i++) channel[i] = pcm[i] / 32768;
      if (t.pause) return keepAudio(t, audio, 0);
      queueAudio(t, audio, 0);
    }
    function queueAudio(t, audio, offset) {
      const node = t.ctx.createBufferSource();
      node.buffer = audio;
      node.connect(t.gate);
      // A full packet after a long drain is a fresh start. Keep the jitter
      // margin for short underruns or tiny packets, never inside the queue.
      const now = t.ctx.currentTime;
      const fresh = !t.next || (now - t.next >= .25 && audio.duration >= .04);
      const at = t.next > now ? t.next : now + (fresh ? .006 : .02);
      node.onended = () => {
        node.disconnect();
        t.sources.delete(node);
        if (turn !== t || t.sources.size || t.playbackFailed) return;
        if (t.done) return complete(t);
        // A drained queue is not a completed turn. Do not invent a reasoning
        // stage or issue a new request. Keep the same interrupt control live.
        t.gapTimer = setTimeout(() => {
          if (turn !== t || t.done || t.sources.size || t.playbackFailed || !t.sounded) return;
          show("waiting","等待后续回答",t.loop?.stream ?
            "麦克风开启，开口或点「打断」即可停止。" : "麦克风已关闭，可随时打断。","打断");
        }, 250);
      };
      node.playFrom = at - offset;
      node.start(at, offset);
      t.next = at + audio.duration - offset;
      t.sources.add(node);
    }

    // Preserve only the unplayed suffix, in memory, for an explicit resume.
    // A real interruption still mutes before any network or identity check.
    function keepAudio(t, audio, offset) {
      if (offset >= audio.duration) return;
      const pause = t.pause;
      pause.duration += audio.duration - offset;
      if (pause.duration > 45 || pause.queue.length >= 1200) {
        pause.queue.length = 0;
        t.playbackFailed = true;
        return;
      }
      if (!t.playbackFailed) pause.queue.push({audio,offset});
    }
    function discardPause(t) {
      if (!t.pause) return;
      clearTimeout(t.pause.expire);
      for (const frame of t.pause.head) frame.fill(0);
      t.pause.queue.length = t.pause.head.length = 0;
      t.pause = null;
    }
    function pauseSpeech(t, head) {
      const now = t.ctx.currentTime;
      t.gate.gain.value = 0;
      t.gate.disconnect();
      clearTimeout(t.gapTimer);
      t.pause = {head, frames:0, speech:0, queue:[], duration:0};
      for (const node of t.sources) {
        const n = Math.max(0, Math.round((now - node.playFrom) * 24000));
        node.onended = null;
        node.stop();
        node.disconnect();
        keepAudio(t, node.buffer, n / 24000);
      }
      t.sources.clear();
      t.next = 0;
      show("checking-speech","已暂停","正在听你是否继续说。","打断");
    }
    function checkSpeech(p, t, frame, reference) {
      const pause = t.pause;
      if (phase !== "checking-speech") return;
      const result = t.loop.vad.detect(frame, reference, true, true);
      pause.head.push(frame);
      pause.frames++;
      if (result.voiced) pause.speech++;
      if (pause.speech >= 4) {
        const head = pause.head.splice(0);
        return beginContinuous(p, head);
      }
      if (pause.frames >= 8) offerResume(t);
    }
    function offerResume(t) {
      const pause = t.pause;
      if (!pause || phase !== "checking-speech") return;
      for (const frame of pause.head) frame.fill(0);
      pause.head.length = 0;
      t.loop.vad.clear();
      for (const track of t.loop.stream?.getAudioTracks() || []) track.enabled = false;
      pause.expire = setTimeout(() => { if (turn === t && t.pause === pause) close(); }, 45000);
      show("paused","刚才想插话吗？","收音已暂停，未发送刚才的短音。继续听会恢复连续对话。","打断");
    }
    resume.onclick = async () => {
      const t = turn, p = panel;
      if (!t?.pause || phase !== "paused" || !p || resume.disabled) return;
      resume.disabled = true;
      try {
        await checkAccount();
        if (turn !== t || !await stillActive(p) || turn !== t || document.hidden) return;
        const remaining = t.pause.queue.splice(0);
        discardPause(t);
        for (const track of t.loop.stream?.getAudioTracks() || []) track.enabled = true;
        t.gate.connect(t.monitor);
        t.gate.gain.value = 1;
        show("waiting","等待后续回答","可随时打断。","打断");
        for (const {audio,offset} of remaining) queueAudio(t, audio, offset);
        if (t.sources.size) playing(t);
        complete(t);
      } catch (_) {
        if (turn === t) close();
      }
    };
    function playing(t) {
      show("playing","正在回答", t.loop && t.loop.rounds < maxRounds ?
        "开口即可打断，也可以点「打断」。" : "随时可以停止播放。","打断");
    }
    function commit(t) {
      if (t !== turn || !t.ready || t.commit || !t.samples) return;
      if (!t.loop) t.mic.disconnect();
      answer.hidden = true;
      answer.textContent = "";
      lines.hidden = transcript.hidden;
      t.commit = performance.now();
      if (t.loop) {
        timing.textContent = t.endpointMs !== undefined ? "判停 " + t.endpointMs + " ms" :
          t.captured >= 750 ? "已达 30 秒" : "手动提交";
        timing.hidden = false;
      }
      const command = {type:"commit"};
      if (t.endpointMs !== undefined) command.endpoint_ms = t.endpointMs;
      send(t, command);
      if (t.loop?.rounds === maxRounds) releaseMic(t.loop);
      show("waiting","正在思考",t.loop?.stream ? "麦克风开启，开口可打断。" : "已关闭麦克风。","打断");
    }
    function finishInput(t) {
      if (t !== turn || phase !== "recording") return;
      if (t.loop) return finishContinuous(t, false);
      releaseMic(t);
      show("finishing","结束录音","已关闭麦克风。","打断");
      t.mic.port.postMessage("finish");
    }
    function record(t) {
      t.frames = [];
      t.captured = 0;
      t.source = t.ctx.createMediaStreamSource(t.stream);
      t.mic = new AudioWorkletNode(t.ctx,"forge-voice-mic",{outputChannelCount:[1]});
      t.mic.onprocessorerror = () => failed(t,"录音已中断，本轮不会自动重发。");
      t.mic.port.onmessage = e => {
        if (turn !== t || t.commit) return;
        if (!e.data) {
          if (t.captured < 1600) return failed(t,"录音太短，请重新打开后再试。");
          return finishQueue(t);
        }
        const frame = e.data.frame.subarray(0, 480000 - t.captured);
        if (!frame.length) return;
        t.captured += frame.length;
        if (!enqueue(t, frame)) return;
        level(e.data.level);
        flush(t);
        if (t.captured >= 480000) finishInput(t);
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
      // A new ticket cannot race the release of the previous one, including
      // after manual interruption. Local mute never waits for this promise.
      panel.closed = new Promise(resolve => socket.addEventListener("close", resolve, {once:true}));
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
              if (event.input_rate !== 16000 || event.output_rate !== 24000 || t.ready) throw new Error();
              t.ready = true;
              if (panel.interview) {
                if (panel.sent >= panel.limit) throw new Error();
                const {refs, repositoryRef} = panel.project || {};
                send(t, {...panel.interview, ...(refs ? {document_refs:refs} : {}),
                  ...(repositoryRef ? {repository_ref:repositoryRef} : {})});
                panel.sent++;
              }
              return flush(t);
            case "transcript": return render(transcript, event.text);
            case "answer": return render(answer, event.text);
            case "done":
              if (Object.hasOwn(event,"practice")) practice.receive(panel,event.practice,event.intent);
              if (panel.finished || panel.continuing) offerResume(t);
              if ((panel.finished || panel.continuing) && t.loop) releaseMic(t.loop);
              render(answer, event.text);
              t.done = true;
              return complete(t);
            case "cancelled": {
              const paused = !!t.pause;
              stop(t, false);
              if (panel.project) return close();
              if (paused) {
                releaseLoop(panel);
                panel.auto = false;
              }
              clear();
              if (review(panel)) return;
              if (continuation(panel)) return;
              practice.cue(panel);
              if (panel.loop) return listen(panel);
              return show("idle","已打断","麦克风已关闭。","再说一句");
            }
            case "error":
              if (event.code === "revoked") return close();
              if (event.code === "voice_budget") {
                return failed(t,"语音额度不足或上次打断正在核算，请稍后再试或改用文字。本轮不会自动重发。");
              }
          }
        } catch (_) { /* Unusable upstream data must never become HTML or actions. */ }
        failed(t,"未能完成识别或回答，本轮不会自动重发。可关闭后重试或手动输入文字。");
      };
      socket.onclose = () => {
        if (!t.done) failed(t,"连接已中断，本轮不会自动重发。可关闭后重试或手动输入文字。");
      };
    }

    // Capture belongs to the opted-in panel. Network turns are short-lived and
    // begin only after the local detector has confirmed a run of voiced frames.
    function listen(p, textOnly = false) {
      const loop = p.loop;
      if (!loop || p !== panel) return;
      if (loop.rounds >= maxRounds) {
        withdraw(p);
        show("dismiss","本次对话已结束","已达到 6 轮上限，麦克风已关闭。","关闭");
        return;
      }
      loop.idleSince = performance.now();
      practice.cue(p);
      show("listening","等你开口", (textOnly ? "请查看文字回答。" : "") +
        "麦克风开启 · 下一轮 " + (loop.rounds + 1) + " / " + maxRounds + "，可随时结束。");
    }

    function enqueue(t, frame) {
      // At most 3.2 seconds of RAM per active turn, including VAD pre-roll.
      if (t.frames.length >= 80) {
        frame.fill(0);
        failed(t,"连接过慢，已清除待发录音。本轮不会自动重发。");
        return false;
      }
      t.frames.push(frame);
      return true;
    }
    // Drain pre-roll in bounded batches, then stream 80 ms packets. Keep
    // the manual turn's first packet short so recognition can start early.
    function flush(t) {
      if (turn !== t || !t.ready || t.commit || t.flushTimer) return;
      // For a short, already finished utterance, send the tail in this
      // task (at most 8 packets / 20 KiB), before the one commit frame.
      const batch = t.finishing && t.frames.length <= tailFrames ? tailFrames / 2 : 2;
      for (let n = 0; t.frames.length && (t.frames.length >= 2 || t.finishing || !t.samples); n++) {
        if (t.socket.readyState !== WebSocket.OPEN || t.socket.bufferedAmount > 64000) {
          return failed(t,"音频发送中断，本轮不会自动重发。");
        }
        if (n === batch) {
          t.flushTimer = setTimeout(() => { t.flushTimer = null; flush(t); }, 12);
          return;
        }
        const a = t.frames.shift(), b = t.frames.shift();
        const packet = new Int16Array(a.length + (b?.length || 0));
        packet.set(a);
        if (b) packet.set(b, a.length);
        a.fill(0);
        b?.fill(0);
        t.socket.send(packet);
        t.samples += packet.length;
      }
      if (t.finishing && !t.frames.length) commit(t);
    }
    function finishQueue(t) {
      t.finishing = true;
      // Do not leave the final short burst behind a backlog timer.
      if (t.frames.length <= tailFrames) {
        clearTimeout(t.flushTimer);
        t.flushTimer = null;
      }
      flush(t);
    }
    function finishContinuous(t, automatic) {
      if (turn !== t || t.finishing) return;
      if (automatic) {
        const elapsed = Math.round(performance.now() - t.lastSpoken);
        if (elapsed >= 0 && elapsed <= 10000) t.endpointMs = elapsed;
      }
      t.loop.vad.clear();
      show("finishing","正在提交","麦克风开启，本轮只发送一次。","打断");
      finishQueue(t);
    }
    function attachOutput(t) {
      t.leading = 1440;
      t.gate = t.ctx.createGain();
      t.monitor = new AudioWorkletNode(t.ctx,"forge-voice-output",{outputChannelCount:[1]});
      t.gate.connect(t.monitor).connect(t.ctx.destination);
      if (t.loop) t.monitor.connect(t.loop.mic, 0, 1);
      t.monitor.port.onmessage = ({data}) => {
        if (turn !== t || !t.commit || t.pause) return;
        if (data.sound && !t.sounded && !t.playbackFailed) {
          t.sounded = true;
          const ms = Math.round(performance.now() - t.commit);
          playing(t);
          if (ms >= 0 && ms <= 120000) {
            if (t.loop) timing.textContent += " · 提交至首声 " + ms + " ms";
            else {
              timing.textContent = "提交至首声 " + ms + " ms";
              timing.hidden = false;
            }
            if (!t.done) send(t, {type:"playback", first_sound_ms:ms});
          }
        }
        // A new packet can be silent. Resume the indicator only when the
        // output worklet hears this turn again. No second playback receipt.
        if (phase === "waiting" && t.sounded && !t.playbackFailed &&
            (data.resumed || data.level > 150 / 32768)) playing(t);
        if (phase === "playing") level(data.level);
      };
    }
    async function beginContinuous(p, head) {
      const loop = p.loop;
      if (turn) {
        stop(turn, true); // Silence first, before awaiting release or a ticket.
        clear();
      } else {
        transcript.textContent = "";
        transcript.hidden = true;
      }
      const t = turn = {loop, ctx:loop.ctx, sources:new Set(), next:0, samples:0, frames:head,
        lastSpoken:performance.now(), quiet:0, captured:head.length, done:false};
      loop.rounds++;
      timing.hidden = true;
      show("recording","正在听",loop.prompt + "也可手动提交。","说完了");
      t.timeout = setTimeout(() => failed(t,"连接超时，本轮不会自动重发。"), 150000);
      try {
        if (p.closed) await p.closed;
        if (t !== turn) return;
        await checkAccount();
        if (t !== turn) return;
        const result = await control({op:"ticket",panel:p.id});
        if (t !== turn) return;
        attachOutput(t);
        connect(t, result.ticket);
      } catch (_) {
        failed(t,"无法开始本轮，已停止录音，不会自动重发。");
      }
    }
    function observe(p, loop, data) {
      if (panel !== p || loop !== p.loop || !loop.stream || !data) return;
      const t = turn, recording = t && !t.finishing;
      if (t && t.finishing && !t.commit) return;
      const {frame, reference} = data;
      if (t?.pause) return checkSpeech(p, t, frame, reference);
      const result = loop.vad.detect(frame, reference, recording, !!t && !recording);
      if (recording) {
        if (!enqueue(t, frame)) return;
        t.captured++;
        if (result.voiced) {
          t.quiet = 0;
          t.lastSpoken = performance.now();
        } else t.quiet++;
        level(data.level);
        if (t.captured >= 750 || (!t.manualEnd && t.quiet >= loop.pause)) {
          finishContinuous(t, !t.manualEnd && t.quiet >= loop.pause);
        } else {
          if (t.captured % 25 === 0) help.textContent = "还可说 " +
            Math.ceil((750 - t.captured) / 25) + " 秒，" + (t.manualEnd ? "本轮请手动提交。" : loop.prompt);
          flush(t);
        }
      } else if (result.head) {
        if (t?.sounded && t.sources.size && !t.playbackFailed) return pauseSpeech(t, result.head);
        beginContinuous(p, result.head);
      }
    }
    function continuousMic(p, initial, vad) {
      const ctx = initial.ctx;
      const mic = new AudioWorkletNode(ctx,"forge-voice-mic",{
        numberOfInputs:2, outputChannelCount:[1], processorOptions:{continuous:true}
      });
      const source = ctx.createMediaStreamSource(initial.stream);
      const pause = p.pause;
      const prompt = "停顿约 " + (pause / 25) + " 秒自动发送。";
      const loop = p.loop = {ctx, vad, mic, source, stream:initial.stream, rounds:0, pause, prompt};
      clearTimeout(initial.timeout);
      turn = null;
      dialog.setAttribute("data-continuous","");
      const broken = () => {
        if (p !== panel || loop !== p.loop) return;
        stop(turn, true);
        withdraw(p);
        clear();
        show("dismiss","连续对话已停止","麦克风或语音检测不可用，请关闭后改用手动模式。","关闭");
      };
      for (const track of loop.stream.getAudioTracks()) track.onended = () => { if (loop.stream) broken(); };
      mic.onprocessorerror = broken;
      mic.port.onmessage = e => {
        try { observe(p, loop, e.data); }
        catch (_) { broken(); }
      };
      source.connect(mic);
      mic.connect(ctx.destination);
      listen(p);
    }

    async function start(p) {
      // Keep the mode chosen on the trusted start click across async setup.
      if (!p.id) {
        p.auto = continuous.checked;
        p.pause = pace.value === "19" ? 19 : 45;
      }
      // Leave the completed prompt visible while speaking. It never enters the next request.
      if (p.completed) {
        transcript.textContent = "";
        transcript.hidden = true;
        timing.hidden = true;
        timing.textContent = "";
      } else clear();
      p.completed = false;
      const t = turn = {sources:new Set(), samples:0, next:0, done:false};
      show("opening","连接语音","请允许浏览器使用麦克风。","取消");
      t.timeout = setTimeout(() => failed(t,"语音连接超时，请重新打开。"), 150000);
      try {
        t.ctx = new AudioContext({sampleRate:48000, latencyHint:"interactive"});
        // After consent, overlap only local audio setup with the identity
        // check. No panel, mic, ticket or voice socket until all three pass.
        await Promise.all([
          t.ctx.resume(),
          t.ctx.audioWorklet.addModule("/assets/coach-voice-worklet.js?v=3"),
          checkAccount(),
          p.closed
        ]);
        if (turn !== t) return;
        if (p.id) {
          if (!await stillActive(p) || turn !== t) return;
        } else {
          const opened = await control({op:"open",scope:p.scope,consent:true,...(p.auto ? {continuous:true} : {})});
          if (turn !== t) return leave(opened.panel);
          p.id = opened.panel;
          p.expire = setTimeout(close, opened.expires_in * 1000);
          watchPanel(p);
          revoke.hidden = false;
        }
        if (p.auto) {
          let vad;
          try {
            vad = await window.ForgeVoiceVAD.create();
          } catch (_) {
            return failed(t,"本地语音检测无法加载。请关闭后重新打开，使用手动模式。");
          }
          if (turn !== t) return vad.close();
          t.vad = vad;
        }
        const stream = await navigator.mediaDevices.getUserMedia({
          video:false, audio:{channelCount:1, echoCancellation:true, noiseSuppression:true}
        });
        if (turn !== t) return stopTracks(stream);
        // User approval can arrive long after the grant was withdrawn.
        // Keep tracks muted until a fresh server check, before creating
        // any capture graph, starting VAD or requesting a turn ticket.
        for (const track of stream.getAudioTracks()) track.enabled = false;
        t.stream = stream;
        if (!await stillActive(p) || turn !== t || panel !== p) return stopTracks(stream);
        for (const track of stream.getAudioTracks()) track.enabled = true;
        if (p.auto) return continuousMic(p, t, t.vad);
        for (const track of stream.getAudioTracks()) track.onended = () => {
          if (turn === t && t.stream) failed(t,"麦克风已断开。");
        };
        // The newly authorized manual turn can listen while the ticket,
        // websocket and ASR warm up. No PCM leaves before validated ready.
        record(t);
        const result = await control({op:"ticket",panel:p.id});
        if (turn !== t) return;
        attachOutput(t);
        connect(t, result.ticket);
      } catch (e) {
        failed(t, e.name === "NotAllowedError" ? "未获得麦克风权限。请在浏览器中允许后再试。" :
          e.status === 409 ? "已有语音会话，请先结束或撤销。" : "无法连接麦克风或语音服务，请关闭后再试。");
      }
    }

    continuous.onchange = () => {
      modeHelp.hidden = pace.hidden = !continuous.checked;
      help.textContent = continuous.checked ? "同意后直接开口，随时可结束并撤销。" : "点下方按钮开始，说完点「说完了」。";
      action.textContent = continuous.checked ? "同意并开启连续对话" : "同意并开始说话";
    };
    open.onclick = () => { if (ready && account && !panel) inspect(); };
    byId("voiceClose").onclick = close;
    hold.onclick = () => {
      if (phase !== "recording" || !turn?.loop || turn.finishing) return;
      turn.manualEnd = true;
      hold.hidden = true;
      help.textContent = "本轮不按停顿提交。麦克风仍在收音，满 30 秒自动提交。";
    };
    revoke.onclick = close;
    dialog.oncancel = e => { e.preventDefault(); close(); };
    dialog.addEventListener("close", () => { if (!dialog.open && panel) close(); });
    action.onclick = async event => {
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
        if ((p.project || phase === "consent") && !event.isTrusted) return;
        if (phase === "consent" && !practice.begin(p)) return;
        clearInterval(p.previewWatch);
        start(p);
      } else if (phase === "recording") {
        finishInput(turn);
      } else if (phase === "waiting" || phase === "playing" || phase === "finishing" || phase === "paused" || phase === "checking-speech") {
        // A pending one-use ticket cannot be reused or retried. Revoke
        // that panel if the user interrupts before the socket is ready.
        if (turn && !turn.ready) return close();
        const wasPaused = !!turn?.pause;
        stop(turn, true);
        clear();
        if (wasPaused) {
          releaseLoop(p);
          p.auto = false;
        }
        if (review(p, true)) return;
        if (continuation(p)) return;
        practice.cue(p);
        if (p.loop) return listen(p);
        show("idle","已打断","麦克风已关闭。","再说一句");
      } else close();
    };
    window.addEventListener("storage", e => {
      if (!e.key || e.key === change || e.key === "forge-ai:access-change" || e.key === "forge.auth.snapshot.v1") close();
    });
    window.addEventListener("pagehide", close);
    window.addEventListener("focus", () => {
      if (panel?.id) stillActive(panel);
      else if (panel?.project) checkPreview(panel);
    });
    window.addEventListener("offline", () => {
      if (turn && !turn.done) failed(turn,"网络已断开，本轮不会自动重发。请恢复连接后核对语音授权。");
      else close();
    });
    document.addEventListener("visibilitychange", () => { if (document.hidden) close(); });
    window.addEventListener("message", e => {
      if (e.source === window.parent && e.origin === location.origin && e.data?.type === "interviewforge:voice-close") close();
    });
    window.ForgeProjectVoice = Object.freeze({start:startProject, cancelProject});
    return {sync, close, offer, preview};
  }

  window.ForgeProjectVoice = Object.freeze({start:() => false, cancelProject:() => false});
  window.ForgeVoice = Object.freeze({mount});
})();
