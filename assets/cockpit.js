/* The cockpit is a reader of existing account data. All persistent preferences
   here are UI-only, and do not contain any learning records. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const make = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  };
  const paths = {
    chart:'M4 4v16h17M8 15v-4m5 4V6m5 9V9',left:'m15 5-7 7 7 7',
    home:"M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z",
    spark:"M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9ZM19 2v6M16 5h6",
    code:"m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    stack:"m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5",
    pen:"M16 4l4 4M3 21l5-1L21 7q2-2-2-5-1-1-3 1L4 15Zm10 0h8",
    book:"M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1Zm0 0v14",
    qa:"M7 19H3V4h18v15h-9l-5 3ZM9 9a3 3 0 1 1 4 3l-1 1m0 3h.01",
    star:"M12 2 15 8.5 22 10l-5 5 1.2 7L12 18.3 5.8 22 7 15l-5-5 7-1.5Z",
    history:"M3 4v6h6M3.5 10a9 9 0 1 1 1.6 7M12 7v5l4 2",
    planet:"M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM3 13q-6 9 11 1 12-6 7-8",
    plus:"M12 4v16M4 12h16",right:"m9 5 7 7-7 7",arrow:"M4 12h16m-7-7 7 7-7 7",
    down:"m6 9 6 6 6-6",up:"m6 15 6-6 6 6",close:"M6 6l12 12M6 18 18 6",
    grid:"M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z",
    toolbox:"M8 7V5q0-2 2-2h4q2 0 2 2v2M4 7h16q2 0 2 2v9q0 2-2 2H4q-2 0-2-2V9q0-2 2-2ZM2 13h20M7 11.5v3m10-3v3",
    booking:"M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4M9 15l2 2 4-4",
    terminal:"M4 4h16q2 0 2 2v12q0 2-2 2H4q-2 0-2-2V6q0-2 2-2ZM6.5 9l3 3-3 3M13 15h4.5",
    timer:"M21 13a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 13l4-4M10 1h4m5 5 2-2",
    panel:"M3 4h18v16H3ZM9 4v16",search:"M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0ZM16 16l5 5",
    bell:"M5 10a7 7 0 1 1 14 0c0 6 2 6 2 8H3c0-2 2-2 2-8Zm5 11q2 2 4 0",
    calendar:"M4 5h16v16H4Zm0 5h16M8 3v4m8-4v4",
    sun:"M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4",
    moon:"M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z",
    cloud:"M7 18a5 5 0 0 1-1-10 7 7 0 0 1 13 2 4 4 0 0 1-1 8Z",
    flame:"M10 2q6 4 6 10 2-2 2-5 8 11-4 15 2-4-2-7 0 4-3 6Q0 16 7 9q0 3 2 4 4-6 1-11Z",
    user:"M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0",
    pin:"m9 3 12 12m-10-10-4 6-4 1 9 9 1-4 6-4M7.5 16.5 2 22",
    mic:"M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6",
    folder:"M3 18V5h7l2 3h9v3M3 19l2-8h17l-2 9H3Z",
    file:"M14 2H5v20h14V7Zm0 0v6h5M9 12h6m-6 4h4",
    link:"m9 15 6-6m-4-3 2-2a5 5 0 1 1 7 7l-3 3M7 10l-3 3a5 5 0 1 0 7 7l2-2",
    repo:"M9 22v-3q-5 1-6-3m6 3q0-2 1-3-7-1-7-7 0-2 2-4L5 2l4 2q3-1 6 0l4-2v3q2 2 2 4 0 6-7 7 1 1 1 3v3",
  };
  function icon(name) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns,"svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("aria-hidden","true");
    svg.setAttribute("class","cp-icon");
    const d = document.createElementNS(ns,"path");
    d.setAttribute("d",paths[name] || paths.grid);
    svg.append(d);
    return svg;
  }
  document.querySelectorAll("i[data-symbol]").forEach(n => n.replaceWith(icon(n.dataset.symbol)));
  function link(href,label,symbol) {
    const a=make("a");
    a.href=href;
    a.dataset.navigationPolicy="same-tab";
    if (symbol) a.append(icon(symbol));
    a.append(make("span",null,label));
    return a;
  }
  function button(title,symbol,fn) {
    const node=make("button","icon-hit");
    node.type="button";
    node.title=title;
    node.setAttribute("aria-label",title);
    node.append(icon(symbol));
    node.onclick=fn;
    return node;
  }
  const dialogs = document.querySelectorAll(".cp-dialog");
  function open(id) {
    const dialog=$(id+"Dialog");
    if (!dialog) return;
    dialogs.forEach(d=>{ if(d.open && d!==dialog) d.close(); });
    dialog.showModal();
  }
  dialogs.forEach(d=>{
    d.addEventListener("click",e=>{
      const r=d.getBoundingClientRect();
      const outside=e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom;
      if ((e.target===d && outside) || e.target.closest("[data-close]")) d.close();
    });
  });
  document.querySelectorAll("[data-open]").forEach(b=>b.addEventListener("click",()=>open(b.dataset.open)));
  $("workspaceAccount").addEventListener("click",e=>{if(e.target.closest("a,button")) $("accountDialog").close();});
  $("feedbackSlot").addEventListener("click",()=>$("accountDialog").close(),true);
  $("accountNav").addEventListener("click",e=>{if(e.target.closest("a")) $("accountDialog").close();});
  $("weatherDialog").addEventListener("click",e=>{
    if(e.target.closest("#weather-city,#weather-geo")) $("weatherDialog").close();
  },true);

  const getSetting=(name,def)=>{try{return JSON.parse(localStorage.getItem("forge.home."+name))??def;}catch{return def;}};
  const save=(name,value)=>{try{localStorage.setItem("forge.home."+name,JSON.stringify(value));}catch{}};
  function fold(folded) {
    document.body.classList.toggle("side-closed",folded);
    $("toggleSide").setAttribute("aria-expanded",String(!folded));
    $("toggleSide").setAttribute("aria-label",folded?"展开导航":"折叠导航");
  }
  fold(getSetting("folded",false)===true);
  $("toggleSide").onclick=()=>{
    const state=!document.body.classList.contains("side-closed");
    fold(state);save("folded",state);
  };
  if (/Mac|iPad/.test(navigator.platform)) $("openSearch").querySelector("kbd").textContent="⌘ K";

  const tools = {
    repo:["GitHub 仓库","repo"], library:["资料空间","folder"], pdf:["简历 PDF","file"],
    interview:["模拟面试","mic"], practice:["动手练习","code"],
    leetcode:["力扣连接","link","pages/leetcode-connect.html"],
    flash:["换题训练","stack","pages/ai-assistant.html#retrain"],
    roadmap:["学习路线","book","books/hot100/00-总览/01-学习路线.html"],
    article:["全文搜索","search","library/search.html"],
    hot:["Hot 100","code","index.html"], extra:["Hot 200","stack","library/hot200-extra/index.html"],
    hand:["AI 与工程手写题","pen","library/ai-handwriting/index.html"],
    shelf:["学习书架","book","library/index.html"], favorites:["我的收藏","star","pages/favorites.html"],
    history:["学习记录","history","pages/history.html"], annual:["年度报告","planet","pages/annual-report.html"],
    assistant:["学习助手","spark","pages/ai-assistant.html"], notices:["重要通知","bell","pages/notices.html"]
  };
  const toolUrl=id=>tools[id][2] || "pages/ai-assistant.html#tool-"+id;
  function openTool(id) {
    if(Object.hasOwn(tools,id)) location.href=toolUrl(id);
  }
  function toolLink(id,short) {
    const [name,symbol]=tools[id];
    const a=link(toolUrl(id),short || name,symbol);
    if(id==="annual") a.addEventListener("click",e=>{
      if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
      e.preventDefault();
      dialogs.forEach(d=>{if(d.open)d.close();});
      $("entry-annual-report").click();
    });
    return a;
  }
  const initial=getSetting("pins",["repo","leetcode"]);
  const pins=[...new Set((Array.isArray(initial)?initial:[]).filter(id=>Object.hasOwn(tools,id)))];
  let dragging=null;
  function refreshTools(focus) {
    $("pinnedApps").replaceChildren(...pins.map(id=>toolLink(id)));
    $("appPins").replaceChildren();
    $("appOthers").replaceChildren();
    function update(id) {
      save("pins",pins);
      refreshTools(id);
    }
    function move(from,to) {
      const [id]=pins.splice(from,1);
      pins.splice(to,0,id);update(id);
    }
    for (const id of [...pins,...Object.keys(tools).filter(k=>!pins.includes(k))]) {
      const i=pins.indexOf(id), pinned=i>=0;
      const row=make("div","tool-row"), name=tools[id][0];
      row.dataset.tool=id;
      const a=toolLink(id);a.draggable=false;row.append(a);
      if(pinned) {
        const up=button("上移"+name,"up",()=>move(i,i-1)),down=button("下移"+name,"down",()=>move(i,i+1));
        up.disabled=i===0;down.disabled=i===pins.length-1;
        row.append(up,down);row.draggable=true;
        row.ondragstart=ev=>{dragging=i;ev.dataTransfer.setData("text/plain",id);};
        row.ondragend=()=>{dragging=null;};
        row.ondragover=ev=>{if(dragging!==null)ev.preventDefault();};
        row.ondrop=ev=>{ev.preventDefault();if(dragging!==null)move(dragging,i);dragging=null;};
      }
      const pin=button("固定"+name,"pin",()=>{
        if(pinned)pins.splice(i,1);else pins.push(id);
        update(id);
      });
      pin.setAttribute("aria-pressed",String(pinned));row.append(pin);
      $(pinned?"appPins":"appOthers").append(row);
      if (focus===id) pin.focus();
    }

  }
  refreshTools();
  ["hot","extra","hand","shelf","assistant","article"].forEach(id=>$("exploreGrid").append(toolLink(id)));
  ["favorites","history","annual","notices","leetcode"].forEach(id=>$("accountNav").append(toolLink(id)));
  const all=button("全部应用","grid",()=>open("apps"));all.append(make("span",null,"全部应用"));$("accountNav").append(all);

  let due=null,plan=null,summaryData=null,filter="all",adviceText="",dashboard=null,catalog=null,epoch=0;
  const taskPhase={due:"pending",plan:"pending"};
  function showPage() {
    const data=document.body.classList.contains("is-authenticated") &&
      ["#insights","#analysis","#ai-coach-card"].includes(location.hash);
    $("dataPage").hidden=!data;
    $("homePage").hidden=data;
    const home=$("workspaceNav").querySelector("a");
    const active=data?$("dataShortcut"):home;
    (data?home:$("dataShortcut")).removeAttribute("aria-current");
    active.setAttribute("aria-current","page");
    if(data && dashboard) window.CockpitInsights?.render($("learningInsights"),dashboard,catalog);
    if(data && location.hash!=="#insights" && !$("ai-coach-card").hidden) {
      if($("ai-body").hidden)$("ai-collapse").click();
      requestAnimationFrame(()=>$("ai-coach-card").scrollIntoView({block:"start"}));
    } else window.scrollTo(0,0);
  }
  window.addEventListener("hashchange",showPage);

  // Keep the same annual launcher and its focus restoration on both layouts.
  const narrow=matchMedia("(max-width:1020px)");
  function moveAnnual() {
    const annual=$("entry-annual-report");
    if(narrow.matches)$("phoneAnnual").append(annual);
    else $("workspaceNav").querySelector(".side-apps").before(annual);
  }
  moveAnnual();narrow.addEventListener("change",moveAnnual);
  function positionFeedback() {
    const node=$("forge-fb-btn");
    if(node && node.parentElement===$("workspaceUtilities")){
      node.textContent="问题反馈";
      $("feedbackSlot").append(node);
    }
  }
  new MutationObserver(positionFeedback).observe($("workspaceUtilities"),{childList:true});
  positionFeedback();
  const number=value=>Number.isSafeInteger(value) && value>=0?value:0;
  function valid(item) {
    if (!item || !item.title || !item.note || !Number.isInteger(Number(item.id))) return false;
    try { const url=new URL(item.note,location.href);return url.origin===location.origin && /^(https?:|file:)$/.test(url.protocol); }
    catch {return false;}
  }
  function tasks(group,data) {
    if(group==="due") due=data;
    else plan=data;
    if(group==="due"||group==="plan") taskPhase[group]="ready";
    renderTasks();
  }
  function setTaskState(group,status) {
    if((group==="due"||group==="plan")&&["pending","ready","error"].includes(status)) {
      taskPhase[group]=status;
      renderTasks();
    }
  }
  function renderTasks() {
    const loading=taskPhase.due==="pending"||taskPhase.plan==="pending";
    const list=$("due-list").parentElement;
    list.setAttribute("aria-busy",String(loading));
    $("taskLoading").hidden=!loading;
    if(loading) {
      $("due-list").hidden=true;
      $("plan-list").hidden=true;
      $("emptyTasks").hidden=true;
      $("taskCount").textContent="";
      $("due-more").textContent="复习记录";
      $("guideNext").href="index.html";
      $("guideNext").textContent="进入题库";
      $("coachBrief").textContent=adviceText || "从一道题开始，先说出思路，再动手实现。";
      return;
    }
    const shown=new Set();
    const rows=[["due",due?.problems],["plan",plan?.items]];
    let first;
    for(const [group,items] of rows) {
      const box=$(group+"-list");
      box.hidden=filter!=="all"&&filter!==group;
      if(taskPhase[group]==="error") continue;
      box.replaceChildren();
      if(box.hidden||!Array.isArray(items)) continue;
      for(const item of items.filter(valid).slice(0,3)) {
        if(shown.has(String(item.id)))continue;
        shown.add(String(item.id));first ||= item;
        const a=link(item.note,item.title);
        a.className="task";
        const late=group==="due" && item.due_date && item.due_date<due.today;
        a.prepend(make("span","task-id","#"+item.id));
        a.append(make("small",late?"late":group,group==="due"?(late?"已逾期":"待复习"):(item.reason||"今日计划")),icon("right"));
        box.append(a);
      }
    }
    const failed=taskPhase.due==="error"||taskPhase.plan==="error";
    $("taskCount").textContent=failed?"":(shown.size||"");
    const more=number(due?.summary?.problems);
    $("due-more").textContent=more>3?"全部复习 · "+more:"复习记录";
    $("emptyTasks").hidden=shown.size>0 || rows.some(([group])=>!$(group+"-list").hidden && $(group+"-list").children.length);
    $("emptyTasks").textContent=filter==="plan"?"今天还没有安排新题。":filter==="due"?"今天没有到期的题目。":"今天的任务已清空，选一道新题试试。";
    if(!first) first=[...(due?.problems||[]),...(plan?.items||[])].find(valid);
    $("guideNext").href=first?.note || "index.html";
    $("guideNext").textContent=first?"练习第 "+first.id+" 题":"进入题库";
    $("coachBrief").textContent=adviceText || (first?
      "试着独立完成「"+first.title+"」。先说清解题思路，再用一个边界用例检查实现。":
      "从一道题开始，先说出思路，再动手实现。");
    refreshGreeting();
  }
  document.querySelectorAll("[data-show]").forEach(b=>b.onclick=()=>{
    filter=b.dataset.show;
    document.querySelectorAll("[data-show]").forEach(n=>n.setAttribute("aria-pressed",String(n===b)));
    renderTasks();
  });
  function advice(items) {
    const result=items.map(t=>t?.result||t?.fallback?.result).find(r=>typeof r?.summary==="string");
    adviceText=result?.summary?.trim() || "";
    $("briefLink").title=adviceText;
    renderTasks();
  }
  function refreshGreeting() {
    if (!summaryData) return;
    const s=summaryData;
    const total=number(due?.summary?.problems);
    const left=Math.max(0,number(s.daily_goal)-number(s.today_rounds));
    const start=s.streak?"已连续学习 "+s.streak+" 天，":"";
    $("heroSubtitle").textContent=start+(total?"今天有 "+total+" 道题待复习。":left?"再通过 "+left+" 道题就能完成今天的目标。":s.daily_goal?"今天的学习目标已达成。":"从一道题或一章书开始。");
  }
  function summary(data,state) {
    summaryData=data;
    const card=$("st-done").closest(".summary");
    if(card) card.dataset.state=state||(data?"ready":"pending");
    const done=number(data?.today_rounds), goal=number(data?.daily_goal);
    for(const [id,key] of [["st-viewed","today_viewed"],["st-done","today_rounds"],["st-total","completed_problems"],["st-rounds","total_rounds"]]) {
      $(id).textContent=data?.[key]??"—";
    }
    $("goalTotal").textContent=goal?" / "+goal:"";
    $("goalArc").style.strokeDashoffset=100-(goal?Math.min(100,100*done/goal):0);
    $("streakLabel").textContent=data?"连续 "+number(data.streak)+" 天":"学习里程碑";
    $("goalStatus").textContent=!goal?"Hot 100 每日目标":done>=goal?"今日目标已达成":"距今日目标还差 "+(goal-done)+" 题";
    $("milestoneList").replaceChildren();
    for (const [key,title,unit] of [["streak","当前连续学习","天"],["active_days","累计活跃","天"],["completed_problems","Hot 100 已通过","题"],["total_rounds","完整轮次","轮"]]) {
      const p=make("p",null,title);p.append(make("b",null,(data?.[key]??"—")+" "+unit));$("milestoneList").append(p);
    }
    refreshGreeting();
  }
  function banks(rows=[]) {
    $("bankProgress").replaceChildren();
    for(const [id,key] of [["hot100","hot"],["hot200","extra"],["ai-handwriting","hand"]]) {
      const row=rows.find(r=>r.id===id);
      const a=toolLink(key),bar=make("div","bank-line"),fill=make("div");
      a.append(make("b",null,row?row.done+" / "+row.total:"进入题库"));
      if (row) fill.style.width=(100*row.done/row.total)+"%";
      bar.append(fill);a.append(bar);$("bankProgress").append(a);
    }
  }
  function recent(rows=[]) {
    const last=rows[0];
    $("resumeAction").textContent=last?"继续学习":"开始刷题";
    $("resumeLink").href=last?.url||"index.html";
    $("resumeLink").title=last?.title||"Hot 100";
    $("recentOpen").hidden=!last;$("resumeTitle").textContent=last?.title||"";
    $("recentList").replaceChildren();
    for(const item of rows){
      const a=link(item.url,item.title,item.kind==="继续阅读"?"book":"code");
      const when=window.InterviewForgeTime.parts(new Date(item.at));
      a.lastElementChild.append(make("small",null,[item.detail,when&&when.month+" 月 "+when.day+" 日"].filter(Boolean).join(" · ")));
      a.append(icon("right"));$("recentList").append(a);
    }
  }
  function begin(key,api,user) {
    const token=++epoch;
    const qa=$("qaEntry");
    qa.hidden=true;qa.removeAttribute("href");
    $("accountNav").querySelector("[data-private]")?.remove();
    $("avatar").textContent=Array.from(user?.nickname||user?.username||"访")[0].toUpperCase();
    $("learningInsights").replaceChildren();
    $("coachDetail").hidden=true;
    due=plan=dashboard=catalog=null;adviceText="";
    taskPhase.due=taskPhase.plan="pending";
    $("briefLink").removeAttribute("title");
    $("briefLink").hidden=true;
    if (token>1) {
      dialogs.forEach(d=>{if(d.open)d.close();});
      $("commandPalette").close();
      $("timerReset").click();
      weatherMode="";description="";
      skyCanvas.parentElement.classList.remove("overcast");
      setWeatherIcon();animate();
    }
    filter="all";
    document.querySelectorAll("[data-show]").forEach(n=>n.setAttribute("aria-pressed",String(n.dataset.show===filter)));
    showPage();
    $("due-list").replaceChildren();$("plan-list").replaceChildren();
    $("due-more").textContent="复习记录";
    $("emptyTasks").hidden=true;
    $("taskCount").textContent="";
    $("skyLocation").textContent="天气";$("skyTemp").textContent="";
    $("coachBrief").textContent="从一道题开始，先说出思路，再动手实现。";
    $("guideNext").href="index.html";$("guideNext").textContent="进入题库";
    summary(null);recent();banks();
    renderTasks();
    if(!key) return;
    if (user?.effective_role==="super_admin") {
      api("/api/private-archive-status").then(({data})=>{
        const path="/library/interview-qa-study/index.html";
        if(token!==epoch || !data.entries?.some(e=>e.url===path))return;
        qa.href=path;qa.hidden=false;
        const a=link(path,"面试问答","qa");a.dataset.private="";$("accountNav").prepend(a);
      }).catch(()=>{});
    }
    const inventory=api("/api/catalog").catch(()=>null);
    const request=path=>path==="/api/catalog"?inventory:api(path);
    api("/api/dashboard").then(r=>r.data).catch(()=>null).then(data=>{
      if(token!==epoch)return;
      dashboard=data;
      if(!data) $("learningInsights").textContent="学习趋势暂时无法载入，请稍后刷新。";
      if(data) inventory.then(res=>{
        if(token!==epoch)return;
        catalog=res?.data;
        if(!$("dataPage").hidden)window.CockpitInsights?.render($("learningInsights"),data,catalog);
      });
      window.CockpitContinue?.load({api:request,dashboard:data}).then(result=>{
        if(token!==epoch)return;
        banks(result.banks);recent(result.recent);
      });
    });
  }

  // Keep a focus interval accurate across background-tab throttling, without
  // writing activity to the account or treating elapsed time as solved work.
  let minutes=25,remaining=minutes*60,end=0,interval;
  function paintTimer() {
    if(end)remaining=Math.max(0,Math.ceil((end-Date.now())/1000));
    if(remaining===0) {end=0;clearInterval(interval);}
    const clock=String(Math.floor(remaining/60)).padStart(2,"0")+":"+String(remaining%60).padStart(2,"0");
    $("timerDisplay").textContent=clock;
    $("timerNote").textContent=end?`正在专注（共 ${minutes} 分钟，关闭窗口后计时继续）`:!remaining?"本轮专注已完成":remaining!==minutes*60?`计时已暂停（剩余 ${clock}）`:`已就绪：${minutes} 分钟（点击开始专注）`;
    $("timerSwitch").textContent=end?"暂停":remaining&&remaining!==minutes*60?"继续":"开始专注";
    document.querySelectorAll('[data-open="timer"] span').forEach(n=>n.textContent=end?clock:remaining?"专注计时":"专注完成");
    document.querySelectorAll("[data-minutes]").forEach(n=>{
      n.disabled=!!end;n.setAttribute("aria-pressed",String(Number(n.dataset.minutes)===minutes));
    });
  }
  $("timerSwitch").onclick=()=>{
    if(end){paintTimer();end=0;clearInterval(interval);}
    else {remaining ||= minutes*60;end=Date.now()+remaining*1000;interval=setInterval(paintTimer,1000);}
    paintTimer();
  };
  $("timerReset").onclick=()=>{end=0;clearInterval(interval);remaining=minutes*60;paintTimer();};
  document.querySelectorAll("[data-minutes]").forEach(n=>n.onclick=()=>{minutes=Number(n.dataset.minutes);$("timerReset").click();});

  // A single, low-rate canvas only runs for weather and starlight. Avoid
  // moving the text or requesting location when changing the time of day.
  const skyCanvas=$("atmosphere"), ctx=skyCanvas.getContext("2d");
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");
  let night=false,weatherMode="",description="",visible=true,animation=0;
  const particles=Array.from({length:80},(_,i)=>[Math.random(),Math.random(),Math.random(),i]);
  function draw() {
    const w=skyCanvas.width,h=skyCanvas.height;
    ctx.clearRect(0,0,w,h);
    const t=performance.now()/1000;
    ctx.strokeStyle=ctx.fillStyle="white";
    for(const [x,y,v,i] of particles) {
      if(weatherMode) {
        const snow=weatherMode==="snow";
        const px=(x*w+Math.sin(v*20+t*.5)*14),py=((y+t*(v+.75)*(snow?.12:.84))%1)*h;
        ctx.globalAlpha=(.14+v*.42)*(snow?1:.5);
        ctx.beginPath();
        if(snow){ctx.arc(px,py,v*1.6+.7,0,Math.PI*2);ctx.fill();}
        else {ctx.moveTo(px,py);ctx.lineTo(px-4,py+12);ctx.stroke();}
      } else if(night && i<42){
        ctx.globalAlpha=.36+.34*Math.sin(t*1.5+i);
        ctx.beginPath();ctx.arc(x*w,y*h*.61,v+.55,0,Math.PI*2);ctx.fill();
      }
    }
    if(!weatherMode&&night) {
      const u=(t%16)/1.6;
      if(u<1){
        ctx.globalAlpha=Math.sin(u*Math.PI)*.75;
        const x=(.92-u*.35)*w,y=(.02+.36*u)*h;
        const tail=ctx.createLinearGradient(x,y,x+100,y-21);
        tail.addColorStop(0,"white");tail.addColorStop(1,"transparent");
        ctx.strokeStyle=tail;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+100,y-21);ctx.stroke();
      }
    }
  }
  function animate() {
    clearInterval(animation);
    if(!ctx)return;
    skyCanvas.width=skyCanvas.clientWidth;skyCanvas.height=skyCanvas.clientHeight;
    if(!visible||document.hidden||reduced.matches||(!night&&!weatherMode))return;
    draw();animation=setInterval(draw,50);
  }
  new ResizeObserver(animate).observe(skyCanvas);
  new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;animate();}).observe(skyCanvas);
  document.addEventListener("visibilitychange",animate);
  reduced.addEventListener("change",animate);
  function setWeatherIcon() {
    $("skyWeather").firstElementChild.replaceWith(icon(/[云雨阴雾雪]/.test(description)?"cloud":night?"moon":"sun"));
  }
  function weather(data) {
    description=data.current.description||"";
    weatherMode=/雪/.test(description)?"snow":/雨/.test(description)?"rain":"";
    $("skyLocation").textContent=data.location.display_name||"南京";
    $("skyTemp").textContent=Math.round(data.current.temperature)+"°";
    $("skyWeather").title=description+" · 查看天气";
    skyCanvas.parentElement.classList.toggle("overcast",!!weatherMode);
    setWeatherIcon();animate();
  }
  function sky(hour){
    const phase=hour<5||hour>=19?"night":hour<9?"dawn":hour<16?"day":"sunset";
    if(document.body.dataset.sky===phase)return;
    document.body.dataset.sky=phase;
    night=phase==="night";
    setWeatherIcon();animate();
  }
  $("coachDetail").onclick=()=>{if($("ai-body").hidden)$("ai-collapse").click();};
  window.Cockpit=Object.freeze({begin,tasks,taskState:setTaskState,summary,refreshGreeting,advice,sky,weather,openTool,openApps:()=>open("apps")});
})();
