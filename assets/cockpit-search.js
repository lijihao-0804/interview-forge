(() => {
  "use strict";

  function init() {
    const dialog = document.getElementById("commandPalette");
    const trigger = document.getElementById("openSearch");
    const input = dialog?.querySelector("#launchQuery");
    if (!input || !trigger) return;

    const commands = [
      ["面试", "interview", "模拟面试"],
      ["练习", "practice", "刷题 训练"],
      ["资料", "library", "资料空间"],
      ["仓库", "repo", "代码库"],
      ["PDF", "pdf", "文档"],
      ["应用", "apps", "全部应用"]
    ].map(([title, tool, keywords]) => ({ title: "/" + title, tool, keywords: tool + " " + keywords, kind: "指令" }));

    function element(tag, name, text = "") {
      const node = document.createElement(tag);
      node.className = name;
      node.textContent = text;
      return node;
    }

    const close = element("button", "cp-close", "×");
    close.type = "button";
    close.setAttribute("aria-label", "关闭搜索");
    dialog.querySelector(".launchpad-head").append(close);
    const status = element("p", "cp-status");
    status.id = "cp-status";
    status.setAttribute("role", "status");
    const list = element("div", "cp-list");
    list.id = "cp-options";
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", "快速结果");
    dialog.querySelector(".launchpad").append(status, list);
    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-controls", dialog.id);
    trigger.setAttribute("aria-keyshortcuts", "Control+k Meta+k");
    input.placeholder = "题号、题名、知识点、应用或 / 指令";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", list.id);
    input.setAttribute("aria-describedby", status.id);

    const normalize = value => value.normalize("NFKC").toLowerCase().replace(/\s+/g, "");
    function apps() {
      const links = new Map();
      for (const a of document.querySelectorAll("#workspaceNav a[href], #appDirectory a[href], .quick-tools a[href]")) {
        if (a.closest('[hidden], [aria-disabled="true"], [inert]') || !a.getAttribute("href")?.trim()) continue;
        const url = new URL(a.href, location.href);
        if (url.origin !== location.origin || url.protocol !== location.protocol || a.getAttribute("href") === "#") continue;
        const title = (a.getAttribute("aria-label") || a.querySelector("strong, h3, .e-title")?.textContent || a.textContent).trim();
        if (title && !links.has(url.href)) links.set(url.href, {
          title, href: url.href, kind: "应用", keywords: a.textContent, shortcut: !!a.closest("[data-admin-tool]")
        });
      }
      return [...links.values()];
    }

    let catalog, pending, timer;
    async function loadCatalog() {
      const response = await fetch("library/manifest.json", { credentials: "omit", mode: "same-origin" });
      if (!response.ok) throw new Error("目录不可用");
      const { modules } = await response.json();
      const base = new URL("library/", document.baseURI);
      const entries = [];
      for (const module of modules) {
        const hot = module.id === "hot100" || module.id === "hot200-extra";
        const exercise = hot || module.id === "ai-handwriting";
        for (const chapter of module.chapters || []) {
          if (!chapter.title || !chapter.url) continue;
          const url = new URL(chapter.url, base);
          if (url.origin !== base.origin || url.protocol !== base.protocol ||
              !/^\/(library|books\/hot100)\//.test(url.pathname)) continue;
          const number = exercise ? Number(chapter.id.split(":")[1]) : null;
          const topic = chapter.category || chapter.url.match(/\/\d+-(.*?)\//)?.[1] || "";
          entries.push({
            number, title: chapter.title, href: url.href,
            kind: hot ? (module.id === "hot100" ? "Hot 100" : "Hot 200") : exercise ? "手写题" : "知识点",
            detail: hot ? [topic, chapter.difficulty].filter(Boolean).join(" · ") : module.title,
            keywords: [module.title, module.category, topic, chapter.method, hot ? "" : chapter.intro].join(" ")
          });
        }
      }
      return entries;
    }

    function rank(entries, q) {
      const id = q.match(/^(?:lc|leetcode|#|第)?(\d+)题?$/);
      return entries.map(item => {
        const title = normalize(item.title);
        let score = 0;
        if (id) {
          if (item.number === Number(id[1])) score = 6;
        } else if (title === q || title.replace(/^(?:lc)?\d+·?/, "") === q) score = 5;
        else if (title.startsWith(q)) score = 4;
        else if (title.includes(q)) score = 3;
        else if (normalize(item.detail || "").includes(q)) score = 2;
        else if (normalize(item.keywords).includes(q)) score = 1;
        return { item, score };
      }).filter(hit => hit.score).sort((a, b) => b.score - a.score).map(hit => hit.item);
    }

    let results = [], active = -1;
    function select(index) {
      list.children[active]?.setAttribute("aria-selected", "false");
      active = index;
      const row = list.children[index];
      if (!row) return input.removeAttribute("aria-activedescendant");
      row.setAttribute("aria-selected", "true");
      input.setAttribute("aria-activedescendant", row.id);
      row.scrollIntoView({ block: "nearest" });
    }

    function run(item) {
      if (item.tool) {
        const api = window.Cockpit;
        const method = item.tool === "apps" ? "openApps" : "openTool";
        if (typeof api?.[method] !== "function") {
          status.textContent = "此入口暂不可用，请稍后重试";
          return;
        }
        dialog.close();
        if (method === "openApps") api.openApps();
        else api.openTool(item.tool);
      } else {
        dialog.close();
        location.assign(item.href);
      }
    }

    function render(items, message, auto = false) {
      const previous = results[active];
      results = items.slice(0, 12);
      list.replaceChildren(...results.map((item, i) => {
        const row = element("div", "cp-option");
        row.id = "cp-option-" + i;
        row.setAttribute("role", "option");
        row.setAttribute("aria-selected", "false");
        const label = element("span", "cp-label", item.title);
        if (item.detail) label.append(element("small", "", item.detail));
        row.append(element("span", "cp-kind", item.kind), label);
        row.addEventListener("click", () => run(item));
        return row;
      }));
      list.hidden = !results.length;
      input.setAttribute("aria-expanded", String(!!results.length));
      status.textContent = message;
      select(auto && results.length ? 0 : results.indexOf(previous));
    }

    function search(failed = false) {
      clearTimeout(timer);
      const q = normalize(input.value);
      if (!q || q.startsWith("/")) {
        const available = q ? commands.concat(apps().filter(a => a.shortcut).map(a => ({
          ...a, title: "/" + a.title, kind: "指令"
        }))) : commands;
        const matches = q.length < 2 ? available : rank(available, q.slice(1));
        render(matches, !matches.length ? "没有匹配的指令，输入 / 查看全部" :
          q ? "回车执行指令" : "输入 / 查找指令，或直接选择", !!q);
        return;
      }
      const items = rank([...apps(), ...(catalog || [])], q);
      render(items, failed ? "目录加载失败，仍可按范围搜索" :
        !catalog ? "正在查找学习内容…" : items.length ? "↑ ↓ 选择，回车打开 · 未选择时按范围搜索" : "没有快速结果，可按范围搜索");
      if (catalog || failed) return;
      timer = setTimeout(async () => {
        pending ||= loadCatalog().finally(() => { pending = null; });
        try { catalog = await pending; } catch { /* Keep the original form available. */ }
        if (dialog.open && normalize(input.value) === q) search(!catalog);
      }, 160);
    }

    function fitViewport() {
      if (dialog.open && window.visualViewport) {
        dialog.style.setProperty("--cp-height", window.visualViewport.height + "px");
      }
    }
    window.visualViewport?.addEventListener("resize", fitViewport);

    function open() {
      if (!dialog.open) dialog.showModal();
      input.focus();
      fitViewport();
      input.select();
      search();
    }
    trigger.addEventListener("click", open);
    document.addEventListener("interviewforge:auth-change", () => {
      if (dialog.open) search();
    });
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => { if (!dialog.open) clearTimeout(timer); });
    dialog.addEventListener("click", event => {
      if (event.target !== dialog) return;
      const r = dialog.getBoundingClientRect();
      if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
    });
    document.addEventListener("keydown", event => {
      if (event.isComposing || event.defaultPrevented) return;
      if ((event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === "k") {
        if (!dialog.open && document.querySelector("dialog[open],.weather-modal.open")) return;
        event.preventDefault();
        open();
      } else if (dialog.open && event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        dialog.close();
      }
    }, true);
    input.addEventListener("input", event => {
      select(-1);
      if (!event.isComposing) search();
    });
    input.addEventListener("compositionend", () => search());
    input.addEventListener("keydown", event => {
      if (event.isComposing || event.keyCode === 229) return;
      const count = results.length;
      if (count && ["ArrowDown", "ArrowUp"].includes(event.key)) {
        event.preventDefault();
        const previous = active <= 0 ? count - 1 : active - 1;
        select(event.key === "ArrowDown" ? (active + 1) % count : previous);
      } else if (event.key === "Enter" && active >= 0) {
        event.preventDefault();
        run(results[active]);
      }
    });
    // Capture slash commands before the existing form stores recent searches.
    input.form.addEventListener("submit", event => {
      if (!normalize(input.value).startsWith("/")) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      if (active >= 0) run(results[active]);
      else input.focus();
    }, true);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();
