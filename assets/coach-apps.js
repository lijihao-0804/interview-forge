// First-party shortcuts only. Availability, permissions and drafts belong to the
// original controls. A shortcut can open a panel, never submit a turn or grant access.
(function () {
  "use strict";

  const apps = [
    {id:"repo", label:"GitHub 仓库", detail:"选取仓库和代码，练习项目追问", control:"materialsOpen",
      path:"M12 .7a11.6 11.6 0 0 0-3.67 22.61c.58.1.79-.25.79-.56v-2.16c-3.23.7-3.91-1.37-3.91-1.37-.53-1.34-1.29-1.7-1.29-1.7-1.05-.72.08-.71.08-.71 1.16.08 1.78 1.2 1.78 1.2 1.03 1.78 2.71 1.27 3.37.97.11-.75.41-1.27.74-1.56-2.58-.29-5.29-1.29-5.29-5.73 0-1.27.45-2.31 1.2-3.12-.12-.29-.52-1.48.11-3.08 0 0 .98-.31 3.19 1.19a11.2 11.2 0 0 1 5.8 0c2.21-1.5 3.19-1.19 3.19-1.19.63 1.6.23 2.79.11 3.08.75.81 1.2 1.85 1.2 3.12 0 4.45-2.71 5.44-5.3 5.73.42.36.79 1.07.79 2.16v3.17c0 .31.21.67.8.56A11.6 11.6 0 0 0 12 .7Z"},
    {id:"library", label:"资料空间", detail:"管理文件，挑选本轮要用的资料", control:"materialsSpace",
      path:"M3 17V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v2M3 18l2-7h17l-2 8a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2Z"},
    {id:"pdf", label:"简历 PDF", detail:"导入简历，按经历准备面试", control:"materialsOpen",
      path:"M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Zm0 0v6h6M8 12h8M8 16h5"},
    {id:"practice", label:"动手练习", detail:"打开互动实验，重练学过的内容", control:"practiceOpen",
      path:"m7 6-5 6 5 6m10-12 5 6-5 6M14 4l-4 16"},
    {id:"interview", label:"模拟面试", detail:"选择面试岗位和提问方式", control:"interviewOpen",
      path:"M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6"},
    {id:"plan", label:"AI 规划", detail:"从一个目标开始安排练习", control:"planOpen",
      path:"M4 20h12a4 4 0 0 0 0-8H8a4 4 0 1 1 0-8h10m-3-3 3 3-3 3M6 20a2 2 0 1 1-4 0 2 2 0 0 1 4 0"},
    {id:"actions", label:"学习操作", detail:"安排计划、标记薄弱题、同步 LeetCode", control:"coachCommands",
      path:"M10 5h11M10 12h11m-11 7h11M2 5l2 2 3-4M2 12l2 2 3-4M2 19l2 2 3-4"},
    {id:"memory", label:"记忆与授权", detail:"查看记忆，管理个性化学习权限", control:"memoryButton",
      path:"m12 2 9 4v5c0 5-4 9-9 11-5-2-9-6-9-11V6ZM8 12l3 3 5-6"}
  ];
  const deepLinkIds = ["repo", "pdf", "library", "interview", "practice"];
  const pendingDeepLinks = ["library", "pdf"];
  function deepLinkTarget() {
    if (!location.hash.startsWith("#tool-")) return "";
    const id = location.hash.slice(6);
    return deepLinkIds.includes(id) ? id : "";
  }
  const bootTarget = deepLinkTarget();
  if (pendingDeepLinks.includes(bootTarget)) document.documentElement.dataset.appPending = bootTarget;
  const pinPath = "m9 3 12 12m-10-10-4 6-4 1 9 9 1-4 6-4M7.5 16.5 2 22";
  const key = "if:chat:shortcuts:v1";
  const byId = id => document.getElementById(id);
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  };

  function icon(path, solid = false) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    const line = document.createElementNS(ns, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    line.setAttribute("d", path);
    line.setAttribute("fill", solid ? "currentColor" : "none");
    if (!solid) line.setAttribute("stroke", "currentColor");
    svg.append(line);
    return svg;
  }

  function preferences() {
    try {
      const ids = JSON.parse(localStorage.getItem(key));
      if (Array.isArray(ids)) return new Set(apps.filter(a => ids.includes(a.id)).map(a => a.id));
    } catch { /* Storage can be disabled in private browsing. */ }
    return new Set(["library","pdf","practice"]);
  }

  function mount(opts) {
    const rail = byId("appRail"), compact = byId("appCompact"), catalog = byId("appCatalog");
    const drawer = byId("sessionDrawer"), notice = byId("appNotice"), github = byId("appGitHub");
    const pinned = preferences();
    const shortcuts = new Map(), rows = new Map();
    // A link from the cockpit may request a panel, never a submit action.
    let requested = deepLinkTarget();
    let pendingRun = 0, pendingDestination = "";
    if (requested) {
      history.replaceState(history.state, "", location.pathname + location.search);
      if (pendingDeepLinks.includes(requested)) beginPending(requested);
    }

    function showPending(destination) {
      const app = apps.find(item => item.id === destination);
      const panel = byId("appPending"), chat = panel?.closest(".chat");
      pendingDestination = destination;
      document.documentElement.dataset.appPending = destination;
      if (!app || !panel) return;
      const title = byId("appPendingTitle"), detail = byId("appPendingDetail");
      if (title) title.textContent = "正在打开" + (/^[A-Z]/.test(app.label) ? " " : "") + app.label + "…";
      if (detail) detail.textContent = "正在确认访问权限，完成后会自动打开。";
      panel.dataset.destination = destination;
      panel.hidden = false;
      chat?.classList.add("app-pending");
    }

    function hidePending() {
      pendingDestination = "";
      document.documentElement.removeAttribute("data-app-pending");
      const panel = byId("appPending"), chat = panel?.closest(".chat");
      if (!panel) return;
      delete panel.dataset.destination;
      panel.hidden = true;
      chat?.classList.remove("app-pending");
    }

    function beginPending(destination) {
      pendingRun++;
      showPending(destination);
      return pendingRun;
    }

    function settlePending(run) {
      if (run !== pendingRun) return;
      pendingRun++;
      hidePending();
    }

    function cancelPending() {
      pendingRun++;
      requested = "";
      hidePending();
    }

    const available = app => {
      const control = byId(app.control);
      return opts.ready() && control && !control.hidden && !control.disabled;
    };

    async function launch(app, fromDeepLink = false) {
      if (!available(app)) return false;
      requested = "";
      if (!fromDeepLink) cancelPending();
      if (catalog.open) catalog.close();
      if (drawer.open) drawer.close();
      const control = byId(app.control);
      if (app.id === "actions") {
        control.open = true;
        control.querySelector("summary").focus();
        return true;
      } else if (app.control.startsWith("materials")) {
        if (fromDeepLink && pendingDeepLinks.includes(app.id)) {
          return !!(opts.openDeepLink && await opts.openDeepLink(app.id));
        }
        opts.browse?.(app.id);
        return true;
      } else {
        control.click();
        return true;
      }
    }

    function shortcut(app, detailed) {
      const button = element("button","app-launch");
      button.type = "button";
      button.dataset.app = app.id;
      button.setAttribute("aria-label", "打开" + (/^[A-Z]/.test(app.label) ? " " : "") + app.label);
      if (app.id !== "actions") button.setAttribute("aria-haspopup","dialog");
      const badge = element("span","app-badge");
      badge.append(icon(app.path, app.id === "repo"));
      const copy = element("span","app-copy",app.label);
      if (detailed) copy.append(element("small","",app.detail));
      button.append(badge,copy);
      button.onclick = () => launch(app);
      return button;
    }

    function sync() {
      const ready = opts.ready();
      for (const app of apps) {
        const fixed = app.id === "repo" || pinned.has(app.id);
        const button = shortcuts.get(app.id);
        const row = rows.get(app.id);
        const enabled = available(app);
        // While a reply is streaming leave the previous shortcuts in place so
        // history doesn't jump under the pointer. Re-evaluate feature flags at rest.
        if (ready) row.hidden = !enabled;
        button.hidden = row.hidden || !fixed;
        button.disabled = row.firstElementChild.disabled = !enabled;
        if (app.id === "repo") github.disabled = !enabled;
        else row.lastElementChild.setAttribute("aria-pressed", String(fixed));
      }
      notice.hidden = ready;
      notice.textContent = ready ? "" : "对话就绪后即可打开应用。";
      if (ready && requested) {
        const destination = requested;
        const app = apps.find(item => item.id === requested);
        if (app && available(app)) {
          requested = "";
          if (pendingDeepLinks.includes(destination)) {
            const run = pendingDestination === destination ? pendingRun : beginPending(destination);
            queueMicrotask(async () => {
              if (run !== pendingRun) return;
              if (document.querySelector("dialog[open]")) {
                settlePending(run);
                return;
              }
              try {
                await launch(app, true);
              } catch (err) {
                opts.unavailable?.(err?.message || "暂时无法打开应用，请稍后重试。");
              }
              settlePending(run);
            });
          } else {
            queueMicrotask(() => {
              if (document.querySelector("dialog[open]")) return;
              launch(app, true).catch(function (err) {
                opts.unavailable?.(err?.message || "暂时无法打开应用，请稍后重试。");
              });
            });
          }
        }
      }
    }

    const observer = new MutationObserver(sync);
    for (const app of apps) {
      const button = shortcut(app,false);
      shortcuts.set(app.id,button);
      byId("appShortcuts").append(button);
      const row = element("div","app-row");
      rows.set(app.id,row);
      row.append(shortcut(app,true));
      if (app.id === "repo") {
        row.append(element("span","app-fixed","常驻"));
        github.append(icon(app.path,true));
        github.onclick = () => launch(app);
      } else {
        const pin = element("button","app-pin");
        pin.type = "button";
        pin.setAttribute("aria-label","固定" + app.label + "到侧栏");
        pin.append(icon(pinPath));
        pin.onclick = () => {
          if (pinned.has(app.id)) pinned.delete(app.id);
          else pinned.add(app.id);
          try { localStorage.setItem(key, JSON.stringify([...pinned])); } catch { /* In memory only. */ }
          sync();
        };
        row.append(pin);
      }
      byId("appChoices").append(row);
      const control = byId(app.control);
      if (control) observer.observe(control,{attributes:true,attributeFilter:["hidden","disabled"]});
    }
    byId("appBrowse").onclick = byId("appMore").onclick = () => {
      if (drawer.open) {
        drawer.close();
        byId("appMore").focus();
      }
      sync();
      catalog.showModal();
      byId("appChoices").scrollTop = 0;
    };
    const close = () => {
      cancelPending();
      if (catalog.open) catalog.close();
    };
    byId("appClose").onclick = close;
    catalog.addEventListener("click", event => { if (event.target === catalog) close(); });
    sync();
    if (requested === "interview") {
      // The voice capability is resolved asynchronously and can be disabled.
      const timeout = setTimeout(() => {
        if (requested === "interview") {
          cancelPending();
          if (opts.ready()) opts.unavailable?.("当前无法使用模拟面试。你可以直接向学习助手描述想练习的岗位。");
        }
      }, 6000);
      const cancel = () => {
        if (requested !== "interview") return;
        clearTimeout(timeout);
        cancelPending();
      };
      document.addEventListener("pointerdown", cancel, {once:true});
      document.addEventListener("keydown", cancel, {once:true});
    }
    rail.hidden = compact.hidden = false;
    return {sync, close, cancelPending};
  }
  window.ForgeChatApps = Object.freeze({mount});
})();
