// Planning is opt-in. Suggestions select an editable form, never an action payload.
(function () {
  "use strict";

  function mount(opts) {
    const $ = name => document.getElementById("plan" + name);
    const panel = $("Panel"), open = $("Open"), goal = $("Goal"), action = $("Action");
    if (!panel || !open) return;
    const confirm = $("Confirm"), quick = $("Quick"), apply = $("Apply"), note = $("Note"), manual = $("Manual");
    // The shortcut opens local, reversible forms only. Even selecting a source
    // tab can list documents, so keep that behind its own explicit confirmation.
    const navigable = new Set(["interview", "voice", "practice", "review"]);
    const fields = [action,$("Role"),$("Style"),$("Source")];
    let current = null, enabled = false;

    function close() {
      const pending = current;
      current = null;
      pending?.controller.abort();
      if (panel.open) panel.close();
      goal.value = $("Role").value = $("Quota").textContent = note.textContent = "";
      for (const field of fields) field.disabled = false;
      action.value = "clarify";
      $("Style").value = "mixed";
      $("Source").value = "";
    }
    function sync(ready, flag) {
      if (flag !== undefined) enabled = flag;
      open.hidden = !enabled || !ready;
      if (open.hidden) close();
    }
    function valid(ctx) {
      return current === ctx && panel.open && !document.hidden && ctx.scope === opts.scope()
        && ctx.original === opts.input.value && opts.ready();
    }
    function edit() {
      if (!current || current.step !== "ask") return;
      const text = goal.value.trim();
      const invalid = /[\r\n]/.test(text) || Array.from(text).length > 240;
      quick.hidden = !current.copied || opts.attached();
      confirm.classList.toggle("primary", quick.hidden);
      quick.disabled = confirm.disabled = !current.ticket || invalid || !text;
      note.textContent = invalid ? "请用一行、240 字以内描述目标。" :
        current.problem || (quick.hidden ? "先处理原草稿或附件。可单独描述目标，只查看建议。" :
          "直接打开练习、重答或语音面试设置。不会开麦、发消息或读取资料。");
    }
    async function start() {
      if (current || !opts.ready() || !enabled) return;
      const ctx = current = {
        scope:opts.scope(), original:opts.input.value, path:opts.path(),
        step:"ask", controller:new AbortController()
      };
      const text = ctx.original.trim();
      ctx.copied = !opts.attached() && !/[\r\n]/.test(text) && Array.from(text).length <= 240;
      goal.value = ctx.copied ? text : "";
      $("Title").textContent = "今天想练什么？";
      $("Ask").hidden = manual.hidden = confirm.hidden = goal.disabled = false;
      $("Preview").hidden = apply.hidden = confirm.disabled = true;
      $("Quota").textContent = "正在核对今日额度…";
      panel.showModal();
      edit();
      // Do not cover the consent controls with the phone keyboard when a
      // complete goal is already in the composer.
      if (goal.value) $("Close").focus({preventScroll:true});
      else goal.focus();
      try {
        const quote = await opts.api(ctx.path, {signal:ctx.controller.signal});
        if (!valid(ctx) || ctx.step !== "ask") return;
        if (!Number.isInteger(quote.remaining) || quote.limit !== 5 || quote.remaining < 0 || quote.remaining > 5)
          throw new Error();
        $("Quota").textContent = "每日 5 次 · 今天还可用 " + quote.remaining + " 次";
        if (quote.remaining) ctx.ticket = quote.request_id;
        else ctx.problem = "今天的规划次数已用完，仍可自己选择。";
      } catch {
        if (!valid(ctx) || ctx.step !== "ask") return;
        $("Quota").textContent = "暂时无法核对额度";
        ctx.problem = "未调用模型。可尝试新会话或自己选择。";
      }
      edit();
    }

    const targets = {
      clarify:["选择下一步", "目标还不明确，请选择下一步。"],
      interview:["核对面试设置", "只预填岗位和方向。材料与麦克风需另行确认。"],
      voice:["打开语音设置", "进入语音设置后，由你决定是否开启麦克风。"],
      materials:["打开选材页", "打开所选入口，你来选材料、核对摘要并决定是否发送。"],
      practice:["选择练习", "在本机试验不同条件，不会自动保存训练卡。"],
      review:["打开重答", "围绕当前会话的上一题重新作答，发送前可修改。"],
      chat:["返回输入框", "这句话适合直接提问。返回后可继续编辑，尚未发送。"]
    };
    function showTarget() {
      const kind = action.value, [label, message] = targets[kind] || targets.clarify;
      $("Interview").hidden = kind !== "interview";
      $("Materials").hidden = kind !== "materials";
      const blocked = kind === "review" && !opts.hasHistory();
      const longRole = kind === "interview" && Array.from($("Role").value.trim()).length > 60;
      note.textContent = blocked ? "本会话还没有回答可复盘。可先练习，或回到之前的会话。" :
        longRole ? "请将岗位缩短至 60 字以内。" : message;
      apply.textContent = label;
      apply.disabled = !kind || kind === "clarify" || blocked || longRole ||
        (kind === "materials" && !$("Source").value);
    }
    function preview(ctx, plan, navigate = false) {
      if (!valid(ctx)) return;
      ctx.step = "preview";
      $("Ask").hidden = manual.hidden = confirm.hidden = quick.hidden = true;
      $("Preview").hidden = apply.hidden = false;
      $("Title").textContent = plan ? "AI 建议 · 可以调整" : "自己选择练习";
      action.value = plan?.action || "clarify";
      $("Role").value = plan?.role || "";
      $("Style").value = plan?.style || "mixed";
      $("Source").value = plan?.source || "";
      showTarget();
      if (navigate && navigable.has(action.value) && !apply.disabled && !opts.attached()) {
        // The POST already rechecked the account after the result. The
        // destination independently verifies ownership before showing its form.
        return forward(true);
      }
      action.focus();
    }
    async function planOnce(navigate) {
      const ctx = current;
      if (!ctx || !valid(ctx) || ctx.step !== "ask" || !ctx.ticket || confirm.disabled) return;
      if (navigate && (quick.hidden || !ctx.copied || opts.attached())) return;
      ctx.step = "pending";
      goal.disabled = quick.disabled = confirm.disabled = manual.hidden = true;
      note.textContent = "正在规划，关闭后不再显示本次结果…";
      const ticket = ctx.ticket;
      ctx.ticket = null;
      try {
        const result = await opts.api(ctx.path, {
          method:"POST", signal:ctx.controller.signal,
          headers:{"Content-Type":"application/json","X-Intent-Request-Id":ticket},
          body:JSON.stringify({text:goal.value.trim(), model_consent:true})
        });
        if (!result.plan || !Object.hasOwn(targets,result.plan.action)) throw new Error();
        preview(ctx, result.plan, navigate);
      } catch (err) {
        if (!valid(ctx)) return;
        ctx.step = "failed";
        $("Quota").textContent = "请重新打开查看最新额度";
        quick.hidden = confirm.hidden = true;
        manual.hidden = false;
        note.textContent = err.status === 422 ? "内容超出规划范围，未计次。请去掉个人信息和材料。" :
          err.status === 429 ? "今日次数已用完，仍可自己选择。" :
          "没有可用建议，未自动重试。已发出的请求会计次。";
      }
    }
    async function forward(immediate = false) {
      const ctx = current;
      if (!ctx || !valid(ctx) || ctx.step !== "preview" || apply.disabled) return;
      ctx.step = "checking";
      apply.disabled = true;
      if (!immediate) {
        for (const field of fields) field.disabled = true;
        try { await opts.check(); } catch { if (current === ctx) close(); return; }
        if (current === ctx) for (const field of fields) field.disabled = false;
      }
      if (!valid(ctx)) return;
      showTarget();
      if (apply.disabled) { ctx.step = "preview"; return; }
      const chosen = {kind:action.value, role:$("Role").value.trim(), style:$("Style").value, source:$("Source").value};
      const text = goal.value;
      close();
      if (chosen.kind === "chat") {
        if (ctx.copied && text !== ctx.original.trim()) opts.setDraft(text);
        opts.input.focus();
        return;
      }
      if (opts.attached()) return opts.error("请先处理引用或附件，再打开练习。");
      let reached = false;
      try { reached = await opts.open(chosen); } catch { /* Retain the draft. */ }
      if (ctx.scope !== opts.scope() || !opts.ready() || current ||
          opts.input.value !== ctx.original || opts.attached() || document.hidden) return;
      if (!reached) return opts.error("未打开目标，原草稿已保留。");
      // Closing a quick voice setup is reversible. It never consumes the
      // original goal. Practice and review need the input for their own draft.
      const keep = immediate && (chosen.kind === "voice" || chosen.kind === "interview");
      if (!keep && ctx.copied && text === ctx.original.trim()) opts.setDraft("");
      opts.error("");
    }
    open.addEventListener("click", start);
    $("Close").addEventListener("click", close);
    panel.addEventListener("cancel", e => { e.preventDefault(); close(); });
    panel.addEventListener("close", () => { if (!panel.open && current) close(); });
    goal.addEventListener("input",edit);
    confirm.addEventListener("click", () => planOnce(false));
    quick.addEventListener("click", () => planOnce(true));
    manual.addEventListener("click", () => { if (current && !manual.hidden) preview(current, null); });
    action.addEventListener("change",showTarget);
    $("Source").addEventListener("change",showTarget);
    $("Role").addEventListener("input",showTarget);
    apply.addEventListener("click", () => forward());
    opts.input.addEventListener("input", () => { if (current) close(); });
    document.addEventListener("visibilitychange", () => { if (document.hidden) close(); });
    window.addEventListener("pagehide",close);
    return {sync, close};
  }

  window.ForgeIntent = Object.freeze({mount});
})();
