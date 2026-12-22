// Public, sandboxed player only. One fixed, data-free request returns one
// bounded observation. No account, editor, log, selection or business bridge.
(function () {
  "use strict";
  const channel = new URLSearchParams(location.hash.slice(1)).get("coach-cue");
  if (parent === window || !/^[a-f0-9-]{36}$/.test(channel || "")) return;
  const query = new URLSearchParams(location.search);
  if (query.get("coach") !== "1" || query.get("embed") !== "1" || window.origin !== "null" ||
      [...query.keys()].some(key => !["coach","embed","mode","panel"].includes(key) ||
        query.getAll(key).length !== 1)) return;
  const path = decodeURIComponent(location.pathname);
  const extra = path.match(/^\/library\/hot200-extra\/demos\/(\d+)\.html$/);
  if (!extra && !path.startsWith("/books/hot100/05-可视化/")) return;
  let edited = false;
  function edit(event) {
    if (event.target.matches("textarea,input:not([type=range]):not([type=checkbox]),[contenteditable=true]"))
      edited = true;
  }
  document.addEventListener("input", edit, true);
  document.addEventListener("change", edit, true);
  const visible = el => el.getClientRects().length && getComputedStyle(el).visibility === "visible";
  function snapshot() {
    // Several of the older pages contain multiple independent panels. Skip
    // ambiguous or hidden players, and never read input editors or the page body.
    if (edited || (extra && Number(window.Hot200Execution?.id) !== Number(extra[1]))) return null;
    const controls = [...document.querySelectorAll(".dk-seek,.legacy-progress input[type=range]")].filter(visible);
    if (controls.length !== 1) return null;
    const seek = controls[0], modern = seek.classList.contains("dk-seek");
    const frame = seek.valueAsNumber - (modern ? 1 : 0);
    if (seek.min !== (modern ? "1" : "0") || !Number.isInteger(frame) || frame < 0 || frame > 4095) return null;
    let cue;
    const count = Number(seek.max) + (modern ? 0 : 1);
    if (!Number.isInteger(count) || frame >= count) return null;
    const expected = (frame+1)+" / "+count;
    if (modern) {
      const dk = window.__dk;
      const descriptions = [...document.querySelectorAll(".dk-desc")].filter(visible);
      if (!dk || dk.idx !== frame || dk.steps.length !== count || !dk.progressEl?.isConnected ||
          !dk.stageEl?.isConnected || !visible(dk.stageEl) || dk.progressEl.textContent !== expected ||
          descriptions.length !== 1) return null;
      cue = dk.steps[frame].desc;
      if (descriptions[0].textContent !== (frame+1)+". "+cue) return null;
    } else {
      const panel = seek.closest(".panel.active");
      if (seek.closest(".legacy-progress")?.querySelector(".step-info")?.textContent !== expected) return null;
      if (query.has("panel") && [...document.querySelectorAll(".panel")].indexOf(panel) !== Number(query.get("panel")))
        return null;
      const notes = panel ? [...panel.querySelectorAll(".vis-msg")].filter(visible) :
        path.endsWith("/15-动态规划-0-1 背包问题：倒序遍历演示.html") ? [...document.querySelectorAll("#desc1")].filter(visible) : [];
      if (notes.length !== 1) return null;
      cue = notes[0].textContent;
    }
    if (typeof cue !== "string" || !cue || cue.length>240 || cue.includes("选择测试数据并点击") || [...cue].length > 120) return null;
    return {frame,cue};
  }
  addEventListener("message", event => {
    if (event.source !== parent || event.origin !== location.origin ||
        event.data !== "forge:read-public-step" || event.ports.length !== 1) return;
    const port = event.ports[0];
    try { port.postMessage({channel, point:snapshot()}); }
    catch (_) { /* The caller falls back to the topic. */ }
    finally { port.close(); }
  });
})();
