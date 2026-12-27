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

  function usableRole(role) {
    return /^[\p{L}][\p{L}\p{N} .+#-]{0,39}$/u.test(role) &&
      !/(?:项目|github|仓库|资料|简历|举例|建议|适合|关于|评价|教我|读取|参加|还是|或者|结束|停止|哪个|没有|是否|面试|练习|请问|帮我|取消|不要|算了|例如|比如|不想|不用|为何|怎么|什么|如何|流程|概念|区别|示例|号码|姓名|手机号|住址|密码|令牌|密钥|\d{7})/i.test(role);
  }
  const roleField = /^(?:应聘)?(?:岗位|职位)(?:是|为|:)?\s*(.+)$/;
  // Remove a distinct, explicit job field before repository matching. Never
  // infer a repository request from the role or look up a repository here.
  function withRole(raw) {
    const parts = raw.match(/^([^\r\n]+)[，,；;。]\s*([^，,；;。]+)[。!]?\s*$/);
    const role = parts?.[2].normalize("NFKC").trim().match(roleField)?.[1].trim();
    return role && usableRole(role) ? {request:parts[1].trim(),role} : null;
  }

  // These shortcuts prepare a local form, never an interview or a material
  // grant. Parse complete requests only. A model reply cannot call this path.
  function entry(raw) {
    if (!raw || raw.length > 160 || /[\r\n\u2028\u2029]/u.test(raw)) return null;
    const text = raw.normalize("NFKC").trim().replace(/[。!]$/, "").trim();
    if (/[“”「」"'<>《》\x60?]|不要|别|不想|不用|拒绝|取消|关闭|不需|禁止|算了|文字|文本|如何|怎么|什么|解释|介绍|示例|举例|写一|帮我写|模拟器|面试题|教程|假设|能否|能不能|可不可以|可以吗/.test(text)) return null;
    const command = text.replace(/^(?:请你?|麻烦你?)?\s*(?:帮我|给我|我想要?|我要)?\s*/, "");
    if (/^(?:打开|查看|管理|整理|进入)(?:我的)?资料空间$/.test(command)) return {kind:"library"};
    const job = withRole(command);
    if (/^(?:上传|导入|选择|打开|解析)(?:一份|我的)?(?:PDF\s*)?简历(?:\s*PDF)?$|^(?:用|根据|拿|结合|基于)(?:我的)?(?:PDF\s*)?简历(?:来|做|进行|开始)?(?:一场|一次)?(?:项目深挖|项目面试|模拟面试|面试我|追问我)$/i.test(job?.request || command)) {
      return job ? {kind:"resume",role:job.role} : {kind:"resume"};
    }
    const clauses = command.split(/[,。;]+/).map(s=>s.trim());
    if (clauses.length > 3 || clauses.some(s=>!s)) return null;
    let style = "", role = "";
    const direction = /^(?:主要|重点|只)?(?:考|练习|练|问|方向是|方向:)?\s*(八股(?:文|问答)?|基础知识|基础题|项目深挖|深挖项目|综合(?:面试)?)$/;
    for (const s of clauses.slice(1)) {
      const focus = s.match(direction);
      const post = s.match(roleField);
      if (focus && !style) style = focus[1];
      else if (post && !role) role = post[1];
      else return null;
    }
    // Keep the original role, including spaces and language names. Don't
    // guess a job from a project identifier, code or a conversational clause.
    const m = clauses[0].match(/^(?:(开始|打开|进入|启动|来|做|进行|模拟|安排)(?:一?场|一?次|一?个)?)?\s*(.*?)\s*(?:的)?(语音模拟面试|语音面试|岗位模拟面试|模拟面试|面试)$/);
    if (!m || (m[3] === "面试" && m[1] !== "模拟")) return null;
    let target = m[2].trim();
    if (target && direction.test(target) && !style) {
      style = target.match(direction)[1];
      target = "";
    }
    if (target && (role || !m[1])) return null;
    role = (target || role).trim();
    if (role && !usableRole(role)) return null;
    const mode = /项目/.test(style) ? "project" : /^(?:八股|基础)/.test(style) ? "fundamentals" : "mixed";
    return {kind:"interview", role, style:mode};
  }

  // Command grammar is intentionally narrower than general conversation. Never
  // strip negation, surrounding examples, extra instructions, or line breaks.
  function suggest(raw) {
    if (raw.length > 160 || /[\r\n\u2028\u2029]/u.test(raw)) return null;
    const text = raw.trim();
    // Produce an editable canonical command only. The existing proposal card
    // and the owner's separate confirmation are still required for writes.
    const plan = text.match(/^(?:请|麻烦你?)?(?:帮我)?(?:把|将)?第?\s*([1-9][0-9]{0,7})\s*题(?:安排在明天(?:复习|再练)?|明天(?:再练|复习)|加入明天的?(?:学习)?计划)[。！!]?$/u);
    if (plan) return {draft:"把第"+plan[1]+"题加入明日学习计划",hint:"核对题号再发送，确认后才加入计划。"};
    const goal = text.match(/^(?:请|麻烦你?)?(?:帮我)?(?:把)?(?:每日|每天)(?:的)?(?:学习)?目标(?:改成|改为|调到|设为|定为)\s*([1-9]|[1-4][0-9]|50)\s*轮[。！!]?$/u);
    if (goal) return {draft:"把每日学习目标设置为"+goal[1]+"轮",hint:"核对轮数再发送，确认后才更新目标。"};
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
  window.ForgeCoachBasis = Object.freeze({render, failure, suggest, guide, observe, entry, withRole});
})();
