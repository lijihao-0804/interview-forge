// A trace is supplied as display data. A graph must also match the server's computed steps.
(function () {
  "use strict";
  const runtime = window.preactSignalsCore;
  const ui = window.ForgeCoachComponents;
  if (!runtime || !ui) return;
  const {text,el} = ui;
  const exact = (o,keys) => o && typeof o === "object" && !Array.isArray(o) &&
    Object.keys(o).length === keys.length && keys.every(k => Object.hasOwn(o,k));
  const list = (a,min,max) => Array.isArray(a) && a.length >= min && a.length <= max;
  const index = (n,size) => Number.isInteger(n) && n >= 0 && n < size;
  const matches = (a,b) => Array.isArray(a) && a.length === b.length && b.every((n,i) => n === a[i]);
  function graph(b) {
    if (!exact(b,["type","title","nodes","edges","start","steps"]) ||
        !list(b.nodes,2,8) || !b.nodes.every(n => text(n,12)) || new Set(b.nodes.map(n => n.normalize("NFC"))).size !== b.nodes.length ||
        !index(b.start,b.nodes.length) || !list(b.edges,1,16) || !list(b.steps,1,b.nodes.length)) return false;
    const size = b.nodes.length;
    const arcs = b.nodes.map(() => new Map());
    for (const edge of b.edges) {
      if (!list(edge,3,3)) return false;
      const [from,to,weight] = edge;
      if (!index(from,size) || !index(to,size) || from === to || !index(weight,1000) ||
          arcs[from].has(to)) return false;
      arcs[from].set(to,weight);
    }
    const done = new Set(), d = Array(size).fill(null), p = Array(size).fill(null);
    d[b.start] = 0;
    for (const step of b.steps) {
      let best = Infinity, u = -1;
      for (let i=0; i<size; i++) {
        if (!done.has(i) && d[i] !== null && d[i] < best) { best = d[i]; u = i; }
      }
      if (u < 0 || !exact(step,["node","distances","parents"]) || step.node !== u) return false;
      done.add(u);
      for (const [v,w] of arcs[u]) {
        if (!done.has(v) && (d[v] === null || best+w < d[v])) {
          d[v] = best+w;
          p[v] = u;
        }
      }
      if (!matches(step.distances,d) || !matches(step.parents,p)) return false;
    }
    return d.every((n,i) => n === null || done.has(i));
  }
  function valid(b) {
    if (!text(b?.title,48)) return false;
    if (b.type === "graph") return graph(b);
    return b.type === "trace" && exact(b,["type","title","frames"]) && list(b.frames,2,12) &&
      b.frames.every(f => exact(f,["caption","cells","active"]) && text(f.caption,80) &&
        list(f.cells,1,12) && index(f.active,f.cells.length) && f.cells.every(cell =>
          (Number.isInteger(cell) && Math.abs(cell) <= 999999) || text(cell,24)));
  }

  function traceFrame(frame) {
    const row = el("div","coach-cells");
    frame.cells.forEach((cell,i) => {
      const slot = el("div","coach-cell");
      if (i === frame.active) slot.setAttribute("aria-current","step");
      slot.append(el("span","coach-offset",i), el("strong","",cell));
      row.append(slot);
    });
    return row;
  }

  function picture(b,step,done,names) {
    const {svg,drawEdge} = window.ForgeTeaching;
    const n = b.nodes.length;
    const h = n === 2 ? 94 : n < 6 ? 230 : 290;
    const points = b.nodes.map((_,i) => {
      const angle = i*2*Math.PI/n - Math.PI/2;
      if (n === 2) return [54+192*i,h/2];
      return [150 + 116*Math.cos(angle), h/2 + (h/2-32)*Math.sin(angle)];
    });
    const image = svg("svg",{viewBox:"0 0 300 "+h,role:"img"});
    image.setAttribute("aria-label","当前定型 " + b.nodes[step.node] + "，各节点距离和前驱见表格");
    const priority = ([a,z]) => a === step.node ? 2 : step.parents[z] === a ? 1 : 0;
    for (const edge of b.edges.slice().sort((a,z) => priority(a)-priority(z))) {
      const [a,z,weight] = edge;
      const reverse = b.edges.some(([x,y]) => x === z && y === a);
      const shape = drawEdge(points[a],points[z],reverse,["other","path","outgoing"][priority(edge)],25);
      shape.append(svg("title",{},b.nodes[a]+" → "+b.nodes[z]+"，权重 "+weight));
      image.append(shape);
    }
    b.nodes.forEach((name,i) => {
      const [x,y] = points[i], dist = step.distances[i];
      const state = step.node === i ? "active" : done.has(i) ? "done" : dist === null ? "muted" : "";
      const node = svg("g",{class:"teach-vertex "+state});
      node.append(svg("title",{},name),svg("circle",{cx:x,cy:y,r:25}),
        svg("text",{x,y:y-3},names[i]),svg("text",{x,y:y+15,class:"coach-distance"},dist ?? "∞"));
      image.append(node);
    });
    return image;
  }
  function graphFrame(b,i) {
    const step = b.steps[i], u = step.node, end = i === b.steps.length-1;
    const done = new Set(b.steps.slice(0,i+1).map(s => s.node));
    const useIds = b.nodes.some(n => [...n].length > 2);
    const names = useIds ? b.nodes.map((_,j) => "#"+j) : b.nodes;
    const frame = el("div","coach-graph");
    const diagram = el("div","coach-diagram");
    diagram.append(picture(b,step,done,names));
    const out = el("div","coach-arcs");
    out.append(el("strong","", "出边权重"));
    for (const [a,z,w] of b.edges) {
      if (a === u) out.append(el("span","",names[a]+" → "+names[z]+" · "+w));
    }
    if (out.childElementCount === 1) out.append(el("span","","无出边"));
    diagram.append(out);
    const table = el("table","coach-distances");
    const header = table.createTHead().insertRow();
    for (const title of ["节点","距离","前驱","状态"]) {
      const th = el("th","",title);
      th.scope = "col";
      header.append(th);
    }
    const data = table.createTBody();
    b.nodes.forEach((name,j) => {
      const row = data.insertRow(), d = step.distances[j], parent = step.parents[j];
      const th = el("th","",useIds ? names[j]+" "+name : name);
      th.scope = "row";
      row.append(th);
      if (u === j) row.setAttribute("aria-current","step");
      row.insertCell().textContent = d ?? "∞";
      row.insertCell().textContent = parent === null ? "—" : names[parent];
      row.insertCell().textContent = u === j ? "刚定型" : done.has(j) ? "已定型" :
        d === null ? (end ? "不可达" : "未到达") : "暂定";
    });
    frame.append(diagram,table);
    return frame;
  }
  function graphNote(b,i) {
    const step = b.steps[i], prev = b.steps[i-1];
    const improved = step.parents.filter((p,j) => p === step.node &&
      (!prev || prev.distances[j] !== step.distances[j])).length;
    const missed = step.distances.filter(v => v === null).length;
    const result = i === b.steps.length-1 ? (missed ? "，还有 "+missed+" 个节点不可达" : "，全部可达") : "";
    return "定型 "+b.nodes[step.node]+"，最短距离 "+step.distances[step.node]+"。"+
      (improved ? "更新 "+improved+" 个距离" : "没有更短路径")+result+"。";
  }

  let serial = 0;
  function mount(host,b) {
    const {signal,effect,batch} = runtime;
    const isGraph = b.type === "graph", frames = isGraph ? b.steps : b.frames;
    const last = frames.length - 1, current = signal(0), playing = signal(false);
    const root = el("section","coach-unit-card coach-motion");
    root.dataset.kind = b.type;
    const head = el("div","coach-unit-head"), title = el("strong","",b.title);
    title.id = "coach-motion-title-" + (++serial);
    root.setAttribute("aria-labelledby",title.id);
    const counter = el("span","coach-index");
    head.append(title,counter);
    const provenance = el("div","coach-origin",isGraph ?
      "Dijkstra 实算 · 起点 "+b.nodes[b.start] : "模型推演，未运行");
    const seek = el("input","coach-seek");
    seek.type = "range";
    seek.min = 0;
    seek.max = last;
    seek.step = 1;
    seek.setAttribute("aria-label",isGraph ? "最短路进度" : "推演进度");
    const nav = el("div","coach-motion-nav");
    const prev = el("button","","上一步"), play = el("button","","播放");
    const next = el("button","","下一步"), reset = el("button","","重置");
    nav.append(prev,play,next,reset);
    seek.hidden = nav.hidden = !last;
    const note = el("div","coach-motion-note");
    note.setAttribute("role","status");
    const display = el("div","coach-motion-frame");
    root.append(head,provenance,seek,nav,note,display);
    if (isGraph) {
      const edges = el("details","coach-edge-list");
      edges.append(el("summary","","全部有向边与权重（"+b.edges.length+"）"));
      const list = el("div","coach-arcs");
      for (const [a,z,w] of b.edges) list.append(el("span","",b.nodes[a]+" → "+b.nodes[z]+" · "+w));
      edges.append(list);
      root.append(edges);
    }
    host.append(root);
    let timer = null, disposed = false;
    function pause() {
      window.clearTimeout(timer);
      timer = null;
      playing.value = false;
    }
    const stop = effect(() => {
      const i = current.value;
      counter.textContent = "第 "+(i+1)+" / "+frames.length+" 步";
      seek.value = i;
      seek.setAttribute("aria-valuetext",counter.textContent);
      prev.disabled = !i;
      next.disabled = i === last;
      note.textContent = isGraph ? graphNote(b,i) : frames[i].caption;
      display.replaceChildren(isGraph ? graphFrame(b,i) : traceFrame(frames[i]));
      if (!isGraph) {
        const row = display.firstElementChild;
        if (row.scrollHeight > row.clientHeight) {
          const cell = row.querySelector("[aria-current]");
          row.scrollTop = cell.getBoundingClientRect().top - row.getBoundingClientRect().top
            - (row.clientHeight-cell.offsetHeight)/2;
        }
      }
    });
    const stopLabel = effect(() => {
      play.textContent = playing.value ? "暂停" : current.value === last ? "重放" : "播放";
    });
    function advance() {
      if (disposed || !root.isConnected || document.hidden || !playing.value) return pause();
      batch(() => {
        current.value++;
        if (current.value === last) pause();
        else timer = window.setTimeout(advance,1500);
      });
    }
    function jump(i) {
      if (!disposed && index(i,frames.length)) batch(() => {pause(); current.value = i;});
    }
    function scrub() { jump(Number(seek.value)); }
    function click(event) {
      if (event.target === prev) jump(current.value-1);
      if (event.target === next) jump(current.value+1);
      if (event.target === reset) jump(0);
      if (event.target !== play || !last) return;
      if (playing.value) return pause();
      batch(() => {
        if (current.value === last) current.value = 0;
        playing.value = true;
      });
      timer = window.setTimeout(advance,1500);
    }
    nav.addEventListener("click",click);
    seek.addEventListener("input",scrub);
    return {pause,selection:() => ({frame:current.peek()}),dispose() {
      if (disposed) return;
      disposed = true;
      stop();
      stopLabel();
      pause();
      nav.removeEventListener("click",click);
      seek.removeEventListener("input",scrub);
    }};
  }
  window.ForgeCoachMotion = Object.freeze({valid,mount});
})();
