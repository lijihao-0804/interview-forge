// Only site-verified, turn-local source categories. Never keep drafts in storage
// or transmit DOM events. A suggestion can fill the composer but cannot submit it.
(function () {
  "use strict";
  const labels = {
    problem:"题页公开信息", page:"页面信息", selection:"所选文字", excerpt:"章节摘录",
    code:"本轮代码或用例", frame:"所选步骤", project:"这次确认的项目摘要", progress:"本人单题进度", queue:"本人复习队列",
    profile1:"近 1 天画像摘要", profile7:"近 7 天画像摘要", profile30:"近 30 天画像摘要"
  };
  const statuses = {
    not_requested:"未生成图解", not_offered:"当前模式或材料不支持图解",
    planned_missing:"本轮未返回计划中的图解", invalid:"图解未通过生成校验",
    unsupported:"暂不支持这种图解", site_invalid:"图解未通过本站校验",
    unavailable:"本轮没有可用图解", render_failed:"图解未能显示"
  };
  function failure(node, reason) {
    const content = node.querySelector(".message-content");
    if (!content || !Object.hasOwn(statuses,reason)) return;
    let note = content.querySelector(".coach-view-note");
    if (!note) {
      note = document.createElement("p");
      note.className = "coach-view-note";
      note.setAttribute("role","status");
      content.append(note);
    }
    note.textContent = statuses[reason] + "，已保留文字。";
    note.dataset.reason = reason;
  }
  function render(node, payload) {
    const b = payload?.turn_basis;
    if (payload?.usage?.backend !== "agenthub" || !b || !Array.isArray(b.sources) ||
        !b.sources.every(s=>typeof s === "string" && Object.hasOwn(labels,s)) ||
        typeof b.requested !== "boolean" || typeof b.offered !== "boolean" ||
        typeof b.status !== "string" || (!Object.hasOwn(statuses,b.status) && b.status !== "delivered")) return;
    const content = node.querySelector(".message-content");
    if (!content || content.querySelector(".coach-basis")) return;
    const details = document.createElement("details");
    details.className = "coach-basis";
    details.dataset.requested = String(b.requested);
    details.dataset.offered = String(b.offered);
    details.dataset.delivery = b.status;
    const summary = document.createElement("summary");
    const personal = b.sources.some(s=>s === "progress" || s === "queue" || s.startsWith("profile"));
    summary.textContent = "本轮依据 · " + (b.sources.map(s=>labels[s]).join("、") || "未附学习记录");
    const detail = document.createElement("div");
    detail.textContent = "这里只列出本站随这条消息附带的资料。" +
      (personal ? "学习数据来自你授权的记录。" : "本轮未读取学习记录。") + "同一会话的上文仍可用于回答。";
    details.append(summary, detail);
    content.append(details);
    if (b.status === "delivered" && (!payload.interactive_view || !window.ForgeTeaching)) {
      failure(node,"render_failed");
    } else if (b.status !== "delivered" && (b.requested ||
               ["planned_missing","invalid","site_invalid","unsupported"].includes(b.status))) {
      failure(node, b.status);
    }
  }

  // Command grammar is intentionally narrower than general conversation. Never
  // strip negation, surrounding examples, extra instructions, or line breaks.
  function suggest(raw) {
    if (raw.length > 160 || /[\r\n\u2028\u2029]/u.test(raw)) return null;
    const text = raw.trim();
    if (/^请解读我的近(1|7|30)天学习画像[，,]可用(0|[1-9][0-9]{0,3})分钟[。！？.!?]?$/u.test(raw)) return null;
    let m = text.match(/^(?:请(?:你)?|麻烦(?:你)?)?((?:把|将)第[1-9][0-9]{0,7}题(?:加入明日学习计划|标记为(?:已掌握|复习中|薄弱|清除标记))|清除第[1-9][0-9]{0,7}题的?标记|[把将]每日学习目标设置为(?:[1-9]|[1-4][0-9]|50)轮|(?:完整)?同步LeetCode)[。！.!]?$/u);
    if (m && m[1] !== raw) return {draft:m[1],hint:"检查学习操作后单独发送，收到确认卡后才能执行。"};
    m = text.match(/^(?:你能|能不能|可以|请|请你|帮我|麻烦你)?(?:帮我)?(?:看一下|看看|分析一下|分析|解读|回顾一下|总结一下|检查)(?:我|我的)(?:最近|过去|近)(一天|一周|一个月|1天|7天|30天)(?:的)?(?:学习画像|学习情况|学习表现|学习进度|学得(?:如何|怎么样))(?:吗|呢)?[，,？?。！! ]*(?:(?:我)?(?:今天)?(?:能练|可用|有|能学|能花|可以练|能用|可以用)(半小时|[1-9][0-9]{0,3}分钟)(?:时间)?)?[。！？.!?]?$/u);
    if (m) {
      const days = ({"一天":1,"一周":7,"一个月":30})[m[1]] || parseInt(m[1],10);
      const mins = m[2] === "半小时" ? 30 : parseInt(m[2] || 0,10);
      if (mins > 1440) return null;
      return {draft:"请解读我的近"+days+"天学习画像，可用"+mins+"分钟",
        hint:"核对范围后再发送。需要单独开启学习画像。" + (!mins ? "0 分钟表示不限时。" : "")};
    }
    m = text.match(/^(?:请|请你|麻烦)?(?:看一下|看看|查一下|查询|查看)我的第([1-9][0-9]{0,7})题(?:的)?进度[，,。；; ]+(?:然后|再|然后再)(?:给我)?(?:出|来)(?:一)?道(?:同类|类似的?|变式|同类变式)题[。！.!]?$/u);
    if (m) return {draft:"请查询我的第"+m[1]+"题进度",hint:"分两步处理。先单独查进度，收到结果后再请教练出同类题。"};
    return null;
  }
  function guide(input, ready) {
    const box = document.getElementById("coachDraftGuide");
    function clear() { box.replaceChildren(); box.hidden = true; }
    input.addEventListener("input", clear);
    return {clear, show(raw) {
      const proposal = suggest(raw);
      if (!proposal) return false;
      clear();
      const info = document.createElement("div"), title = document.createElement("strong");
      title.textContent = "还未发送 · "+proposal.hint;
      info.append(title, document.createElement("br"), proposal.draft);
      const fill = document.createElement("button");
      fill.type = "button"; fill.className = "button"; fill.textContent = "填入草稿";
      fill.onclick = () => {
        if (input.value !== raw || !ready() || input.disabled) return clear();
        input.value = proposal.draft;
        input.dispatchEvent(new Event("input", {bubbles:true}));
        input.focus();
      };
      const edit = document.createElement("button");
      edit.type = "button"; edit.className = "button"; edit.textContent = "继续编辑";
      edit.onclick = () => {clear(); input.focus();};
      box.append(info,fill,edit); box.hidden = false;
      fill.focus({preventScroll:true});
      return true;
    }};
  }
  // Diagnostics stay on the displayed answer only. Never log text, selections or IDs.
  function observe(node, host, active, history) {
    const panel = node.querySelector(".coach-basis");
    if (!panel) return () => {};
    panel.dataset.origin = history ? "history" : "completion";
    panel.dataset.mounted = "true";
    const visible = new IntersectionObserver(entries => {
      if (!active()) return;
      if (entries.some(e => e.isIntersecting && e.intersectionRect.width > 0 && e.intersectionRect.height > 0)) {
        panel.dataset.visible = "true";
        visible.disconnect();
      }
    });
    for (const child of host.children) visible.observe(child);
    const position = () => Array.from(host.querySelectorAll(".coach-index,.teach-count"), n => n.textContent).join("|");
    function check() {
      const before = position();
      requestAnimationFrame(() => {
        if (!active() || !before || position() === before) return;
        panel.dataset.changed = "true";
      });
    }
    const events = ["click", "keydown", "input"];
    for (const event of events) host.addEventListener(event, check, true);
    return () => {
      visible.disconnect();
      for (const event of events) host.removeEventListener(event, check, true);
    };
  }
  window.ForgeCoachBasis = Object.freeze({render, failure, suggest, guide, observe});
})();
