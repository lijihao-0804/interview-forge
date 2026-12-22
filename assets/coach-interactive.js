// Official reply decorations are data only. No paths, messages or executable text from the model.
(function () {
  "use strict";
  const exact = (obj, keys) => obj && typeof obj === "object" && !Array.isArray(obj) &&
    Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj, k));
  const integer = n => Number.isInteger(n) && Math.abs(n) <= 999;

  function player(b, kinds) {
    if (b?.type === "animation") {
      return exact(b, ["type","problem_id"]) && Number.isSafeInteger(b.problem_id) &&
        b.problem_id >= 1 && b.problem_id <= 1e8 ? b : null;
    }
    if (b?.type !== "example" || typeof b.kind !== "string" || !kinds.includes(b.kind)) return null;
    if (exact(b, ["type","kind"])) return b;
    if (b.kind === "sliding_window") {
      return exact(b, ["type","kind","input"]) && typeof b.input === "string" &&
        b.input.length <= 12 && !/[^a-zA-Z0-9\u4e00-\u9fff]/.test(b.input) ? b : null;
    }
    if (!Array.isArray(b.input) || b.input.length > 12 || !b.input.every(integer)) return null;
    if (b.kind === "array") return exact(b, ["type","kind","input"]) && b.input.length ? b : null;
    if (b.kind === "binary_search" && exact(b, ["type","kind","input","target"]) &&
        integer(b.target) && b.input.every((v,i) => !i || b.input[i-1] <= v)) return b;
    return null;
  }

  function blocks(view, kinds) {
    if (!exact(view, ["v","blocks"]) || view.v !== 1 ||
        !Array.isArray(view.blocks) || view.blocks.length < 1 || view.blocks.length > 4) return null;
    let seen = false;
    const wire = [];
    for (const b of view.blocks) {
      if (["animation","example","graph","trace"].includes(b?.type)) {
        if (seen) return null;
        seen = true;
        if (b.type === "graph" || b.type === "trace") {
          if (!window.ForgeCoachMotion?.valid(b)) return null;
        } else if (!player(b,kinds)) return null;
      } else if (!window.ForgeCoachComponents?.valid(b)) return null;
      // The header budget covers the model's fields, before GET adds bounded graph steps.
      if (b.type === "graph") {
        const {steps,...source} = b;
        wire.push(source);
      } else wire.push(b);
    }
    return [...JSON.stringify({v:1,blocks:wire})].length <= 12280 ? view.blocks : null;
  }

  // JSON.parse normally collapses 1.0 and 1. Where source tokens are available,
  // reject a non-integer literal only within the optional view. The authenticated
  // server always enforces integer types before committing the turn.
  function parseReceipt(raw) {
    const bad = new WeakSet();
    return JSON.parse(raw, function (key, value, context) {
      if ((typeof value === "number" && context?.source && !/^-?\d+$/.test(context.source)) ||
          bad.has(value)) {
        if (key === "interactive_view") return undefined;
        bad.add(this);
      }
      return value;
    });
  }

  async function fetchCatalog() {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 4000);
    try {
      const response = await fetch("/assets/coach-animations.json?v=1", {
        credentials:"omit", redirect:"error", mode:"same-origin", signal:controller.signal
      });
      if (response.ok) return await response.json();
    } catch (_) { /* A missing public resource must not affect the receipt. */ }
    finally { window.clearTimeout(timeout); }
    return null;
  }
  let catalog;
  async function resolve(pid) {
    const attempt = catalog || (catalog = fetchCatalog());
    const rows = await attempt;
    if (!rows) { if (catalog === attempt) catalog = null; return null; }
    if (!Object.hasOwn(rows, pid)) return null;
    const row = rows[pid];
    if (!Array.isArray(row) || row.length !== 4 || row.some(v => typeof v !== "string")) return null;
    const [title, file, mode, panel] = row;
    if (!title || (mode && panel) || (mode && mode !== String(pid).padStart(4,"0")) ||
        (panel && !/^\d{1,2}$/.test(panel)) || (!file && (mode || panel)) ||
        (file && (!/^[^/\\?#%:]+\.html$/.test(file) || file.includes("..")))) return null;
    const url = file ? "/books/hot100/05-可视化/" + encodeURIComponent(file) :
      "/library/hot200-extra/demos/" + pid + ".html";
    const query = new URLSearchParams({embed:"1",coach:"1"});
    if (mode) query.set("mode", mode);
    if (panel) query.set("panel", panel);
    return {label: "#" + pid + " " + title, src: url + "?" + query};
  }

  // Only a visible, explicitly opened card creates an isolated, opaque-origin document.
  function animation(entry, active, player) {
    const host = entry.host;
    const launch = document.createElement("button");
    launch.type = "button";
    launch.className = "teach-launch";
    launch.textContent = "播放动画 · " + player.label;
    launch.setAttribute("aria-expanded", "false");
    host.append(launch);
    let frame = null;
    function resize(event) {
      if (!frame || !active() || event.source !== frame.contentWindow || event.origin !== "null" ||
          event.data?.type !== "hot100:visual-height" || !Number.isFinite(event.data.height)) return;
      frame.style.height = Math.max(320, Math.min(1360, Math.ceil(event.data.height))) + "px";
    }
    function collapse() {
      window.removeEventListener("message", resize);
      frame?.remove();
      frame = null;
      launch.setAttribute("aria-expanded", "false");
      launch.textContent = "播放动画 · " + player.label;
    }
    entry.discard = collapse;
    launch.onclick = () => {
      if (!active()) return;
      if (frame) return collapse();
      frame = document.createElement("iframe");
      frame.className = "teach-animation";
      frame.title = player.label + " · 本站公共演示";
      frame.setAttribute("sandbox", "allow-scripts");
      frame.referrerPolicy = "no-referrer";
      frame.loading = "lazy";
      frame.src = player.src;
      window.addEventListener("message", resize);
      host.append(frame);
      launch.textContent = "收起动画 · " + player.label;
      launch.setAttribute("aria-expanded", "true");
    };
  }
  window.ForgeInteractive = Object.freeze({blocks, resolve, animation, parseReceipt});
})();
