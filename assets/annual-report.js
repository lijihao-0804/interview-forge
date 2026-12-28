/* The reader keeps one active scene. The complete story remains printable. */
(function () {
  "use strict";
  const $ = selector => document.querySelector(selector);
  const $$ = selector => Array.from(document.querySelectorAll(selector));
  const edition = window.ForgeAnnual;
  const params = new URLSearchParams(location.search);
  const embedded = window !== parent && (params.get("embedded") === "1" || params.get("embed") === "1");
  const year = /^20\d{2}$/.test(params.get("year")) ? params.get("year") : edition.year();
  const app = $("#app"), picker = $("#pageSelect"), auto = $("#auto"), motion = $("#motionBtn");
  const systemMotion = matchMedia("(prefers-reduced-motion: reduce)");
  let still = systemMotion.matches, timer, index = -1, pages = [], user, report, recap, selectedMonth = 0;
  const sky = window.AnnualSky?.($("#sky"));
  const number = new Intl.NumberFormat("zh-CN", {maximumFractionDigits: 2});
  const fmt = n => number.format(Number(n) || 0);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
  const pad = n => String(n).padStart(2, "0");
  const date = iso => Number(iso.slice(5,7))+" 月 "+Number(iso.slice(8,10))+" 日";
  const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
  const count = n => `<span class="count" data-value="${Number(n)||0}">${fmt(n)}</span>`;
  const action = (name, title, symbol, cls = "primary") =>
    `<button type="button" data-act="${name}" class="${cls}">${title}${icon(symbol)}</button>`;
  const metric = (n, unit) => `<div class="metric" style="--digits:${Math.max(4,fmt(n).length)}">${count(n)}<small>${unit}</small></div>`;
  function clock(value) {
    const digits=[...value].map((s,i)=>{
      if (s===":") return "<i>:</i>";
      const reel=Array.from({length:6},(_,n)=>`<b>${(Number(s)+n)%10}</b>`).join("");
      return `<span class="numeral" style="--i:${i}"><span>${reel}</span></span>`;
    }).join("");
    return `<p class="time" role="img" aria-label="${esc(value)}">${digits}</p>`;
  }
  function duration(sec) {
    const hours = Math.floor(sec / 3600), minutes = Math.floor(sec / 60) % 60;
    return (hours ? hours+" 小时 " : "") + (minutes ? minutes+" 分钟" : !hours ? sec+" 秒" : "");
  }
  function facts(pairs) {
    return `<dl class="facts">${pairs.filter(([,v]) => v != null).map(([k, v]) =>
      `<div><dt>${k}</dt><dd>${typeof v === "number" ? count(v) : esc(v)}</dd></div>`).join("")}</dl>`;
  }
  const star = icon("spark");
  function chapter(id, title, copy, visual = "", extra = "") {
    return `<section class="scene ${id} ${extra}" data-id="${id}" data-title="${title}" aria-label="${title}" inert>
      <div class="spread"><div class="copy"><div class="kicker">${star}${title}</div>${copy}</div>
      ${visual ? `<div class="visual">${visual}</div>` : ""}</div></section>`;
  }
  const point = (angle, radius) => [Math.sin(angle) * radius, -Math.cos(angle) * radius];
  const xy = (i, n, r) => point(i / n * Math.PI * 2, r).map(v => +v.toFixed(2)).join(",");
  function months(days) {
    // One light per date, shared with the calendar for the handoff between scenes.
    return `<div class="orbit">
      <svg viewBox="-180 -180 360 360" role="img" aria-label="每个扇区代表一个月，每个亮点代表一天有学习记录">
      <defs><radialGradient id="band" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="141">
        <stop offset=".45" stop-color="#88dcff" stop-opacity=".02"/><stop offset="1" stop-color="#8bd9ff" stop-opacity=".2"/>
      </radialGradient></defs>
      ${[65,71,141,146].map((r,i)=>`<circle class="guide" r="${r}" stroke-dasharray="${i===3?'1 3':'none'}"/>`).join("")}
      ${days.map((v,i) => {
        const path = `M${xy(i-.46,12,70)}L${xy(i-.46,12,141)}A141 141 0 0 1 ${xy(i+.46,12,141)}L${xy(i+.46,12,70)}A70 70 0 0 0 ${xy(i-.46,12,70)}Z`;
        const [x,y] = xy(i,12,161).split(",");
        const last = new Date(Date.UTC(+year,i+1,0)).getUTCDate();
        const dots = Array.from({length:last},(_,n)=>{
          const key=year+"-"+pad(i+1)+"-"+pad(n+1);
          const lit=report.daily_calendar[key]>0;
          const [a,b]=xy(i+(n%4-1.5)*.202,12,78+Math.floor(n/4)*8.1).split(",");
          return `<circle class="orb-day${lit?' on':''}" data-date="${key}" cx="${a}" cy="${b}" r="${lit?2.75:1.45}"/>`;
        }).join("");
        return `<g class="month-beam" style="--i:${i}"><path d="${path}" fill="url(#band)"/>${dots}
          <text x="${x}" y="${y}" dy=".35em">${i+1}月</text></g>`;
      }).join("")}</svg>
      ${days.map((v,i) => {
        const [x,y]=point(i/6*Math.PI,32);
        return `<button class="month-hit" style="left:${50+x}%;top:${50+y}%;--angle:${30*i}deg" data-month="${i}" aria-label="${i+1} 月学习 ${v} 天"></button>`;
      }).join("")}
      <button type="button" class="dial-text" data-act="open-month" aria-live="polite">
        <span id="monthLabel"></span><b id="monthDays"></b><span id="monthTime"></span>
      </button>
    </div><p class="hint">选择月份，点圆心查看每天的记录</p>`;
  }

  function calendar(d, active, monthly) {
    const cells = Array.from({length:12}, (_,m) => {
      const offset = (new Date(Date.UTC(+year,m,1)).getUTCDay()+6)%7;
      const last = new Date(Date.UTC(+year,m+1,0)).getUTCDate();
      return `<button class="mini" style="--i:${m}" data-zoom="${m}" aria-label="放大 ${m+1} 月，学习 ${monthly[m]} 天">
        <span>${m+1} 月</span><span class="constellation">${"<i></i>".repeat(offset)}${Array.from({length:last},(_,n)=>{
          const dateKey = year+"-"+pad(m+1)+"-"+pad(n+1);
          const light = d.daily_calendar[dateKey] > 0;
          return `<i data-date="${dateKey}" class="day${light ? ' lit' : ''}${recap.streak.length>1 && recap.streak.includes(dateKey)?' streak':''}${d.daily_seconds?.[dateKey]>=3600?' bright':''}" style="--i:${m*4+n*.28}"></i>`;
        }).join("")}</span></button>`;
    }).join("");
    return chapter("calendar","学习日历",
      `<h2>${recap.streak.length>1 ? '最长连续学习' : '有学习记录的月份'}</h2>
      ${recap.streak.length>1 ? metric(recap.streak.length,"天") : metric(recap.months,"个月")}
      <p>${recap.streak.length>1 ? date(recap.streak[0])+' 到 '+date(recap.streak.at(-1))+'，<br>这段时间你每天都在学习。' :
        '第一条学习记录在 '+date(active[0])+'。'}</p>
      <p class="legend"><i></i>有记录${Object.values(d.daily_seconds||{}).some(n=>n>=3600)?'<i></i>满一小时':''}${recap.streak.length>1?'<i class="run"></i>最长连续':''}</p>`,
      `<div class="months">${cells}</div>
      <div id="zoom" hidden><div class="zoom-head">
        <button class="glass round" aria-label="上个月" data-shift="-1">${icon("back")}</button>
        <strong id="zoomMonth"></strong><button class="glass round" aria-label="下个月" data-shift="1">${icon("forward")}</button>
        <button class="all-months" data-act="overview">全部月份</button></div>
        <div id="dayGrid"></div><p id="dayDetail" aria-live="polite"></p>
      </div><p class="hint zoom-hint">点开一个月，查看每天的记录</p>`);
  }

  function tracks(d) {
    const rows = Object.entries(d.module_distribution||{}).sort((a,b)=>b[1]-a[1]);
    if (!rows.length) return "";
    const title = id => esc(d.module_titles?.[id] || id);
    const share = d.module_events ? Math.round(100*rows[0][1]/d.module_events) : null;
    return chapter("topics","学习方向",
      `<h2>你最常翻开的书</h2><p class="book-title">${title(rows[0][0])}</p>
      <p>浏览和完成记录共 <strong>${count(rows[0][1])}</strong> 次${share!=null?'，<br>占所有方向的 <strong>'+share+'%</strong>':''}。</p>
      ${facts([["学习方向",d.module_count?fmt(d.module_count)+" 个":null],["书架内容",d.total_contents?fmt(d.total_contents)+" 项":null],["Hot 100 题目",d.total_problems?fmt(d.total_problems)+" 道":null]])}`,
      `<ol class="ranking">${rows.slice(0,6).map(([id,val],i) =>
        `<li><div><span>${title(id)}</span><b>${fmt(val)} 次</b></div>
        <div class="track"><i style="--i:${i};width:${val/rows[0][1]*100}%"></i></div></li>`).join("")}</ol>
      ${rows.length>6?'<p class="hint">按浏览和完成次数展示前六个方向</p>':""}`);
  }
  function hours(d) {
    const bins = Array.from({length:24},(_,h)=>Number(d.hour_histogram?.[h])||0);
    const max = Math.max(...bins);
    if (!max) return "";
    const peak = bins.indexOf(max);
    const peakName=peak<5?"凌晨":peak<9?"清晨":peak<12?"上午":peak<17?"午后":peak<19?"傍晚":"夜间";
    return chapter("rhythm","学习时段",
      `<h2>最常学习的时刻</h2>${clock(pad(peak)+":00")}
      <p>${peakName}的这一小时，<br>你留下了 <strong>${fmt(max)}</strong> 次浏览和完成记录。</p>`,
      `<div class="spectrum">
      <p id="hourReadout" aria-live="polite"></p>
      <div class="histogram">${bins.map((v,i)=>
        `<button type="button" data-hour="${i}" aria-label="${i} 点 ${v} 次" class="${i===peak?'peak':''}">
          <i style="--i:${i};height:${v?Math.max(2,v/max*100):0}%"></i>${i%3===0?`<span>${pad(i)}</span>`:""}</button>`).join("")}</div>
      <div class="axis"><span>凌晨</span><span>上午</span><span>下午</span><span>晚上</span></div></div>`);
  }
  function submissions(d) {
    const s = d.submission_stats || {};
    const total = s.total || d.total_submissions;
    if (!total && !d.mock_exams) return "";
    if (!total) return chapter("ac","模拟考试",`<h2>这一年，你抽取了</h2>${metric(d.mock_exams,"次模拟题")}`);
    const rate = Math.max(0,Math.min(100,s.ac_rate??Math.round((s.ac||0)/total*100)));
    const maximum=Math.max(...recap.activity.map(m=>m.total));
    const trend=maximum ? `<div class="attempts">
      <div class="attempt-head"><span>每月提交</span><span>其中通过</span></div>
      <div class="columns">${recap.activity.map((m,i)=>`<button class="bar" data-attempt="${i}" style="--height:${m.total*100/maximum}%;--accepted:${m.total?m.ac*100/m.total:0}%;--i:${i}" aria-label="${i+1} 月提交 ${m.total} 次，通过 ${m.ac} 次">
        <i></i><span>${i+1}</span></button>`).join("")}</div>
      <p class="hint" id="attemptReadout" aria-live="polite"></p></div>` : "";
    return chapter("ac","提交战绩",
      `<h2>这一年，你提交了</h2>${metric(total,"次代码")}
      ${facts([["通过次数",s.ac || 0],["最快通过",s.fastest_ms!=null?s.fastest_ms+" ms":null],["模拟出题",d.mock_exams||null]])}
      <p class="languages">${(s.languages||[]).map(l=>`<span>${esc(l.name)}　${fmt(l.count)} 次</span>`).join("")}</p>`,
      `<div class="gauge${trend?' condensed':''}"><svg viewBox="-170 -170 340 340" aria-hidden="true">
        <circle class="guide" r="150"/><circle class="guide" r="91" stroke-dasharray="1 3"/>
        <circle r="117" fill="none" stroke="#9cbfff33" stroke-width="35" stroke-dasharray="2.45 4.9"/>
        <circle class="ticks" r="117" pathLength="100" stroke-dasharray=".38 .62" stroke-width="35" fill="none" transform="rotate(-90)" stroke="#ffdc98" mask="url(#progress)"/>
        <mask id="progress"><circle class="sweep" r="117" pathLength="100" stroke-dasharray="${rate} 100" stroke="white" stroke-width="39" fill="none"/></mask>
      </svg><div class="dial-text"><b>${count(rate)}<small>%</small></b><span>提交通过率</span></div></div>${trend}`);
  }
  function memory(d) {
    const m = d.memory_stats||{};
    if (!d.total_reviews && !d.favorites && !m.cards) return "";
    const cards = [
      ["复习次数",d.total_reviews,"次","每次回顾，都给记忆多一次机会。"],
      ["复习过的卡片",m.cards,"张","同一张卡反复复习，只计一张。"],
      ["今年加入的收藏",d.favorites,"条","那些想再看一遍的题目与章节。"],
      ["平均记忆稳定性",m.avg_stability,"天","根据年内最后一次复习估算，衡量记忆能维持多久。"]
    ].filter(([,v])=> v>0);
    return chapter("review","复习与收藏",
      `<h2>读过的，再读一遍。</h2><p>${d.total_reviews?'你在这一年复习了 '+fmt(d.total_reviews)+' 次。':'你把喜欢的内容收进了收藏。'}<br>${m.cards?'有 '+fmt(m.cards)+' 张卡片陪你走过这一年。':''}</p>`,
      `<div class="stack">${cards.map(([label,n,unit,tip],i)=>`<div class="paper" data-paper="${i}" style="--digits:${Math.max(4,fmt(n).length)}">
      ${star}<h3>${label}</h3><strong>${fmt(n)} <small>${unit}</small></strong><p>${tip}</p><em>${pad(i+1)} / ${pad(cards.length)}</em></div>`).join("")}</div>
      ${cards.length>1 ? action("flip","翻看下一张","restart","text-btn"):""}`);
  }
  function keywords(d) {
    const words=(d.top_keywords||[]).filter(w=>w.keyword && w.count>0).slice(0,6);
    if (!words.length) return "";
    const coords=[[52,42],[21,22],[75,17],[87,66],[48,84],[12,66]];
    const points=coords.slice(0,words.length).map(([x,y])=>x+","+y).join(" ");
    return chapter("keywords","搜索足迹",
      `<h2>${d.search_count?'你在这里搜索了':'哪些问题让你好奇？'}</h2>
      ${d.search_count?metric(d.search_count,"次"):""}
      <p>${d.keyword_count?'一共搜过 <strong>'+fmt(d.keyword_count)+'</strong> 个不同的词。<br>':''}点亮星星，看看${words.length===1?"那个":"最常搜的"}关键词。</p>
      <p id="wordRevealed" class="word-result" aria-live="polite">搜索词默认隐藏</p>`,
      `<div class="words">
        <svg class="word-path" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          <polyline points="${points}" pathLength="1"/>
        </svg>
        ${words.map((w,i)=>`<button type="button" data-word="${i}" style="--i:${i};left:${coords[i][0]}%;top:${coords[i][1]}%;--size:${.56+.44*Math.sqrt(w.count/words[0].count)}" aria-expanded="false" aria-controls="wordRevealed" aria-label="关键词 ${i+1}，搜索 ${fmt(w.count)} 次">${star}<b>${fmt(w.count)} 次</b></button>`).join("")}
      </div>`);
  }
  function firsts(d) {
    const list = Object.entries({first_view:"第一次打开题目或章节",first_ac:"第一次提交通过",
      first_favorite:"第一次收藏",first_review:"第一次复习",first_gym:"第一次成功预约体育馆"})
      .filter(([k])=>d.firsts?.[k]).sort(([a],[b])=>d.firsts[a].localeCompare(d.firsts[b]));
    if (!list.length) return "";
    return chapter("firsts","年内的第一次",
      `<h2>${list.length>1?'沿着时间，回到第一次':'还记得这一天吗？'}</h2>`,
      `<ol class="timeline" style="--events:${list.length}">${list.map(([key,label],i)=>`<li style="--i:${i};--rise:${[0,50,16,81,126][i]}px">
        <time>${date(d.firsts[key])}</time>${star}<span>${label}</span></li>`).join("")}</ol>`);
  }
  function personality(d) {
    const tags=d.persona||[];
    if (!tags.length) return "";
    const details={reviewer:"一年复习了至少 100 次",athlete:"成功预约体育馆至少 10 次",
      explorer:"探索了至少 12 个学习方向",night_owl:"至少 35% 的学习记录在晚上十点到凌晨三点之间",
      early_bird:"至少 35% 的学习记录在清晨五点到九点之间",marathon:"累计学习至少 20 小时",
      collector:"这一年收藏了至少 20 项内容",grinder:"这一年提交了至少 300 次代码",
      focused:"最常学的方向占了至少四成学习记录"};
    return chapter("persona","学习画像",
      `<h2>这一年的你</h2><div class="tags">${tags.map((t,i)=>`<button type="button" data-tag="${i}" aria-pressed="${!i}">${esc(t.label)}</button>`).join("")}</div>`,
      `<div class="emblem"><svg viewBox="-160 -160 320 320" aria-hidden="true">
        ${[118,130,145].map((r,i)=>`<circle class="guide" r="${r}" stroke-dasharray="${i===1?'1 7':'none'}"/>`).join("")}
        ${Array.from({length:16},(_,n)=>`<use href="#spark" width="${n%4?8:18}" height="${n%4?8:18}" transform="rotate(${22.5*n}) translate(${n%4?-4:-9} ${n%4?-134:-139})"/>`).join("")}</svg>
        <div class="seal" aria-live="polite">${tags.map((t,i)=>`<div data-seal="${i}" ${i?'hidden':''}>${star}<h3>${esc(t.label)}</h3><p>${esc(details[t.key]||t.detail)}</p></div>`).join("")}</div></div>`);
  }
  function build(d, name) {
    recap=window.AnnualRecap(d,{year,fmt,esc,icon,date});
    const {days,active:nb,monthly,months:activeMonths,peak}=recap;
    const g=d.gym||{}, late=d.latest_activity;
    const title = "年度学习报告";
    const peakMonths=monthly.filter(n=>n===monthly[peak]).length;
    const peakNote=activeMonths>1 && peakMonths===1
      ? `${peak+1} 月最活跃，学习了 <strong>${monthly[peak]} 天</strong>。`
      : activeMonths===1 ? `这一年的学习记录都在 ${peak+1} 月。`
      : `有 ${activeMonths} 个月留下了学习足迹。`;
    app.innerHTML = [
      `<section class="scene cover" data-title="序章" data-id="cover" inert><div class="spread"><div class="copy">
        <p class="dedication">${star}<span>致 ${esc(name)}</span><i></i></p>
        <h1><span class="year">${year}${star}</span>${title}</h1>
        <p class="lead">${days.length?'从 <strong>'+date(days[0])+'</strong> 的第一笔记录，回望这一年。':'来看看，这一年你留下了哪些足迹。'}</p>
        ${action("start","翻开这一年","arrow")}</div></div></section>`,
      nb ? chapter("overview","年度总览",
        `<h2>这一年，你学习了</h2>${metric(nb,"天")}
        <p>${peakNote}</p>
        ${facts([["记录到的学习时长",d.total_seconds?duration(d.total_seconds):null],["有学习记录的月份",activeMonths?activeMonths+" 个月":null]])}`,
        days.length ? months(monthly) : "") : "",
      days.length ? calendar(d, days, monthly) : "",
      firsts(d), tracks(d), keywords(d), hours(d),
      late?.clock && late.date ? chapter("latest","最晚的一次",
        `<h2>${date(late.date)}</h2>${clock(late.clock.slice(0,5))}
        <p>${late.title?'你打开了「<strong>'+esc(late.title)+'</strong>」。':'你打开了一个学习页面。'}<br>这是这一年记录到的最晚打开时间。</p>`) : "",
      submissions(d), memory(d),
      g.total ? chapter("gym","体育馆预约",`<h2>书桌之外</h2>${metric(g.total,"次成功预约")}
        <p>这一年，你也给运动留了时间。</p>`,facts([["常约场地",({"129":"一层","162":"负一层"})[g.venue]||g.venue],
          ["常约时段",g.favorite_slot],["预约成功率",g.success_rate!=null?g.success_rate+"%":null]])) : "",
      personality(d),
      recap.markup()
    ].join("");
    pages = $$(".scene");
    picker.replaceChildren(...pages.map((p,i)=>new Option(p.dataset.title,String(i))));
    $("#trail").innerHTML = pages.map((p,i)=>`<button data-page="${i}" title="${p.dataset.title}" aria-label="${p.dataset.title}"><i></i></button>`).join("");
    auto.hidden = $("#controls").hidden = $("#summaryBtn").hidden = false;
    $("#summaryBtn").onclick=()=>{pause();go(pages.length-1);app.focus({preventScroll:true});};
    if ($(".orbit")) selectMonth(monthly.indexOf(Math.max(...monthly)));
    if ($(".peak")) selectHour(+$(".peak").dataset.hour);
    if ($(".stack")) flip(0);
    if ($(".attempts")) selectAttempt(recap.activity.map(m=>m.total).indexOf(Math.max(...recap.activity.map(m=>m.total))));
    $("#printBtn").addEventListener("click",()=>printReport(false));
    $("#sheetBtn").addEventListener("click",()=>printReport(true));
    $("#posterBtn").addEventListener("click",poster);
    go(location.hash==="#summary" ? pages.length-1 : 0);
  }
  function printReport(single) {
    pause();
    document.body.classList.toggle("single-sheet",single);
    window.print();
  }
  async function poster() {
    const btn=$("#posterBtn"), status=$("#posterStatus");
    btn.disabled=true;
    status.textContent="正在生成成绩单…";
    try {
      const blob=await recap.png();
      if (!blob) throw new Error("PNG");
      const link=document.createElement("a");
      link.href=URL.createObjectURL(blob);
      link.download=year+"-年度成绩单.png";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),30000);
      status.textContent="成绩单已生成，不含昵称、搜索词或浏览标题。";
    } catch {
      status.textContent="生成失败，请稍后重试或保存为 PDF。";
    } finally {btn.disabled=false;}
  }

  function selectMonth(n) {
    selectedMonth=n;
    const {days,seconds}=recap.activity[n];
    $("#monthLabel").textContent=(n+1)+" 月";
    $("#monthDays").textContent=days+" 天";
    $("#monthTime").textContent=seconds ? duration(seconds) : "查看日历";
    $$(".month-hit").forEach((el,i)=>el.setAttribute("aria-pressed",String(n===i)));
    $$(".month-beam").forEach((el,i)=>el.classList.toggle("selected",n===i));
  }
  function selectAttempt(n) {
    const m=recap.activity[n];
    $("#attemptReadout").textContent=(n+1)+" 月　提交 "+fmt(m.total)+" 次，通过 "+fmt(m.ac)+" 次";
    $$("[data-attempt]").forEach(el=>el.setAttribute("aria-pressed",String(+el.dataset.attempt===n)));
  }
  function selectHour(n) {
    $("#hourReadout").textContent=pad(n)+":00 – "+pad(n+1)+":00　"+fmt(report.hour_histogram[n])+" 次";
    $$("[data-hour]").forEach((el,i)=>el.setAttribute("aria-pressed",String(n===i)));
  }
  let month = 0, paper = 0;
  function zoomMonth(n) {
    month=(n+12)%12;
    const offset=(new Date(Date.UTC(+year,month,1)).getUTCDay()+6)%7;
    const last=new Date(Date.UTC(+year,month+1,0)).getUTCDate();
    $(".months").hidden=$(".zoom-hint").hidden=true;
    $("#zoom").hidden=false;
    $("#zoomMonth").textContent=month+1+" 月";
    $("#dayGrid").innerHTML = [..."一二三四五六日"].map(s=>" <span>"+s+"</span>").join("")+"<i></i>".repeat(offset)+
      Array.from({length:last},(_,i)=>{
        const k=year+"-"+pad(month+1)+"-"+pad(i+1);
        const lit=report.daily_calendar[k]>0;
        return `<button class="${lit?'lit':''}" aria-label="${date(k)}${lit?'，有学习记录':''}" data-day="${k}">${i+1}</button>`;
      }).join("");
    const active=$("#dayGrid .lit") || $("#dayGrid button");
    selectDay(active.dataset.day);
    active.focus({preventScroll:true});
    sky?.scene("calendar",true);
  }
  function selectDay(k) {
    const seconds=report.daily_seconds?.[k];
    const attempts=report.daily_submissions?.[k],reviews=report.daily_reviews?.[k];
    const lines=[seconds?"学习 "+duration(seconds):report.daily_calendar[k]?"有学习记录，未记录时长":"暂无学习记录"];
    if (attempts?.total) lines.push(`提交 ${fmt(attempts.total)} 次，通过 ${fmt(attempts.ac)} 次`);
    if (reviews) lines.push(`复习 ${fmt(reviews)} 次`);
    $("#dayDetail").textContent=date(k)+"　"+lines.join("  ·  ");
    $$("[data-day]").forEach(el=>el.setAttribute("aria-pressed",String(el.dataset.day===k)));
  }
  function unzoom() {
    $("#zoom").hidden=true;
    $(".months").hidden=$(".zoom-hint").hidden=false;
    $$("[data-zoom]")[month].focus({preventScroll:true});
    sky?.scene("calendar",false);
  }
  function flip(n) {
    const stack=$$("[data-paper]");
    paper=n%stack.length;
    stack.forEach((p,i)=>{
      const level=(i+stack.length-paper)%stack.length;
      p.style.setProperty("--level",level);
      p.setAttribute("aria-hidden",String(level>0));
      if (!still && !level && n) p.animate([
        {transform:"translate(26%, -18%) rotate(15deg)",opacity:0},
        {transform:"translate(0) rotate(-3deg)",opacity:1}
      ],{duration:550,easing:"cubic-bezier(.17,.8,.2,1)"});
    });
  }
  function pause() {
    clearTimeout(timer);
    auto.setAttribute("aria-pressed","false");
    auto.setAttribute("aria-label","自动播放");
    auto.innerHTML=icon("play")+"<span>自动播放</span>";
    document.body.classList.remove("playing");
  }
  function play() {
    if (index===pages.length-1) go(0);
    auto.setAttribute("aria-pressed","true");
    auto.setAttribute("aria-label","暂停播放");
    auto.innerHTML=icon("pause")+"<span>暂停播放</span>";
    document.body.classList.add("playing");
    schedule();
  }
  const hold = {overview:9700,calendar:10500,firsts:10500,topics:10500,keywords:10000,ac:11000,latest:7200};
  function schedule() {
    clearTimeout(timer);
    if (index===pages.length-1) return pause();
    const ms=hold[pages[index]?.dataset.id] || 8500;
    document.body.style.setProperty("--hold",ms+"ms");
    if (auto.getAttribute("aria-pressed")==="true") timer=setTimeout(()=>go(index+1),ms);
  }
  let counterFrame = 0;
  function countIn(page) {
    cancelAnimationFrame(counterFrame);
    const all = Array.from(page.querySelectorAll(".count"));
    if (!all.length) return;
    const start=performance.now();
    function update(now) {
      const p=still?1:Math.max(0,Math.min(1,(now-start-140)/910));
      all.forEach(el=>{
        const n=+el.dataset.value;
        el.textContent=fmt(p===1?n:Math.round((1-Math.pow(1-p,4))*n));
      });
      if (p<1) counterFrame=requestAnimationFrame(update);
    }
    update(start);
  }
  function go(n) {
    if (n===index || !pages[n]) return;
    const prev=pages[index], page=pages[n];
    const origin=sky?.capture(prev,page.dataset.id);
    if (prev) {
      prev.inert=true;
      prev.classList.remove("here");
      prev.querySelectorAll(".count").forEach(el=>el.textContent=fmt(el.dataset.value));
      if (prev.contains(document.activeElement)) app.focus({preventScroll:true});
    }
    document.body.dataset.scene=page.dataset.id;
    document.body.classList.toggle("reverse",n<index);
    page.inert=false;
    page.classList.add("here");
    page.scrollTop=0;
    picker.value=String(n);
    $("#chapterName").textContent=page.dataset.title;
    $("#pageCount").innerHTML=`<b>${pad(n+1)}</b> / ${pad(pages.length)}`;
    $("#pagePrev").disabled=!n;
    $("#pageNext").disabled=n===pages.length-1;
    $$("[data-page]").forEach((b,i)=>{
      b.classList.toggle("past",i<n);
      b.setAttribute("aria-current",String(i===n));
    });
    $("#announcement").textContent="第 "+(n+1)+" 章，"+page.dataset.title;
    sky?.scene(page.dataset.id,n>index,origin);
    index=n;
    countIn(page);
    schedule();
  }
  function communicate(type) {
    if (embedded) parent.postMessage({type:"forge-annual-"+type},location.origin);
  }
  function quit() {
    if (embedded) communicate("close");
    else location.assign("../cockpit.html");
  }
  function setMotion(value) {
    still=value;
    document.body.classList.toggle("still",still);
    motion.title=still?"开启动效":"关闭动效";
    motion.setAttribute("aria-label",motion.title);
    motion.innerHTML=icon(still?"still":"motion");
    sky?.motion(!still);
    if (still) document.getAnimations().forEach(a=>a.cancel());
  }
  setMotion(still);
  systemMotion.addEventListener("change",e=>setMotion(e.matches));
  motion.onclick=()=>setMotion(!still);
  if (embedded) $("#quit").onclick=e=>{e.preventDefault();quit();};
  if (embedded) app.addEventListener("click",e=>{
    const link=e.target.closest("a[href]");
    if (!link || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    // The site's navigation policy strips target="_top" from internal anchors.
    e.preventDefault();
    parent.location.assign(link.href);
  });
  picker.onchange=()=>{pause();go(+picker.value);};
  auto.onclick=()=>auto.getAttribute("aria-pressed")==="true"?pause():play();
  $("#pagePrev").onclick=()=>{pause();go(index-1);};
  $("#pageNext").onclick=()=>{pause();go(index+1);};
  $("#trail").onclick=e=>{
    const b=e.target.closest("[data-page]");
    if (b) {pause();go(+b.dataset.page);}
  };
  app.addEventListener("click",e=>{
    const b=e.target.closest("button");
    if (!b) return;
    pause();
    const v=b.dataset;
    if (v.act==="start") go(1);
    if (v.act==="open-month") {
      go(pages.findIndex(p=>p.dataset.id==="calendar"));
      zoomMonth(selectedMonth);
    }
    if (v.act==="replay") {
      const revealed=$('[data-word][aria-expanded="true"]');
      if (revealed) revealed.click();
      go(0);
    }
    if (v.act==="flip") flip(paper+1);
    if (v.act==="overview") unzoom();
    if (v.month!=null) selectMonth(+v.month);
    if (v.zoom!=null) zoomMonth(+v.zoom);
    if (v.shift!=null) zoomMonth(month+Number(v.shift));
    if (v.day!=null) selectDay(v.day);
    if (v.hour!=null) selectHour(+v.hour);
    if (v.word!=null) {
      const expand=b.getAttribute("aria-expanded")!=="true";
      const kw=report.top_keywords.filter(w=>w.keyword&&w.count>0)[+v.word];
      $$("[data-word]").forEach(el=>el.setAttribute("aria-expanded",String(expand && el===b)));
      $("#wordRevealed").textContent=expand ? "「"+kw.keyword+"」 · "+fmt(kw.count)+" 次" : "搜索词默认隐藏";
      $("#wordRevealed").classList.toggle("lit",expand);
    }
    if (v.attempt!=null) selectAttempt(+v.attempt);
    if (v.tag!=null) {
      $$("[data-tag]").forEach(el=>el.setAttribute("aria-pressed",String(el===b)));
      $$("[data-seal]").forEach(el=>el.hidden=el.dataset.seal!==v.tag);
      sky?.scene("persona",true);
    }
  });
  app.addEventListener("pointerover",e=>{
    if (e.pointerType!=="mouse") return;
    const b=e.target.closest("[data-hour],[data-month],[data-attempt]");
    if (b?.dataset.attempt!=null) selectAttempt(+b.dataset.attempt);
    if (b?.dataset.hour!=null) selectHour(+b.dataset.hour);
    if (b?.dataset.month!=null) selectMonth(+b.dataset.month);
  });
  document.addEventListener("keydown",e=>{
    if (e.defaultPrevented || e.altKey || e.metaKey || e.ctrlKey || e.target.closest("select,input,textarea")) return;
    if (e.key==="Escape") {e.preventDefault();quit();return;}
    if (!pages.length) return;
    const dir=({ArrowRight:1,PageDown:1,ArrowLeft:-1,PageUp:-1})[e.key];
    if (dir || e.key==="Home" || e.key==="End") {
      e.preventDefault();pause();go(dir?index+dir:e.key==="Home"?0:pages.length-1);
    } else if (e.code==="Space" && !e.target.closest("button,a")) {
      e.preventDefault();auto.click();
    }
  });
  let start, wheel=0, lastWheel=0, changedAt=0;
  app.addEventListener("touchstart",e=>{
    start=e.touches.length===1?e.touches[0]:null;
  },{passive:true});
  app.addEventListener("touchend",e=>{
    if (!start || !pages.length) return;
    const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;
    const page=pages[index];
    start=null;
    if (Math.abs(dx)>48 && Math.abs(dx)>Math.abs(dy)*1.5) {pause();go(index+(dx<0?1:-1));}
    else if (page.scrollHeight<=page.clientHeight+2 && Math.abs(dy)>72 && Math.abs(dy)>Math.abs(dx)*1.5) {
      pause();go(index+(dy<0?1:-1));
    }
  },{passive:true});
  app.addEventListener("wheel",e=>{
    const el=pages[index];
    if (!el || e.ctrlKey || Math.abs(e.deltaY)<Math.abs(e.deltaX)) return;
    if (el.scrollHeight>el.clientHeight+2 && (e.deltaY<0 ? el.scrollTop>1 : el.scrollTop+el.clientHeight<el.scrollHeight-1)) return;
    const now=performance.now();
    if (now-lastWheel>160) wheel=0;
    lastWheel=now;
    if (now-changedAt<900) return;
    wheel+=e.deltaY*(e.deltaMode===1?30:1);
    if (Math.abs(wheel)>75) {pause();go(index+Math.sign(wheel));changedAt=now;wheel=0;}
  },{passive:true});
  document.addEventListener("visibilitychange",()=>{if (document.hidden) pause();});
  window.addEventListener("beforeprint",()=>{
    pause(); cancelAnimationFrame(counterFrame);
    $$(".count").forEach(el=>el.textContent=fmt(el.dataset.value));
    pages.forEach(p=>p.inert=false);
  });
  window.addEventListener("afterprint",()=>{
    document.body.classList.remove("single-sheet");
    pages.forEach((p,i)=>p.inert=i!==index);
  });
  window.addEventListener("pageshow",e=>{if (e.persisted) location.reload();});
  window.addEventListener("storage",e=>{
    if (e.key!=="forge.auth.snapshot.v1" || !user) return;
    let next;
    try {next=JSON.parse(e.newValue)?.user;} catch {}
    if ((next?.id||next?.username)!==(user.id||user.username)) location.reload();
  });

  function state(title, text, link, label) {
    document.body.dataset.scene="cover";
    const target=embedded?'target="_top"':"";
    app.innerHTML=`<section class="scene status here"><div class="spread"><div class="copy">
      <div class="kicker">${star}${year} 年度学习报告</div><h1>${title}</h1>
      <p>${text}</p><a class="primary" href="${esc(link)}" ${target} data-navigation-policy="same-tab">${label} ${icon("arrow")}</a>
      </div></div></section>`;
    communicate("empty");
  }
  function guest() {
    state("登录后查看年度报告","学习记录仅本人可见。登录后会回到这一页。",
      window.InterviewForgeGuestAuth.authHref("/pages/login.html",location.pathname+"?year="+year),"登录查看");
  }
  async function get(url,signal) {
    const res=await fetch(url,{signal,cache:"no-store",credentials:"same-origin"});
    if (res.status===401) return null;
    if (!res.ok) throw new Error(String(res.status));
    return res.json();
  }
  async function load() {
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),14000);
    try {
      // A cockpit preview is valid only for its confirmed user and edition.
      const session=embedded ? parent.InterviewForgeGuestAuth?.getState() : null;
      user=session?.status==="authenticated" && session.reason!=="cached" ? session.user :
        await get("/api/me",controller.signal);
      if (!user) return guest();
      const preview=embedded && parent.forgeAnnualPreview;
      const matching=preview && preview.year===year && preview.userId===String(user.id||user.username);
      report=matching?preview.data:await get("/api/report/annual?year="+year,controller.signal);
      if (!report) return guest();
      if (report.error || String(report.year)!==year) throw new Error("Invalid report");
      if (!edition.hasData(report)) {
        state("这一年还没有学习记录","到书架翻开第一章，下一次来就有故事可读了。","../library/index.html","去学习书架");
        return;
      }
      build(report,user.nickname||user.username||"正在努力的你");
      document.title=year+" 年度学习报告 · InterviewForge";
      edition.markSeen(user,year);
      communicate("ready");
    } catch {
      state("暂时读不到年度记录","检查网络连接后，可以再试一次。",location.pathname+"?year="+year,"重新加载");
    } finally {clearTimeout(timer);}
  }
  load();
})();
