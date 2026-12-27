// Local experiments never create a chat turn. Saved variants are owned and marked by the site.
(function () {
  "use strict";
  const topics = {
    pool:["线程池接纳任务","改动队列容量，看第 5 个任务入队还是交给新线程。"],
    delivery:["消息重投","改变退出时机，看业务会不会执行两次。"],
    isolation:["事务隔离","切换隔离级别，看看第二次查询读到哪个版本。"],
    evidence:["项目贡献与证据","分清个人职责、团队成果和可以核实的效果。"]
  };
  const url = "/api/chat/retrain";
  // The only hint carried across the closed voice panel is a validated enum.
  // The exercises use the same fictional case and never send another turn.
  const reviewDrills = {
    verify:["验证方法", "团队调整了账单生成流程。怎样验证账单生成时间是否缩短？", [
      ["只挑新版最快的一次。","缺少旧版对照，也无法反映波动。"],
      ["固定输入和环境，重复对比新旧版本的耗时分布。","再核对账单内容一致，避免用漏算换取更短耗时。"],
      ["新版上线后没人投诉。","还需要直接的耗时记录和可复查的比较条件。"]
    ]],
    boundary:["结论边界", "小批量测试中，账单生成时间缩短了一半。可以据此承诺高峰期也能减半吗？", [
      ["可以，代码是同一份。","并发和数据量可能改变瓶颈。"],
      ["只能说明小批量结果，还要在高峰负载下复测。","边界明确。还可以补充并发数、超时比例和尾延迟。"],
      ["不能，所以本次测试没有价值。","测试仍能说明已覆盖条件下的表现。"]
    ]],
    tradeoff:["方案取舍", "增加并发能缩短账单生成时间，但会挤占在线查询资源。你会如何决策？", [
      ["直接用最大并发。","要先看在线请求和资源能否承受。"],
      ["永远串行执行。","还要考虑账单最晚交付时间。"],
      ["比较不同并发下的交付时间和查询延迟，再设置并发上限。","同时衡量收益与代价，再定一个可观测的回退条件。"]
    ]]
  };
  const id = name => document.getElementById(name);
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function action(label, fn, cls="") {
    const btn = el("button", label, cls);
    btn.type = "button";
    btn.addEventListener("click", fn);
    return btn;
  }
  function row(...buttons) {
    const block = el("div", "", "rt-actions");
    block.append(...buttons);
    return block;
  }
  function item(label, sub, fn) {
    const btn = action("", fn, "rt-item");
    btn.append(el("span", label, "rt-title"), el("span", sub, "rt-sub"));
    return btn;
  }
  function dates(label) {
    const field = el("label", label);
    const select = el("select");
    for (let days = 1; days <= 7; days++) select.append(new Option(days === 1 ? "明天" : days + " 天后", days));
    field.append(select);
    return {field, days:() => Number(select.value)};
  }

  function mount({api, check, ready, draft}) {
    const dialog = id("retrainPanel"), body = id("retrainBody"), back = id("retrainBack");
    const title = id("retrainTitle"), note = id("retrainNote");
    let revision = 0, disposed, snapshot, locked = false, minutes = 10;
    let changes, rechecking = false;
    try { changes = new BroadcastChannel("forge-training-cards"); } catch { /* focus check still applies */ }
    function tell(message) {
      note.textContent = message;
      note.hidden = !message;
    }
    function dispose() {
      ++revision;
      if (typeof disposed === "function") disposed();
      disposed = null;
      minutes = 10;
      busy(false);
      snapshot = null;
      body.replaceChildren();
      title.textContent = "动手实验与重练";
      back.onclick = null;
      tell("");
    }
    function close() {
      dispose();
      if (dialog.open) dialog.close();
    }
    function screen(text, parent=home) {
      if (typeof disposed === "function") disposed();
      disposed = null;
      title.textContent = text;
      back.hidden = !parent;
      back.onclick = parent;
      body.replaceChildren();
      body.scrollTop = 0;
      tell("");
      const box = el("div", "", "retrain-grid");
      body.append(box);
      title.focus({preventScroll:true});
      return box;
    }
    function valid(n) { return n === revision && dialog.open && ready(); }
    function busy(value) {
      locked = value;
      body.inert = value;
      back.disabled = value;
      dialog.setAttribute("aria-busy", String(value));
    }
    async function open(page) {
      if (!ready() || dialog.open || id("voicePanel")?.open) return;
      id("coachCommands").open = false;
      const n = ++revision;
      dialog.showModal();
      screen("正在打开练习", null);
      busy(true);
      try {
        await check();
        if (valid(n)) { busy(false); page(); return valid(n); }
        else if (n === revision) close();
      } catch {
        if (n === revision) close();
      }
    }
    // Snapshot scope changes after every mutation. A stale tab must read again,
    // never repeat an answer or silently apply a change to a different account.
    async function cards(next, mutation) {
      const n = revision;
      if (locked || !valid(n)) return;
      busy(true);
      tell(mutation ? "正在记录…" : "正在核对训练卡…");
      try {
        const data = await api(url, mutation ? {
          method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({...mutation, scope:snapshot.scope})
        } : {});
        // Other tabs may discard a view. This signal cannot grant access or
        // carry card details, and is valid even if the sender closed meanwhile.
        if (mutation) changes?.postMessage("changed");
        if (!valid(n)) return;
        if (!data.scope || !Array.isArray(data.cards)) throw new Error();
        snapshot = data;
        busy(false);
        next();
      } catch (error) {
        if (!valid(n)) return;
        busy(false);
        snapshot = null;
        const box = screen("重新核对训练卡");
        box.append(el("p", error.status === 409 ? "训练卡已变化或尚未到期。" :
          "暂时无法核实训练卡状态，请重新查看。不会自动重复提交。"),
          row(action("查看训练卡", () => cards(deck))));
      }
    }
    async function verifySnapshot() {
      if (!snapshot || locked || rechecking || !dialog.open) return;
      const n = revision, stamp = snapshot;
      rechecking = true;
      try {
        const current = await api(url);
        if (n === revision && snapshot === stamp && !locked && current.scope !== stamp.scope) close();
      } catch {
        if (n === revision && snapshot === stamp && !locked) close();
      } finally { rechecking = false; }
    }
    const find = topic => snapshot.cards.find(card => card.topic === topic);
    function fill(text) {
      if (!ready() || !draft(text)) return tell("请先处理原草稿、提示或附件，再填入本次追问。");
      close();
      id("messageInput").focus();
    }
    function home() {
      snapshot = null;
      const box = screen("动手实验与重练", null);
      box.append(el("p", "先猜结果，再改一个条件。实验在本机运行，不消耗对话额度。", "rt-sub"));
      for (const topic of ["pool","delivery","isolation"]) {
        box.append(item(...topics[topic], () => lab(topic)));
      }
      box.append(item(...topics.evidence, () => evidence("chat")),
        item("能力画像与路线", "按训练卡的实际作答和可用时间选下一步。仅在本机计算。", itinerary),
        row(action("我的训练卡", () => cards(deck), "rt-primary")));
    }
    function itinerary() { return cards(roadmap); }
    function roadmap() {
      const box = screen("能力画像与路线");
      if (!window.ForgeCoachRoadmap) {
        tell("路线未加载，请刷新后再试。");
        return;
      }
      const head = el("div", "", "rt-time");
      const picker = el("div", "", "rt-budget");
      picker.role = "group";
      picker.setAttribute("aria-label", "本次可用时间");
      head.append(el("h3", "这次练多久？"), picker);
      const path = el("div", "", "rt-path");
      path.setAttribute("aria-live", "polite");
      const stats = el("section", "", "rt-stats");
      box.append(head, path, stats);
      // A route holds no question or answer. Re-read on navigation in case
      // another tab answered, rescheduled or removed the card.
      function withCurrentCards(go) {
        const stamp = snapshot.scope;
        cards(() => {
          if (snapshot.scope !== stamp) {
            roadmap();
            tell("训练卡有变化，已更新路线，请重新选择。");
          } else go();
        });
      }
      function follow(topic, mode) {
        if (mode === "answer") view(find(topic), false, itinerary);
        else if (topic === "evidence") evidence("chat", itinerary);
        else lab(topic, itinerary);
      }
      function showRoute() {
        const plan = window.ForgeCoachRoadmap.build(snapshot.cards, minutes);
        for (const btn of picker.children) btn.setAttribute("aria-pressed", String(+btn.value === minutes));
        path.replaceChildren();
        for (const [i, step] of plan.steps.entries()) {
          const label = (i+1) + ". " + topics[step.topic][0] + (step.mode === "answer" ? " · 去作答" : " · 去练习");
          const start = item(label, step.reason, () => withCurrentCards(() => follow(step.topic, step.mode)));
          start.dataset.step = step.topic;
          path.append(start);
        }
        if (plan.steps.length) path.append(el("p", "约 " + plan.totalMinutes +
          " 分钟。到期先答，等待复测时换个主题。", "rt-sub"));
        else path.append(el("p","今天没有待答题，等下一张卡到期再练。", "rt-tip"));
        return plan.topics;
      }
      for (const value of [5, 10, 15]) {
        const btn = action(value + " 分钟", () => { minutes = value; showRoute(); });
        btn.value = value;
        picker.append(btn);
      }
      const summary = showRoute();
      const totals = el("div", "", "rt-numbers");
      const sum = key => summary.reduce((n, t) => n + t[key], 0);
      const weekly = summary.filter(t => t.gapDays >= 7 && t.delayed);
      const score = (hits, count) => count ? hits + " / " + count : "待验证";
      for (const [label, value] of [
        ["未看提示答对", score(sum("correct"), sum("unaided"))],
        ["看提示后作答", sum("assisted") + " 次"],
        ["间隔 ≥ 7 天", score(weekly.filter(t => t.delayedCorrect).length, weekly.length)]
      ]) {
        const stat = el("div");
        stat.append(el("span", label), el("strong", value));
        totals.append(stat);
      }
      stats.append(el("h3", "四个主题的作答依据"), totals,
        el("p", "比例只计未看站内提示的作答，按答对次数 / 作答次数显示。间隔按两次作答的北京日期计算。", "rt-sub"));
      const focus = {pool:"任务接纳边界", delivery:"故障与重复执行", isolation:"并发读的可见性", evidence:"职责与验证方法"};
      for (const entry of summary) {
        const card = find(entry.topic);
        const evidence = el("div", "", "rt-fact");
        evidence.dataset.topic = entry.topic;
        const line = el("div", "", "rt-fact-head");
        line.append(el("strong", topics[entry.topic][0]),el("span", entry.status));
        evidence.append(line,el("p", focus[entry.topic] + (card?.due && !card.ready ? " · 下次 " + card.due : ""), "rt-sub"));
        if (entry.attempted) {
          const results = card.results.map(r => (r.day === 1 ? "首次" : "换题") +
            (r.hinted ? "看过提示" : "未看提示") + (r.correct ? "答对" : "答错"));
          if (entry.gapDays !== null) results.push("间隔 " + entry.gapDays + " 天");
          evidence.append(el("p", results.join(" · "), "rt-result"));
        }
        stats.append(evidence);
      }
      const complete = summary.filter(t => find(t.topic)?.done).map(t => t.topic);
      if (complete.length >= 2) box.append(item("跨主题自检", "从已完成的主题中选两项，用同一套标准检验推理。自检不计分。",
        () => withCurrentCards(() => transfer(complete))));
      box.append(el("p", "仅统计已保存训练卡每道题的第一次选择。无法识别站外帮助，不推断掌握程度，不向教练发送。", "rt-sub"),
        row(action("管理训练卡", () => cards(deck))));
    }
    function transfer(complete) {
      const prompts = {
        pool:["导出请求已进入线程池队列。能断定文件已经开始生成吗？",
          "入队只说明任务已被接纳。让工作线程保持忙碌，比较入队时间与任务开始日志。"],
        delivery:["同一订单出现两条消费日志。能断定实际扣了两次库存吗？",
          "两次消费不一定有两次扣减。用同一业务号重投，核对实际提交的库存流水。"],
        isolation:["同一事务第二次查到的价格没变。能断定没有别的事务提交调价吗？",
          "旧快照可能仍然可见。在 PostgreSQL 可重复读下，先读一次，再让另一事务调价并提交，比较原事务与新事务的查询结果。"],
        evidence:["上线当周订单处理变快了。能认定是你写的批处理带来的吗？",
          "同期变化不能单独证明因果。固定数据和资源，对比开启与关闭批处理的结果，并说明自己负责的环节。"]
      };
      const box = screen("跨主题自检", itinerary);
      box.append(el("p", "分别口述你的判断、决定结论的条件，以及能验证它的证据。答完两题再对照。"),
        el("p","只在本机自检，不开麦、不保存、不计入训练卡。","rt-sub"));
      const choices = complete.slice(0, 2);
      const form = el("div", "", "retrain-grid");
      const reveal = action("查看两题的核对要点", () => {
        for (const [i, part] of Array.from(form.children).entries()) {
          part.append(el("p", prompts[choices[i]][1], "rt-tip"));
        }
        reveal.hidden = true;
        form.querySelector("select").focus();
      }, "rt-primary");
      function questions() {
        reveal.hidden = false;
        form.replaceChildren();
        choices.forEach((topic, i) => {
          const part = el("div", "", "retrain-grid"), menu = el("select");
          const label = el("label", "情境 " + (i + 1));
          for (const key of complete) menu.append(new Option(topics[key][0], key));
          menu.value = topic;
          menu.onchange = () => {
            if (choices[1-i] === menu.value) choices[1-i] = topic;
            choices[i] = menu.value;
            questions();
            form.children[i].querySelector("select").focus();
          };
          label.append(menu);
          part.append(label, el("p", prompts[topic][0]));
          form.append(part);
        });
      }
      questions();
      box.append(form, row(reveal));
    }
    function retry() {
      const box = screen("练一次同类问题");
      const label = el("label", "换你再答一次");
      const answer = el("textarea");
      answer.placeholder = "写下你的新判断、依据或需要纠正的地方…";
      answer.maxLength = 4000;
      answer.autocomplete = "off";
      label.append(answer);
      box.append(label, el("p", "先填入当前对话的草稿，确认发送后才交给教练。请勿填写敏感内容。", "rt-sub"),
        row(action("请教练看重答", () => {
          if (!answer.value.trim()) { tell("请先写下你的重答。"); answer.focus(); return; }
          fill("我想重答上一题。请以这次作答为准，只追问一处尚缺的依据，不要直接给出标准答案。\n我的重答：" + answer.value.trim());
        }, "rt-primary"),
        action("换个情境", () => fill("请针对上一题的关键条件，换一个场景出一道同难度的题。先只给题目，等我回答再给反馈。"))),
        item("做一次实验或安排复测", "自选训练点，保存时不会复制本段对话。", home));
    }
    function lab(topic, parent=home) {
      screen(topics[topic][0], parent);
      body.replaceChildren();
      if (!window.ForgeCoachLab) { tell("实验未加载，请刷新后再试。"); return; }
      disposed = window.ForgeCoachLab.mount(body, {topic, onDraft:fill,
        onSave:() => cards(() => plan(topic, "lab"))});
    }
    function evidence(source, parent=home, skill=null) {
      const drill = source === "voice" && Object.hasOwn(reviewDrills,skill) ? reviewDrills[skill] : null;
      const box = screen(drill ? drill[0] : "项目贡献与证据", parent);
      box.append(el("p",drill ? drill[1] : "小组缩短了账单生成时间。你负责搭建对照环境，其他同事修改了算法。面试时，怎样描述你的贡献？"));
      const feedback = el("p", "", "rt-tip");
      feedback.setAttribute("role","status");
      feedback.hidden = true;
      for (const [label, hint] of drill ? drill[2] : [
        ["我把算法速度提高了一倍。","谁完成了改动，提升幅度如何测得？团队数据不能直接算作个人贡献。"],
        ["我搭建了对照环境，用同一批数据验证团队的改动。","职责和验证方法已经明确。再补充比较指标和可复查的结果会更有说服力。"],
        ["我们做了很多优化，性能明显变好。","还缺少个人负责的环节、对照条件和可量化结果。"]
      ]) box.append(action(label, () => { feedback.hidden=false; feedback.textContent=hint; }, "rt-item"));
      box.append(feedback, row(action(drill ? "安排项目证据复测" : "安排换题复测",
        () => cards(() => plan("evidence", source)), "rt-primary")));
    }
    function plan(topic, source) {
      const card = find(topic);
      if (card) { view(card); tell("已保存这个训练点，未覆盖之前的记录。"); return; }
      const box = screen("安排换题复测");
      const date = dates("首次练习时间（北京时间）");
      box.append(el("h3", topics[topic][0]), el("p", topics[topic][1]),
        date.field, el("p", "默认明天和第七天换题。每次只记录首次选择，查看提示会标记为辅助完成。", "rt-sub"),
        el("p", "确认后，本站保存训练点、来源类别、日期、选择与提示及对错记录。不会存入原对话、面试材料或录音。可在「我的训练卡」改期或移除。", "rt-tip"),
        row(action("确认保存", () => cards(deck, {op:"save", topic, consent:true, source, days:date.days()}), "rt-primary"),
          action("暂不保存", close)));
    }
    function deck() {
      const box = screen("我的训练卡");
      if (!snapshot.cards.length) {
        box.append(el("p", "还没有训练卡。做一次实验，或先练习说明你的项目贡献。"),row(action("选择训练点", home)));
        return;
      }
      for (const card of snapshot.cards) {
        const next = card.done ? "两次练习均已完成" : (card.ready ? "现在作答" : card.due) +
          (card.day === 1 ? " · 首次换题" : " · 再次换题");
        box.append(item(topics[card.topic][0], next, () => view(card)));
      }
      box.append(el("p", "日期按北京时间。练习结果只对应这道变式。", "rt-sub"),
        row(action("能力画像与路线", itinerary)));
    }
    function view(card, lastAnswer=false, parent=deck) {
      const topic = card.topic, box = screen(topics[topic][0], parent);
      if (card.ready) {
        box.append(el("p", card.day === 1 ? "首次换题" : "再次换题", "rt-sub"), el("h3", card.question));
        for (const [i, option] of card.options.entries()) {
          const label = el("label", "", "rt-choice"), radio = el("input");
          radio.type = "radio";
          radio.name = "retrainChoice";
          radio.value = i;
          label.append(radio, el("span", option));
          box.append(label);
        }
        const submit = action("提交首次选择", () => {
          const selected = box.querySelector("input:checked");
          if (!selected) return tell("请先选一个答案。");
          cards(() => view(find(topic), true, parent), {op:"answer",topic,choice:Number(selected.value)});
        }, "rt-primary");
        if (!card.hinted) {
          box.append(el("p", "提交前查看提示会留下提示标记。", "rt-sub"),
            row(submit, action("查看提示", () => cards(() => view(find(topic), false, parent), {op:"hint",topic}))));
        } else {
          box.append(el("p", card.hint, "rt-tip"), row(submit));
        }
      } else {
        for (const result of [...card.results].reverse()) {
        box.append(el("h3", (result.day === 1 ? "首次换题" : "再次换题") + " · " +
            (result.correct ? "答对" : "答错") + " · " + (result.hinted ? "看过提示" : "未看站内提示")),
            el("p", result.explanation), el("p", result.date + " · 首次选择第 " + (result.choice + 1) + " 项", "rt-sub"));
        }
        if (!card.done) {
          box.append(el("p", "下次练习在 " + card.due + "，到时再看新题。", "rt-tip"));
        }
        if (lastAnswer) {
          if (!card.done) box.append(row(action("改为 7 天后复测", () =>
            cards(deck, {op:"reschedule",topic,days:7}))));
          box.append(row(action("完成", close, "rt-primary"),action("能力画像与路线", itinerary)));
        }
      }
      const controls = row();
      if (!card.done) controls.append(action("改期", () => {
        const form = screen("修改练习时间", () => view(card));
        const date = dates("希望安排在");
        form.append(el("h3", topics[topic][0]), date.field, el("p", "第二次练习最早在保存七天后，且至少与上次相隔一天。改期不会清除提示记录。","rt-sub"),
          row(action("确认改期", () => cards(deck,{op:"reschedule",topic,days:date.days()}), "rt-primary")));
      }));
      controls.append(action("移除", () => {
        const confirm = screen("移除训练卡", () => view(card));
        confirm.append(el("p","移除「" + topics[topic][0] + "」会删除这张卡及两次练习记录。"),
          row(action("保留", () => view(card)), action("确认移除", () => cards(deck, {op:"drop",topic}), "rt-delete")));
      }, "rt-delete"));
      box.append(controls);
    }

    const entrances = [id("practiceOpen"),id("practiceMenu")];
    let openDeck = location.hash === "#retrain";
    for (const btn of entrances) btn.addEventListener("click", () => open(home));
    id("profileRoadmap")?.addEventListener("click", () => {
      if (!ready() || !id("profileDialog").open || id("profileContent").hidden) return;
      id("profileClose").click();
      open(itinerary);
    });
    id("retrainClose").addEventListener("click", close);
    dialog.addEventListener("cancel", e => { e.preventDefault(); close(); });
    dialog.addEventListener("close", () => { if (!dialog.open && body.firstChild) dispose(); });
    if (changes) changes.onmessage = () => { if (snapshot || locked) close(); };
    document.addEventListener("visibilitychange", () => {
      if (document.hidden && (snapshot || locked)) close();
    });
    window.addEventListener("focus", verifySnapshot);
    window.addEventListener("pagehide", close);
    window.addEventListener("forge:practice-review", event => {
      if (event.detail?.topic !== "evidence") return;
      const skill = event.detail.skill;
      open(() => evidence("voice", home, typeof skill === "string" ? skill : null));
    });
    return {
      close,
      preview(review) {
        if (!ready() || dialog.open || id("voicePanel")?.open) return false;
        return open(review ? retry : home);
      },
      projectEvidence() { open(() => evidence("chat")); },
      addEntry(host) {
        if (!host.querySelector(".try-again")) {
          const btn = action("重答 · 换题", () => open(retry), "button try-again");
          btn.setAttribute("aria-haspopup","dialog");
          btn.hidden = !ready();
          host.append(btn);
        }
      },
      sync(enabled) {
        if (!enabled && dialog.open) close();
        if (enabled && openDeck) {
          openDeck = false;
          if (location.hash === "#retrain") history.replaceState(history.state, "", location.pathname + location.search);
          open(() => cards(deck));
        }
        for (const btn of entrances) btn.hidden = !enabled;
        if (id("profilePractice")) id("profilePractice").hidden = !enabled;
        const last = id("messages").lastElementChild?.querySelector(".try-again");
        if (last) last.hidden = !enabled;
      }
    };
  }
  window.ForgeRetrain = Object.freeze({mount});
})();
