(() => {
  const source = document.getElementById("problemExample");
  const example = source ? JSON.parse(source.textContent) : null;
  const kit = window.DemoKit;
  const execution = window.Hot200Execution;
  document.body.classList.add("dk-trace-player");
  const text = value => JSON.stringify(value);
  const cases = example ? [{label: "思路推演"}, ...execution.cases] : execution.cases;

  function explain(line, returning, method) {
    if (returning) return method + " 本次调用结束，返回值见变量栏。";
    if (/^(if|elif|while)\b/.test(line)) return "用当前变量判断条件 " + line.replace(/^(if|elif|while)\s+|:$/g, "");
    if (/^for\b/.test(line)) return "按当前顺序遍历 " + line.slice(4).replace(/:$/, "");
    if (/^return\b/.test(line)) return "用当前状态求出返回表达式 " + line.slice(6).trim();
    return "即将执行 " + line;
  }

  function formatExcerpt(lines) {
    const parts = lines.map(line => /^\s*(\d+)  ( *)(.*)$/.exec(line));
    const base = Math.min(...parts.map(part => part[2].length));
    return parts.map(([, number, spaces, code]) => {
      const indent = " ".repeat(Math.floor((spaces.length - base) / 2));
      return number + " " + indent + code;
    }).join("\n");
  }

  const {el, keyed} = kit;
  const style = el("style", null, `
.dk-trace-player .dk-stage {
  --af-accent:var(--dk-brand-strong,#4f46e5);
  --af-fill:color-mix(in srgb,var(--dk-warn) 12%,var(--dk-panel));
  --af-good:color-mix(in srgb,var(--dk-ok) 12%,var(--dk-panel));
  overflow-wrap:anywhere;
}
.dk-stage .af-scene {margin:10px 0 12px;display:grid;gap:10px;min-width:0;font-variant-numeric:tabular-nums}
.af-scene .dk-cells {gap:8px;align-items:stretch}
.af-scene .dk-cell,.af-unit {
  display:inline-flex;align-items:center;justify-content:center;flex-direction:column;
  min-width:min(40px,100%);max-width:100%;padding:7px 10px;gap:3px;
  background:var(--dk-soft);border:1px solid var(--dk-line);border-radius:8px;
  color:var(--dk-text);line-height:1.35;font-size:16px;font-weight:650;
}
.af-scene .af-field,.af-scene .af-op,.af-unit small,.af-caption {
  color:var(--af-accent);font:600 12px/1.4 system-ui,sans-serif;
}
.af-scene .af-field {display:block;max-width:100%}
.af-scene .af-op {font-size:18px;padding:0 4px}
.af-row,.af-expr {display:flex;gap:4px;flex-wrap:wrap;align-items:center;max-width:100%}
.af-expr {gap:1px;justify-content:center}
.af-piece {padding:3px 6px;border-radius:5px;background:var(--dk-panel);border:1px solid var(--dk-line)}
.af-link .af-piece {border-radius:50%;min-width:30px}
.af-scene .af-main,.dk-stage .af-current {background:var(--dk-brand-soft);border-color:var(--af-accent);color:var(--af-accent)}
.dk-stage .af-confirm {background:var(--af-good);border-color:var(--dk-ok);color:var(--dk-ok)}
.dk-stage .af-change {background:var(--af-fill);border-color:var(--dk-warn);box-shadow:inset 0 -2px var(--dk-warn)}
.dk-stage [data-before]::before,.dk-stage [data-pin]::after {
  display:block;font:650 11px/1.4 system-ui,sans-serif;white-space:normal;overflow-wrap:anywhere;
}
.dk-stage [data-before]::before {content:attr(data-before) ' →';color:var(--dk-warn)}
.dk-stage [data-pin]::after {content:'▲ ' attr(data-pin);color:var(--af-accent)}
.dk-stage [data-pin] {outline:2px solid var(--af-accent);outline-offset:-1px}
.af-row:has([data-pin]),.dk-stage .dk-trace-strip {align-items:stretch;gap:5px}
.af-unit {padding:5px;min-width:34px}
.af-unit:has(small),.dk-stage .dk-trace-strip li {justify-content:flex-start}
.af-height {display:flex;align-items:end;gap:5px;flex-wrap:wrap}
.af-height .af-unit::before {content:"";width:18px;height:var(--af-h);background:var(--af-accent);border-radius:3px 3px 0 0}
.af-matrix {display:grid;grid-template-columns:repeat(var(--af-cols),minmax(0,42px));gap:4px}
.af-matrix .af-unit {min-width:0;aspect-ratio:1}
.af-track {position:relative;background:var(--dk-soft);height:25px;border-radius:5px}
.af-track b {position:absolute;top:0;line-height:25px;font-size:13px;text-align:center;border-radius:5px;
 background:var(--dk-brand-soft);color:var(--af-accent);box-shadow:inset 3px 0,inset -3px 0}
.af-track .af-overlap {background:var(--af-fill);color:var(--dk-warn)}
.af-range {display:grid;gap:3px}
.af-room {display:grid;grid-template-columns:auto 1fr;gap:10px;align-items:center;font-size:13px}
.af-room .af-track b {box-sizing:border-box;border-inline-end:2px solid var(--dk-panel)}
.af-source {display:grid;gap:4px;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);max-width:360px}
.af-source .af-muted {opacity:.5;text-decoration:line-through}
.af-source .af-unit {min-width:0;padding:4px 1px}
.af-stations {display:flex;align-items:center;justify-content:space-between;max-width:450px;
 background:linear-gradient(var(--dk-line),var(--dk-line)) center / 100% 2px no-repeat}
.af-stations .af-unit {border-radius:20px;font-size:13px}
.af-gone {display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:12px;color:var(--dk-muted)}
.af-gone del {padding:0 4px;text-decoration-color:var(--dk-warn)}
.dk-stage .dk-trace-vars {margin-top:10px;gap:8px;align-items:start;grid-template-columns:fit-content(30%) minmax(0,1fr)}
.dk-stage .dk-trace-vars dd {min-width:0;white-space:normal;overflow-wrap:anywhere}
.dk-stage .dk-trace-vars dd>span {white-space:pre-wrap}
.dk-stage .dk-trace-strip li,.dk-stage .dk-trace-grid td {
  min-width:32px;text-align:center;border-radius:6px;padding:4px 6px;max-width:100%;line-height:1.45;
}
.dk-stage .dk-trace-strip li {display:flex;flex-direction:column}
.dk-stage .dk-trace-grid {table-layout:auto;max-width:none;border-spacing:4px;color:var(--dk-text);font:inherit}
.dk-stage .af-bars {align-items:flex-end;flex-wrap:nowrap;overflow-x:auto;padding:3px 3px 24px}
.dk-stage .af-bars li {position:relative;flex:1;min-width:32px;align-items:center}
.af-bars li>span::before {content:"";display:block;margin:auto;width:16px;height:var(--af-h);
 background:var(--af-accent);border-radius:3px 3px 0 0}
.af-bars li[data-pin]>span::before {background:var(--dk-warn)}
.dk-stage .af-bars li[data-pin]::after {position:absolute;top:calc(100% + 3px);white-space:nowrap;content:attr(data-pin)}
.af-scene .af-flow {color:var(--af-accent);font-size:18px}
.af-scene .af-fold {display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.af-scene .af-fold b {padding:2px 6px;background:var(--dk-soft);border-radius:4px;font-size:14px}
.af-scene .af-fold .af-turn {background:var(--af-fill);color:var(--dk-warn)}
.af-scene .af-fold .af-turn::after {content:" ↶"}
.dk-stage .af-io {display:grid;grid-template-columns:fit-content(20%) minmax(0,1fr);gap:8px;margin:10px 0}
.af-io dt {color:var(--af-accent);font-size:13px}
.dk-stage .af-io dd {margin:0;min-width:0;overflow-x:auto}
.af-io .dk-trace-strip li {background:var(--dk-soft)}
.dk-stage dd:has(> .dk-trace-grid) {overflow-x:auto}
.dk-stage .dk-trace-map {grid-template-columns:fit-content(35%) minmax(0,1fr);gap:4px}
.dk-stage .dk-trace-map>dt {text-align:right;color:var(--af-accent)}
.dk-stage .dk-trace-map>dt::after {content:' →'}
.dk-stage .dk-trace-change {color:var(--dk-warn)}
.dk-stage .af-value {display:inline-block;padding:1px 6px;border-radius:4px;max-width:100%}
.dk-stage .af-node {display:flex;gap:5px;align-items:center;flex-wrap:wrap}
.af-node .af-unit {border-radius:20px}
.af-node .af-branch {display:grid;gap:5px;min-width:0}
.af-node .af-branch>div {display:flex;gap:5px;align-items:center}
.af-caption {margin:4px 0}
.af-scene [data-slot]::before {content:attr(data-slot);font-size:11px;color:var(--dk-muted)}
.af-scene [data-slot][data-before]::before {content:attr(data-slot) ' · ' attr(data-before) ' →';color:var(--dk-warn)}
.af-scene .af-stack {display:flex;flex-direction:column-reverse;gap:4px;border:solid var(--dk-line);border-width:0 2px 2px;padding:4px}
.af-stack .af-unit:last-child::after {content:' 栈顶';font-size:11px;color:var(--af-accent)}
@media(max-width:560px){
 .dk-stage .dk-trace-vars {grid-template-columns:minmax(0,25%) minmax(0,1fr);font-size:13px}
 .af-scene .dk-cell {font-size:14px;padding:6px}
 .dk-stage .dk-trace-map {display:block}
 .dk-stage .dk-trace-map>dt {text-align:left}
}
@media(prefers-reduced-motion:no-preference){
 .dk-stage .af-change:not([data-key]) {animation:af-write .38s ease-out}
 @keyframes af-write {from{background-color:color-mix(in srgb,var(--dk-warn) 32%,var(--dk-panel))}}
}
`);
  document.head.appendChild(style);

  function markBefore(node, old) {
    if (old === undefined) return;
    node.classList.add("af-change");
    const label = String(old);
    if (label.length <= 18) node.dataset.before = label;
    else node.title = "上一帧 " + label;
  }

  // Keep the authored text (including separators) intact and match named fields
  // across frames even when another field is inserted ahead of them.
  function fieldOf(value) {
    const match = /^([^=<>≤≥:]+[=:]|[a-zA-Z]+@|(?:栈|窗口)(?=\[)|(?:前终点|新起点|长度|平均|岛数|当前|队列|距离|余数|候选|左|右|差|合计|分量|输出|返回|栈顶|栈底|列|行|头|尾|分|计|需|累计|上色|本色|总价|最小|结果|打印|哨兵|因子|配对|已扫|朝向|角|边|选|深度|胜者)\s*(?=[+−\dA-Za-z]))(.+)$/.exec(value);
    return match && !/[→↔×+]/.test(match[1]) ? [match[1], match[2]] : ["", value];
  }

  function entries(values) {
    const counts = new Map();
    return values.map(value => {
      const [field, body] = fieldOf(value);
      const id = field ? "field:" + field : "literal:" + value;
      const count = counts.get(id) || 0;
      counts.set(id, count + 1);
      return {key: id + ":" + count, field, body, value};
    });
  }

  function expression(body) {
    const row = el("span", "af-expr");
    const edge = /^(.+?)(→|↔|←)(.+)$/.exec(body);
    if (edge) {
      row.classList.add("af-link");
      row.append(el("span", "af-piece", edge[1]), el("span", "af-op", edge[2]),
                 el("span", "af-piece", edge[3]));
    } else if (/^[\[{].*[\]}]$/.test(body) || /^[+−\d]+(?:,[+−\d]+)+$/.test(body)) {
      for (const token of body.split(/([,{}\[\]])/).filter(Boolean)) {
        row.appendChild(el("span", /^[,{}\[\]]$/.test(token) ? "af-field" : "af-piece", token));
      }
    } else if (/^[+\-]{3,}$/.test(body) || [186, 249, 269, 411, 425].includes(execution.id) && /^[a-z01]{2,8}$/.test(body)) {
      for (const char of body) row.appendChild(el("span", "af-piece", char));
    } else {
      for (const token of body.split(/([×=<>≤≥✓])/).filter(Boolean)) {
        row.appendChild(el("span", /^[×=<>≤≥✓]$/.test(token) ? "af-op" : "", token));
      }
    }
    return row;
  }

  function matrix(rows, active, filled) {
    const board = el("div", "af-matrix");
    board.style.setProperty("--af-cols", Math.max(...rows.map(row => row.length)));
    rows.forEach((row, r) => row.forEach((v, c) => {
      const cls = active(r, c) ? " af-change" : filled(r, c) ? " af-main" : "";
      const node = keyed("span", "board:" + r + ":" + c, "af-unit" + cls, v);
      node.title = "[" + r + ", " + c + "]";
      board.appendChild(node);
    }));
    return board;
  }

  function intervals(frame) {
    const read = cells => cells.flatMap(v => {
      const m = /^(工作|空闲)?\[(\d+),(\d+)\]$/.exec(v);
      return m ? [[+m[2], +m[3], m[1]]] : [];
    });
    const source = read(example.frames[0].cells);
    if (!source.length) return;
    const left = Math.min(...source.map(x => x[0]));
    const span = Math.max(...source.map(x => x[1])) - left;
    if (!span) return;
    const plot = el("div", "af-range");
    const end = frame.cells.find(v => v.startsWith("前终点"))?.slice(3);
    const start = frame.cells.find(v => v.startsWith("新起点"))?.slice(3);
    const rows = frame.index ? source.concat(read(frame.cells)) : source;
    rows.forEach(([a, b, label], i) => {
      const track = el("div", "af-track");
      const focus = i >= source.length || b === Number(end) || a === Number(start);
      const bar = keyed("b", "range:" + i, focus ? "af-overlap" : "", a + "–" + b);
      bar.style.left = (a - left) * 100 / span + "%";
      bar.style.width = (b - a) * 100 / span + "%";
      if (label === "空闲") bar.className = "af-confirm";
      track.appendChild(bar);
      plot.appendChild(track);
    });
    return plot;
  }

  // These diagrams have problem-specific coordinate systems. Use only bounds
  // and positions recorded in the worked example, never the Python case input.
  function diagram(frame) {
    const {cells, index, state} = frame;
    const first = example.frames[0].cells;
    const history = example.frames.slice(0, index + 1);
    switch (execution.id) {
      case 186: {
        const before = index ? frame.prior : state.split(" → ")[0].split(" ");
        if (before.length !== cells.length) return;
        const row = el("div", "af-fold");
        before.forEach((word,i) => row.appendChild(el("b",
          !index || word !== cells[i] ? "af-turn" : "", word)));
        row.appendChild(el("span", "af-caption", index ? "逐词反转 ↓" : "整段反转 ↓"));
        return row;
      }
      case 255: case 426: case 772: {
        const row = el("div", "af-row");
        for (const cell of cells) {
          const match = /^(栈|nums|ops):?\[(.+)\]$/.exec(cell);
          if (!match) continue;
          const stack = el("div", "af-stack");
          match[2].split(",").forEach((v,i) => {
            stack.appendChild(keyed("span", "stack:" + match[1] + i, "af-unit", v));
          });
          row.append(el("span", "af-caption", match[1]), stack);
        }
        return row.childElementCount ? row : undefined;
      }
      case 243: case 244: case 245: {
        const positions = new Map();
        for (const cell of cells) {
          const match = /^(\w+)(?:@(\d+)|:\[([\d,]+)\])$/.exec(cell);
          if (!match) continue;
          for (const pos of (match[2] || match[3]).split(",")) positions.set(+pos, match[1]);
        }
        const last = Math.max(...positions.keys());
        if (!positions.size || last > 20) return;
        const row = el("div", "af-row");
        for (let i = 0; i <= last; i++) {
          const cell = unit("distance", i, positions.get(i) || "·", []);
          if (positions.has(i)) cell.classList.add("af-main");
          row.appendChild(cell);
        }
        return row;
      }
      case 253: {
        const meetings = Array.from(example.example.matchAll(/\[(\d+),(\d+)\]/g), m => [+m[1],+m[2]]);
        if (meetings.length !== example.frames.length) return;
        const start = meetings[0][0], span = Math.max(...meetings.map(pair => pair[1])) - start;
        if (span <= 0) return;
        const plot = el("div", "af-range");
        const rooms = new Map();
        for (const [i, step] of history.entries()) {
          const [a,b] = meetings[i];
          const name = step.cells.find(v=>v.endsWith(":" + b))?.split(":")[0];
          if (!name || !/^房\d+$/.test(name)) return;
          if (!rooms.has(name)) {
            const row = el("div", "af-room");
            const track = el("div", "af-track");
            row.append(el("span", "af-caption", name), track);
            plot.appendChild(row);
            rooms.set(name, track);
          }
          const bar = keyed("b","meeting:" + i, i === index ? "af-overlap" : "", a + "–" + b);
          bar.style.left = (a-start)*100/span + "%";
          bar.style.width = (b-a)*100/span + "%";
          rooms.get(name).appendChild(bar);
        }
        return plot;
      }
      case 716: {
        const row = el("div", "af-row");
        const stack = el("div", "af-stack");
        const latest = index === 1 ? Number(cells[1]?.split("=")[1]) : -1;
        const rest = index < 2 ? first : cells.filter(v => first.includes(v));
        rest.forEach((v, i) => stack.appendChild(keyed("span", "maxstack:" + v,
          i === latest ? "af-unit af-change" : "af-unit", v)));
        row.append(stack, el("span","af-caption", index === 1 ? "↑ 优先移除靠近栈顶的最大值" : "↑ 栈顶"));
        return row;
      }
      case 727: case 1176: {
        const string = execution.id === 727;
        const items = string ? example.example.match(/源串 (\w+)/)?.[1]?.split("") :
          example.example.match(/\[([\d,]+)\]/)?.[1].split(",");
        if (!items) return;
        const last = string ? Number(cells[0].split("=")[1]) : index + Number(example.example.match(/k=(\d+)/)?.[1]) - 1;
        const len = string ? Number(cells.find(v => /^ab:\d+$/.test(v))?.split(":")[1] || 1) : last-index+1;
        if (!Number.isInteger(last) || !items[last]) return;
        const row = el("div", "af-source");
        items.forEach((item,i) => {
          const node = unit("source",i,item,[]);
          if (i <= last && i > last-len) node.classList.add(i === last ? "af-change" : "af-main");
          row.appendChild(node);
        });
        return row;
      }
      case 774: {
        const ends = example.example.match(/位于 (\d+) 和 (\d+)/);
        const d = Number(cells[0].split("=")[1]);
        if (!ends || !(d > 0)) return;
        const a = +ends[1], b = +ends[2], segments = Math.ceil((b-a)/d);
        if (segments < 1 || segments > 6) return;
        const plot = el("div","af-range");
        const row = el("div","af-stations");
        for (let j=0; j<=segments; j++) {
          const inner = j && j<segments;
          row.appendChild(keyed("span", "station:" + (a+j*d),
            inner ? "af-unit af-change" : "af-unit", String(a+j*(b-a)/segments)));
        }
        plot.append(el("div","af-caption","等分示例，标色位置需要增设站点"),row);
        return plot;
      }
      case 256: {
        const rows = Array.from(example.example.matchAll(/\[([\d,]+)\]/g),m=>m[1].split(",").map(Number));
        if (rows.length !== 2 || rows.some(r=>r.length!==3)) return;
        const table = el("div","af-range");
        rows.forEach((values,r)=>{
          const line=el("div","af-source");
          values.forEach((value,c)=>{
            const node=unit("paint:"+r,c,value,[]);
            if (index===1 && r===0 && c===0) node.classList.add("af-muted");
            if (index>0 && ((r===0 && c===1)||(r===1 && !c))) node.classList.add(index===1?"af-main":"af-confirm");
            line.appendChild(node);
          });
          table.appendChild(line);
        });
        return table;
      }
      case 252: case 759:
        return intervals(frame);
      case 259: {
        const row = el("div", "af-row");
        for (const cell of cells) {
          const match = /^nums\[([ilr])\]=(.+)$/.exec(cell);
          if (!match) continue;
          if (row.childElementCount) row.appendChild(el("span", "af-flow", "+"));
          const term = keyed("span", "operand:" + match[1], "af-unit", match[2]);
          term.dataset.pin = match[1];
          row.appendChild(term);
        }
        const total = state.match(/(?:总和 |=)([−\d]+)/);
        if (total) row.append(el("span", "af-flow", "="), el("span", "af-unit af-main", total[1]));
        return row;
      }
      case 353: {
        const positions = /格子按 ([\d、]+) 编号/.exec(example.frames[0].state);
        if (!positions) return;
        const row = el("div", "af-row");
        positions[1].split("、").forEach(pos => {
          const role = cells.find(v => v === "头" + pos || v === "尾" + pos)?.[0];
          const tile = el("span", "af-unit");
          tile.append(el("small", null, pos), role ? keyed("b", "snake:" + role,
            role === "头" ? "af-change" : "af-main", role) : el("span", null, "·"));
          row.appendChild(tile);
        });
        return row;
      }
      case 708: {
        const row = el("div", "af-row");
        const chain = index ? state.match(/\d+(?:→\d+)+/)?.[0].split("→") : first.slice(0,2).map(v => v.split("=")[1]);
        if (!chain) return;
        chain.forEach((v,i) => {
          if (i) row.appendChild(el("span", "af-flow", "→"));
          row.appendChild(el("span", "af-unit" + (v === chain[0] ? " af-main" : ""), v));
        });
        return row;
      }
      case 1265: {
        if (!state.includes("压入")) return;
        const stack = el("div", "af-stack");
        cells.forEach(v => stack.appendChild(keyed("span", "stack:" + v, "af-unit", v)));
        const row = el("div", "af-row");
        row.appendChild(stack);
        return row;
      }
      case 348: {
        const moves = history.map(f => /^\((\d+),(\d+)\):([12])$/.exec(f.cells[0]));
        if (moves.some(m => !m || +m[1] > 1 || +m[2] > 1)) return;
        const rows = [["·", "·"], ["·", "·"]];
        moves.forEach(([, r, c, v]) => rows[r][c] = v);
        const last = moves.at(-1);
        return matrix(rows, (r,c) => r === +last[1] && c === +last[2], (r,c) => rows[r][c] !== "·");
      }
      case 711: {
        const points = new Set(cells.filter(v => /^\(\d+,\d+\)$/.test(v)));
        if (!points.size) return;
        const coords = [...points].map(v => v.match(/\d+/g).map(Number));
        const rows = Array.from({length: 1 + Math.max(...coords.map(p => p[0]))},
          () => Array(1 + Math.max(...coords.map(p => p[1]))).fill(""));
        const land = (r,c) => points.has("(" + r + "," + c + ")");
        return matrix(rows, (r,c) => land(r,c) && !frame.prior.includes("(" + r + "," + c + ")"), land);
      }
      case 302: case 750: {
        const rows = first.slice(0, 2).map(v => [...v.split(":").at(-1).replaceAll(",", "")]);
        const point = first[2]?.match(/黑点\((\d+),(\d+)\)/);
        return matrix(rows, (r,c) => point ? r === +point[1] && c === +point[2] :
          index > 0 && rows.every(row => row[c] === "1"), (r,c) => rows[r][c] === "1");
      }
      case 723: {
        const rows = cells.map(v => v.split(","));
        if (rows.every(row => row.length > 1)) return matrix(rows, () => false, (r,c) => rows[r][c] !== "0");
        if (index === 1) return matrix(rows, r => r < 2, () => false);
        break;
      }
      case 340: {
        const bounds = /l=(\d+)，r=(\d+)/.exec(state);
        if (!bounds) return;
        const row = el("div", "af-row");
        const chars = cells.filter(v => v.length === 1);
        if (chars.length !== +bounds[2] - +bounds[1] + 1) return;
        chars.forEach((v,i) => row.appendChild(unit("window", +bounds[1] + i, v,
          [i === 0 && "l", i === chars.length - 1 && "r"].filter(Boolean))));
        return row;
      }
      case 755: {
        const row = el("div", "af-height");
        const [name, pos] = cells[0].split("=");
        cells.slice(1).forEach((v,i) => {
          const bar = keyed("span", "height:" + i, "af-unit", v);
          bar.style.setProperty("--af-h", (+v * 12) + "px");
          if (i === +pos) bar.dataset.pin = name;
          if (frame.prior.length && frame.prior[i+1] !== v) bar.classList.add("af-change");
          row.appendChild(bar);
        });
        return row;
      }
    }
  }

  function renderScene(frame) {
    const scene = el("div", "af-scene");
    const picture = diagram(frame);
    if (picture) scene.appendChild(picture);
    const cells = el("div", "dk-cells");
    const old = new Map(entries(frame.prior).map(item => [item.key, item]));
    const items = entries(frame.cells);
    const slots = [280, 286, 305, 370].includes(execution.id);
    const pointer = [280,293].includes(execution.id) && /i=(\d+)/.exec(frame.state + " " + frame.cells.join(" "));
    items.forEach(({key, field, body, value}, i) => {
      const prev = old.get(key);
      old.delete(key);
      const fixed = slots && execution.id !== 280 && !field;
      const node = keyed("span", fixed ? "slot:" + i : "scene:" + key, "dk-cell");
      if (field) node.appendChild(el("span", "af-field", field));
      const expr = expression(body);
      node.appendChild(expr);
      if (prev && prev.body !== body) markBefore(node, prev.body);
      else if (frame.index && !prev && !fixed) node.classList.add("af-change");
      else if (!frame.index && (field || /[↔→]/.test(value) || execution.id === 186)) node.classList.add("af-main");
      if (execution.id === 186 && frame.index === example.frames.length - 1 && prev) node.classList.add("af-confirm");
      if (execution.id === 286 && value === "0") node.classList.add("af-confirm");
      if (execution.id === 305 && value === "地" && !node.classList.contains("af-change")) node.classList.add("af-main");
      if (/^(true|返回.+|胜者.+)$|✓$/.test(value)) node.classList.add("af-confirm");
      if (slots && !field && !value.startsWith("重复")) {
        node.dataset.slot = i;
        if (pointer && +pointer[1] === i) node.dataset.pin = "i";
        if (frame.prior.length && frame.prior[i] !== value) {
          if (execution.id === 280) node.classList.add("af-change");
          else markBefore(node, frame.prior[i]);
        }
      }
      if (execution.id === 293 && pointer && /^[+-]+$/.test(body)) {
        [...expr.children].slice(+pointer[1], +pointer[1] + 2).forEach(n => n.classList.add("af-change"));
      }
      cells.appendChild(node);
    });
    scene.appendChild(cells);
    if (!slots && !picture && old.size && old.size < frame.prior.length) {
      const gone = el("div", "af-gone", "上帧独有");
      old.forEach(item => gone.appendChild(el("del", null, item.value)));
      scene.appendChild(gone);
    }
    return scene;
  }

  function unit(path, index, value, pins) {
    const cell = keyed("span", path + ":" + index, "af-unit");
    cell.append(el("small", null, String(index)), el("span", null, value));
    if (pins.length) cell.dataset.pin = pins.join(" · ");
    return cell;
  }

  // Python line events precede evaluation. Only resolve simple subscripts;
  // don't evaluate source, infer aliases, or predict a branch or a write.
  function references(frame) {
    const refs = new Map();
    const add = (name, index, label) => {
      const key = text([name, ...index]);
      if (!refs.has(key)) refs.set(key, new Set());
      refs.get(key).add(label);
    };
    const {locals} = frame;
    const source = (frame.statement || frame.line).split("#")[0];
    const indexOf = (token, arr) => {
      const n = /^-?\d+$/.test(token) ? Number(token) : locals[token];
      if (!Number.isInteger(n) || !Array.isArray(arr) && typeof arr !== "string") return;
      const length = typeof arr === "string" ? [...arr].length : arr.length;
      if (n < length && n >= -length) return n < 0 ? n + length : n;
    };
    if (!frame.returning && !Object.hasOwn(locals, "产出")) {
      for (const [, name, x, y] of source.matchAll(/(?<![\w.])([A-Za-z_]\w*)\[(-?\d+|[A-Za-z_]\w*)\](?:\[(-?\d+|[A-Za-z_]\w*)\])?/g)) {
        const arr = locals[name];
        const i = indexOf(x, arr);
        if (i === undefined) continue;
        const j = y && indexOf(y, arr[i]);
        if (y && j !== undefined) add(name, [i, j], x + "," + y);
        else if (!y) add(name, [i], x);
      }
    }
    // Retain known cursor positions between reads for these implementations.
    const cursors = {
      1: ["nums","index"], 3: ["s","left","right"], 11: ["height","left","right"],
      15: ["nums","i","left","right"], 42: ["height","left","right"],
      75: ["nums","index","left","right"], 76: ["s","left","right"],
      238: ["nums","i"], 283: ["nums","slow","index"], 438: ["s","right"],
      739: ["temperatures","i"]
    };
    const [name, ...names] = cursors[execution.id] || [];
    for (const token of names) {
      const index = indexOf(token, locals[name]);
      if (index !== undefined && locals[token] >= 0) add(name, [index], token);
    }
    return (...path) => [...(refs.get(text(path)) || [])];
  }

  function difference(node, value, old, added) {
    if (old !== undefined && text(value) !== text(old)) markBefore(node, text(old));
    else if (added) node.classList.add("af-change");
  }

  function showValue(value, old, path, pins) {
    if (value && Array.isArray(value.$set) && typeof value.$size === "number") {
      const set = el("span", "af-set", "{");
      const prior = old?.$set?.map(text);
      value.$set.forEach((item, i) => {
        if (i) set.append(", ");
        set.appendChild(el("span", prior && !prior.includes(text(item)) ? "af-change" : "af-piece", text(item)));
      });
      set.append(value.$size > value.$set.length ? ", …}" : "}");
      return set;
    }
    if (Array.isArray(value)) {
      const prev = Array.isArray(old) ? old : undefined;
      if (value.length && value.every(Array.isArray)) {
        const table = el("table", "dk-trace-grid");
        value.forEach((row, i) => {
          const tr = el("tr");
          row.forEach((cell,j) => {
            const td = keyed("td", path + ":" + i + ":" + j, "", text(cell));
            td.title = "[" + i + "][" + j + "]";
            const labels = pins(i,j);
            if (labels.length) td.dataset.pin = labels.join(" · ");
            if (pins(i).length) td.classList.add("af-current");
            if (cell === true) td.classList.add("af-confirm");
            difference(td, cell, prev?.[i]?.[j], prev && j >= (prev[i]?.length ?? 0));
            tr.appendChild(td);
          });
          table.appendChild(tr);
        });
        return table;
      }
      const strip = el("ol", "dk-trace-strip");
      value.forEach((item, i) => {
        const cell = keyed("li", path + ":" + i, "");
        cell.append(el("small", null, String(i)), el("span", null, text(item)));
        const labels = pins(i);
        if (labels.length) cell.dataset.pin = labels.join(" · ");
        difference(cell, item, prev?.[i], prev && i >= prev.length);
        strip.appendChild(cell);
      });
      if (!value.length) strip.appendChild(el("li", null, "[]"));
      return strip;
    }
    if (value && typeof value === "object" && Object.keys(value).length) {
      const pairs = el("dl", "dk-trace-map");
      Object.entries(value).forEach(([key, item]) => {
        const cell = el("dd");
        const before = old && Object.hasOwn(old,key) ? old[key] : undefined;
        cell.appendChild(showValue(item, before, path + "/" + text(key), () => []));
        pairs.append(el("dt", old && before === undefined ? "af-change" : "", key), cell);
      });
      return pairs;
    }
    const scalar = keyed("span", path, "af-value", text(value));
    difference(scalar, value, old);
    if (value === true) scalar.classList.add("af-confirm");
    return scalar;
  }

  function drawNode(value, previous, key) {
    const tree = el("div", "af-node");
    if (!value || !Object.hasOwn(value,"val")) {
      tree.appendChild(el("span", "af-unit", text(value)));
      return tree;
    }
    const root = keyed("span", key, "af-unit af-main", text(value.val));
    difference(root, value.val, previous?.val);
    tree.appendChild(root);
    const edges = el("div", "af-branch");
    for (const name of ["left", "right", "next"]) {
      if (!Object.hasOwn(value,name)) continue;
      const branch = el("div");
      const arrow = el("small", "af-caption", {left:"↗ L",right:"↘ R",next:"→"}[name]);
      if (previous && text(previous[name]) !== text(value[name])) arrow.classList.add("af-change");
      branch.append(arrow, drawNode(value[name], previous?.[name], key + "/" + name));
      edges.appendChild(branch);
    }
    if (edges.childElementCount) tree.appendChild(edges);
    return tree;
  }

  function renderFocus(frame, refs) {
    const scene = el("div", "af-scene");
    const values = Object.entries(frame.locals);
    const old = frame.previous?.locals;
    for (const [name, value] of values) {
      if (typeof value === "string" && value.length && [...value].some((_,i) => refs(name,i).length)) {
        const row = el("div", "af-row");
        row.appendChild(el("span", "af-caption", name));
        [...value].forEach((ch,i) => row.appendChild(unit("str:" + name, i, ch === " " ? "␣" : ch, refs(name,i))));
        scene.appendChild(row);
      }
    }
    const nodes = values.filter(([,v]) => v && Object.hasOwn(v,"val") &&
      ["left","right","next"].some(k => Object.hasOwn(v,k)));
    const focus = nodes.find(([name]) => frame.line.split(/\W+/).includes(name)) || nodes[0];
    if (focus) {
      const [name, value] = focus;
      const row = el("div", "af-row");
      row.append(el("span", "af-caption", name), drawNode(value, old?.[name], "node:" + name));
      scene.appendChild(row);
    }
    return scene;
  }

  function renderVariables(frame, stage) {
    const refs = references(frame);
    const focus = renderFocus(frame, refs);
    if (focus.childElementCount) stage.appendChild(focus);
    const variables = el("dl", "dk-trace-vars");
    const old = frame.previous?.locals;
    for (const [name, value] of Object.entries(frame.locals)) {
      const label = el("dt", null, name);
      const before = old && Object.hasOwn(old,name) ? old[name] : undefined;
      if (frame.changed.includes(name)) {
        label.appendChild(el("small", "dk-trace-change", before === undefined ? "新出现" : "已变"));
      }
      const cell = el("dd");
      const visual = showValue(value, before, "var:" + frame.method + "/" + name, (...path) => refs(name,...path));
      if (name === "height" && Array.isArray(value) && value.length && value.every(v => Number.isFinite(v) && v >= 0)) {
        const scale = 58 / Math.max(1, ...value);
        visual.classList.add("af-bars");
        value.forEach((v,i) => visual.children[i].style.setProperty("--af-h", v * scale + "px"));
      }
      cell.appendChild(visual);
      if (name === "返回" || name === "产出") label.classList.add("af-confirm");
      variables.append(label, cell);
    }
    stage.appendChild(variables);
  }

  function showParameters(frame) {
    const input = "input" in frame;
    const args = input ? frame.input.split("\n").map(line => {
      try { return JSON.parse(line); } catch { return undefined; }
    }) : [frame.output];
    const list = el("dl", "af-io");
    args.forEach((value,i) => {
      if (!Array.isArray(value) || !value.length || value.length > 40 || text(value).length > 700) return;
      const cell = el("dd");
      cell.appendChild(showValue(value, undefined, "io:" + i, () => []));
      list.append(el("dt", null, input ? "第 " + (i+1) + " 行" : "输出"), cell);
    });
    return list;
  }

  kit.mount({
    no: execution.id,
    title: execution.title,
    tag: example ? example.tag : "Python 用例回放",
    sizes: cases,
    sizeLabel: "演示输入",
    build(ctx, selected) {
      selected = selected || cases[0];
      if (selected.steps) {
        ctx.step("按顺序读入各行参数，再调用题解中的 Python 实现。", {input: selected.input});
        let previous = null;
        selected.steps.forEach(([position, lineNo, method, locals, returning]) => {
          const line = execution.lines[lineNo];
          const statement = execution.statements?.[lineNo];
          const changed = previous && previous.method === method ? Object.keys(locals).filter(
            key => text(previous.locals[key]) !== text(locals[key])) : [];
          const why = Object.hasOwn(locals, "产出") ? method + " 产出一个值，保留游标供下次继续。" :
            explain(statement ? statement.trim().replace(/\s*\n\s*/g, " ") : line, returning, method);
          ctx.step(why, {
            position, count: selected.count, method, lineNo, line, statement, locals, changed, returning,
            previous: previous?.method === method ? previous : null
          }, {phase: returning ? "recursive_return" : "visit"});
          previous = {method, locals, position};
        });
        ctx.step("此输入运行结束，输出与该用例的预期值一致。", {output: selected.output}, {phase: "done"});
        return;
      }
      example.frames.forEach((frame, index) => {
        ctx.step(frame.why, {...frame, index, prior: example.frames[index - 1]?.cells || [], example: example.example}, {phase: index === example.frames.length - 1 ? "done" : "update"});
      });
    },
    render(frame, stage) {
      if ("input" in frame || "output" in frame) {
        const input = "input" in frame;
        stage.appendChild(el("h2", "dk-head", input ? "输入参数" : "判题输出"));
        const preview = showParameters(frame);
        if (preview.childElementCount) stage.appendChild(preview);
        stage.appendChild(el("pre", "dk-trace-code", input ? frame.input : text(frame.output)));
        return;
      }
      if (frame.locals) {
        stage.append(kit.el("h2", "dk-head", frame.method + " · 第 " + frame.lineNo + " 行"),
                     kit.el("pre", "dk-trace-code", frame.line),
                     kit.el("p", "dk-note", "执行位置 " + frame.position + " / " + frame.count +
                       (frame.previous && frame.position - frame.previous.position > 1 ? "（对比位置 " + frame.previous.position + "）" : "")));
        if (frame.statement) {
          stage.append(kit.el("h3", "dk-note", "完整 Python 语句"),
                       kit.el("pre", "dk-trace-code", frame.statement));
        }
        renderVariables(frame, stage);
        return;
      }
      stage.appendChild(kit.el("p", "dk-note", frame.example));
      stage.appendChild(kit.el("h2", "dk-head", frame.label));
      stage.append(renderScene(frame), kit.el("p", "dk-log", frame.state));
      if (frame.code?.length) {
        stage.append(kit.el("h3", "dk-note", "对应 Python 代码"),
                     kit.el("pre", "dk-trace-code", formatExcerpt(frame.code)));
      }
    }
  });

  const statePanel = document.querySelector(".dk-stage");
  statePanel.tabIndex = 0;
  statePanel.setAttribute("role", "region");
  statePanel.setAttribute("aria-label", "当前步骤的算法状态");

  function reportHeight() {
    if (parent !== window) {
      parent.postMessage({type: "hot100:visual-height", height: document.body.offsetHeight}, "*");
    }
  }
  new ResizeObserver(reportHeight).observe(document.body);
  window.addEventListener("message", event => {
    if (event.source === parent && event.data?.type === "hot100:measure") reportHeight();
  });
})();
