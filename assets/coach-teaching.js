// A teaching view is a reference to a public, local example. Never parse the transcript.
(function () {
  "use strict";
  const ids = Object.freeze({
    lru_cache: 146, binary_search: 704, sliding_window: 3, array: 283, linked_list: 206,
    tree: 94, graph: 207, dp: 70, stack_queue: 20, code_trace: 1
  });
  const registry = window.ForgeTeachingExamples || {};
  const available = Object.keys(ids).filter(kind => typeof registry[kind]?.build === "function");
  const choices = {
    policy: ["LRU", "LFU"], cycle: ["否", "是"],
    list: ["反转", "合并有序链表", "快慢指针判环"],
    recursive: ["显式栈", "递归"],
    walk: ["拓扑排序", "广度优先 BFS", "深度优先 DFS"],
    mode: ["栈", "队列", "错配", "单调栈"]
  };
  // Subexamples are local choices only. They do not create new public views.
  function presentation(kind, settings) {
    if (settings.list === 1) return ["扩展 #21 合并两个有序链表", "甲表只有 1，乙表是 2 → 3。怎样把它们连成一条有序链表？"];
    if (settings.list === 2) return ["扩展 #141 环形链表", "节点 3 指回节点 2。快慢指针会在哪个节点相遇？"];
    if (settings.mode === 4) return ["扩展 #739 每日温度", "要等几天才能升温？用单调栈记录仍在等待的日期。"];
    if (settings.walk) return ["#207 课程表 · 遍历对照", "在同一张无环图上，遍历顺序一定满足先修关系吗？"];
    if (settings.recursive) return ["#94 中序遍历 · 递归", "左子树处理完后，调用栈怎样带我们回到父节点？"];
    return ["#" + ids[kind] + "  " + registry[kind].title, registry[kind].intro];
  }

  function spec(kind) {
    if (typeof kind !== "string" || !available.includes(kind)) return null;
    return {v: 1, kind, example_id: kind + "-v1", problem_id: ids[kind]};
  }
  function exactly(obj, keys) {
    return obj && typeof obj === "object" && !Array.isArray(obj) &&
      Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k));
  }
  function accepts(view) {
    const expected = spec(view?.kind);
    return !!expected && exactly(view, Object.keys(expected)) &&
      Object.keys(expected).every(k => view[k] === expected[k]);
  }

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }
  function button(label, onClick, cls = "") {
    const b = el("button", "button " + cls, label);
    b.type = "button";
    b.addEventListener("click", onClick);
    return b;
  }
  function select(label, entries, initial, onChange) {
    const menu = el("select");
    menu.setAttribute("aria-label", label);
    for (const [value, name] of entries) menu.add(new Option(name, value));
    menu.value = initial;
    menu.onchange = () => onChange(menu.value);
    return menu;
  }

  // Fixed coordinates keep node identities stable when edges disappear or reverse.
  const layouts = {
    linked_list: [[40, 46], [160, 46], [280, 46]],
    tree: [[160, 24], [66, 84], [254, 84], [119, 144], [201, 144]],
    graph: [[29, 79], [115, 23], [115, 138], [207, 79], [292, 79]]
  };
  function svg(tag, attrs, text) {
    const shape = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) shape.setAttribute(key, value);
    if (text != null) shape.textContent = text;
    return shape;
  }
  // Use the same arrow geometry for fixed examples and weighted graph frames.
  function drawEdge([x,y], [u,v], twoWay, cls, radius=20) {
    const distance = Math.hypot(u - x, v - y) - radius - 2;
    const angle = Math.atan2(v - y, u - x) * 180 / Math.PI;
    const edge = svg("g", {class: "teach-edge " + cls,
      transform: "translate(" + x + " " + y + ") rotate(" + angle + ") translate(0 " + (twoWay ? 6 : 0) + ")"});
    edge.append(svg("line", {x1: radius + 1, y1: 0, x2: distance - 5, y2: 0}),
      svg("path", {d: "M" + distance + " 0 l-9 -4 v8 Z"}));
    return edge;
  }
  function renderLinks(stage, kind, step) {
    const coords = layouts[kind];
    const picture = svg("svg", {viewBox: "0 0 320 " + (kind === "linked_list" ? 100 : 184), role: "img"});
    const description = step.cells.map(c => c.text).join("，");
    const edges = step.links.map(pair => pair.join(" → ")).join("，");
    picture.setAttribute("aria-label", description + (kind === "graph" ? "。剩余先修关系 " + (edges || "无") : ""));
    for (const [a, b] of step.links) {
      const twoWay = step.links.some(([i, j]) => i === b && j === a);
      picture.append(drawEdge(coords[a], coords[b], twoWay, twoWay ? "cycle" : ""));
    }
    step.cells.forEach((cell, i) => {
      const [x, y] = coords[i];
      const [name, detail] = cell.text.split(kind === "linked_list" ? " → " : " · ");
      const node = svg("g", {class: "teach-vertex " + cell.role});
      node.append(svg("circle", {cx: x, cy: y, r: 20}), svg("text", {x, y: y + 6}, name));
      if (kind === "graph" || detail === "∅") {
        node.append(svg("text", {x, y: y + 38, class: "teach-caption"}, detail === "∅" ? "next ∅" : detail));
      }
      picture.append(node);
    });
    stage.append(picture);
  }
  function renderCells(stage, kind, step) {
    if (Object.hasOwn(layouts, kind)) return renderLinks(stage, kind, step);
    if (kind === "code_trace" || kind === "stack_queue") {
      const group = el("div", kind === "code_trace" ? "teach-vars" : "teach-row");
      step.cells.forEach(c => group.append(el("span", "teach-cell " + c.role, c.text)));
      stage.append(group);
      return;
    }
    const cache = kind === "lru_cache";
    const row = el("div", "teach-row" + (cache ? " teach-cache" : ""));
    if (cache) {
      const order = el("div", "teach-order");
      order.append(el("span", "", "最近使用"), el("span", "", "最久未用"));
      stage.append(order);
    }
    step.cells.forEach((cell, i) => {
      const slot = el("div", "teach-slot");
      const [value, marks] = cell.text.split("·");
      if (kind === "dp") {
        slot.append(el("span", "teach-index", value.trim()),
          el("strong", "teach-cell " + cell.role, marks.trim().split(" ")[0]));
        row.append(slot);
        return;
      }
      if (!cache) slot.append(el("span", "teach-index", i));
      const face = el("strong", "teach-cell " + cell.role, value.trim());
      if (cache && marks) face.append(el("small", "", marks.trim()));
      slot.append(face);
      if (!cache) slot.append(el("span", "teach-marker", marks));
      row.append(slot);
    });
    stage.append(row);
    if (kind === "dp") stage.append(el("span", "teach-index", "每级的走法数"));
  }

  function showSource(container, step) {
    const code = el("code", "teach-lines");
    step.code.forEach((source, i) => {
      const line = el("span");
      line.append(el("span", "teach-lineno", i + 1), document.createTextNode(source));
      if (step.line === i + 1) line.setAttribute("aria-current", "step");
      code.append(line);
    });
    container.replaceChildren(code);
  }

  function initialState(kind, anchor) {
    const settings = Object.fromEntries(registry[kind].options.map(o => [o.key, o.initial]));
    return {view: spec(kind), anchor, settings, index: 0};
  }

  function validState(state) {
    if (!exactly(state, ["view", "anchor", "settings", "index"]) || !accepts(state.view) ||
        !(state.anchor === null || validAnchor(state.anchor)) || !Number.isSafeInteger(state.index) ||
        state.index < 0) return false;
    const example = registry[state.view.kind];
    return exactly(state.settings, example.options.map(o => o.key)) &&
      example.options.every(o => o.values.includes(state.settings[o.key])) &&
      state.index < example.build(state.settings).length;
  }

  // Local input lives only in this panel's DOM and trace. Retain the previous
  // preset separately, including its step, even when the trial has more steps.
  function trialForm(kind, build, render, restore) {
    const form = el("form", "teach-trial");
    form.autocomplete = "off";
    const search = kind === "binary_search", string = kind === "sliding_window";
    const fields = el("div", "teach-fields");
    function input(label, example) {
      const box = el("label", "", label), field = el("input");
      field.type = "text";
      field.autocomplete = "off";
      field.spellcheck = false;
      field.placeholder = example;
      field.setAttribute("aria-label", label);
      box.append(field);
      fields.append(box);
      return field;
    }
    const raw = input(string ? "我的字符串" : "我的数组", string ? "例：abca" :
      search ? "例：-2, 0, 2, 6" : "例：0, 5, 0, -2");
    const target = search ? input("查找目标", "例：2") : null;
    const help = string ? "0–12 个英文字母、数字或基本汉字，区分大小写。" :
      "用逗号分隔，最多 12 个 −999 到 999 的整数。" + (search ? "按非降序排列，可用 [] 表示空数组。" : "");
    const message = el("div", "teach-validation");
    message.setAttribute("role","status");
    const apply = el("button", "button primary teach-apply", "开始演示");
    apply.type = "submit";
    const actions = el("div", "teach-trial-actions");
    const edit = button("修改输入", () => {
      form.classList.remove("is-running");
      raw.focus();
    }, "teach-edit");
    actions.append(apply, edit, button("恢复预设",restore,"teach-restore"));
    form.append(fields,el("div","teach-help",help),actions,message);
    form.oninput = () => {message.textContent = "输入已修改，点击开始演示后更新。";};
    form.onsubmit = event => {
      event.preventDefault();
      try {
        const trial = build(raw.value, target?.value);
        message.textContent = "";
        form.classList.add("is-running");
        render(trial);
      } catch (err) {
        message.textContent = err.message;
      }
    };
    return form;
  }

  function panel(root, state, save, close, clearOther, fixed = false, sample = null, player = null) {
    const header = el("div", "teach-header");
    const menu = fixed ? el("strong", "teach-caption") : select("选择演示题目", available.map(kind => [kind, presentation(kind, {})[0]]), state.view.kind, kind => {
      if (!spec(kind)) return;
      clearOther();
      Object.assign(state, initialState(kind, state.anchor));
      setup();
    });
    const dismiss = button("×", close, "teach-close");
    dismiss.setAttribute("aria-label", fixed ? "收起本条演示" : "关闭并清除演示");
    const cost = el("span", "teach-local");
    cost.append(el("span", "", "本地演示，"), "不扣额度");
    header.append(menu, cost, dismiss);
    const intro = el("div", "teach-intro");
    const config = el("div", "teach-config");
    const body = el("div", "teach-body");
    const stage = el("div", "teach-stage");
    const desc = el("div", "teach-description");
    desc.setAttribute("aria-live", "polite");
    desc.setAttribute("aria-atomic", "true");
    // Keep local annotations out of the page-context heading extractor.
    const title = el("div", "teach-title"), note = el("p"), question = el("p", "teach-question");
    title.setAttribute("role", "heading");
    title.setAttribute("aria-level", "2");
    desc.append(title, note, question);
    const source = el("details", "teach-source");
    const summary = el("summary"), lines = el("div");
    source.append(summary, lines);
    body.append(stage, desc, source);
    const nav = el("div", "teach-nav");
    const reset = button("重置", () => move(0));
    const prev = button("上一步", () => move(position - 1));
    const next = button("下一步", () => move(position + 1), "primary");
    const slider = el("input");
    slider.type = "range";
    slider.min = "0";
    slider.setAttribute("aria-label", "演示进度");
    slider.oninput = () => move(slider.valueAsNumber);
    const counter = el("span", "teach-count");
    nav.append(reset, prev, slider, counter, next);
    function revealNavigation() {
      // Only a deliberate control interaction can move the transcript. Layout
      // changes on receipt, restoration and manual scrolling leave it alone.
      const host = nav.closest("#messages");
      if (!host || !nav.contains(document.activeElement)) return;
      const viewport = host.getBoundingClientRect(), bar = nav.getBoundingClientRect();
      const bottom = bar.bottom + 4 - viewport.bottom;
      const top = bar.top - 4 - viewport.top;
      if (bottom > 0) host.scrollTop += Math.ceil(bottom);
      else if (top < 0) host.scrollTop += Math.floor(top);
    }
    nav.addEventListener("focusin", revealNavigation);
    const trial = el("div", "teach-local-input");
    const currentInput = el("div","teach-current");
    root.append(header, intro, config, trial, currentInput, body, nav);

    let steps, position, custom = false, trialSample;
    if (player) {
      player.selection = () => {
        if (trialSample) return {frame:position,sample:trialSample};
        return {frame:sample ? position : 0};
      };
      player.attachQuestion?.(header);
    }
    function updateDescription() {
      const {kind} = state.view;
      const [caption, instruction] = presentation(kind, state.settings);
      if (player?.askButton && !sample) {
        // Only the original topic exists on the server. A local variant
        // (e.g. merging lists instead of reversing one) has no such receipt.
        const variant = !!(state.settings.list || state.settings.policy || state.settings.walk ||
          (state.view.kind === "stack_queue" && state.settings.mode !== 1));
        player.askButton.disabled = variant;
        player.askButton.textContent = variant ? "仅本地演示" : "问原题";
        player.askButton.title = variant ? "请切回原题再追问，或直接输入扩展题的题号" :
          "只附上原题主题，不附带本地设置和帧位置";
      }
      if (fixed) menu.textContent = caption;
      else for (const option of menu.options) {
        option.textContent = option.value === kind ? caption : presentation(option.value, {})[0];
      }
      menu.title = caption;
      intro.textContent = (fixed ? "公共示例，参数可能不同。 " : "") + instruction;
      const cycle = config.querySelector("[data-key=cycle]");
      if (cycle) cycle.hidden = !!state.settings.walk;
    }
    function move(index) {
      position = Math.min(steps.length - 1, Math.max(0, index));
      const step = steps[position];
      stage.replaceChildren();
      renderCells(stage, state.view.kind, step);
      source.hidden = !step.code;
      if (step.code) {
        summary.textContent = "静态走查 · 第 " + step.line + " 行";
        showSource(lines, step);
      } else lines.replaceChildren();
      title.textContent = step.label;
      note.textContent = step.note;
      question.textContent = step.question;
      slider.max = String(steps.length - 1);
      slider.value = position;
      counter.textContent = (position + 1) + " / " + steps.length;
      slider.setAttribute("aria-valuetext", "第 " + (position + 1) + " 步，共 " + steps.length + " 步");
      const last = position === steps.length - 1;
      const focus = document.activeElement;
      reset.disabled = prev.disabled = position === 0;
      next.disabled = last;
      slider.disabled = steps.length === 1;
      if (focus === next && last && !prev.disabled) prev.focus({preventScroll: true});
      if ((focus === prev || focus === reset) && !position && !last) next.focus({preventScroll: true});
      if (nav.contains(focus)) revealNavigation();
      if (!custom) {
        state.index = position;
        save();
      }
    }
    function setup() {
      custom = false;
      trialSample = null;
      player?.clearQuestion?.();
      if (player?.askButton) player.askButton.disabled = false;
      root.removeAttribute("data-trial");
      config.hidden = false;
      trial.replaceChildren();
      currentInput.textContent = "";
      const example = registry[state.view.kind];
      root.dataset.kind = state.view.kind;
      source.open = state.view.kind === "code_trace";
      config.replaceChildren();
      for (const option of example.options) {
        const {key, values} = option;
        const field = el("label", "", key === "policy" ? "策略" : option.label);
        field.dataset.key = key;
        field.append(select(field.textContent, values.map((v, i) => [v, choices[key]?.[i] ?? v]),
          state.settings[key], value => {
            if (!values.includes(Number(value))) return;
            player?.clearQuestion?.();
            state.settings[key] = Number(value);
            updateDescription();
            steps = example.build(state.settings);
            // Compare the same cache operation under both eviction policies.
            move(state.view.kind === "lru_cache" ? state.index : 0);
          }));
        config.append(field);
      }
      if (example.tryInput) config.append(button("试自己的例子", () => {
        clearOther();
        function editing() {
          player?.clearQuestion?.();
          if (player?.askButton) player.askButton.disabled = true;
        }
        editing();
        config.hidden = true;
        intro.textContent = player?.attachQuestion ?
          "本地试算。点「问这步」后可预览输入，发送才会附上，回复可能引用。离开页面会清空。" :
          "仅在本页演示，不会发送或保存。切换题目或离开页面会清空。";
        currentInput.textContent = sample ? "下方仍是回复中的示例。" : "下方仍是预设示例。";
        const editor = trialForm(state.view.kind, example.tryInput, data => {
          custom = true;
          player?.clearQuestion?.();
          if (player?.askButton) player.askButton.disabled = false;
          trialSample = {type:"example",kind:state.view.kind,input:data.input};
          if (player?.askButton) {
            player.askButton.textContent = "问这步";
            player.askButton.title = "附上本次输入和当前步骤，确认发送后才提问";
          }
          if (state.view.kind === "binary_search") trialSample.target = data.target;
          root.dataset.trial = "true";
          currentInput.textContent = "我的示例  " + data.label;
          steps = data.steps;
          move(0);
          root.focus({preventScroll:true});
          root.scrollIntoView({block:"nearest"});
        }, () => {
          setup();
          config.querySelector(".teach-try").focus();
        });
        editor.addEventListener("input", editing);
        editor.querySelector(".teach-edit").addEventListener("click", editing);
        trial.append(editor);
        editor.querySelector("input").focus();
      }, "teach-try"));
      updateDescription();
      if (sample) {
        const raw = typeof sample.input === "string" ? sample.input : JSON.stringify(sample.input);
        const generated = example.tryInput(raw, String(sample.target));
        steps = generated.steps;
        intro.textContent = "按这条回复给出的参数在本页计算。";
        currentInput.textContent = "本轮示例  " + generated.label;
        for (const option of config.querySelectorAll("label")) option.remove();
      } else steps = example.build(state.settings);
      move(state.index);
    }
    root.onkeydown = event => {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
          event.target.matches("select,input")) return;
      const at = {ArrowLeft: position - 1, ArrowRight: position + 1, Home: 0, End: steps.length - 1};
      if (event.key === "Escape") close();
      else if (Object.hasOwn(at, event.key)) move(at[event.key]);
      else return;
      event.preventDefault();
    };
    setup();
    return () => { if (trial.childElementCount) setup(); };
  }

  const prefix = account => "forge-ai:" + encodeURIComponent(account) + ":teaching:";
  const validAnchor = id => typeof id === "string" && /^[a-zA-Z0-9_.:-]{1,128}$/.test(id);
  function remove(key) {
    try { sessionStorage.removeItem(key); } catch (_) { /* storage may be blocked */ }
  }
  function prune(account, visible) {
    const start = prefix(account);
    const keep = new Set(Array.from(visible, id => encodeURIComponent(id)));
    try {
      for (let i = sessionStorage.length - 1; i >= 0; i--) {
        const key = sessionStorage.key(i);
        if (key?.startsWith(start) && !keep.has(key.slice(start.length).split(":")[0])) remove(key);
      }
    } catch (_) { /* in-memory only */ }
  }

  function attach(transcript, input, questions) {
    if (!available.length) return null;
    let current = null;
    input.addEventListener("input", () => {
      if (current?.draftPrefix && !input.value.startsWith(current.draftPrefix)) current.draftPrefix = "";
    });
    function clearPrivate() {
      questions?.clear();
      current?.discard?.();
      if (current) for (const entry of current.replies.values()) entry.discard?.();
    }
    window.addEventListener("pagehide", clearPrivate);
    document.addEventListener("visibilitychange", () => { if (document.hidden) clearPrivate(); });
    function focused() {
      const node = document.activeElement;
      return transcript.contains(node) && node.closest(".teach,.teach-launch,.coach-unit-card,.coach-ask") ? node : null;
    }
    function leave(forget) {
      if (current) {
        clearPrivate();
        current.root?.remove();
        for (const entry of current.replies.values()) {
          entry.dispose();
          entry.host.remove();
          if (forget) remove(entry.key);
        }
        if (forget) remove(current.key);
      }
      current = null;
    }
    function enter(account, session, focus) {
      if (!account || !session) return leave(false);
      const key = prefix(account) + encodeURIComponent(session);
      if (current?.key !== key) {
        leave(false);
        current = {key, session, replies: new Map()};
      }
      const nodes = Array.from(transcript.children);
      const byId = new Map();
      for (const node of nodes) {
        const id = node._teachingAnchor;
        if (validAnchor(id)) byId.set(id, byId.has(id) ? null : node);
      }
      // Reuse the exact DOM (including native controls and code disclosure)
      // only when an authorized reload returns the same message and view.
      for (const [id, entry] of current.replies) {
        const node = byId.get(id);
        if (!node || identity(node._teachingView) !== entry.identity) {
          entry.dispose();
          entry.host.remove();
          current.replies.delete(id);
          remove(entry.key);
        }
      }
      if (current.root) {
        const anchor = byId.get(current.anchor);
        if (anchor) anchor.after(current.root);
        else if (!current.anchor) transcript.prepend(current.root);
        else {
          current.root = null;
          remove(key);
        }
      } else restoreManual(key, byId);
      const answers = nodes.filter(n => n.classList.contains("assistant") && n._teachingAnchor);
      for (const node of answers) {
        if (byId.get(node._teachingAnchor) === node) reply(node, node._teachingView, node === answers.at(-1));
      }
      if (focus && transcript.contains(focus)) focus.focus({preventScroll:true});
    }
    function restoreManual(key, byId) {
      let stored;
      try { stored = sessionStorage.getItem(key); } catch (_) { return; }
      if (!stored) return;
      try {
        const state = JSON.parse(stored);
        if (validState(state)) {
          const anchor = state.anchor && byId.get(state.anchor);
          if (!state.anchor || anchor) return open(state, anchor);
        }
      } catch (_) { /* ignore corrupt or outdated references */ }
      remove(key);
    }

    function identity(view) {
      return accepts(view) || window.ForgeInteractive?.blocks(view, available) ? JSON.stringify(view) : null;
    }
    function reply(node, payload, latest = true, mounted) {
      const owner = current, id = node._teachingAnchor;
      const blocks = window.ForgeInteractive?.blocks(payload, available);
      const local = node._sitePlayer === true;
      if (local && (blocks?.length !== 1 || blocks[0].type !== "animation")) return;
      if (owner?.session && !blocks && !accepts(payload) && node.parentNode === transcript &&
          node.querySelector(".coach-basis")?.dataset.delivery === "delivered") {
        window.ForgeCoachBasis?.failure(node, "render_failed");
        return;
      }
      if (!owner?.session || (!blocks && !accepts(payload)) || !validAnchor(id) ||
          node.parentNode !== transcript || !node.classList.contains("assistant")) return;
      const content = node.querySelector(".message-content");
      if (!content) return;
      const existing = owner.replies.get(id);
      if (existing) {
        if (!existing.host.isConnected && existing.identity === identity(payload)) content.append(existing.host);
        return;
      }
      const key = owner.key + ":reply:" + encodeURIComponent(id);
      const host = el("div", "teach-reply");
      const components = [], player = {}, unbind = [];
      const entry = {key, host, identity:identity(payload),
        discard() {
          player.discard?.();
          for (const component of components) component.pause();
        },
        dispose() {
          for (const remove of unbind) remove();
          unbind.length = 0;
          player.discard?.();
          for (const component of components) component.dispose();
          components.length = 0;
        }
      };
      const active = () => current === owner && owner.replies.get(id) === entry && transcript.contains(host);
      function reject() {
        if (active()) window.ForgeCoachBasis?.failure(node, "render_failed");
        entry.dispose();
        host.remove();
        if (owner.replies.get(id) === entry) owner.replies.delete(id);
      }
      function render(route) {
        if (!active()) return;
        try {
          if (!blocks) return renderExample(player, host, key, id, active, latest, payload, null);
          if (blocks.length > 1 || !["example","animation"].includes(blocks[0].type))
            host.classList.add("coach-composition");
          for (const [index,block] of blocks.entries()) {
            const attach = (slot, control, label) => {
              if (questions) unbind.push(questions.bind(slot,active,id,index,block,control,label));
            };
            player.clearQuestion = () => questions?.clear(player);
            if (block.type === "animation") {
              player.host = el("div", "coach-player");
              host.append(player.host);
              window.ForgeInteractive.animation(player, active, route);
              if (local) {
                const topic = "第" + block.problem_id + "题";
                const ask = button("问原题", () => {
                  if (!active() || input.disabled || questions?.peek() || questions?.waiting()) return;
                  const prefix = topic + "（" + route.label.replace(/^#\d+\s+/, "") + "）";
                  const previous = owner.draftPrefix;
                  const draft = previous && input.value.startsWith(previous) ?
                    input.value.slice(previous.length) : input.value;
                  owner.draftPrefix = draft.startsWith(prefix) ? "" : prefix + "：";
                  input.value = owner.draftPrefix + draft;
                  input.dispatchEvent(new Event("input"));
                  input.focus();
                }, "coach-ask");
                ask.title = "只把公开题号和题名填入草稿，确认发送后才提问，不附播放位置";
                player.host.append(ask);
                if (latest) {
                  player.follow = () => mounted?.(host, true);
                  player.host.querySelector(".teach-launch").click();
                }
              } else attach(player.host,player,route.label);
            } else if (block.type === "example") {
              const slot = el("div","coach-player");
              host.append(slot);
              if (questions) player.attachQuestion = header => attach(header,player,presentation(block.kind,{})[0]);
              renderExample(player, slot, key, id, active, latest, spec(block.kind), block);
            } else {
              const renderer = block.type === "trace" || block.type === "graph" ?
                window.ForgeCoachMotion : window.ForgeCoachComponents;
              const component = renderer.mount(host,block);
              components.push(component);
              attach(host.lastElementChild.querySelector(".coach-unit-head"),component,block.title);
            }
          }
        } catch (_) { reject(); return; }
        if (window.ForgeCoachBasis && window.IntersectionObserver)
          unbind.push(window.ForgeCoachBasis.observe(node, host, active, !mounted));
      }
      content.append(host);
      owner.replies.set(id, entry);
      const animation = blocks?.find(b => b.type === "animation");
      // Resolve the entire composition before showing even its first component.
      if (animation) window.ForgeInteractive.resolve(animation.problem_id)
        .then(route => {
          if (!route) return reject();
          render(route);
          if (active()) mounted?.(host);
        }).catch(reject);
      else render(null);
    }
    function renderExample(entry, host, key, id, active, latest, view, block) {
      const sample = block && Object.hasOwn(block, "input") ? block : null;
      let state = initialState(view.kind, id), expanded = latest && !transcript.querySelector(".teach:not([hidden])");
      try {
        const saved = JSON.parse(sessionStorage.getItem(key));
        if (saved && validState(saved.state) && saved.state.anchor === id &&
            saved.state.view.kind === view.kind && typeof saved.expanded === "boolean") {
          state = saved.state;
          expanded = saved.expanded;
        } else if (saved) remove(key);
      } catch (_) { remove(key); }
      let root;
      function save() {
        if (!active()) return;
        launch.textContent = "演示 " + presentation(view.kind, state.settings)[0];
        try { sessionStorage.setItem(key, JSON.stringify({state, expanded})); } catch (_) { /* optional */ }
      }
      function toggle(show, user) {
        if (!active()) return;
        if (user && show) clearPrivate();
        if (!show) { entry.clearQuestion?.(); entry.discard?.(); }
        expanded = show;
        launch.hidden = show;
        launch.setAttribute("aria-expanded", String(show));
        if (show && !root) {
          root = el("section", "teach");
          root.tabIndex = 0;
          root.setAttribute("aria-label", "本条回复的算法演示，左右方向键切换步骤");
          host.append(root);
          entry.discard = panel(root, state, save, () => toggle(false, true), clearPrivate, true, sample, block ? entry : null);
        }
        if (root) root.hidden = !show;
        if (user) {
          save();
          (show ? root : launch).focus({preventScroll:true});
          (show ? root : launch).scrollIntoView({block:"nearest"});
        }
      }
      const launch = button("演示 " + presentation(view.kind, state.settings)[0], () => toggle(true, true), "teach-launch");
      host.append(launch);
      toggle(expanded, false);
    }

    function open(state, anchor) {
      const owner = current;
      const root = el("section", "teach");
      root.id = "teachingBoard";
      root.tabIndex = 0;
      root.setAttribute("aria-label", "算法演示，左右方向键切换步骤，Esc 关闭");
      owner.root = root;
      owner.anchor = state.anchor;
      if (anchor) anchor.after(root);
      else transcript.prepend(root);
      owner.discard = panel(root, state, () => {
        if (current !== owner || owner.root !== root) return;
        try { sessionStorage.setItem(owner.key, JSON.stringify(state)); } catch (_) { /* optional */ }
      }, () => {
        if (current !== owner || owner.root !== root) return;
        owner.discard?.();
        owner.discard = null;
        root.remove();
        owner.root = null;
        remove(owner.key);
        input.focus();
      }, clearPrivate);
    }
    function openExamples() {
      if (!current) return;
      if (!current.root) {
        clearPrivate();
        const anchor = Array.from(transcript.children).reverse().find(n => validAnchor(n._teachingAnchor));
        open(initialState(available[0], anchor?._teachingAnchor || null), anchor);
      }
      current.root.focus({preventScroll: true});
      current.root.scrollIntoView({block: "nearest"});
    }
    function containsSelection() {
      if (document.activeElement?.closest(".teach-trial")) return true;
      const selection = window.getSelection();
      return !!current && !!selection?.rangeCount && Array.from(transcript.querySelectorAll(".teach,.teach-reply"))
        .some(node => selection.getRangeAt(0).intersectsNode(node));
    }
    return {enter, leave, prune, containsSelection, reply, focused, clearPrivate, openExamples};
  }
  window.ForgeTeaching = Object.freeze({spec, accepts, attach, svg, drawEdge});
})();
