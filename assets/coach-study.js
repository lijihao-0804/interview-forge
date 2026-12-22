// Local editor state never enters drafts or browser storage. Only an explicit
// attachment participates in a chat request; execution has its own button.
(function () {
  "use strict";
  const steps = {
    orient: ["方向", "先看题目条件，确定切入点。"],
    key: ["关键思路", "聚焦关键性质和推理。"],
    demo: ["演示", "用一个例子逐步推演。"],
    attempt: ["独立尝试", "写下你的思路或目前卡住的步骤。"],
    feedback: ["纠错", "写下你的推理和不确定的地方。"],
    transfer: ["迁移", "试着在变式中使用这个方法。"],
    solution: ["完整解", "本轮会请求完整解答，发送后恢复默认提示。"]
  };
  const labels = {boundary:"边界条件", logic:"逻辑", implementation:"实现", complexity:"复杂度", syntax:"语法"};
  const byId = id => document.getElementById(id);
  function element(tag, text, cls) {
    const el = document.createElement(tag);
    el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function lines(code) {
    const rows = code.split(/\r?\n/);
    if (rows.at(-1) === "") rows.pop();
    return rows;
  }
  function invalid(code) {
    if (!code.trim()) return "请先输入源代码。";
    if (/\r(?!\n)|[\0\v\f\x1c-\x1e\x85\u2028\u2029]/.test(code)) return "请用 LF 或 CRLF 换行。";
    if (code.length > 16000 || Array.from(code).length > 8000 || lines(code).length > 200)
      return "最多 8000 字符、200 行。请缩短代码，不会自动截断。";
    return "";
  }
  function validMark(mark, code) {
    return mark && Object.keys(mark).length === 3 && mark.v === 1 && Number.isInteger(mark.line) &&
      mark.line > 0 && typeof mark.category === "string" && Object.hasOwn(labels, mark.category) &&
      !!lines(code)[mark.line - 1]?.trim();
  }
  // Longest common subsequence, bounded by 200 physical lines. Keep whitespace
  // and the final newline significant, including when comparing repeated lines.
  function lineChanges(source, current) {
    const split = text => text.match(/[^\n]*\n|[^\n]+$/g) || [];
    const a = split(source), b = split(current);
    const lengths = Array.from({length:a.length+1}, () => new Uint8Array(b.length+1));
    for (let i=a.length-1; i>=0; i--) {
      for (let j=b.length-1; j>=0; j--) {
        lengths[i][j] = a[i] === b[j] ? 1 + lengths[i+1][j+1] :
          Math.max(lengths[i+1][j], lengths[i][j+1]);
      }
    }
    const edits = [];
    let i = 0, j = 0;
    while (i < a.length || j < b.length) {
      if (a[i] === b[j]) {i++; j++; continue;}
      if (j === b.length || (i < a.length && lengths[i+1][j] >= lengths[i][j+1])) {
        edits.push(["修改前 − ", i+1, a[i++], "lab-minus"]);
      } else edits.push(["修改后 + ", j+1, b[j++], "lab-plus"]);
    }
    return edits;
  }
  function showLevel(message, step) {
    if (!message || !Object.hasOwn(steps, step)) return;
    message.querySelector(".message-content").append(element("span", "提示层级 · " + steps[step][0], "coach-level-tag"));
  }

  function create({api, state, attachment, input, error}) {
    const level = byId("coachLevel"), lab = byId("codeLab"), code = byId("labSource");
    const stdin = byId("labStdin"), expected = byId("labExpected"), language = byId("labLanguage");
    const feedback = byId("labFeedback"), result = byId("labResult"), run = byId("labRun");
    const changes = byId("labChanges"), locate = byId("labLocate"), numbers = byId("labNumbers");
    const attach = byId("labUse"), detach = byId("detachCode");
    const trace = byId("labTrace"), timeline = byId("labTimeline");
    const prev = byId("labPrev"), nextFrame = byId("labNext"), jumpFrame = byId("labLine");
    let session = null, topic, queued = false, baseline = null, submitted = null, marker = null;
    let revision = 0, runner = null;
    const active = () => !!session && state.current === session && !!state.account;
    const ready = () => active() && state.phase === "ready";

    function refresh() {
      byId("coachLevelBar").hidden = !active() || state.studyMode !== "hint";
      byId("coachEditorBar").hidden = !active() || (state.studyMode !== "code" && !code.value);
      byId("coachLevelHelp").textContent = steps[level.value]?.[1] || "可选一个层级，只对这一轮生效。";
      byId("editorState").textContent = queued ? "将附本轮 · " + lines(code.value).length + " 行" : "未附代码";
      detach.hidden = !queued;
      level.disabled = attach.disabled = !ready();
      run.disabled = !ready() || !!runner;
      byId("labTraceOptions").hidden = !window.ForgePythonTrace || language.value !== "python";
    }
    function forgetMark() {
      marker?.remove();
      marker = null;
      locate.hidden = true;
      locate.textContent = "";
      locate.onclick = null;
    }
    function cancelExecution() {
      runner?.abort();
      runner = null;
      window.ForgePythonTrace?.clear();
      result.replaceChildren();
      timeline.hidden = true;
      prev.onclick = nextFrame.onclick = jumpFrame.onclick = null;
      for (const name of ["labStatement", "labValues", "labLine", "labCounter"]) byId(name).textContent = "";
      run.disabled = !ready();
    }
    function drawChanges() {
      const box = byId("labDiff");
      box.replaceChildren();
      changes.hidden = !baseline || baseline.source === code.value || !!invalid(code.value);
      if (changes.hidden) return;
      for (const [label, number, raw, cls] of lineChanges(baseline.source, code.value)) {
        const text = raw.endsWith("\n") ? raw.slice(0,-1) : raw + "  ↵ 无末尾换行";
        box.append(element("pre", label + number + "  " + text, cls));
      }
    }
    function changed() {
      revision++;
      submitted = null;
      queued = false;
      forgetMark();
      cancelExecution();
      const warning = invalid(code.value);
      feedback.textContent = code.value ? warning : "";
      const rows = lines(code.value).length;
      byId("labSize").textContent = rows + " / 200 行";
      numbers.textContent = Array.from({length: Math.min(rows + Number(code.value.endsWith("\n")), 201)},
        (_, i) => i+1).join("\n");
      numbers.scrollTop = code.scrollTop;
      drawChanges();
      refresh();
    }
    function clear() {
      baseline = null;
      level.value = "";
      changes.open = false;
      code.value = stdin.value = expected.value = "";
      language.value = "python";
      trace.checked = false;
      changed();
    }
    function reset() {
      session = null;
      topic = undefined;
      clear();
      if (lab.open) lab.close();
    }
    function containsSelection() {
      const selection = window.getSelection();
      return !!selection?.rangeCount && selection.getRangeAt(0).intersectsNode(lab);
    }
    function enable(id, allowed) {
      if (id !== session || !allowed) reset();
      if (allowed && id.startsWith("coach_")) session = id;
      refresh();
    }
    function observe(page) {
      const next = page?.problem_id || page?.content_id || page?.path || "";
      if (topic !== undefined && topic !== next) {
        const selected = queued || !!level.value;
        clear();
        if (lab.open) lab.close();
        topic = next;
        return selected;
      }
      topic = next;
      return false;
    }
    function modeChanged() {
      if (state.studyMode !== "hint") level.value = "";
      if (state.studyMode !== "code") queued = false;
      refresh();
    }
    function decorate(body) {
      if (!active()) return;
      if (body.study_mode === "hint" && Object.hasOwn(steps, level.value)) {
        body.teaching_step = level.value;
        level.value = "";
      }
      if (body.study_mode === "code" && queued) {
        const warning = invalid(code.value);
        if (warning) throw new Error(warning);
        body.practice_source = "editor";
        body.practice_snapshot = code.value;
        baseline = {source: code.value};
        submitted = {key: body.client_request_id, revision};
        queued = false;
        forgetMark();
        drawChanges();
      }
      refresh();
    }
    function selectLine(row) {
      const source = lines(code.value);
      if (!source[row-1]) return;
      const at = source.slice(0, row-1).reduce((n, line) => n + line.length + 1, 0);
      if (!lab.open) lab.showModal();
      code.focus();
      code.setSelectionRange(at, at + source[row-1].length);
      code.scrollTop = Math.max(0, (row-3) * parseFloat(getComputedStyle(code).lineHeight));
      code.scrollIntoView({block:"nearest"});
    }
    function annotation(node, turn, mark) {
      if (!active() || !submitted || submitted.key !== turn.key || submitted.revision !== revision ||
          !baseline || baseline.source !== code.value || !validMark(mark, code.value)) return;
      forgetMark();
      const row = mark.line;
      const stamp = revision;
      function jump() {
        if (!active() || stamp !== revision || submitted?.key !== turn.key || baseline?.source !== code.value) return;
        selectLine(row);
      }
      const label = "第 " + row + " 行 · " + labels[mark.category];
      marker = element("button", "定位 " + label + "（静态走查）", "button coach-line");
      marker.type = "button";
      marker.onclick = jump;
      node.querySelector(".message-content").append(marker);
      locate.hidden = false;
      locate.textContent = "定位 " + label;
      locate.onclick = jump;
    }

    function showTrace(frames) {
      const source = lines(code.value);
      const safe = Array.isArray(frames) ? frames.slice(0,60).filter(frame =>
        Number.isInteger(frame?.line) && frame.line > 0 && source[frame.line-1]?.trim() &&
        typeof frame.values === "string") : [];
      if (!safe.length) {feedback.textContent = "未取得可展示的追踪步骤。";return;}
      let index = 0;
      function draw() {
        const frame = safe[index];
        byId("labCounter").textContent = "第 " + (index+1) + " / " + safe.length + " 步";
        prev.disabled = !index;
        nextFrame.disabled = index === safe.length-1;
        jumpFrame.textContent = "定位第 " + frame.line + " 行";
        byId("labStatement").textContent = source[frame.line-1];
        byId("labValues").textContent = frame.values.slice(0,1600) || "（暂无基础变量）";
      }
      prev.onclick = () => {if (index > 0) {index--;draw();}};
      nextFrame.onclick = () => {if (index < safe.length-1) {index++;draw();}};
      jumpFrame.onclick = () => {if (active() && !timeline.hidden) selectLine(safe[index].line);};
      timeline.hidden = false;
      draw();
    }
    function showResult(data, tracing) {
      if (tracing) {
        try {
          const parsed = window.ForgePythonTrace.parse(data.stderr || "", code.value);
          data = {...data, stderr:parsed.stderr};
          showTrace(parsed.frames);
        } catch (_) {feedback.textContent = "无法解析追踪步骤。";}
      }
      const names = {ok:"运行结束",timeout:"运行超时",output_limit:"输出过长",runtime_error:"运行出错",compile_error:"编译出错"};
      const status = Object.hasOwn(names, data.status) ? names[data.status] : "无法确认运行状态";
      const time = Number.isFinite(data.run_time_ms) ? " · " + data.run_time_ms + " ms" : "";
      result.replaceChildren(element("strong", status + time));
      const stdout = typeof data.stdout === "string" ? data.stdout : "";
      result.append(element("div","标准输出"), element("pre",stdout || "（空）"));
      if (data.stderr) result.append(element("div","诊断输出"),element("pre",data.stderr));
      if (data.output_truncated || data.timed_out || data.status !== "ok" || !expected.value) return;
      const normalize = window.InterviewForgePracticeChecker.normalize;
      const a = normalize(stdout).split("\n"), b = normalize(expected.value).split("\n");
      let line = 0;
      while (line < Math.max(a.length, b.length) && a[line] === b[line]) line++;
      if (line === Math.max(a.length,b.length)) {
        result.append(element("p","这个用例与期望输出一致。"));
      } else {
        result.append(element("p","首处差异在第 " + (line+1) + " 行"),
          element("pre", "期望  " + (b[line] ?? "（缺行）"),"lab-minus"),
          element("pre", "实际  " + (a[line] ?? "（缺行）"),"lab-plus"));
      }
    }
    run.addEventListener("click", async () => {
      if (runner || !ready()) return;
      const warning = invalid(code.value);
      if (warning) {feedback.textContent = warning; return;}
      if (new TextEncoder().encode(stdin.value).length > 16384) {feedback.textContent = "标准输入最多 16 KiB。";return;}
      const controller = new AbortController(), id = session;
      const tracing = trace.checked && language.value === "python";
      const valid = () => active() && session === id && runner === controller;
      cancelExecution();
      runner = controller;
      feedback.textContent = "";
      result.textContent = "正在核对会话…";
      refresh();
      try {
        const access = await api("/api/chat/sessions/" + encodeURIComponent(id) + "/actions?status=pending&receipts=1",
          {signal:controller.signal});
        if (!valid()) return;
        if (access.proposals !== true) {reset(); error("会话已失效，请重新连接。");return;}
        const body = JSON.stringify({language:language.value,
          code:tracing ? window.ForgePythonTrace.wrap(code.value) : code.value, stdin:stdin.value});
        result.textContent = "正在沙箱中运行…";
        const data = await api("/api/practice/run", {method:"POST", signal:controller.signal,
          headers:{"Content-Type":"application/json"}, body});
        if (valid()) showResult(data, tracing);
      } catch (err) {
        if (valid()) {
          if (err.status === 404) {reset(); error("会话已失效，请重新连接。");}
          else result.textContent = err.status === 429 ? "沙箱忙，请稍后手动重试。" : "未取得运行结果，请稍后手动重试。";
        }
      } finally {
        if (runner === controller) {
          window.ForgePythonTrace?.clear();
          runner = null;
          refresh();
          if (lab.open) (timeline.hidden ? result : timeline).scrollIntoView({block:"nearest"});
        }
      }
    });
    code.addEventListener("input", changed);
    code.addEventListener("scroll", () => {numbers.scrollTop = code.scrollTop;});
    language.addEventListener("change", () => {trace.checked = false; changed();});
    trace.addEventListener("change", cancelExecution);
    for (const field of [stdin,expected]) field.addEventListener("input", cancelExecution);
    byId("labClear").onclick = clear;
    byId("labClose").onclick = () => lab.close();
    lab.addEventListener("close", () => {if (!lab.open && runner) cancelExecution();});
    byId("openCodeLab").onclick = () => {
      if (!active()) return;
      lab.showModal();
      code.focus();
    };
    attach.onclick = () => {
      if (!ready()) return;
      const warning = invalid(code.value);
      if (warning) {feedback.textContent = warning; return;}
      attachment.checked = false;
      queued = true;
      refresh();
      lab.close();
      input.focus();
    };
    detach.onclick = () => {queued = false;refresh();};
    attachment.addEventListener("change", () => {if (attachment.checked) detach.onclick();});
    level.addEventListener("change", () => {refresh();input.focus();});
    window.addEventListener("pagehide", () => {clear(); if (lab.open) lab.close();});
    function canSend(key) {
      return active() && submitted?.key === key && submitted.revision === revision && baseline?.source === code.value;
    }
    return {enable, reset, observe, modeChanged, decorate, annotation, refresh, showLevel, containsSelection, canSend,
      canOpen: active, attached: () => active() && queued, hasLevel: () => active() && !!level.value};
  }
  window.ForgeCoachStudy = Object.freeze({create});
})();
