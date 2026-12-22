/* A change notification can expire an existing view, never grant a session. */
(function () {
  "use strict";
  const key = "forge.auth.snapshot.v1";
  function identity(user) {
    return user?.username ? JSON.stringify([user.id, user.username]) : "";
  }
  function read(value) {
    try { return identity(JSON.parse(value)?.user); } catch (_) { return ""; }
  }

  window.guardStudyPage = function (currentUser, clear) {
    let closed = false;
    function leave() {
      if (closed) return;
      closed = true;
      clear();
      document.querySelectorAll("input").forEach(input => { input.value = ""; });
      document.body.classList.add("session-ended");
    }
    window.addEventListener("storage", event => {
      if (event.storageArea !== localStorage || (event.key !== null && event.key !== key)) return;
      const next = read(event.newValue);
      const current = identity(currentUser());
      // Same account, only the cached display name or timestamp changed.
      if (next && !closed && (current || read(event.oldValue)) === next) return;
      leave();
      if (next) {
        location.reload();
        return;
      }
      // The global logout button clears the snapshot before its request completes.
      // Do not race that request by fetching personal data on another tab.
      if (document.querySelector(".session-notice")) return;
      const box = document.createElement("main");
      box.className = "session-notice";
      box.setAttribute("role", "status");
      const text = document.createElement("p");
      text.textContent = "登录状态已变化，当前页面已锁定。";
      const refresh = document.createElement("button");
      refresh.className = "primary";
      refresh.textContent = "重新确认登录状态";
      refresh.onclick = () => location.reload();
      box.append(text, refresh);
      document.body.appendChild(box);
      refresh.focus();
    });
    window.addEventListener("pagehide", leave);
    window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
  };
})();
