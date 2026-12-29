// Finite, local experiments. Only the host can open a draft or schedule practice.
(function () {
  "use strict";

  function pool(capacity) {
    const core = 2, max = 4;
    const intro = "Java 线程池（ThreadPoolExecutor）初始为空，核心线程数 " + core + "，最多 " + max +
      " 个线程。连续提交 5 个任务，期间没有任务完成，线程都能成功创建。";
    const workers = [], queue = [], frames = [];
    // An empty, running ThreadPoolExecutor. Worker creation always succeeds.
    // With these two queue sizes the five submissions cannot reach rejection.
    for (let task = 1; task <= 5; task++) {
      const belowCore = workers.length < core;
      const enqueue = !belowCore && queue.length < capacity;
      (enqueue ? queue : workers).push(task);
      const why = belowCore ? "提交前的线程数还不到 " + core + "，新建线程接手。"
        : enqueue ? "提交时已有 " + core + " 个核心线程，队列还有空位，任务排到队尾。"
        : "队列已满，线程数还不到上限 " + max + "，新线程直接接手这次提交的任务。";
      frames.push({
        title: "任务 " + task + (enqueue ? " 进入队列" : " 交给新线程"),
        why, enqueue, task, workers: workers.slice(), queue: queue.slice(),
        summary: "线程接手任务 " + workers.join("、") + "，" +
          (queue.length ? "排队等待的任务为 " + queue.join("、") : "队列为空") + "。"
      });
    }
    return {
      question: "第 5 个任务会去哪？",
      intro, parameters: intro + "队列容量 " + capacity + "。",
      choices: [["queue", "进入队列"], ["thread", "新建线程接手"]],
      frames, max, capacity,
      answer: frames.at(-1).enqueue ? "queue" : "thread",
      conclusion: "达到核心线程数后先尝试入队。只有队列放不下，才会在上限内增加线程。",
      limit: "这里只看任务接纳。判断吞吐量和延迟，还需要任务耗时、到达节奏和可用资源。",
      prompt: "仅看这一步，应该核对哪条接纳条件？请只给线索，不揭示后续结果。",
      followUp: "要判断扩大队列能否提高吞吐量，还需要收集哪些证据？"
    };
  }

  const exits = [["before", "提交前"], ["between", "提交后、确认前"], ["after", "确认后"]];
  function delivery(exit, dedup) {
    const frames = [];
    let attempts = 1, writes = 0, recorded = false, acknowledged = false;
    function capture(event, title, why) {
      const facts = [
        ["投递", attempts + " 次"], ["业务写入", writes + " 次"],
        ["消息确认", acknowledged ? "已确认" : "未确认"],
        ["幂等记录", !dedup ? "未启用" : recorded ? "已写入" : "暂无"]
      ];
      frames.push({event, title, why, facts, summary: facts.map(pair => pair.join(" ")).join("，") + "。"});
    }
    function commit() {
      if (recorded) {
        capture("跳过", "跳过业务写入", "同一业务编号的记录已经提交，这次不再重复写入。");
        return;
      }
      writes++;
      recorded = dedup;
      capture("提交", "本地事务提交", dedup ? "业务变更和唯一业务编号的幂等记录一起生效。"
        : "本次业务变更已生效，没有写入幂等记录。");
    }
    function confirm() {
      acknowledged = true;
      capture("确认", "消息确认生效", "消息服务已收到并记下消费者的确认。");
    }
    capture("投递", "首次投递", "消费者收到消息，开始本地事务。此时还没有提交。");
    if (exit !== "before") commit();
    if (exit === "after") confirm();
    capture("退出", "消费者退出", exit === "before" ? "未提交的事务回滚，本地写入没有生效。"
      : acknowledged ? "本地事务已经提交，消息确认也已生效。" : "本地事务已提交，消息服务还没收到确认。");
    // Follow one specified retry path, not a general promise about a broker.
    if (acknowledged) {
      capture("重启", "消费者重启", "这次确认已经生效，本例中消息服务没有再投递。");
    } else {
      attempts++;
      capture("重投", "重启后再次投递", "消息未确认。本例中消息服务重投了同一业务编号的消息。");
      commit();
      confirm();
    }
    const when = exits.find(([value]) => value === exit)[1];
    const intro = "消息至少投递一次。先提交本地事务，再向消息服务确认。本例中，重启后只将未确认的消息重投一次，之后不再故障。" +
      (dedup ? "唯一业务编号的幂等记录与业务写入在同一事务内提交。" : "");
    return {
      question: "处理完后，投递和写入各几次？",
      intro, parameters: intro + "消费者在" + when + "退出。" + (dedup ? "" : "不做幂等去重。"),
      choices: [["1-1", "投递 1 次，写入 1 次"], ["2-1", "投递 2 次，写入 1 次"], ["2-2", "投递 2 次，写入 2 次"]],
      frames, answer: attempts + "-" + writes,
      conclusion: exit === "after" ? "这次没有重投，无法据此判断重复投递时能否防止重复写入。"
        : exit === "before" ? "第一次提交前就退出了，只有重投后的业务写入生效。"
        : dedup ? "第一次提交留下了幂等记录。重投时命中同一业务编号，业务只生效一次。"
        : "第一次提交的结果仍然有效。重投时没有去重，第二次提交又写入了一次。",
      limit: "本地事务只保护库内变更。发短信等外部操作仍需下游支持幂等。",
      prompt: "只看这一步，哪些状态在消费者退出后还能保留？请只给线索，不揭示后续结果。",
      followUp: "如果幂等记录和业务写入分两次提交，中途退出可能留下什么问题？"
    };
  }

  // PostgreSQL ordinary snapshot SELECTs only. No locks or writes by reader A.
  function visibility(isolation) {
    const fixed = isolation === "repeatable";
    const level = fixed ? "可重复读" : "读已提交";
    const intro = "PostgreSQL 中库存初值为 8。A 在同一事务里用普通 SELECT 读两次。其间只有 B 把库存改为 5 并提交。";
    const frames = [];
    function step(event, title, committed, other, seen, why) {
      const facts = [["已提交", committed], ["B 事务", other], ["A 上次读值", seen], ["A 隔离级别", level]];
      frames.push({event, title, facts, why, summary:facts.map(([k,v]) => k + " " + v).join("，") + "。"});
    }
    step("首读", "A 首次查询", 8, "未开始", 8, "A 开启事务并读到了当时已提交的库存。");
    step("修改", "B 写入 5，尚未提交", 8, "写入 5", 8, "此时 B 的改动还没有提交，A 没有执行新的查询。");
    step("提交", "B 提交修改", 5, "已提交", 8, "数据库中最新的已提交值现在是 5。A 仍处在原事务中。");
    step("再读", "A 再次查询", 5, "已提交", fixed ? 8 : 5, fixed ?
      "A 沿用第一次查询取得的事务快照，所以仍看到 8。" : "A 为新语句取得新快照，所以读到 B 已提交的 5。");
    return {intro, frames, parameters:intro + "A 使用" + level + "。",
      question:"A 第二次查询读到几件库存？", choices:[["old","8 件"],["new","5 件"]],
      answer:fixed ? "old" : "new", conclusion:"对比两种隔离级别，关键在于第二条语句是否沿用原快照。",
      limit:"只推演普通快照查询。加锁查询或 A 自己改过数据需要另行分析。",
      prompt:"请只提示我该核对哪个快照时点？不要先透露后续结果。",
      followUp:"如果把 B 的提交移到 A 第一次查询之前，判断会怎么变？"};
  }

  function node(tag, className, text) {
    const el = document.createElement(tag);
    el.className = className;
    if (text !== undefined) el.textContent = text;
    return el;
  }

  function board(round, frame) {
    const view = node("div", "lab-board");
    view.setAttribute("aria-hidden", "true"); // The live region reads the same snapshot in prose.
    if (frame.facts) {
      view.className += " lab-facts";
      for (const [name, value] of frame.facts) {
        const item = node("div", "lab-fact");
        item.append(node("span", "", name), node("strong", "", value));
        view.append(item);
      }
    } else {
      function lane(label, tasks, size) {
        const row = node("div", "lab-lane");
        row.append(node("span", "", label + " " + tasks.length + "/" + size));
        for (let i = 0; i < size; i++) {
          const task = tasks[i];
          const cell = node("span", "lab-slot", task ? "#" + task : "空");
          if (task) cell.className += task === frame.task ? " lab-new" : " lab-filled";
          row.append(cell);
        }
        view.append(row);
      }
      lane("线程", frame.workers, round.max);
      lane("队列", frame.queue, round.capacity);
    }
    return view;
  }

  function mount(host, {topic, onDraft, onSave, onClose}) {
    if (!["pool","delivery","isolation"].includes(topic)) throw new TypeError("未知的练习主题");
    const isPool = topic === "pool";
    const settings = {capacity: 2, exit: "between", dedup: false, isolation:"committed"};
    let round, index, prediction;
    const root = node("section", "coach-lab");
    root.dataset.topic = topic;
    root.setAttribute("aria-label", isPool ? "线程池接纳实验" : "消息投递实验");
    root.tabIndex = 0;
    function action(key, label, run, value) {
      const button = node("button", "lab-action", label);
      button.type = "button";
      button.dataset.lab = key;
      if (value !== undefined) button.dataset.value = String(value);
      button.onclick = () => {
        if (root.parentNode === host && root.contains(button) && !button.disabled) run();
      };
      return button;
    }
    const heading = node("div", "lab-heading");
    const title = node("h3", "lab-title");
    heading.append(title);
    if (onClose) heading.append(action("close", "结束", onClose));
    const intro = node("p", "lab-intro");
    const options = node("div", "lab-options");
    const work = node("div", "lab-work");
    root.append(heading, intro, options, work);
    host.replaceChildren(root);

    const syncOptions = [];
    function param(key, label, values) {
      const group = node("div", "lab-param");
      group.setAttribute("role", "group");
      group.setAttribute("aria-label", label);
      group.append(node("span", "lab-label", label));
      for (const [value, text] of values) {
        const button = action(key, text, () => {
          if (settings[key] === value) return;
          settings[key] = value;
          reset(false);
        }, value);
        syncOptions.push(() => button.setAttribute("aria-pressed", String(settings[key] === value)));
        group.append(button);
      }
      options.append(group);
    }
    if (isPool) param("capacity", "队列容量", [[2, "2"], [3, "3"]]);
    else if (topic === "isolation") param("isolation", "隔离级别", [["committed","读已提交"], ["repeatable","可重复读"]]);
    else {
      param("exit", "退出时机", exits);
      param("dedup", "按业务编号", [[false, "不去重"], [true, "同事务去重"]]);
    }

    function reset(focus) {
      prediction = null;
      index = -1;
      round = isPool ? pool(settings.capacity) : topic === "isolation" ? visibility(settings.isolation) :
        delivery(settings.exit, settings.dedup);
      title.textContent = round.question;
      intro.textContent = round.intro;
      root.dataset.phase = "predict";
      root.dataset.step = "0";
      for (const sync of syncOptions) sync();
      status.replaceChildren();
      actions.replaceChildren();
      const prompt = node("div", "lab-prompt");
      prompt.append(node("strong", "", "先猜一次"), action("skip", "跳过预测", () => begin(null)));
      const guesses = node("div", "lab-guesses");
      for (const [value, label] of round.choices) {
        guesses.append(action("predict", label, () => begin(value), value));
      }
      work.replaceChildren(prompt, guesses);
      if (focus) guesses.firstElementChild.focus();
    }

    const prev = action("prev", "上一步", () => show(index - 1));
    const next = action("next", "下一步", () => show(index + 1));
    prev.setAttribute("aria-keyshortcuts", "ArrowLeft");
    next.setAttribute("aria-keyshortcuts", "ArrowRight");
    const counter = node("span", "lab-counter");
    const nav = node("div", "lab-nav");
    nav.append(prev, counter, next, action("reset", "重置", () => reset(true)));
    const status = node("div", "lab-status");
    status.dataset.lab = "state";
    status.setAttribute("role", "status");
    status.setAttribute("aria-atomic", "true");
    const actions = node("div", "lab-actions");
    function begin(value) {
      prediction = value;
      work.replaceChildren(nav, status, actions);
      show(0);
    }
    function again() {
      if (isPool) settings.capacity = settings.capacity === 2 ? 3 : 2;
      else if (topic === "isolation") settings.isolation = settings.isolation === "committed" ? "repeatable" : "committed";
      else if (settings.exit === "between") settings.dedup = !settings.dedup;
      else settings.exit = "between";
      reset(true);
    }
    function show(step) {
      if (step < 0 || step >= round.frames.length || index === step) return;
      const movingFromAction = actions.contains(document.activeElement);
      index = step;
      const frame = round.frames[index];
      const last = index === round.frames.length - 1;
      root.dataset.phase = last ? "result" : "run";
      root.dataset.step = String(step + 1);
      counter.textContent = (step + 1) + " / " + round.frames.length;
      prev.disabled = step === 0;
      next.disabled = last;
      const caption = node("strong", "lab-caption", frame.title);
      const spoken = node("span", "lab-spoken", "第 " + (step + 1) + " 步。" + frame.summary);
      status.replaceChildren(caption, spoken);
      if (!isPool) {
        const timeline = node("ol", "lab-timeline");
        timeline.dataset.lab = "timeline";
        timeline.setAttribute("aria-label", "已发生的事件");
        for (const item of round.frames.slice(0, step + 1)) {
          const mark = node("li", "", item.event);
          if (item === frame) mark.setAttribute("aria-current", "step");
          timeline.append(mark);
        }
        status.append(timeline);
      }
      status.append(board(round, frame), node("p", "lab-why", frame.why));
      actions.replaceChildren();
      if (last) {
        const outcome = node("div", "lab-outcome");
        outcome.dataset.lab = "result";
        const match = prediction === null ? "skipped" : prediction === round.answer ? "right" : "wrong";
        outcome.dataset.match = match;
        const result = round.choices.find(([value]) => value === round.answer)[1];
        const prefix = {skipped: "本次结果", right: "和预测一致", wrong: "和预测不同"}[match];
        outcome.append(node("strong", "", prefix + " · " + result));
        if (match === "wrong") {
          const guess = round.choices.find(([value]) => value === prediction)[1];
          outcome.append(node("p", "", "你选了「" + guess + "」。"));
        }
        outcome.append(node("p", "", round.conclusion), node("p", "lab-limit", round.limit));
        if (onSave) {
          outcome.append(node("p", "lab-limit", "演示已完成（" + round.frames.length + "/" + round.frames.length + "）。点击下方「排进明天」即可计入学习路线并安排换题自测。"));
        }
        status.append(outcome);
        actions.append(action("again", "换个条件重答", again));
        if (onSave) actions.append(action("save", "排进明天", () => onSave(topic)));
      }
      if (onDraft) {
        const draft = action("draft", "追问写入草稿", () => {
          onDraft(round.parameters + "第 " + (step + 1) + " 步，" + frame.title + "。" +
            frame.summary + (last ? round.followUp : round.prompt));
        });
        draft.title = "只填入当前条件、这一步的状态和一个问题，可编辑后再发送";
        actions.append(draft);
      }
      // Replacing a focused action must not send the next arrow key outside the lab.
      if (last) prev.focus();
      else if (step === 0 || movingFromAction) next.focus();
    }
    root.onkeydown = event => {
      if (root.parentNode !== host || index < 0 || event.defaultPrevented || event.isComposing ||
          event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      const target = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: round.frames.length - 1};
      if (!Object.hasOwn(target, event.key)) return;
      event.preventDefault();
      event.stopPropagation();
      show(target[event.key]);
    };
    reset(false);
    return function cleanup() {
      root.onkeydown = null;
      root.remove();
    };
  }
  window.ForgeCoachLab = Object.freeze({mount});
})();
