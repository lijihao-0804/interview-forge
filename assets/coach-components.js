// Local projections of authorized teaching data. Signals Core 1.15.0 (MIT),
// unmodified dist/signals-core.min.js from @preact/signals-core. See vendor/preact-signals-core-LICENSE.
(function () {
  "use strict";
  const runtime = window.preactSignalsCore;
  const invisible = /[\p{C}\p{Zl}\p{Zp}\p{Default_Ignorable_Code_Point}\u2800]/u;
  const forbidden = [
    /[<>\x60]|\[\[|\]\]|\]\s*\(|(?<!\w)\[[^\]]+\]\s*\[|^\[[^\]]+\]\s*[:：]/,
    /\/\/|\\\\|www\.|(?:^|[^a-z0-9+.-])[a-z][a-z0-9+.-]*:(?=[!-~])/i,
    /(?:^|[^a-z0-9+.-])(?:https?|ftp|file|data|javascript|vbscript|mailto|tel|blob)\s*[:：]/i,
    /[\p{L}\p{N}-]\.[a-zA-Z]{2,}\b|(?:\d{1,3}\.){3}\d{1,3}/u,
    /\b(?:on[a-z]+\s*=|(?:alert|prompt|confirm|eval|function|setTimeout)\s*\()|&(?:lt|gt|#(?:0*6[02]|x0*3[ce]));/i
  ];
  function text(value, limit) {
    if (typeof value !== "string" || !value || value.length > 2*limit || value.trim() !== value ||
        [...value].length > limit || invisible.test(value)) return false;
    const normalized = value.split("：").map(s => s.normalize("NFKC")).join("：").replaceAll("。",".");
    return !forbidden.some(re => re.test(value) || re.test(normalized));
  }
  const integer = n => Number.isInteger(n) && Math.abs(n) <= 999999;
  const list = (a, n) => Array.isArray(a) && a.length > 0 && a.length <= n;
  const labels = (a, n) => list(a,n) && a.every(s => text(s,32)) && new Set(a.map(s => s.normalize("NFC"))).size === a.length;
  function valid(b) {
    if (!runtime || !b || typeof b !== "object" || Array.isArray(b) ||
        Object.keys(b).length !== 4 || !Object.hasOwn(b,"title") || !text(b.title,48)) return false;
    const has = (a, c) => Object.hasOwn(b,"type") && Object.hasOwn(b,a) && Object.hasOwn(b,c);
    switch (b.type) {
      case "table":
        return has("columns","rows") && labels(b.columns,5) && list(b.rows,8) && b.rows.every(row =>
          Array.isArray(row) && row.length === b.columns.length && row.every(v => integer(v) || text(v,64)));
      case "bars":
        return has("labels","values") && labels(b.labels,10) && Array.isArray(b.values) &&
          b.labels.length === b.values.length && b.values.every(integer);
      case "sequence":
        return has("items","active") && list(b.items,12) && b.items.every(s => text(s,32)) &&
          Number.isInteger(b.active) && b.active >= 0 && b.active < b.items.length;
      default: return false;
    }
  }

  let serial = 0;
  function el(tag, cls, content) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content !== undefined) node.textContent = String(content);
    if (tag === "button") node.type = "button";
    return node;
  }
  function table(block, body, options) {
    const grid = el("table");
    const head = grid.createTHead().insertRow();
    for (const column of block.columns) {
      const th = el("th", "", column);
      th.scope = "col";
      head.append(th);
    }
    const rows = grid.createTBody();
    for (const values of block.rows) {
      const row = rows.insertRow();
      const button = el("button", "coach-pick", values[0]);
      row.insertCell().append(button);
      for (const cell of values.slice(1)) row.insertCell().textContent = String(cell);
      options.push({button, surface:row});
    }
    body.classList.add("coach-scroll");
    body.tabIndex = 0;
    body.setAttribute("role", "region");
    body.setAttribute("aria-label", "数据表，可横向滚动，选择首列可突出显示整行");
    body.append(grid);
  }
  function bars(block, body, options) {
    const low = Math.min(0,...block.values), high = Math.max(0,...block.values);
    const scale = value => high === low ? 50 : 100 * (value - low) / (high - low);
    const zero = scale(0);
    body.style.setProperty("--axis",zero+"%");
    block.values.forEach((value,i) => {
      const button = el("button","coach-pick coach-bar");
      const track = el("span","coach-track"), bar = el("span","coach-fill");
      track.setAttribute("aria-hidden","true");
      bar.style.left = Math.min(zero,scale(value)) + "%";
      bar.style.width = Math.abs(scale(value)-zero) + "%";
      if (value < 0) bar.classList.add("negative");
      if (!value) bar.classList.add("zero");
      track.append(bar);
      button.append(el("span","coach-name",block.labels[i]),track,el("span","coach-number",value));
      options.push({button,surface:button});
      body.append(button);
    });
  }
  function sequence(block, body, options) {
    block.items.forEach((value,i) => {
      const button = el("button","coach-pick coach-unit");
      button.append(el("span","coach-offset",i),el("span","",value));
      options.push({button,surface:button});
      body.append(button);
    });
  }

  // A component owns its signals, event listeners and single finite playback.
  // No state is shared with a different answer or saved to browser storage.
  function mount(host, block) {
    const {signal,computed,effect,batch} = runtime;
    const initial = block.type === "sequence" ? block.active : 0;
    const focus = signal(initial), running = signal(false);
    const root = el("section","coach-unit-card");
    root.dataset.kind = block.type;
    const head = el("div","coach-unit-head"), title = el("strong","",block.title);
    title.id = "coach-unit-title-" + (++serial);
    root.setAttribute("aria-labelledby",title.id);
    const status = el("span","coach-index");
    status.setAttribute("role","status");
    head.append(title,status);
    const body = el("div","coach-unit-body"), options = [];
    ({table,bars,sequence})[block.type](block,body,options);
    const last = options.length-1;
    const nav = el("div","coach-unit-control");
    const tip = el("span","",block.type === "table" ? "横滑看表 · 点选行" : "点选或用方向键");
    const reset = el("button","", "复位"), play = el("button","","重放");
    nav.append(tip, reset,play);
    play.hidden = last === 0;
    root.append(head, body, nav);
    host.append(root);

    const position = computed(() => (block.type === "table" ? "行 " : "项 ") + (focus.value+1)+" / "+options.length);
    let timer = null, disposed = false;
    const dispose = effect(() => {
      const index = focus.value;
      status.textContent = position.value;
      play.textContent = running.value ? "暂停" : "重放";
      for (const [i,{button,surface}] of options.entries()) {
        surface.classList.toggle("is-current",i === index);
        button.tabIndex = i === index ? 0 : -1;
        button.setAttribute("aria-pressed",String(i === index));
      }
      // Scroll only this list. A replay must not pull the reader away from
      // another message or reset horizontal inspection of the data columns.
      if (body.scrollHeight > body.clientHeight) {
        const viewport = body.getBoundingClientRect();
        const item = options[index].surface.getBoundingClientRect();
        const top = viewport.top + (body.querySelector("thead")?.offsetHeight || 0) + 1;
        if (item.top < top || item.height >= viewport.bottom-top) body.scrollTop += item.top-top;
        else if (item.bottom > viewport.bottom-1) body.scrollTop += item.bottom-viewport.bottom+1;
      }
    });
    function pause() {
      window.clearTimeout(timer);
      timer = null;
      running.value = false;
    }
    function choose(index, move) {
      if (disposed || index < 0 || index > last) return;
      batch(() => {pause(); focus.value = index;});
      if (move) options[index].button.focus();
    }
    function advance() {
      if (disposed || !root.isConnected || document.hidden || !running.value) return pause();
      batch(() => {
        focus.value++;
        if (focus.value === last) pause();
        else timer = window.setTimeout(advance, 850);
      });
    }
    function click(event) {
      if (event.target === play) {
        if (running.value) return pause();
        if (!last) return;
        batch(() => {focus.value=0; running.value=true;});
        timer = window.setTimeout(advance,850);
      } else if (event.target === reset) choose(initial,false);
      else {
        const i = options.findIndex(item => item.surface.contains(event.target));
        if (i !== -1) choose(i,false);
      }
    }
    function key(event) {
      if (event.altKey || event.metaKey || event.ctrlKey || event.defaultPrevented) return;
      const i = options.findIndex(item => item.button === event.target);
      if (i < 0) return;
      const moves = {ArrowLeft:i-1,ArrowUp:i-1,ArrowRight:i+1,ArrowDown:i+1,Home:0,End:last};
      if (!Object.hasOwn(moves,event.key)) return;
      event.preventDefault();
      choose(Math.min(last,Math.max(0,moves[event.key])),true);
    }
    root.addEventListener("click",click);
    root.addEventListener("keydown",key);
    return {pause,selection:() => ({frame:focus.peek()}),dispose() {
      if (disposed) return;
      disposed = true;
      dispose();
      pause();
      root.removeEventListener("click",click);
      root.removeEventListener("keydown",key);
    }};
  }
  window.ForgeCoachComponents = Object.freeze({valid,mount,text,el});
})();
