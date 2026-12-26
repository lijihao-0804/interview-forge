// Personal evidence stays in this dialog. No browser persistence, no model call on preview.
(function () {
  "use strict";
  const by = id => document.getElementById(id);
  const url = "/api/chat/learning-profile";
  const errors = {none:"未标记", boundary:"边界条件", logic:"逻辑", implementation:"实现", complexity:"复杂度", syntax:"语法"};
  const modes = {none:"未标记", independent:"独立完成", assisted:"有辅助"};
  function el(tag, text, name) {
    const node = document.createElement(tag);
    if (name) node.className = name;
    if (text != null) node.textContent = text;
    return node;
  }
  function button(label, action) {
    const node = el("button", label, "button");
    node.type = "button";
    node.onclick = action;
    return node;
  }
  function link(item) {
    const a = el("a", "#" + item.problem_id + " " + item.title);
    if (item.url.startsWith("/books/hot100/") && new URL(item.url, location.origin).origin === location.origin) {
      a.href = item.url;
      a.target = "_blank";
      a.rel = "noopener";
    }
    return a;
  }
  function reason(item) {
    if (item.reason === "due") return item.due_date + " 到期，优先复习";
    if (item.reason === "weak") return "本期有 " + item.misses + " 次未通过";
    return item.marked ? "你标记过的薄弱题" : "选一题继续练习";
  }
  // The snapshot contains attempts and per-problem self-reports, no retest results.
  const retestStatus = "暂无独立复测证据";
  const isCount = n => Number.isSafeInteger(n) && n >= 0;
  const count = (n, unit) => isCount(n) ? n + " " + unit : "暂无数据";
  function overview(data) {
    const p = data.profile;
    by("profileDate").textContent = data.start + " 至 " + p.date + " · Hot 100";
    const cards = el("div", null, "profile-stats");
    for (const [title, value, unit, previous] of [
      ["本期全部提交",p.submits,"次",p.previous_submits],["其中通过",p.ac_submits,"次",p.previous_ac_submits],
      ["自报独立",p.independent,"题"],["自报有辅助",p.assisted,"题"]
    ]) {
      const tile = el("div");
      tile.append(el("span",title), el("strong",count(value,unit)));
      if (isCount(previous) && isCount(value)) {
        const diff = value - previous;
        tile.append(el("small","上期 " + previous + " 次 · " + (diff > 0 ? "+" : "") + diff));
      }
      cards.append(tile);
    }
    const heading = el("div",null,"profile-row");
    heading.append(el("h3","练习回顾"),el("span",retestStatus,"profile-retest"));
    by("profileOverview").replaceChildren(heading, cards,
      el("p","上期从 " + data.previous_start + " 起共 " + p.days + " 天。重复提交逐次计入。自报完成方式按题统计，每题只取本期最近一次有效标记。"));
  }
  function plan(data, draft) {
    const p = data.profile, pick = data.recommendation;
    const head = el("div", null, "profile-row");
    head.append(el("h3","建议下一题"),el("span",p.due+" 题到期","profile-chip"));
    const rec = el("div", null, "profile-row");
    rec.append(link(pick), button("起草明日计划", () => draft("把第"+pick.problem_id+"题加入明日学习计划")));
    const summary = "今日完成 " + data.today_rounds + " 轮 · " +
      (p.goal ? "目标 "+p.goal+" 轮" : "未设目标，按 3 轮预览") + (p.minutes ? " · 可用 "+p.minutes+" 分钟" : "");
    const list = el("ol",null,"profile-list");
    for (const item of data.plan) {
      const row = el("li");
      row.append(link(item), el("span",(item.preview_only ? "先读题 " : "")+item.minutes+" 分钟"), el("small",reason(item)));
      list.append(row);
    }
    by("profilePlan").replaceChildren(head,rec,el("p",reason(pick)+"。计划变更需发送指令并确认。"),
      el("h3","今日计划预览"),el("p",summary),list,
      el("p",data.plan.length ? "先排到期题，再看未通过和薄弱标记。每题估算 10–15 分钟，最多预览 6 题。" :
        "目标已完成或暂无更多候选题。下一题可留到下次练习。"));
  }
  function graph(data) {
    const topics = data.topics;
    const box = by("profileGraph"), picker = el("select");
    picker.id = "profileTopic";
    picker.setAttribute("aria-label","查看练习主题");
    for (const item of topics) picker.add(new Option(item.topic + " · " + count(item.submits,"次"), item.topic));
    const heading = el("div",null,"profile-row");
    heading.append(el("h3","主题与学习路径"),picker);
    const path = el("div",null,"profile-path"), evidence = el("div",null,"profile-topic");
    evidence.setAttribute("aria-live","polite");
    function choose(name) {
      const t = topics.find(x => x.topic === name);
      if (!t) return;
      picker.value = name;
      path.replaceChildren();
      const lane = (text, names) => {
        const group = el("div");
        group.append(el("small",text));
        for (const label of names) group.append(button(label, () => {choose(label); picker.focus();}));
        if (!names.length) group.append(el("span","—"));
        return group;
      };
      path.append(lane("建议前置",t.parents),el("span","→"),el("strong",name),el("span","→"),
        lane("下一步",topics.filter(x => x.parents.includes(name)).map(x => x.topic)));
      const submissions = t.submits === 0 ? "本期暂无提交" :
        "本期全部提交 " + count(t.submits,"次") + "，通过 " + count(t.ac_submits,"次");
      const reports = "自报独立 " + count(t.independent,"题") + "，自报有辅助 " + count(t.assisted,"题");
      const example = el("div",null,"profile-row");
      example.append(el("span",retestStatus,"profile-retest"),link(t.example));
      evidence.replaceChildren(el("strong",submissions), el("div",reports), example);
    }
    picker.onchange = () => choose(picker.value);
    choose(data.profile.topic === "none" ? data.recommendation.topic : data.profile.topic);
    box.replaceChildren(heading,path,evidence,el("p","点击路径中的主题可切换记录。自报只标记完成方式，无法判断每次提交是否独立。"));
  }
  function mistakes(data) {
    const list = el("div",null,"profile-tags");
    for (const [kind,n] of Object.entries(data.errors))
      list.append(el("span", errors[kind] + " × " + n,"profile-chip"));
    by("profileErrors").replaceChildren(el("h3","我标记的错因"),list,
      el("p",list.children.length ? "按题目和提交日统计本人选择的错因。" : "本期暂无自报错因，未通过的提交不会自动归因。"));
  }

  function create({api,state,input,memoryDialog,selectMode,recheckAccess,setError}) {
    const entry = by("profileEntry"), open = by("profileOpen"), dialog = by("profileDialog");
    const days = by("profileDays"), minutes = by("profileMinutes"), ask = by("profileAsk");
    const status = by("profileStatus"), content = by("profileContent"), choice = by("noteEvidence");
    const completion = by("noteCompletion"), category = by("noteError"), save = by("noteSave");
    let serial = 0, grant = null, current = null;
    for (const [kind,label] of Object.entries(errors)) category.add(new Option(label,kind));
    const isQuestion = text => /^请解读我的近(1|7|30)天学习画像[，,]可用(0|[1-9][0-9]{0,3})分钟[。！？.!?]?$/u.test(text);
    const call = (path, body, method="POST") => api(url+path, {
      method, headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
    });
    function clearData() {
      current = null;
      ask.disabled = content.hidden = true;
      ask.onclick = choice.onchange = by("noteForm").onsubmit = null;
      completion.value = category.value = "none";
      for (const name of ["profileDate","profileOverview","profilePlan","profileGraph","profileErrors",
        "profileRecords","noteEvidence","profileStatus"]) by(name).replaceChildren();
    }
    function reset() {
      serial++;
      grant = null;
      entry.hidden = true;
      open.disabled = false;
      if (dialog.open) dialog.close();
      minutes.value = "";
      days.value = "7";
      clearData();
      return serial;
    }
    function offer(access, stamp) {
      if (stamp !== serial || !memoryDialog.open || !access.enabled || !(access.profile || access.profile_gate)) return;
      grant = access.profile ? true : access.profile_gate;
      entry.hidden = false;
      open.textContent = access.profile ? "查看我的学习面板" : "开启学习画像";
    }
    function draft(text) {
      if (!current || !dialog.open) return;
      if (!state.current || by("coachCommands").hidden || state.pending || input.disabled || input.value.trim()) {
        status.textContent = "请先在新教练会话中结束当前请求，并处理输入框里的草稿。";
        status.scrollIntoView({block:"nearest"});
        return;
      }
      selectMode("auto");
      input.value = text;
      reset();
      input.focus();
    }
    function records(data) {
      const key = item => item.problem_id + "/" + item.date;
      const saved = new Map(data.notes.map(x => [key(x),x]));
      const proof = new Map(data.evidence.map(x => [key(x),x]));
      const list = by("profileRecords");
      choice.replaceChildren();
      for (const row of data.evidence) {
        choice.add(new Option(row.date + " · #" + row.problem_id + " · 通过 " + row.ac_submits + "/" + row.submits, key(row)));
      }
      for (const note of data.notes) {
        if (!proof.has(key(note))) choice.add(new Option(note.date+" · #"+note.problem_id+" · 已有记录",key(note)));
      }
      function load() {
        const note = saved.get(choice.value), row = proof.get(choice.value);
        completion.disabled = row ? !row.ac_submits : !note;
        category.disabled = row ? row.submits === row.ac_submits : !note;
        completion.value = completion.disabled ? "none" : note?.completion || "none";
        category.value = category.disabled ? "none" : note?.error || "none";
        save.textContent = note ? "确认纠正" : "保存记录";
      }
      choice.onchange = load;
      choice.disabled = save.disabled = !proof.size && !saved.size;
      if (choice.disabled) choice.add(new Option("本期无可标记的提交",""));
      load();
      list.append(el("h4","全部自报记录 · " + saved.size));
      for (const note of data.notes) {
        const row = el("div",null,"profile-record");
        const label = "#" + note.problem_id + " · " + note.date;
        row.append(el("span",label+" · "+modes[note.completion]+" / "+errors[note.error]));
        row.append(button("纠正", () => {choice.value = key(note);load();choice.focus();}));
        const remove = button("删除", () => {
          if (window.confirm("删除 "+label+" 的自报记录并停用用过画像的旧会话？"))
            update(data, note, true);
        });
        row.append(remove);
        list.append(row);
      }
      by("noteForm").onsubmit = event => {
        event.preventDefault();
        const row = proof.get(choice.value) || saved.get(choice.value);
        if (!row) return;
        if (completion.value === "none" && category.value === "none") {
          status.textContent = "请至少选择一项完成方式或错因。"; status.scrollIntoView({block:"nearest"});return;
        }
        update(data,{...row,completion:completion.value,error:category.value},false);
      };
    }
    function failed(stamp, err) {
      if (stamp !== serial) return;
      clearData();
      status.textContent = err.status === 400 ? "请核对提交依据、完成方式和错因，再更新预览。" :
        [403,404,409].includes(err.status) ? "授权或记录已变化，请关闭并重新打开「记忆与授权」。" :
        "暂时无法核实，未自动重试。请刷新预览核对。";
    }
    async function update(data, note, remove) {
      if (data !== current || !dialog.open) return;
      const stamp = ++serial;
      const body = {revision:data.revision,problem_id:note.problem_id,date:note.date};
      if (!remove) Object.assign(body,{completion:note.completion,error:note.error});
      clearData();
      status.textContent = "正在核对并更新记录…";
      try {
        const reply = await call("/memory",body,remove ? "DELETE" : "PUT");
        try {localStorage.setItem("forge-ai:access-change",String(Date.now()));} catch (_) {}
        if (reply.invalidated) {
          await recheckAccess(true);
          setError("记录已更新，使用过旧画像的会话已停用。");
        } else if (stamp === serial) await refresh("已保存自报记录。");
      } catch (err) {failed(stamp,err);}
    }
    async function refresh(notice="", rechecking=false) {
      if (!dialog.open) return;
      const stamp = ++serial;
      clearData();
      status.textContent = "正在核对本人的学习记录…";
      try {
        const data = await call("",{days:Number(days.value),minutes:Number(minutes.value)});
        if (stamp !== serial || !dialog.open) return;
        current = data;
        const p = data.profile;
        overview(data); plan(data,draft); graph(data); mistakes(data); records(data);
        ask.onclick = () => draft("请解读我的近"+p.days+"天学习画像，可用"+p.minutes+"分钟");
        ask.disabled = content.hidden = false;
        status.textContent = notice;
      } catch (err) {
        if (rechecking && stamp === serial) {
          reset();
          setError("学习记录或授权无法核实，请重新打开「记忆与授权」。");
        } else failed(stamp,err);
      }
    }
    open.onclick = async () => {
      if (!grant || !memoryDialog.open || open.disabled) return;
      const stamp = ++serial;
      open.disabled = true;
      try {
        if (grant !== true) await call("/enable",{profile_gate:grant});
        if (stamp !== serial || !memoryDialog.open) return;
        grant = true;
        memoryDialog.close();
        dialog.showModal();
        await refresh();
      } catch (err) {
        if (stamp === serial) by("learningState").textContent = "未确认画像授权，请重新打开此窗口。";
      } finally {if (stamp === serial) open.disabled = false;}
    };
    by("profileFilter").onsubmit = event => {event.preventDefault();refresh();};
    days.onchange = () => {if (minutes.checkValidity()) refresh();};
    minutes.oninput = () => {
      serial++;
      clearData();
      status.textContent = "点击更新预览，按可用时间重新安排。";
    };
    by("profileClose").onclick = reset;
    dialog.addEventListener("close", () => {if (!dialog.open) reset();});
    window.addEventListener("pagehide",reset);
    function containsSelection() {
      const s = window.getSelection();
      return !!s?.rangeCount && s.getRangeAt(0).intersectsNode(dialog);
    }
    return {reset,offer,isQuestion,containsSelection,revalidate:()=>refresh("",true)};
  }
  window.ForgeCoachProfile = Object.freeze({create});
})();
