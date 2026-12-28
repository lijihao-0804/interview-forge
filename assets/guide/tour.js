(() => {
  "use strict";
  const script=document.currentScript;
  const root=new URL("../../",script.src);
  const url=path=>new URL(path,root).href;
  const find=s=>document.querySelector(s);
  const home=!!find("#cockpitTitle"), shelf=!!find("#shelfEdition");
  if (!home && !shelf && !find("#dashboardTitle")) return;
  const supplement=location.pathname.includes("/hot200-extra/");
  const writing=location.pathname.includes("/ai-handwriting/");
  const seen="forge.welcome.v1";
  const requested=new URLSearchParams(location.search).get("tour")==="1";
  const step=(selector,title,text,go,path)=>({selector,title,text,go,path});
  function route(){
    if (home) return [
      step(".resume-line","从这里继续学习","第一次来可以直接刷题或浏览书架。登录后，这里会根据学习记录显示上次的进度。","逛逛题库","index.html?tour=1"),
      step("#openSearch","记得关键词就能找","点这里搜索题名、知识点或应用。在电脑上，还可以按 Ctrl K 或 ⌘ K 打开搜索。","试试搜索","#openSearch"),
      step("#workspaceNav a[href='library/index.html'], .guest-books, .bottom-nav a[href='library/index.html']","按章节补基础","书架里有计算机基础、数据库和 AI 工程等课程。可以从一本书开始，也可以直接搜章节。","带我找书","library/index.html?tour=1"),
      step("#taskHeading","今天先复习什么？","先看待复习，再切换到计划。完成一项后，可以回到首页查看今天的进度。","看学习记录","pages/history.html"),
      step("#workspaceNav button[data-open=apps]:not([aria-label]), .tools [data-open=apps]","还有哪些功能？","打开全部应用，可以找到学习助手、模拟面试和更多练习入口。部分功能需要登录。","打开应用","#apps"),
      step(".guest-portal h2, .study-actions, #resumeLink","选一条学习路线","想练算法、补开发基础，或者准备 AI 工程面试？图文指南里有三条路线，每一步都可以直接打开。","选择学习路线","guide.html#paths")
    ];
    if (shelf) return [
      step("#shelfSearch","先搜你想弄懂的词","输入 Redis 或 Transformer，可以同时查书名、章节和题目。直接点搜索结果就能开始读。","试试搜索","#shelfSearch"),
      step("#shelfTracks","按学习目标筛选","选「系统学习」打基础，选「面试题库」练习，或进入「面经与项目实战」看真实场景。"),
      step(".shelf-layout","封面和列表随时切换","用封面找熟悉的书，用列表快速扫书名。下次打开时会记住你的选择。"),
      step("#moduleGrid .module-card:not([hidden]) .book-info","打开喜欢的书","点书名或封面进入目录。登录后点书签就能收藏整本书，在「已收藏」中快速找回。","开始选书")
    ];
    return [
      step("#search", "先找一道想练的题",writing?"试试输入 Softmax，或者根据方向和优先级筛选。":"可以输入题号、题名或方法。只想练一个知识点时，试试按专题筛选。","试试搜索","#search"),
      step("#track","选择目标方向","选开发或算法，两个方向都会保留通用题。再按优先级选 P0，先把常用方法写熟。","选择方向","#track"),
      step("#category","一次只练一个专题","先选一个专题，再用难度缩小范围。从两三道相似的题开始，比较它们的解法。"),
      step("#grid a[href*='chapter-'], #grid a[href*='03-'], #grid a","先自己想，再看题解",writing?"打开题目后，先从起始代码动手写，遇到困难再查看答案。":supplement?"打开题解，跟着例子推演。再点「本站 ACM」独立写一遍，提交评测需要登录。":"打开题解，先读题意，想一遍自己的方法。再切换 Java 或 Python，对照推导和代码。","开始选题")
    ];
  }

  const entry=document.createElement("button");
  entry.type="button";
  entry.className="if-tour-entry";
  entry.title="新手导览";
  entry.setAttribute("aria-label","新手导览");
  entry.innerHTML='<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.5 2c-1 .9-1.9 1-1.9 2.5M12 17h.01"/></svg>';
  if(home) find(".masthead .tools")?.prepend(entry);
  else if(shelf) find("#shelfExtras")?.prepend(entry);
  else find("#catalogTitle")?.after(entry);

  let invite,dialog,ring,steps,current,anchor,restore,resizeFrame;
  const mark=()=>{
    try{localStorage.setItem(seen,"seen");}catch{}
    invite?.remove();
  };
  const visible=el=>el && el.getClientRects().length && getComputedStyle(el).visibility!=="hidden";
  const target=s=>s.split(",").map(part=>[...document.querySelectorAll(part)].find(visible)).find(Boolean);
  function position(){
    if(!dialog?.open)return;
    if(!visible(anchor))anchor=target(steps[current].selector);
    const box=anchor?.getBoundingClientRect();
    const w=innerWidth,h=innerHeight,pad=12,dh=dialog.offsetHeight,dw=dialog.offsetWidth;
    if(!box){ring.hidden=true;dialog.style.top=Math.max(pad,(h-dh)/2)+"px";dialog.style.left=(w-dw)/2+"px";return;}
    const left=Math.max(5,box.left-5),right=Math.min(w-5,box.right+5);
    const top=Math.max(5,box.top-5),bottom=Math.min(h-5,box.bottom+5);
    ring.hidden=right<=left||bottom<=top;
    Object.assign(ring.style,{top:top+"px",left:left+"px",width:Math.max(0,right-left)+"px",height:Math.max(0,bottom-top)+"px"});
    const y=bottom+dh+28<=h ? bottom+14 : top>=dh+28 ? top-dh-14 : (box.top<h/2?h-dh-pad:pad);
    dialog.style.top=Math.max(pad,y)+"px";
    dialog.style.left=Math.max(pad,Math.min(w-dw-pad,(left+right-dw)/2))+"px";
  }
  function schedule(){
    cancelAnimationFrame(resizeFrame);
    resizeFrame=requestAnimationFrame(position);
  }
  function show(n){
    current=n;
    const s=steps[n];
    anchor=target(s.selector);
    dialog.querySelector("small").textContent="新手导览　"+(n+1)+" / "+steps.length;
    dialog.querySelector("h2").textContent=s.title;
    dialog.querySelector("p").textContent=s.text;
    dialog.querySelector("progress").value=n+1;
    const prev=dialog.querySelector("[data-prev]"),next=dialog.querySelector("[data-next]");
    prev.disabled=!n;
    next.textContent=n+1===steps.length?(s.go||"完成"):"下一步 →";
    const go=dialog.querySelector("[data-go]");
    go.hidden=!s.path || n+1===steps.length;
    go.textContent=s.go||"";
    if(anchor){
      const r=anchor.getBoundingClientRect();
      if(r.top<78||r.bottom>innerHeight-85)anchor.scrollIntoView({block:"center",behavior:"instant"});
    }
    position();
    next.focus({preventScroll:true});
    schedule();
  }
  function stop(){
    window.removeEventListener("resize",schedule);
    window.removeEventListener("scroll",schedule,true);
    cancelAnimationFrame(resizeFrame);
    dialog?.close();
    dialog?.remove();
    ring?.remove();
    dialog=null;
    if(visible(restore))restore.focus({preventScroll:true});
  }
  function follow(){
    const path=steps[current].path;
    stop();
    if(!path)return;
    if(path==="#apps"){target(".tools [data-open=apps], #workspaceNav button[data-open=apps]")?.click();return;}
    if(path==="#openSearch"){find(path).click();return;}
    if(path.startsWith("#")){find(path)?.focus();return;}
    location.assign(url(path));
  }
  function start(){
    if(dialog || find("dialog[open],.weather-modal.open"))return;
    if(home && !visible(find("#homePage"))){location.assign(url("cockpit.html?tour=1"));return;}
    mark();
    if(shelf)find("#shelfMore")?.setAttribute("aria-expanded","false");
    steps=route().filter(s=>target(s.selector));
    if(!steps.length){location.assign(url("guide.html"));return;}
    restore=visible(entry)?entry:document.activeElement;
    ring=document.createElement("div");
    ring.id="if-tour-ring";
    ring.setAttribute("aria-hidden","true");
    dialog=document.createElement("dialog");
    dialog.id="if-tour";
    dialog.setAttribute("aria-labelledby","if-tour-title");
    dialog.setAttribute("aria-describedby","if-tour-text");
    dialog.innerHTML='<progress></progress><div class="ift-inner"><button type="button" class="ift-close" aria-label="退出导览">×</button><small></small><div aria-live="polite"><h2 id="if-tour-title"></h2><p id="if-tour-text"></p></div><button type="button" data-go></button><div class="ift-row"><a data-navigation-policy="same-tab">图文指南</a><button type="button" data-prev>上一步</button><button type="button" data-next></button></div></div>';
    document.body.append(ring,dialog);
    dialog.querySelector("progress").max=steps.length;
    dialog.querySelector("progress").setAttribute("aria-label","导览进度");
    dialog.querySelector("a").href=url("guide.html");
    dialog.querySelector(".ift-close").onclick=stop;
    dialog.querySelector("[data-prev]").onclick=()=>show(current-1);
    dialog.querySelector("[data-go]").onclick=follow;
    dialog.querySelector("[data-next]").onclick=()=>current+1<steps.length?show(current+1):follow();
    dialog.addEventListener("cancel",e=>{e.preventDefault();stop();});
    dialog.addEventListener("keydown",e=>{
      if(e.key==="ArrowRight" && current<steps.length-1)show(current+1);
      if(e.key==="ArrowLeft" && current>0)show(current-1);
    });
    window.addEventListener("resize",schedule);
    window.addEventListener("scroll",schedule,true);
    dialog.showModal();
    show(0);
  }
  entry.onclick=start;
  if(requested){
    const here=new URL(location.href);
    here.searchParams.delete("tour");
    try{history.replaceState(history.state,"",here.href);}catch{}
    // Let the account check finish mounting task rows and the first question.
    const ready = writing ? window.handwritingReady : window.InterviewForgeGuestAuth?.ready?.();
    Promise.race([Promise.resolve(ready).catch(()=>{}), new Promise(resolve=>setTimeout(resolve,1200))])
      .then(()=>requestAnimationFrame(start));
  }else if(home && !location.hash){
    try{if(localStorage.getItem(seen))return;}catch{return;}
    invite=document.createElement("div");
    invite.id="if-welcome";
    invite.innerHTML='<strong>第一次来？</strong><button type="button" data-walk>带我逛逛 →</button><a data-navigation-policy="same-tab">图文指南</a><button type="button" class="ift-close" aria-label="关闭新手提示">×</button>';
    invite.querySelector("[data-walk]").onclick=start;
    invite.querySelector(".ift-close").onclick=mark;
    invite.querySelector("a").href=url("guide.html");
    invite.querySelector("a").onclick=mark;
    find(".vista")?.after(invite);
    try{localStorage.setItem(seen,"seen");}catch{}
  }
})();
