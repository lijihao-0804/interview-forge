(() => {
  "use strict";

  let serial = 0;

  function history(data) {
    const rows = new Map((Array.isArray(data.activity) ? data.activity : [])
      .filter(row => row?.date).map(row => [row.date, row]));
    // Use calendar dates from the server, independent of the browser timezone.
    const end = Date.parse((data.today || [...rows.keys()].sort().pop()) + "T00:00:00Z");
    if (!Number.isFinite(end)) return [];
    return Array.from({length: 365}, (_, i) => {
      const date = new Date(end - (364 - i) * 86400000).toISOString().slice(0, 10);
      const row = rows.get(date);
      const count = key => Number.isSafeInteger(row?.[key]) && row[key] > 0 ? row[key] : 0;
      const viewed = count("viewed"), rounds = count("rounds"), submits = count("submits");
      return {date, viewed, rounds, submits, solved: count("newly_solved"),
        volume: viewed + rounds + submits, label: date.slice(5).replace("-", "/")};
    });
  }

  function trend(card, year) {
    const id = "ci-fill-" + ++serial;
    card.innerHTML = `
      <div class="ci-head"><h2>学习趋势</h2>
        <div class="ci-period" role="group" aria-label="趋势范围">
          ${[7,30,90].map(n => `<button type="button" value="${n}">${n} 天</button>`).join("")}
        </div>
      </div>
      <div class="ci-readout"></div>
      <div class="ci-plot">
        <div class="ci-grid"></div>
        <svg viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
          <defs><linearGradient id="${id}" x2="0" y2="1">
            <stop stop-color="currentColor" stop-opacity=".23"/>
            <stop offset="1" stop-color="currentColor" stop-opacity=".015"/>
          </linearGradient></defs>
          <path fill="url(#${id})"/>
          <path class="ci-line" stroke="currentColor"/>
          <path class="ci-line" stroke="var(--ci-mint)"/>
        </svg>
        <div class="ci-guide"><i></i><i></i></div>
        <input type="range" min="0" aria-label="按日查看学习趋势">
        <div class="ci-axis"></div>
      </div>
      <div class="ci-empty"></div>`;
    const get = s => card.querySelector(s);
    const plot = get(".ci-plot"), range = get("input"), guide = get(".ci-guide");
    const buttons = card.querySelectorAll("button");
    let days, top;
    function select(index) {
      const d = days[index];
      range.value = index;
      range.setAttribute("aria-valuetext", `${d.date} 浏览 ${d.viewed}，完成 ${d.rounds}`);
      get(".ci-readout").innerHTML = `<time>${d.label}</time><span>浏览 <b>${d.viewed}</b></span><span>完成 <b>${d.rounds}</b></span>`;
      guide.style.left = 100 * index / (days.length - 1) + "%";
      guide.firstChild.style.top = 100 * (1 - d.viewed / top) + "%";
      guide.lastChild.style.top = 100 * (1 - d.rounds / top) + "%";
    }
    function draw(n) {
      buttons.forEach(b => b.setAttribute("aria-pressed", Number(b.value) === n));
      days = year.slice(-n);
      const peak = Math.max(0, ...days.map(d => Math.max(d.viewed, d.rounds)));
      plot.hidden = get(".ci-readout").hidden = !peak;
      get(".ci-empty").hidden = !!peak;
      if (!peak) {
        get(".ci-empty").textContent = year.length ? `近 ${n} 天暂无浏览或完成记录` : "暂无趋势数据";
        return;
      }
      top = Math.ceil(peak / 4) * 4;
      get(".ci-grid").innerHTML = [4,3,2,1,0].map(i => `<span>${i * top / 4}</span>`).join("");
      const ticks = n === 7 ? 7 : 5;
      get(".ci-axis").innerHTML = Array.from({length:ticks}, (_, i) =>
        `<span style="left:${100*i/(ticks-1)}%">${days[Math.round(i*(n-1)/(ticks-1))].label}</span>`).join("");
      const line = key => "M" + days.map((d,i) => `${1000*i/(n-1)},${200*(1-d[key]/top)}`).join(" L");
      const [fill, views, rounds] = card.querySelectorAll("path");
      views.setAttribute("d", line("viewed"));
      fill.setAttribute("d", line("viewed") + " L1000,200 H0 Z");
      rounds.setAttribute("d", line("rounds"));
      range.max = n - 1;
      select(n - 1);
    }
    buttons.forEach(b => b.onclick = () => draw(Number(b.value)));
    range.oninput = () => select(range.valueAsNumber);
    range.onpointermove = e => {
      if (e.pointerType !== "mouse" || e.buttons) return;
      const rect = plot.getBoundingClientRect();
      select(Math.round(Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)) * (days.length - 1)));
    };
    draw(30);
  }

  function progress(card, problems, catalog) {
    // Dashboard omits untouched problems. Only the catalog defines membership.
    const groups = new Map();
    const seen = new Set();
    for (const entry of Array.isArray(catalog?.problems) ? catalog.problems : []) {
      const id = entry?.id;
      if (!Number.isSafeInteger(id) || seen.has(id)) continue;
      seen.add(id);
      const name = String(entry.category || "").trim() || "未分类";
      if (!groups.has(name)) groups.set(name, {name, passed: 0, total: 0});
      const group = groups.get(name);
      group.total++;
      if (problems?.[id]?.rounds > 0) group.passed++;
    }
    if (!groups.size) {
      card.hidden = true;
      return;
    }
    const items = Array.from(groups.values(), group => ({
      ...group, ratio: group.passed / group.total,
    })).sort((a,b) => b.ratio - a.ratio);
    card.innerHTML = `<div class="ci-head"><h2>专题进度</h2><button type="button" aria-expanded="false">全部专题</button></div>
      <div class="ci-caption">共 ${seen.size} 题 · ${items[0].passed ? "已通过 / 题数" : "暂无通过记录"}</div>
      <div class="ci-list"></div>`;
    const more = card.querySelector("button");
    const list = card.querySelector(".ci-list");
    for (const {name, passed, total, ratio} of items) {
      const row = document.createElement("div");
      row.innerHTML = `<span></span><div class="ci-track"><div class="${ratio === 1 ? "ci-full" : ""}" style="width:${ratio*100}%"></div></div><span><b>${passed}</b> / ${total}</span>`;
      row.firstElementChild.textContent = name;
      list.append(row);
    }
    more.hidden = items.length <= 5;
    more.onclick = () => {
      const open = card.classList.toggle("ci-open");
      list.tabIndex = open ? 0 : -1;
      list.scrollTop = 0;
      more.setAttribute("aria-expanded", open);
      more.textContent = open ? "收起专题" : "全部专题";
    };
  }

  function calendar(card, days) {
    card.innerHTML = `<div class="ci-head"><h2>年度学习热力图</h2>
      <div class="ci-scale" role="group" aria-label="活跃度图例">少 ${["0","1–2","3–5","6–9","10 以上"].map((v,i) =>
        `<i data-level="${i}" role="img" aria-label="活跃度 ${i} 级：浏览、完成与提交合计 ${v}" title="浏览、完成与提交合计 ${v}"></i>`).join("")} 多</div></div>`;
    if (!days.length) {
      card.insertAdjacentHTML("beforeend", '<div class="ci-empty">暂无学习记录</div>');
      return;
    }
    const start = (new Date(days[0].date).getUTCDay() + 6) % 7;
    const active = days.filter(d => d.volume).length;
    card.insertAdjacentHTML("beforeend", `
      <p class="ci-scroll-hint">左右滑动查看完整 53 周学习热力图</p>
      <div class="ci-calendar">
        <div class="ci-week"><span>一</span><span>三</span><span>五</span><span>日</span></div>
        <div class="ci-scroll" dir="rtl" tabindex="-1"><div class="ci-days" dir="ltr" role="group" aria-label="学习日期，左右切换周，上下切换天"></div></div>
      </div>
      <div class="ci-footer"><span>${active ? `近一年学习了 <b>${active}</b> 天` : "近一年暂无学习记录"}</span>
        <div role="status"></div></div>
      <p class="ci-cal-note">口径说明：热力图按滚动 365 天统计每日浏览、完成轮次与提交次数合计；年度报告按自然年统计学习时长、全部提交（含未通过）、首次通过与复习日志。</p>`);
    const grid = card.querySelector(".ci-days"), detail = card.querySelector('[role="status"]');
    const cells = [];
    let selected = days.length - 1;
    function choose(i, focus) {
      const prev = cells[selected];
      prev.tabIndex = -1;
      prev.setAttribute("aria-pressed", false);
      selected = i;
      const cell = cells[i];
      cell.tabIndex = 0;
      cell.setAttribute("aria-pressed", true);
      if (focus) cell.focus();
      const d = days[i];
      detail.innerHTML = `<time>${d.date}</time><span>浏览 <b>${d.viewed}</b></span><span>完成 <b>${d.rounds}</b></span><span>提交 <b>${d.submits}</b></span><span>首次通过 <b>${d.solved}</b> 题</span>`;
    }
    days.forEach((d,i) => {
      const col = Math.floor((start+i)/7) + 1;
      if (d.date.endsWith("-01") && col <= 51) {
        grid.insertAdjacentHTML("beforeend", `<span style="grid-area:1 / ${col} / 2 / span 3">${Number(d.date.slice(5,7))}月</span>`);
      }
      const cell = document.createElement("button");
      cell.type = "button";
      cell.tabIndex = -1;
      cell.style.gridArea = `${2+(start+i)%7} / ${col}`;
      cell.dataset.level = [1,3,6,10].filter(n => d.volume >= n).length;
      cell.title = `${d.date} 浏览 ${d.viewed}，完成 ${d.rounds}，提交 ${d.submits}，首次通过 ${d.solved} 题`;
      cell.setAttribute("aria-label", cell.title);
      cell.setAttribute("aria-pressed", false);
      cell.onclick = () => choose(i, false);
      grid.append(cell);
      cells.push(cell);
    });
    grid.onkeydown = e => {
      const delta = {ArrowLeft:-7, ArrowRight:7, ArrowUp:-1, ArrowDown:1, Home:-365, End:365}[e.key];
      if (!delta) return;
      e.preventDefault();
      choose(Math.max(0, Math.min(days.length-1, selected+delta)), true);
    };
    choose(selected, false);
  }

  window.CockpitInsights = {
    render(root, dashboard, catalog) {
      if (!root) return;
      const days = history(dashboard || {});
      root.classList.add("ci-insights");
      root.innerHTML = '<article class="ci-trend"></article><article class="ci-topics"></article><article class="ci-year"></article>';
      trend(root.children[0], days);
      progress(root.children[1], dashboard?.problems, catalog);
      calendar(root.children[2], days);
    }
  };
})();
