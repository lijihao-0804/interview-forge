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
    let revision = 0, disposed, snapshot, locked = false;
    function tell(message) {
      note.textContent = message;
      note.hidden = !message;
    }
    function dispose() {
      ++revision;
      if (typeof disposed === "function") disposed();
      disposed = null;
      locked = false;
      snapshot = null;
      body.replaceChildren();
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
        if (valid(n)) { busy(false); page(); }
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
    const find = topic => snapshot.cards.find(card => card.topic === topic);
    function fill(text) {
      if (!ready() || !draft(text)) return tell("请先处理原草稿、提示或附件，再填入本次追问。");
      close();
      id("messageInput").focus();
    }
    function home() {
      const box = screen("动手实验与重练", null);
      box.append(el("p", "先猜结果，再改一个条件。实验在本机运行，不消耗对话额度。", "rt-sub"));
      for (const topic of ["pool","delivery","isolation"]) {
        box.append(item(...topics[topic], () => lab(topic)));
      }
      box.append(item(...topics.evidence, () => evidence("chat")),
        row(action("我的训练卡", () => cards(deck), "rt-primary")));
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
    function lab(topic) {
      screen(topics[topic][0]);
      body.replaceChildren();
      if (!window.ForgeCoachLab) { tell("实验未加载，请刷新后再试。"); return; }
      disposed = window.ForgeCoachLab.mount(body, {topic, onDraft:fill,
        onSave:() => cards(() => plan(topic, "lab"))});
    }
    function evidence(source) {
      const box = screen("项目贡献与证据");
      box.append(el("p","小组缩短了账单生成时间。你负责搭建对照环境，其他同事修改了算法。面试时，怎样描述你的贡献？"));
      const feedback = el("p", "", "rt-tip");
      feedback.hidden = true;
      for (const [label, hint] of [
        ["我把算法速度提高了一倍。","谁完成了改动，提升幅度如何测得？团队数据不能直接算作个人贡献。"],
        ["我搭建了对照环境，用同一批数据验证团队的改动。","职责和验证方法已经明确。再补充比较指标和可复查的结果会更有说服力。"],
        ["我们做了很多优化，性能明显变好。","还缺少个人负责的环节、对照条件和可量化结果。"]
      ]) box.append(action(label, () => { feedback.hidden=false; feedback.textContent=hint; }, "rt-item"));
      box.append(feedback, row(action("安排换题复测", () => cards(() => plan("evidence", source)), "rt-primary")));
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
      box.append(el("p", "日期按北京时间。练习结果只对应这道变式。", "rt-sub"));
    }
    function view(card, lastAnswer=false) {
      const topic = card.topic, box = screen(topics[topic][0], deck);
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
          cards(() => view(find(topic), true), {op:"answer",topic,choice:Number(selected.value)});
        }, "rt-primary");
        if (!card.hinted) {
          box.append(el("p", "提交前查看提示会留下提示标记。", "rt-sub"),
            row(submit, action("查看提示", () => cards(() => view(find(topic)), {op:"hint",topic}))));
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
        if (lastAnswer) box.append(row(action("完成", close, "rt-primary")));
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
    id("retrainClose").addEventListener("click", close);
    dialog.addEventListener("cancel", e => { e.preventDefault(); close(); });
    window.addEventListener("pagehide", close);
    window.addEventListener("forge:practice-review", event => {
      if (event.detail?.topic === "evidence") open(() => evidence("voice"));
    });
    return {
      close,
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
          open(() => cards(deck));
        }
        for (const btn of entrances) btn.hidden = !enabled;
        const last = id("messages").lastElementChild?.querySelector(".try-again");
        if (last) last.hidden = !enabled;
      }
    };
  }
  window.ForgeRetrain = Object.freeze({mount});
})();
