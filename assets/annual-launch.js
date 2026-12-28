/* Only the embedded report calls markSeen(), after rendering valid data. */
(function () {
  "use strict";
  const annual = window.ForgeAnnual;
  const auth = window.InterviewForgeGuestAuth;
  const entry = document.getElementById("entry-annual-report");
  const dialog = document.getElementById("annual-dialog");
  const exit = document.getElementById("annual-exit");
  if (!annual || !auth || !dialog.showModal || window !== window.top) return;

  const year = annual.year();
  if (!/^\d{4}$/.test(year)) return;
  const url = new URL(entry.href);
  url.searchParams.set("embedded", "1");
  url.searchParams.set("year", year);
  entry.setAttribute("aria-haspopup", "dialog");

  let account = "";
  let checked = false;
  let pending = null;
  let active = null;

  function userId(user) {
    return String(user && (user.id || user.username) || "");
  }

  function cancelCheck() {
    if (pending) pending.abort();
    pending = null;
  }

  function close(pop = true) {
    if (!active) return;
    const { frame, focus, x, y, timer } = active;
    active = null;
    delete window.forgeAnnualPreview;
    clearTimeout(timer);
    frame.remove();
    dialog.close();
    if (focus && focus.isConnected) focus.focus({ preventScroll: true });
    window.scrollTo({ left: x, top: y, behavior: "instant" });
    if (pop && history.state?.forgeAnnualOpen) history.back();
  }

  function escape(event) {
    if (event.key !== "Escape" || !active) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    close();
  }

  function open(preview) {
    if (active) return true;
    const frame = document.createElement("iframe");
    frame.title = year + " 年度报告";
    frame.src = url.href;
    frame.addEventListener("load", () => {
      const doc = frame.contentDocument;
      if (!doc) return;
      doc.addEventListener("keydown", escape, true);
    });
    const focus = document.activeElement;
    const x = window.scrollX, y = window.scrollY;
    exit.hidden = false;
    try {
      dialog.showModal();
    } catch (_) {
      return false; // Allow native link navigation.
    }
    active = { frame, focus, x, y, auto: !!preview };
    if (preview) window.forgeAnnualPreview = preview;
    try {
      if (!history.state?.forgeAnnualOpen) {
        history.pushState({ ...history.state, forgeAnnualOpen: true }, "");
      }
    } catch (_) { /* Esc and close remain available without history. */ }
    if (preview) active.timer = setTimeout(close, 20000);
    dialog.append(frame);
    return true;
  }

  entry.addEventListener("click", event => {
    if (event.defaultPrevented || event.button || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return;
    // A guest follows the normal top-level sign-in redirect, never a framed login.
    if (auth.getState().status !== "authenticated") return;
    checked = true;
    cancelCheck();
    if (open()) event.preventDefault();
  });
  exit.addEventListener("click", () => close());
  dialog.addEventListener("cancel", event => { event.preventDefault(); close(); });
  dialog.addEventListener("close", () => { if (!dialog.open) close(); });
  window.addEventListener("keydown", escape, true);
  window.addEventListener("popstate", () => close(false));
  window.addEventListener("pagehide", () => { cancelCheck(); close(false); });
  window.addEventListener("message", event => {
    if (!active || event.origin !== location.origin || event.source !== active.frame.contentWindow) return;
    switch (event.data?.type) {
      case "forge-annual-ready":
        clearTimeout(active.timer);
        if (document.activeElement === exit) active.frame.focus();
        exit.hidden = true;
        break;
      case "forge-annual-empty":
        if (active.auto) close();
        else exit.hidden = true;
        break;
      case "forge-annual-close":
        close();
    }
  });

  async function check(user) {
    const id = userId(user);
    const controller = new AbortController();
    pending = controller;
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      if (annual.seen(user, year)) return;
      const response = await fetch("/api/report/annual?year=" + year, {
        credentials: "same-origin", cache: "no-store", signal: controller.signal
      });
      if (!response.ok) return;
      const data = await response.json();
      const current = auth.getState();
      if (controller.signal.aborted || current.status !== "authenticated" ||
          current.reason === "cached" || userId(current.user) !== id ||
          annual.seen(user, year) || !annual.hasData(data) ||
          document.querySelector("dialog[open],.weather-modal.open")) return;
      open({ year, userId: id, data });
    } catch (_) {
      // Optional preview only. Keep the manual link usable on failure.
    } finally {
      clearTimeout(timer);
      if (pending === controller) pending = null;
    }
  }

  function sessionChanged(session) {
    // auth-widget publishes an optimistic snapshot before /api/me returns.
    const id = session?.status === "authenticated" && session.reason !== "cached"
      ? userId(session.user) : "";
    if (account !== id) {
      cancelCheck();
      if (account) close();
      account = id;
    }
    if (!id || checked) return;
    checked = true;
    check(session.user);
  }

  document.addEventListener("interviewforge:auth-change", event => sessionChanged(event.detail));
  // The widget clears its snapshot and redirects after logout without publishing a guest event.
  document.addEventListener("click", event => {
    const button = event.target.closest?.("#forge-auth-pill button");
    if (button?.textContent.trim() !== "退出") return;
    checked = true;
    cancelCheck();
    close();
  }, true);
  window.addEventListener("storage", event => {
    if (event.key !== null && event.key !== "forge.auth.snapshot.v1") return;
    try {
      if (account && userId(JSON.parse(event.newValue)?.user) === account) return;
    } catch (_) { /* Treat an invalid snapshot as signed out. */ }
    cancelCheck();
    close();
  });
  auth.ready().then(() => sessionChanged(auth.getState())).catch(() => {});
})();
