/* Mobile reading controls for book chapters and all solution collections.
 * The original links, status widgets, language selection and editor stay live.
 */
(() => {
  "use strict";
  const $ = (selector, scope=document) => scope.querySelector(selector);
  const all = (selector, scope=document) => Array.from(scope.querySelectorAll(selector));
  const body = document.body;
  const article = $(".hot100-solution, .chapter-shell .reader-body");
  const book = article?.classList.contains("reader-body");
  const main = article?.closest("main");
  const title = main && $("h1",main);
  if (!title || $("#mobileReaderDock")) return;
  const compact = matchMedia("(max-width: 1150px)");
  const unit = book ? "章" : "题";
  const sourceNav = $(book ? ".chapter-nav" : ".problem-nav", main);
  const status = $(book ? ".chapter-status" : "#solutionProgress",main);
  const topLinks = book ? ".chapter-shell > .topbar a" : ".site-topbar a";
  const topicLinks = book ? ".shelf-topic-rail .shelf-topic-link" : ".sol-rail-left .sol-nav-item";
  const iconPaths = {
    outline:"M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1",
    left:"m15 6-6 6 6 6", right:"m9 6 6 6-6 6",
    more:"M5 12h.1m6.9 0h.1m6.9 0h.1",
    top:"M5 5h14M12 20V9m-5 5 5-5 5 5",
    close:"M6 6l12 12M6 18 18 6",
    progress:"M4 19h16M6 15v-4m6 4V5m6 10V8",
    expand:"M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
    code:"m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    demo:"M4 4h16v16H4ZM10 8l6 4-6 4Z",
    write:"m4 16 12-12 4 4-12 12H4Zm9-9 4 4",
    theme:"M21 13A9 9 0 1 1 11 3a8 8 0 0 0 10 10Z",
    message:"M4 4h16v12H9l-5 4V4Zm4 5h8m-8 3h4"
  };
  function element(tag, cls, label) {
    const el = document.createElement(tag);
    if (cls) el.className=cls;
    if (label) el.textContent=label;
    return el;
  }
  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 24 24");
    svg.setAttribute("aria-hidden","true");
    const path = document.createElementNS(svg.namespaceURI,"path");
    path.setAttribute("d",iconPaths[name]);
    if(name==="more") path.setAttribute("stroke-width","4");
    svg.append(path);
    return svg;
  }
  function button(label, act, symbol, cls="") {
    const b=element("button",cls,label);
    b.type="button";
    if(symbol) b.prepend(icon(symbol));
    b.addEventListener("click",act);
    return b;
  }
  function link(label,source,cls) {
    const a=element("a",cls,label);
    a.href=source.href;
    a.dataset.navigationPolicy="same-tab";
    return a;
  }
  function name(source) {
    return source.textContent.trim().replace(/\s+/g," ");
  }
  function visible(node) {
    return node && node.getClientRects().length && !node.closest("[hidden],[inert]") &&
      getComputedStyle(node).visibility!=="hidden";
  }
  // Use the current, filtered destinations. The handwriting reader can change
  // these links after its progress request or a "completed" toggle.
  const bar=element("div","mr-head");
  const back=element("a","mr-back");
  back.dataset.navigationPolicy="same-tab";
  const statusButton=button("学习记录",()=>toggleStatus(!body.classList.contains("mr-records")),"progress","mr-status");
  const crumbs=$(book?".breadcrumb":".page-breadcrumb",main);
  const originalCatalog=crumbs && (book ? all("a",crumbs).at(-1) : $("a",crumbs));
  bar.append(back);
  if (!book && crumbs) {
    const topic=$('[aria-current="page"]',crumbs);
    if (topic) bar.append(element("span","mr-topic",name(topic)));
  }
  if (status) {
    status.id ||= "mrChapterStatus";
    statusButton.setAttribute("aria-controls",status.id);
    statusButton.setAttribute("aria-expanded","false");
    bar.append(statusButton);
  }
  function toggleStatus(show) {
    body.classList.toggle("mr-records",show);
    statusButton.setAttribute("aria-expanded",String(show));
    const details=status?.closest("details.solution-phone-progress");
    if(details) details.open=show;
  }
  main.prepend(bar);
  const dock=element("nav","mr-dock");
  dock.id="mobileReaderDock";
  dock.setAttribute("aria-label","阅读导航");
  const outlineButton=button("目录",()=>openPanel("outline"),"outline","mr-directory");
  const toolsButton=button("工具",()=>openPanel("tools"),"more","mr-tools");
  const prev=element("a","mr-step","上一"+unit);
  const next=element("a","mr-step","下一"+unit);
  prev.prepend(icon("left"));next.append(icon("right"));
  dock.append(outlineButton,prev,next,toolsButton);
  for (const b of [outlineButton,toolsButton]) {
    b.setAttribute("aria-haspopup","dialog");
    b.setAttribute("aria-controls","mrPanel");
  }
  function refreshNav() {
    const links=sourceNav ? all("a[href]:not([hidden])",sourceNav) : [];
    const left=links.find(a=>a.dataset.chapterNav==="prev" || /上一[题章]/.test(name(a)));
    const right=links.find(a=>a.dataset.chapterNav==="next" || /下一[题章]/.test(name(a)));
    for(const [b,source] of [[prev,left],[next,right]]) {
      b.dataset.navigationPolicy="same-tab";
      if (source) {
        b.href=source.href;
        b.removeAttribute("aria-disabled");
        b.title=name(source);
      } else {
        b.removeAttribute("href");
        b.removeAttribute("title");
        b.setAttribute("aria-disabled","true");
      }
    }
    const catalog=links.find(a=>a!==left && a!==right) || originalCatalog;
    back.hidden=!catalog;
    if(catalog) {
      back.href=catalog.href;
      const label=originalCatalog ? name(originalCatalog).replace(/\s*面板$/u,"") : "返回目录";
      back.replaceChildren(icon("left"),element("span","",label));
    }
  }
  refreshNav();
  if (sourceNav) new MutationObserver(refreshNav).observe(sourceNav,{
    subtree:true,childList:true,attributes:true,attributeFilter:["href","hidden"]
  });
  const panel=element("dialog","mr-dialog");
  panel.id="mrPanel";
  panel.setAttribute("aria-label","阅读菜单");
  const inside=element("div","mr-sheet");
  const panels=element("div","mr-tabs");
  const listing=element("div","mr-list");
  const closeButton=button("",()=>panel.close(),"close","mr-close");
  closeButton.setAttribute("aria-label","关闭阅读菜单");
  const search=element("input","mr-search");
  search.type="search";
  search.autocomplete="off";
  const tabs=new Map();
  for (const [key,label] of [["outline","本页目录"],["topic",book?"全书章节":"同专题"],["tools","工具"]]) {
    if (key==="topic" && !$(topicLinks)) continue;
    const control=button(label,()=>choose(key));
    tabs.set(key,control);
    panels.append(control);
  }
  panels.append(closeButton);
  inside.append(panels,search,listing);
  panel.append(inside);
  body.append(dock,panel);
  let tab, rows=[], opener;
  panel.addEventListener("click",event=>{if(event.target===panel) panel.close();});
  panel.addEventListener("close",()=>{
    body.classList.remove("mr-open");
    if (opener && document.activeElement===body) opener.focus({preventScroll:true});
    opener=null;
  });
  function openPanel(key) {
    opener=document.activeElement;
    panel.showModal();
    body.classList.add("mr-open");
    choose(key);
  }
  function jump(target) {
    opener=null;
    if (panel.open) panel.close();
    for (let p=target.parentElement;p;p=p.parentElement) {
      if(p.matches("details:not([open])")) p.open=true;
    }
    if(target===bar && location.hash) history.replaceState(history.state,"",location.pathname+location.search);
    if (target.id) {
      // Use the real fragment for back/forward navigation, including repeated jumps.
      const dest=new URL(location.href);
      dest.hash=target.id;
      if(location.hash!==dest.hash) location.hash=dest.hash;
    }
    if(!target.hasAttribute("tabindex")) {
      target.tabIndex=-1;
      target.addEventListener("blur",()=>target.removeAttribute("tabindex"),{once:true});
    }
    target.focus({preventScroll:true});
    target.scrollIntoView({block:"start",behavior:"instant"});
  }
  function addShortcuts() {
    const actions=$("#selftestBar",article);
    if(!actions || $(".mr-shortcut",actions)) return;
    const demo=$("#interactive-demo-title",article);
    const editor=$("#editor",article);
    if($(".codehilite pre",article)) actions.append(button("看代码",()=>{
      const sample=all(".codehilite .mr-code",article).find(visible);
      if(sample) jump(sample);
      else openPanel("outline");
    },"code","mr-shortcut"));
    if(editor) actions.append(button("去练习",()=>jump(editor),"write","mr-shortcut"));
    else if(demo) actions.append(button("看演示",()=>jump(demo),"demo","mr-shortcut"));
  }
  function outlineRows() {
    // Derive anchors from what is currently readable, never from hidden
    // language panels, unexpanded answers or the desktop rail alone.
    const items=[title,...all("h2[id],h3[id],h4[id],details#editor,details#notes",article)
      .filter(h=>visible(h) && !h.closest(".solution-progress,.mr-codebar"))];
    const current=items.filter(h=>h.getBoundingClientRect().top<=72).at(-1)||title;
    return items.map(h=>{
      const summary=h.matches("details") ? $("summary",h) : h;
      const label=h===title?"回到页首":name(summary||h);
      const row=button(label,()=>jump(h===title?bar:h),h===title?"top":null,"mr-jump");
      if (h.id) row.dataset.anchor=h.id;
      row.dataset.level=h.tagName;
      if(h===current) row.setAttribute("aria-current","location");
      return row;
    });
  }
  function chapterRows() {
    return all(topicLinks).filter(a=>a.hasAttribute("href")&&!a.hidden).map(a=>{
      const num=$(".shelf-topic-number",a);
      const label=num?name(num)+"　"+name($(".shelf-topic-label",a)||a):name(a);
      const row=link(label,a,"mr-jump");
      if (a.matches(".current,.active,[aria-current=page]") || a.pathname===location.pathname) {
        row.setAttribute("aria-current","page");
        row.addEventListener("click",e=>{e.preventDefault();panel.close();});
      }
      return row;
    });
  }
  function filterRows() {
    const key=search.value.trim().toLocaleLowerCase();
    const found=rows.filter(row=>name(row).toLocaleLowerCase().includes(key));
    listing.replaceChildren(...found);
    if(!found.length) listing.append(element("p","mr-empty","没有找到匹配的标题"));
    listing.scrollTop=0;
    const current=$("[aria-current]",listing);
    if(current && !key) listing.scrollTop=current.offsetTop-listing.clientHeight*.34;
  }
  search.addEventListener("input",filterRows);
  function choose(key) {
    tab=key;
    tabs.forEach((b,k)=>b.setAttribute("aria-pressed",String(k===key)));
    tabs.get(key).focus({preventScroll:true});
    search.value="";
    search.placeholder=key==="topic" ? (book?"搜索章节":"搜索专题题目") : "搜索本页小节";
    search.setAttribute("aria-label",search.placeholder);
    search.hidden=true;
    listing.replaceChildren();
    listing.scrollTop=0;
    if(key==="tools") renderTools();
    else {
      rows=key==="topic" ? chapterRows() : outlineRows();
      search.hidden=rows.length<=7;
      filterRows();
    }
  }

  const setting="forge.reader.font.v1";
  function setType(size) {
    body.dataset.readerFont=String(size);
    all("[data-reading-size]",panel).forEach(b=>b.setAttribute("aria-pressed",String(+b.dataset.readingSize===size)));
  }
  function readFont() {
    try { return Number(localStorage.getItem(setting))||16; } catch {return 16;}
  }
  const sizes=[15,16,18,20];
  setType(sizes.includes(readFont()) ? readFont() : 16);
  function renderTools() {
    function group(label) {
      const block=element("div","mr-group");
      block.append(element("strong","",label));
      listing.append(block);
      return block;
    }
    const type=group("正文字号");
    for(const size of sizes) {
      const b=button(String(size),()=>{
        setType(size);
        try { localStorage.setItem(setting,String(size)); } catch {}
      });
      b.dataset.readingSize=String(size);
      type.append(b);
    }
    setType(+body.dataset.readerFont);
    const options=group("阅读工具");
    options.append(button("回到页首",()=>jump(bar),"top"));
    function proxy(group,node,label,symbol) {
      if (!node || node.hidden || node.disabled) return;
      group.append(button(label,()=>{panel.close();node.click();},symbol));
    }
    proxy(options,$("#forge-theme-btn"),"切换主题","theme");
    proxy(options,$("#forge-fb-btn"),"问题反馈","message");
    proxy(options,$("#if-ai-launcher, .fap-ai"),"AI 助手");
    const opt=all(".glossary-ctl .gc-opt");
    if(opt.length) {
      const terms=group("术语注释");
      opt.forEach(source=>{
        const b=button(source.dataset.d==="all"?"全部显示":"每节一次",()=>{
          source.click();
          renderTools();
        });
        b.setAttribute("aria-pressed",String(source.classList.contains("on")));
        terms.append(b);
      });
      proxy(terms,$(".gc-reset"),"重新标注");
    }
    const personal=all("#forge-auth-pill :is(a[href],button):not(.fap-ai):not([hidden])");
    if(personal.length) {
      const account=group("账号");
      personal.forEach(el=>proxy(account,el,name(el)||el.title||"个人设置"));
    }
    const shortcuts=group("站内导航");
    const known=new Set();
    all(topLinks+", .mr-extras a[href]").forEach(a=>{
      if (!a.href || !name(a) || known.has(a.href) || a.closest(".problem-nav,.site-brand")) return;
      known.add(a.href);
      const item=link(name(a),a);
      if(a.hash && a.pathname===location.pathname) item.addEventListener("click",()=>panel.close());
      shortcuts.append(item);
    });
  }

  // Use the source text for copying, regardless of line wrapping or font size.
  // Mobile book chapters also have an inline copy button inside <pre>.
  function ensureWrappedLines(pre) {
    const code = $("code", pre) || pre;
    if (code.dataset.mrLinesWrapped === "1") return;
    const html = code.innerHTML;
    if (!html || !html.includes("\n")) return;
    if (typeof code._mrOrigHtml !== "string") code._mrOrigHtml = html;
    if (typeof code._mrOrigText !== "string") code._mrOrigText = code.textContent;
    // Split on newlines outside tags while keeping span nesting valid per logical line.
    const rawLines = html.split("\n");
    const openStack = [];
    const wrapped = rawLines.map(line => {
      const prefix = openStack.join("");
      const tagRe = /<\/?span\b[^>]*>/gi;
      let m;
      while ((m = tagRe.exec(line)) !== null) {
        if (m[0].startsWith("</")) openStack.pop();
        else openStack.push(m[0]);
      }
      const suffix = openStack.slice().reverse().map(() => "</span>").join("");
      return '<span class="mr-code-line">' + prefix + line + suffix + "</span>";
    });
    code.innerHTML = wrapped.join("");
    code.dataset.mrLinesWrapped = "1";
  }
  function restoreUnwrappedLines(pre) {
    const code = $("code", pre) || pre;
    if (code.dataset.mrLinesWrapped !== "1" || typeof code._mrOrigHtml !== "string") return;
    code.innerHTML = code._mrOrigHtml;
    delete code.dataset.mrLinesWrapped;
  }
  function sourceText(pre) {
    const code=$("code",pre);
    if(code) {
      if (typeof code._mrOrigText === "string") return code._mrOrigText;
      return code.textContent;
    }
    const clone=pre.cloneNode(true);
    all("button",clone).forEach(b=>b.remove());
    return clone.textContent;
  }
  async function copySource(pre,control) {
    const text=sourceText(pre);
    let copied=false;
    try { await navigator.clipboard.writeText(text); copied=true; }
    catch {
      const input=element("textarea","mr-clipboard");
      input.value=text;
      input.readOnly=true;
      (control.closest("dialog")||body).append(input);
      input.select();
      try { copied=document.execCommand("copy"); } catch {}
      input.remove();
      control.focus({preventScroll:true});
    }
    control.textContent=copied?"已复制":"请长按复制";
    setTimeout(()=>control.textContent="复制",1500);
  }
  const full=element("dialog","mr-dialog mr-full");
  full.setAttribute("aria-label","全屏代码");
  body.append(full);
  // Older book pages use Escape and Ctrl+arrows to leave a chapter.
  // A modal owns those keys until the native dialog is dismissed.
  for(const dialog of [full,panel]) dialog.addEventListener("keydown",event=>{
    if(["Escape","ArrowLeft","ArrowRight"].includes(event.key)) event.stopPropagation();
  });
  full.addEventListener("close",()=>{
    full.replaceChildren();
    body.classList.remove("mr-open");
  });
  function fullscreen(pre,label) {
    const clone=pre.cloneNode(true);
    all("[id]",clone).forEach(node=>node.removeAttribute("id"));
    all("button",clone).forEach(node=>node.remove());
    clone.removeAttribute("id");
    clone.removeAttribute("style");
    clone.tabIndex=0;
    const header=element("div","mr-full-head");
    const close=button("退出",()=>full.close(),"close");
    header.append(element("strong","",label),close);
    const frame=element("div","mr-full-source");
    frame.append(clone);
    full.append(header,codeControls(clone,label,true),frame);
    body.classList.add("mr-open");
    full.showModal();
    full.style.setProperty("--mr-code-size","14px");
    clone.scrollLeft=pre.scrollLeft;
  }
  function codeControls(pre,label,expanded=false) {
    const tools=element("div","mr-codebar");
    if(expanded) {
      let size=14;
      const resize=n=>{
        size=Math.max(11,Math.min(23,size+n));
        full.style.setProperty("--mr-code-size",size+"px");
        smaller.disabled=size===11;
        larger.disabled=size===23;
      };
      const smaller=button("A−",()=>resize(-1));
      const larger=button("A+",()=>resize(1));
      smaller.setAttribute("aria-label","减小代码字号");
      larger.setAttribute("aria-label","增大代码字号");
      tools.append(smaller,larger);
    } else {
      tools.append(element("span","",label),button("全屏",()=>fullscreen(pre,label),"expand"));
    }
    const wrap=button("换行",()=>{
      const on=pre.classList.toggle("code-wrap");
      pre.classList.toggle("code-nowrap",!on);
      if(on) ensureWrappedLines(pre);
      else restoreUnwrappedLines(pre);
      pre.scrollLeft=0;
      wrap.setAttribute("aria-pressed",String(on));
      wrap.textContent=on?"原样":"换行";
      if(!expanded) updateOverflow(pre);
    });
    if(pre.classList.contains("code-wrap")) ensureWrappedLines(pre);
    wrap.setAttribute("aria-pressed",String(pre.classList.contains("code-wrap")));
    wrap.textContent=pre.classList.contains("code-wrap")?"原样":"换行";
    const copy=button("复制",()=>copySource(pre,copy));
    tools.append(wrap,copy);
    return tools;
  }
  function updateOverflow(pre) {
    const group=pre.parentElement;
    group.classList.toggle("mr-more-right",pre.scrollWidth-pre.clientWidth-pre.scrollLeft>3);
    group.classList.toggle("mr-more-left",pre.scrollLeft>3);
  }
  const observer=new ResizeObserver(items=>items.forEach(({target})=>updateOverflow(target)));
  function markOverflow(event) { updateOverflow(event.currentTarget); }
  function restoreCode() {
    observer.disconnect();
    for(const group of all(".mr-code",article)) {
      const pre=$("pre",group);
      if(!pre) continue;
      pre.removeEventListener("scroll",markOverflow);
      group.replaceWith(pre);
      const wrap=$(".code-toolbar [aria-pressed]",pre.parentElement);
      if(wrap) {
        const active=pre.classList.contains("code-wrap");
        wrap.setAttribute("aria-pressed",String(active));
        wrap.textContent=active?"原样":"换行";
      }
    }
  }
  function enhanceCode() {
    for (const pre of all("pre",article)) {
      if(pre.closest(".mr-code,.mermaid,.reader-visual,.hljs-mermaid,.hand-editor,#editor,.practice-playground,.tl-lab,[data-no-mobile-code]")) continue;
      const code=$("code",pre);
      if (!code && !pre.closest(".code-block,.codehilite")) continue;
      const language=Array.from(code?.classList||[]).find(c=>c.startsWith("language-"))?.slice(9)
        ||pre.closest("[data-lang]")?.dataset.lang ||"";
      const label=({cpp:"C++",javascript:"JavaScript",python:"Python",java:"Java",go:"Go",text:"文本",plaintext:"文本",bash:"Bash"})[language]
        || language.toUpperCase() || "代码";
      const group=element("div","mr-code");
      pre.before(group);
      group.append(codeControls(pre,label),pre);
      pre.addEventListener("scroll",markOverflow,{passive:true});
      observer.observe(pre);
    }
  }
  // Hide the old link paragraph only after its links are available in Tools.
  const extras=$("#solutionProgressToast + p",article);
  if(extras && $("a",extras)) {
    const residual=extras.cloneNode(true);
    all("a",residual).forEach(a=>a.remove());
    if(!residual.textContent.replace(/[\s·|←]/g,"")) extras.classList.add("mr-extras");
  }
  let ticking=false;
  function updateProgress() {
    ticking=false;
    const length=document.documentElement.scrollHeight-innerHeight;
    dock.style.setProperty("--mr-read",String(length>0?Math.min(1,Math.max(0,scrollY/length)):0));
  }
  function onScroll() {
    if(!ticking && compact.matches) {
      ticking=true;
      requestAnimationFrame(updateProgress);
    }
  }
  function layout() {
    body.classList.toggle("mobile-reading",compact.matches);
    if(!compact.matches) {
      if(panel.open) panel.close();
      if(full.open) full.close();
      toggleStatus(false);
      all(".mr-shortcut",article).forEach(b=>b.remove());
      restoreCode();
      return;
    }
    if (body.classList.contains("mr-records")) toggleStatus(true);
    enhanceCode();
    addShortcuts();
    onScroll();
  }
  window.addEventListener("scroll",onScroll,{passive:true});
  window.addEventListener("resize",onScroll,{passive:true});
  compact.addEventListener("change",layout);
  window.addEventListener("pageshow",layout);
  document.addEventListener("forge-lang-change",()=>{ if(panel.open && tab==="outline") choose(tab); });
  layout();
})();
