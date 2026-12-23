/* InterviewForge 认证胶囊 + 悬浮聊天室 + 个人资料（由 study_server 在 HTML 响应中注入）。
 * 胶囊：聊天室入口（悬浮窗）/ 管理后台（仅管理员可见）/ 用户名（点击设置昵称与头像）/ 退出。
 * 聊天室：自研轻量公屏（轮询增量），自己的消息靠右、别人的靠左，消息保留最近 2000 条。 */
(function () {
  "use strict";
  if (window.InterviewForgeAuth) return;
  // Retire the previous per-tab shelf cache without reading its contents.
  try { window.sessionStorage.removeItem("if_private_notes_v1"); } catch (_) {}
  var sessionOnly = document.currentScript &&
    new URL(document.currentScript.src, location.href).searchParams.get("ui") === "session";

  var authState = { status: "checking", user: null, reason: "" };
  var authReady = null;
  var resolveAuthReady = null;
  var authSettled = false;

  // Last confirmed identity, kept only to paint the pill (including the
  // "管理后台" entry) immediately on the next page open.  It is never trusted
  // for authorization: every request is still checked by the server, and the
  // snapshot is replaced as soon as /api/me answers.
  var SNAPSHOT_KEY = "forge.auth.snapshot.v1";
  var SNAPSHOT_TTL_MS = 7 * 24 * 60 * 60 * 1000;

  function readSessionSnapshot() {
    try {
      var raw = window.localStorage.getItem(SNAPSHOT_KEY);
      if (!raw) return null;
      var saved = JSON.parse(raw);
      var user = saved && saved.user;
      if (!user || !user.username || Date.now() - Number(saved.ts || 0) > SNAPSHOT_TTL_MS) return null;
      return user;
    } catch (_) { return null; }
  }

  function writeSessionSnapshot(user) {
    try {
      if (user && user.username) {
        window.localStorage.setItem(SNAPSHOT_KEY, JSON.stringify({ user: user, ts: Date.now() }));
      }
    } catch (_) { }
  }

  function clearSessionSnapshot() {
    try { window.localStorage.removeItem(SNAPSHOT_KEY); } catch (_) { }
  }

  function snapshot() {
    return { status: authState.status, user: authState.user, reason: authState.reason };
  }

  function currentNext() {
    return (window.location.pathname || "/index.html") + (window.location.search || "") + (window.location.hash || "");
  }

  function authHref(path) {
    return path + (path.indexOf("?") >= 0 ? "&" : "?") + "next=" + encodeURIComponent(currentNext());
  }

  function emit(name) {
    try {
      document.dispatchEvent(new CustomEvent(name, { detail: snapshot() }));
    } catch (_) { }
  }

  function publish(status, user, reason) {
    authState = { status: status, user: user || null, reason: reason || "" };
    emit("interviewforge:auth-change");
    if (!authSettled) {
      authSettled = true;
      resolveAuthReady(snapshot());
      emit("interviewforge:auth-ready");
    }
  }

  function installAuthStyles() {
    if (document.getElementById("forge-auth-fallback-style")) return;
    var style = document.createElement("style");
    style.id = "forge-auth-fallback-style";
    style.textContent =
      "#forge-auth-pill{position:fixed;right:16px;bottom:16px;z-index:9998;display:flex;align-items:center;gap:8px;flex-wrap:wrap;max-width:calc(100vw - 20px);" +
      "padding:6px 8px 6px 12px;border:1px solid var(--line,#dfe4ee);border-radius:999px;background:var(--surface,var(--panel,#fff));box-shadow:0 8px 24px rgba(33,45,73,.16);" +
      "font:13px/1.4 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;color:var(--text,#182235)}" +
      "#forge-auth-pill button{border:0;background:var(--brand-soft,#eeedff);color:var(--brand-strong,#4543bd);font:inherit;font-size:12px;font-weight:650;padding:5px 11px;border-radius:999px;cursor:pointer}" +
      "#forge-auth-pill button:hover{background:color-mix(in srgb,var(--brand-soft,#eeedff) 82%,var(--brand,#5654d4))}" +
      "#forge-auth-pill .fap-guest-label{color:var(--muted,#66748a);font-weight:650;white-space:nowrap}" +
      "#forge-auth-pill .fap-auth-link{display:inline-flex;align-items:center;min-height:28px;padding:0 10px;border-radius:999px;background:var(--brand-soft,#eeedff);color:var(--brand-strong,#4543bd);text-decoration:none;font-size:12px;font-weight:700}" +
      "#forge-auth-pill .fap-auth-link.is-primary{background:var(--brand,#5654d4);color:#fff}" +
      "#forge-auth-pill .fap-auth-link:hover{filter:brightness(.96);text-decoration:none}" +
      "#forge-auth-pill .fap-retry{background:transparent;color:var(--muted,#66748a)!important;padding:4px 6px!important}" +
      "#forge-auth-modal{position:fixed;inset:0;width:100%;height:100%;max-width:none;max-height:none;box-sizing:border-box;margin:0;border:0;display:grid;place-items:center;padding:20px;background:transparent;overscroll-behavior:contain}" +
      "#forge-auth-modal::backdrop{background:rgba(12,18,30,.5);backdrop-filter:blur(3px)}" +
      "#forge-auth-modal[hidden]{display:none}.forge-auth-dialog{width:min(100%,430px);padding:24px;border:1px solid var(--line,#dfe4ee);border-radius:16px;background:var(--surface,var(--panel,#fff));color:var(--text,#182235);box-shadow:0 24px 70px rgba(10,14,22,.28);font:14px/1.65 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif}" +
      ".forge-auth-dialog h2{margin:0;font-size:20px}.forge-auth-dialog p{margin:10px 0 0;color:var(--muted,#66748a)}.forge-auth-actions{display:flex;align-items:center;justify-content:flex-end;gap:9px;flex-wrap:wrap;margin-top:20px}" +
      ".forge-auth-actions a,.forge-auth-actions button{border:1px solid var(--line,#dfe4ee);border-radius:9px;padding:8px 13px;background:var(--soft,#f7f8fc);color:var(--text,#182235);font:inherit;font-weight:650;text-decoration:none;cursor:pointer}" +
      ".forge-auth-actions .is-primary{border-color:var(--brand,#5654d4);background:var(--brand,#5654d4);color:#fff}.forge-auth-actions .is-quiet{background:transparent;color:var(--muted,#66748a)}" +
      "@media(max-width:640px){#forge-auth-pill{right:10px;bottom:calc(10px + env(safe-area-inset-bottom));gap:6px}.forge-auth-dialog{padding:20px}html:has(#forge-auth-pill) #forge-theme-btn{bottom:calc(var(--forge-auth-reserve,76px) + env(safe-area-inset-bottom))!important}}";
    document.head.appendChild(style);
  }

  function openLoginPrompt(feature, options) {
    installAuthStyles();
    var old = document.getElementById("forge-auth-modal");
    if (old && old.open) return old;
    var opener = options && options.focusSelector ? document.querySelector(options.focusSelector) : document.activeElement;
    var action = String(feature || "使用此功能");
    var isError = authState.status === "error";
    var modal = document.createElement("dialog");
    modal.id = "forge-auth-modal";
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-labelledby", "forge-auth-title");
    modal.innerHTML = '<section class="forge-auth-dialog" tabindex="-1">' +
      '<h2 id="forge-auth-title">' + (isError ? "暂时无法确认登录状态" : "登录后即可继续") + '</h2>' +
      '<p id="forge-auth-copy"></p><div class="forge-auth-actions">' +
      '<button class="is-quiet" type="button" data-auth-close>暂不登录</button>' +
      (isError ? '<button type="button" data-auth-retry>重新检查</button>' : '') +
      '<a href="' + authHref("/pages/register.html") + '" data-auth-register>注册</a>' +
      '<a class="is-primary" href="' + authHref("/pages/login.html") + '" data-auth-login>登录</a></div></section>';
    document.body.appendChild(modal);
    var copy = modal.querySelector("#forge-auth-copy");
    copy.textContent = isError
      ? "当前网络暂时无法确认账号状态。阅读不受影响；恢复连接后可以重试，或直接登录/注册。"
      : "游客模式可阅读和搜索。登录后才能" + action + "，完成后会回到当前页面。";
    function close() {
      modal.close();
    }
    modal.addEventListener("close", function () {
      modal.remove();
      if (opener && opener.isConnected) opener.focus();
    }, { once: true });
    modal.querySelector("[data-auth-close]").onclick = close;
    modal.addEventListener("click", function (event) { if (event.target === modal) close(); });
    var retry = modal.querySelector("[data-auth-retry]");
    if (retry) retry.onclick = function () { close(); checkSession(true); };
    modal.showModal();
    modal.querySelector("[data-auth-close]").focus();
    return modal;
  }

  function authRequired(feature) {
    var error = new Error("登录后才能" + String(feature || "使用此功能"));
    error.code = "AUTH_REQUIRED";
    error.category = "unauthorized";
    return error;
  }

  function setGuest(reason) {
    installAuthStyles();
    clearSessionSnapshot();
    publish("guest", null, reason || "unauthorized");
    renderGuestIdentity("guest");
  }

  function setError(reason) {
    installAuthStyles();
    publish("error", null, reason || "session_check_failed");
    renderGuestIdentity("error");
  }

  function reserveFloatingSpace(pill) {
    function update() {
      var height = Math.ceil(pill.getBoundingClientRect().height || 0);
      document.documentElement.style.setProperty("--forge-auth-reserve", (height + 28) + "px");
    }
    update();
    if (typeof ResizeObserver === "function") new ResizeObserver(update).observe(pill);
    window.addEventListener("resize", update, { passive: true });
  }

  function renderGuestIdentity(mode) {
    installAuthStyles();
    var existing = document.getElementById("forge-auth-pill");
    if (existing) existing.remove();
    var pill = document.createElement("div");
    pill.id = "forge-auth-pill";
    pill.dataset.authState = mode || "guest";
    var label = document.createElement("span");
    label.className = "fap-guest-label";
    label.textContent = mode === "error" ? "游客 · 状态未确认" : "游客";
    pill.appendChild(label);
    var login = document.createElement("a");
    login.className = "fap-auth-link";
    login.href = authHref("/pages/login.html");
    login.textContent = "登录";
    pill.appendChild(login);
    var register = document.createElement("a");
    register.className = "fap-auth-link is-primary";
    register.href = authHref("/pages/register.html");
    register.textContent = "注册";
    pill.appendChild(register);
    if (mode === "error") {
      var retry = document.createElement("button");
      retry.type = "button";
      retry.className = "fap-retry";
      retry.textContent = "重试";
      retry.setAttribute("aria-label", "重新检查登录状态");
      retry.onclick = function () { retry.disabled = true; checkSession(true); };
      pill.appendChild(retry);
    }
    (document.getElementById("workspaceAccount") || document.body).appendChild(pill);
    reserveFloatingSpace(pill);
    return pill;
  }

  var authApi = Object.freeze({
    ready: null,
    getState: snapshot,
    loginUrl: function () { return authHref("/pages/login.html"); },
    registerUrl: function () { return authHref("/pages/register.html"); },
    promptLogin: openLoginPrompt,
    markGuest: function (reason) { setGuest(reason); },
    markError: function (reason) { setError(reason); },
    handleUnauthorized: function (feature) {
      setGuest("unauthorized");
      openLoginPrompt(feature);
      return authRequired(feature);
    },
    requireUser: function (feature) {
      return authReady.then(function () {
        var current = snapshot();
        if (current.status === "authenticated" && current.user) return current.user;
        openLoginPrompt(feature);
        throw authRequired(feature);
      });
    },
    fetchProtected: function (input, options, feature) {
      return authApi.requireUser(feature).then(function () {
        var request = Object.assign({ credentials: "same-origin" }, options || {});
        return fetch(input, request).then(function (response) {
          if (response.status === 401) throw authApi.handleUnauthorized(feature);
          return response;
        });
      });
    },
    refresh: function () { return checkSession(true); }
  });

  authReady = new Promise(function (resolve) { resolveAuthReady = resolve; });
  authApi = Object.freeze(Object.assign({}, authApi, { ready: authReady }));
  window.InterviewForgeAuth = authApi;

  function checkSession(isRetry, background) {
    if (!isRetry && !background && authState.status !== "checking") return authReady;
    if (!background) {
      authState = { status: "checking", user: null, reason: "" };
      emit("interviewforge:auth-change");
    }
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timer = controller ? window.setTimeout(function () { controller.abort(); }, 10000) : null;
    return fetch("/api/me", { credentials: "same-origin", cache: "no-store", signal: controller ? controller.signal : undefined })
      .then(function (response) {
        if (response.status === 401) { setGuest("anonymous"); return null; }
        if (!response.ok) throw new Error("session_http_" + response.status);
        return response.json();
      })
      .then(function (me) {
        if (!me) return null;
        publish("authenticated", me, "authenticated");
        writeSessionSnapshot(me);
        return me;
      })
      .catch(function (error) {
        // On a background revalidation, a network blip must not hide an
        // identity the server already confirmed; keep it until 401 arrives.
        if (background && authState.status === "authenticated") return null;
        setError(error && error.name === "AbortError" ? "timeout" : "session_check_failed");
        return null;
      })
      .finally(function () { if (timer) window.clearTimeout(timer); });
  }

  var cachedSessionUser = readSessionSnapshot();
  if (cachedSessionUser) publish("authenticated", cachedSessionUser, "cached");
  checkSession(false, !!cachedSessionUser);
  if (sessionOnly) return;
  authReady.then(function (session) {
    var me = session && session.user;
    if (!me || document.getElementById("forge-auth-pill")) return;
    installAuthStyles();
    // 主题切换已放入「昵称与头像」卡片；登录后隐藏左下角悬浮主题按钮。
    var _tb = document.getElementById("forge-theme-btn");
    if (_tb) _tb.style.display = "none";
    setTimeout(function () { var t = document.getElementById("forge-theme-btn"); if (t) t.style.display = "none"; }, 800);

      var style = document.createElement("style");
      style.textContent =
        "#forge-auth-pill{position:fixed;right:16px;bottom:16px;z-index:9998;display:flex;align-items:center;gap:10px;" +
        "padding:6px 8px 6px 14px;border:1px solid var(--line,#dfe4ee);border-radius:999px;background:color-mix(in srgb,var(--surface,var(--panel,#fff)) 92%,transparent);" +
        "box-shadow:0 8px 24px rgba(33,45,73,.16);font:13px/1.4 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;color:var(--text,#182235)}" +
        "#forge-auth-pill .fap-name{max-width:160px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted,#66748a)}" +
        "#forge-auth-pill a{color:var(--brand,#5654d4);text-decoration:none;font-weight:600}" +
        "#forge-auth-pill a:hover{color:var(--brand-strong,#4543bd);text-decoration:underline}" +
        "#forge-auth-pill .fap-chat,#forge-auth-pill .fap-name{cursor:pointer}" +
        "#forge-auth-pill .fap-ai{display:none;border:0;background:var(--brand-soft,#eeedff);color:var(--brand-strong,#4543bd);font:inherit;font-size:12px;font-weight:700;padding:4px 9px;border-radius:999px;cursor:pointer}" +
        "#forge-auth-pill .fap-name{border:0;padding:0;background:transparent;font:inherit}" +
        "#forge-auth-pill button{border:0;background:var(--brand-soft,#eeedff);color:var(--brand-strong,#4543bd);font:inherit;font-size:12px;font-weight:600;" +
        "padding:4px 12px;border-radius:999px;cursor:pointer}" +
        "#forge-auth-pill .fap-name{padding:0;background:transparent;color:var(--muted,#66748a);font-size:13px;font-weight:400}" +
        "#forge-auth-pill button:hover{background:color-mix(in srgb,var(--brand-soft,#eeedff) 82%,var(--brand,#5654d4))}" +
        "@keyframes forge-panel-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){.forge-panel{animation:none}}.forge-panel{position:fixed;right:16px;bottom:calc(var(--forge-auth-reserve,76px) + 16px + env(safe-area-inset-bottom));z-index:9999;width:min(360px,calc(100vw - 32px));animation:forge-panel-in .2s cubic-bezier(.22,1,.36,1);" +
        "background:var(--surface,var(--panel,#fff));border:1px solid var(--line,#dfe4ee);border-radius:14px;box-shadow:0 16px 44px rgba(33,45,73,.22);" +
        "font:14px/1.6 -apple-system,'Segoe UI','Microsoft YaHei',sans-serif;color:var(--text,#182235);display:flex;flex-direction:column}" +
        ".forge-panel{box-sizing:border-box;max-height:calc(100dvh - var(--forge-auth-reserve,76px) - 32px - env(safe-area-inset-bottom));overflow:auto;overscroll-behavior:contain}" +
        ".forge-panel .fp-head{display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--line,#dfe4ee)}" +
        ".forge-panel .fp-head h3{margin:0;font-size:14px}" +
        ".forge-panel .fp-head .fp-sub{font-size:11px;color:var(--muted,#66748a);flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
        ".forge-panel .fp-head .fp-close{margin-left:auto;border:0;background:transparent;color:var(--muted,#66748a);cursor:pointer;font-size:14px;padding:2px 6px}" +
        ".forge-panel .fcp-older{display:flex;align-items:center;justify-content:center;min-height:30px;padding:4px 12px;border-bottom:1px solid var(--line,#dfe4ee);font-size:12px;color:var(--muted,#66748a)}" +
        ".forge-panel .fcp-older button{border:0;background:transparent;color:var(--brand,#5654d4);font:inherit;font-weight:600;cursor:pointer;padding:3px 8px;border-radius:7px}" +
        ".forge-panel .fcp-older button:hover{background:var(--brand-soft,#eeedff)}.forge-panel .fcp-older button:disabled{cursor:default;opacity:.65}" +
        ".forge-panel .fcp-status{min-height:18px;padding:0 12px 5px;color:var(--muted,#66748a);font-size:12px}" +
        "@media (max-width:640px){#forge-auth-pill{right:10px;bottom:calc(10px + env(safe-area-inset-bottom));padding:4px 6px 4px 10px}#forge-auth-pill .fap-ai{display:inline-flex;align-items:center;justify-content:center;min-width:30px;min-height:28px}" +
        ".forge-panel{right:10px;bottom:calc(var(--forge-auth-reserve,76px) + 16px + env(safe-area-inset-bottom))}}";
      document.head.appendChild(style);

      function closePanels(except) {
        ["forge-chat-panel", "forge-profile"].forEach(function (id) {
          if (id !== except) {
            var p = document.getElementById(id);
            if (p) {
              p.remove();
              (id === "forge-chat-panel" ? chatLink : name).setAttribute("aria-expanded", "false");
              if (id === "forge-profile") profilePanel = null;
              if (id === "forge-chat-panel") {
                chatState.generation += 1;
                chatState.pollAgain = false;
              }
            }
          }
        });
        if (except !== "forge-chat-panel" && chatTimer) { clearInterval(chatTimer); chatTimer = null; }
      }

      function openWidgetPanel(panel, opener, closePanel) {
        panel.setAttribute("role", "dialog");
        panel.setAttribute("aria-label", panel.querySelector("h3").textContent);
        opener.setAttribute("aria-expanded", "true");
        var close = panel.querySelector(".fp-close");
        close.setAttribute("aria-label", "关闭" + panel.getAttribute("aria-label"));
        close.onclick = closePanel;
        panel.addEventListener("keydown", function (event) {
          if (event.key !== "Escape" || event.isComposing) return;
          event.preventDefault();
          event.stopPropagation();
          closePanel();
        });
        close.focus();
      }

      /* ===================== 悬浮聊天室（公屏） ===================== */
      var chatTimer = null;
      var chatState = {
        oldestId: null, latestId: -1, hasOlder: true, olderLoading: false,
        myName: "", myRole: "user", messages: [], messageById: Object.create(null),
        pollInFlight: false, pollAgain: false, sendInFlight: false,
        generation: 0
      };
      var CHAT_COLORS = ["#5654d4", "#157a52", "#a85b00", "#b3372f", "#4543bd", "#0f766e"];
      var unread = 0, seenId = -1, unreadTimer = null, unreadInFlight = false, baseTitle = document.title;
      function setUnread(n) {
        unread = n;
        var b = document.getElementById("fap-unread");
        if (b) { b.textContent = n > 0 ? String(n) : ""; b.style.display = n > 0 ? "inline-block" : "none"; }
        document.title = n > 0 ? "(" + n + ") " + baseTitle : baseTitle;
      }
      function authGone(feature, quiet) {
        closePanels();
        if (unreadTimer) { clearInterval(unreadTimer); unreadTimer = null; }
        unreadInFlight = false;
        if (quiet) {
          authApi.markGuest("unauthorized");
          return;
        }
        authApi.handleUnauthorized(feature || "继续使用聊天室");
      }

      function toggleChat() {
        var exist = document.getElementById("forge-chat-panel");
        if (exist) {
          exist.remove();
          chatLink.setAttribute("aria-expanded", "false");
          chatLink.focus();
          if (chatTimer) { clearInterval(chatTimer); chatTimer = null; }
          chatState.generation += 1;
          chatState.pollAgain = false;
          return;
        }
        closePanels("forge-chat-panel");
        chatState.generation += 1;
        var panelGeneration = chatState.generation;
        chatState.myName = me.username;
        chatState.myRole = me.role;
        chatState.oldestId = null;
        chatState.latestId = -1;    // 重置增量游标：重新加载最近 50 条，否则旧游标导致面板卡在加载中
        chatState.hasOlder = true;
        chatState.olderLoading = false;
        chatState.messages = [];
        chatState.messageById = Object.create(null);
        chatState.pollInFlight = false;
        chatState.pollAgain = false;
        chatState.sendInFlight = false;
        setUnread(0);               // 打开面板即视为全部已读
        var panel = document.createElement("div");
        panel.id = "forge-chat-panel";
        panel.className = "forge-panel";
        panel.style.height = "min(480px, 70vh)";
        panel.innerHTML =
          '<div class="fp-head"><h3>聊天室</h3><span class="fp-sub">公屏 · 所有人可见 · 请文明发言</span>' +
          '<button class="fp-close" type="button">✕</button></div>' +
          '<div class="fcp-older"><button id="fcp-load-older" type="button">加载更早消息</button><span id="fcp-older-state" aria-live="polite" hidden></span></div>' +
          '<div id="fcp-msgs" style="flex:1;overflow-y:auto;padding:12px 12px 4px;display:flex;flex-direction:column;gap:9px;background:var(--surface,var(--panel,#fff))">' +
          '<div style="color:var(--muted,#66748a);font-size:13px;padding:8px">加载中…</div></div>' +
          '<div class="fcp-status" id="fcp-status" aria-live="polite"></div>' +
          '<div style="display:flex;gap:8px;padding:10px 12px 12px;border-top:1px solid var(--line,#dfe4ee)">' +
          '<input id="fcp-input" maxlength="500" placeholder="说点什么…（Enter 发送）" autocomplete="off" style="flex:1;min-width:0;padding:8px 11px;border:1px solid var(--line,#dfe4ee);border-radius:9px;font:inherit;color:var(--text,#182235);background:var(--surface-softer,var(--soft,#fbfcff))">' +
          '<button id="fcp-send" style="border:0;border-radius:9px;padding:8px 15px;font:inherit;font-weight:600;cursor:pointer;background:var(--brand,#5654d4);color:#fff">发送</button></div>';
        document.body.appendChild(panel);
        openWidgetPanel(panel, chatLink, toggleChat);
        panel.querySelector("#fcp-input").setAttribute("aria-label", "聊天室消息");

        var msgs = panel.querySelector("#fcp-msgs");
        function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
        function avaNode(username, nickname) {
          var img = el("img");
          img.style.cssText = "flex:0 0 30px;width:30px;height:30px;border-radius:50%;object-fit:cover;border:1px solid #dfe4ee";
          img.alt = nickname;
          img.onerror = function () {
            var d = el("div", null, (nickname || username || "?").slice(0, 1).toUpperCase());
            d.style.cssText = "flex:0 0 30px;width:30px;height:30px;border-radius:50%;display:flex;align-items:center;justify-content:center;" +
              "color:#fff;font-weight:700;font-size:14px;background:" + CHAT_COLORS[(username || "").length % CHAT_COLORS.length];
            img.replaceWith(d);
          };
          img.src = "/api/avatar/" + encodeURIComponent(username);
          return img;
        }
        function fmtDivider(iso) {
          var item = window.InterviewForgeTime && window.InterviewForgeTime.parts(iso);
          var now = window.InterviewForgeTime && window.InterviewForgeTime.nowParts();
          if (!item || !now) return String(iso || "").replace("T", " ");
          var hm = window.InterviewForgeTime.formatTime(iso);
          if (item.year === now.year && item.month === now.month && item.day === now.day) return hm;
          return item.month + "-" + item.day + " " + hm;
        }
        function setChatStatus(message, isError) {
          var status = panel.querySelector("#fcp-status");
          if (!status) return;
          status.textContent = message || "";
          status.style.color = isError ? "var(--danger,#c1363e)" : "var(--muted,#66748a)";
        }
        function mergeMessages(items) {
          var changed = false;
          (items || []).forEach(function (m) {
            if (m == null || m.id == null || chatState.messageById[m.id]) return;
            chatState.messageById[m.id] = m;
            chatState.messages.push(m);
            changed = true;
          });
          if (!changed) return false;
          chatState.messages.sort(function (a, b) { return a.id - b.id; });
          // 服务端只保留 2000 条；客户端保留完整同等窗口，支持连续向前浏览且不裁掉刚加载的旧消息。
          if (chatState.messages.length > 2000) {
            var removed = chatState.messages.splice(0, chatState.messages.length - 2000);
            removed.forEach(function (m) { delete chatState.messageById[m.id]; });
          }
          chatState.oldestId = chatState.messages.length ? chatState.messages[0].id : null;
          chatState.latestId = chatState.messages.length ? chatState.messages[chatState.messages.length - 1].id : -1;
          return true;
        }
        function appendMessageNode(m, previousTime) {
          var isSelf = m.username === chatState.myName;
          var ts = new Date(m.created_at).getTime();
          // 时间分隔根据完整有序模型重算，跨分页批次仍保持正确。
          if (previousTime == null || !Number.isFinite(previousTime) || !Number.isFinite(ts) || ts - previousTime > 5 * 60 * 1000) {
            var divider = el("div", null, fmtDivider(m.created_at));
            divider.style.cssText = "text-align:center;font-size:11px;color:var(--muted,#8a97ab);margin:4px 0";
            msgs.appendChild(divider);
          }
          var row = el("div");
          row.style.cssText = "display:flex;gap:8px;max-width:100%;align-items:flex-start;" +
            (isSelf ? "flex-direction:row-reverse;" : "");
          row.appendChild(avaNode(m.username, m.nickname));
          var body = el("div");
          body.style.cssText = "min-width:0;background:" + (isSelf ? "var(--brand-soft,#eeedff)" : "var(--surface-soft,var(--soft,#f8f9fd))") +
            ";border:1px solid var(--line,#dfe4ee);border-radius:10px;padding:6px 10px;width:fit-content;" +
            "max-width:82%;align-self:" + (isSelf ? "flex-end" : "flex-start") + ";" +
            (isSelf ? "text-align:left;" : "");
          var meta = el("div");
          meta.style.cssText = "font-size:11px;color:var(--muted,#66748a);display:flex;gap:6px;align-items:center;";
          if (!isSelf) meta.appendChild(el("span", null, m.nickname || m.username));
          if (meta.children.length) { meta.style.marginBottom = "2px"; body.appendChild(meta); }
          var txt = el("div", null, m.content);
          txt.style.cssText = "overflow-wrap:anywhere;white-space:pre-wrap";
          body.appendChild(txt);
          row.appendChild(body);
          msgs.appendChild(row);
          return ts;
        }
        function renderMessages(scrollMode, oldHeight, oldTop) {
          msgs.textContent = "";
          if (!chatState.messages.length) {
            var hint = el("div", null, "还没有人发言，来抢沙发！");
            hint.style.cssText = "color:var(--muted,#66748a);font-size:13px;padding:8px";
            msgs.appendChild(hint);
          } else {
            var previousTime = null;
            chatState.messages.forEach(function (m) { previousTime = appendMessageNode(m, previousTime); });
          }
          if (scrollMode === "bottom") msgs.scrollTop = msgs.scrollHeight;
          else if (scrollMode === "prepend") msgs.scrollTop = Math.max(0, msgs.scrollHeight - oldHeight + oldTop);
          else if (scrollMode === "preserve") msgs.scrollTop = oldTop;
        }
        function appendNewMessages(items, nearBottom, previousLatestId) {
          var additions = (items || []).filter(function (m) {
            return m && Number(m.id) > Number(previousLatestId);
          }).sort(function (a, b) { return Number(a.id) - Number(b.id); });
          if (!additions.length) return;
          if (msgs.children.length === 1 && msgs.firstElementChild &&
              msgs.firstElementChild.textContent === "还没有人发言，来抢沙发！") {
            msgs.textContent = "";
          }
          var previous = chatState.messages.filter(function (m) { return Number(m.id) <= Number(previousLatestId); }).pop();
          var previousTime = previous ? new Date(previous.created_at).getTime() : null;
          additions.forEach(function (m) { previousTime = appendMessageNode(m, previousTime); });
          if (nearBottom) msgs.scrollTop = msgs.scrollHeight;
        }
        function setOlderState(message, isError) {
          var button = panel.querySelector("#fcp-load-older");
          var state = panel.querySelector("#fcp-older-state");
          if (!button || !state) return;
          button.disabled = chatState.olderLoading || !chatState.hasOlder;
          button.hidden = !chatState.hasOlder;
          button.textContent = chatState.olderLoading ? "加载中…" : (isError ? "重新加载" : "加载更早消息");
          state.hidden = !message;
          state.textContent = message || "";
          state.dataset.error = isError ? "1" : "0";
          state.style.color = isError ? "var(--danger,#c1363e)" : "var(--muted,#66748a)";
        }
        function loadOlder() {
          if (chatState.olderLoading || !chatState.hasOlder || chatState.oldestId == null) return;
          chatState.olderLoading = true;
          var generation = panelGeneration;
          setOlderState("正在加载更早消息…", false);
          fetch("/api/chat/messages?before=" + chatState.oldestId + "&limit=50", { cache: "no-store" })
            .then(function (r) {
              if (r.status === 401) { authGone(); return null; }
              if (!r.ok) throw new Error("older messages request failed");
              return r.json();
            })
            .then(function (d) {
              if (!d || generation !== chatState.generation || !document.body.contains(panel)) return;
              var oldHeight = msgs.scrollHeight;
              var oldTop = msgs.scrollTop;
              var changed = mergeMessages(d.items);
              chatState.hasOlder = d.has_older === true;
              if (changed) renderMessages("prepend", oldHeight, oldTop);
              setOlderState(chatState.hasOlder ? "" : "没有更早消息了", false);
            })
            .catch(function () {
              if (generation === chatState.generation && document.body.contains(panel)) {
                setOlderState("加载失败，点击重试", true);
              }
            })
            .finally(function () {
              if (generation !== chatState.generation) return;
              chatState.olderLoading = false;
              var state = panel.querySelector("#fcp-older-state");
              if (state && state.dataset.error === "1") {
                setOlderState("加载失败，请重试", true);
              } else {
                setOlderState(chatState.hasOlder ? "" : "没有更早消息了", false);
              }
            });
        }
        function poll() {
          if (document.hidden) return;
          if (chatState.pollInFlight) { chatState.pollAgain = true; return; }
          chatState.pollInFlight = true;
          var generation = panelGeneration;
          var cursor = chatState.latestId;
          var isInit = cursor < 0;
          setChatStatus("", false);
          fetch("/api/chat/messages?after=" + cursor, { cache: "no-store" })
            .then(function (r) {
              if (r.status === 401) { authGone(); return null; }
              if (!r.ok) throw new Error("chat messages request failed");
              return r.json();
            })
            .then(function (d) {
              if (generation !== chatState.generation || !document.body.contains(panel)) return;
              if (!d) return;
              var nearBottom = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 90;
              var oldTop = msgs.scrollTop;
              var previousLatestId = chatState.latestId;
              var previousLength = chatState.messages.length;
              var changed = mergeMessages(d.items);
              if (isInit) chatState.hasOlder = d.has_older === true;
              var canAppend = !isInit && previousLatestId >= 0 &&
                chatState.messages.length >= previousLength &&
                chatState.messages.length <= 2000 &&
                (d.items || []).some(function (m) { return m && Number(m.id) > previousLatestId; });
              if (changed && canAppend) appendNewMessages(d.items, nearBottom, previousLatestId);
              else if (changed || isInit) renderMessages(isInit || nearBottom ? "bottom" : "preserve", 0, oldTop);
              setOlderState(chatState.hasOlder ? "" : "没有更早消息了", false);
            })
            .catch(function () {
              if (generation === chatState.generation && document.body.contains(panel)) {
                setChatStatus("聊天室连接暂时不可用，请稍后重试", true);
              }
            })
            .finally(function () {
              if (generation !== chatState.generation) return;
              chatState.pollInFlight = false;
              if (chatState.pollAgain) { chatState.pollAgain = false; poll(); }
            });
        }
        panel.querySelector("#fcp-load-older").onclick = function () {
          loadOlder();
        };
        msgs.addEventListener("scroll", function () {
          if (msgs.scrollTop < 64) loadOlder();
        }, { passive: true });
        function send() {
          var input = panel.querySelector("#fcp-input");
          var btn = panel.querySelector("#fcp-send");
          var content = input.value.trim();
          if (!content || chatState.sendInFlight) return;
          chatState.sendInFlight = true;
          var sendGeneration = panelGeneration;
          btn.disabled = true;
          setChatStatus("发送中…", false);
          fetch("/api/chat/send", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: content }) })
            .then(function (r) {
              if (r.status === 401) { authGone(); return null; }
              return r.json().then(function (d) { return { ok: r.ok, data: d }; });
            })
            .then(function (res) {
              if (sendGeneration !== chatState.generation || !document.body.contains(panel)) return;
              if (!res) return;
              if (!res.ok) { setChatStatus(res.data.error || "发送失败，请稍后重试", true); return; }
              input.value = "";
              setChatStatus("", false);
              poll();
            })
            .catch(function () {
              if (sendGeneration === chatState.generation && document.body.contains(panel)) {
                setChatStatus("发送失败，请检查网络后重试", true);
              }
            })
            .finally(function () {
              if (sendGeneration !== chatState.generation) return;
              chatState.sendInFlight = false;
              btn.disabled = false;
            });
        }
        panel.querySelector("#fcp-send").onclick = send;
        panel.querySelector("#fcp-input").addEventListener("keydown", function (e) {
          if (e.isComposing || e.keyCode === 229) return;
          if (e.key === "Enter") send();
        });
        poll();
        chatTimer = setInterval(poll, 3000);
      }

      /* ===================== 个人资料（昵称 + 头像） ===================== */
      var profilePanel = null;
      function toggleProfile() {
        var exist = document.getElementById("forge-profile");
        if (exist) {
          exist.remove();
          profilePanel = null;
          name.setAttribute("aria-expanded", "false");
          name.focus();
          return;
        }
        closePanels("forge-profile");
        var panel = document.createElement("div");
        panel.id = "forge-profile";
        panel.className = "forge-panel";
        panel.style.display = "block";
        profilePanel = panel;
        panel.innerHTML =
          '<div class="fp-head"><h3>昵称与头像</h3><span class="fp-sub">' + me.username + '</span>' +
          '<a href="/pages/account.html" style="margin-left:auto;margin-right:6px;font-size:12px;color:#5654d4;text-decoration:none">账号设置</a>' +
          '<button class="fp-close" type="button">✕</button></div>' +
          '<div style="padding:12px 14px 14px">' +
          '<div style="display:flex;gap:10px;align-items:center;margin-bottom:10px">' +
          '<span id="fpr-ava-box"></span>' +
          '<input type="file" id="fpr-file" accept="image/png,image/jpeg,image/webp" style="font-size:12px;max-width:160px">' +
          '</div>' +
          '<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px;flex-wrap:wrap">' +
      '<span style="font-size:12px;color:#66748a;flex:none">题解语言</span>' +
      '<span id="fpr-lang" style="display:flex;gap:5px;flex-wrap:wrap"></span>' +
      '</div>' +
      '<div style="border-top:1px solid #eef1f7;padding-top:10px;margin-top:4px;margin-bottom:10px">' +
      '<div style="font-size:12px;color:#66748a;margin-bottom:6px">独立学习内容打开方式</div>' +
      '<label style="font-size:12px;color:#334155;margin-right:12px;cursor:pointer"><input type="radio" name="fpr-nav-mode" value="same-tab"> 当前标签页</label>' +
      '<label style="font-size:12px;color:#334155;cursor:pointer"><input type="radio" name="fpr-nav-mode" value="new-tab"> 新标签页</label>' +
      '<div style="font-size:11px;line-height:1.5;color:#8a96a8;margin-top:5px">仅影响从中控台、书架、搜索等入口打开的独立学习内容；下一题等连续学习操作仍在当前页。</div>' +
      '</div>' +
      '<div style="border-top:1px solid #eef1f7;padding-top:10px;margin-top:4px;margin-bottom:10px">' +
      '<div style="font-size:12px;color:#66748a;margin-bottom:6px">主题（深浅色）</div>' +
      '<div id="fpr-theme" style="display:flex;gap:6px;flex-wrap:wrap"></div>' +
      '</div>' +
      '<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px">' +
          '<input type="text" id="fpr-nick" maxlength="16" placeholder="昵称（1~16 字，留空显示用户名）" style="flex:1;min-width:0;padding:7px 10px;border:1px solid #dfe4ee;border-radius:8px;font:inherit;background:#fbfcff">' +
          '<button id="fpr-save" style="border:0;border-radius:8px;padding:7px 13px;font:inherit;font-weight:600;cursor:pointer;background:#5654d4;color:#fff">保存</button>' +
          '</div>' +
          '<button id="fpr-clear" style="border:1px solid #dfe4ee;background:transparent;color:#66748a;border-radius:8px;padding:5px 11px;font:inherit;cursor:pointer">清除头像</button>' +
          '<div id="fpr-hint" style="font-size:12px;color:#66748a;margin-top:6px;min-height:16px"></div></div>';
        document.body.appendChild(panel);
        openWidgetPanel(panel, name, toggleProfile);
        panel.querySelector("#fpr-file").setAttribute("aria-label", "上传头像");
        panel.querySelector("#fpr-nick").setAttribute("aria-label", "昵称");
        var hint = panel.querySelector("#fpr-hint");
        var avaBox = panel.querySelector("#fpr-ava-box");
        var navModeInputs = panel.querySelectorAll('input[name="fpr-nav-mode"]');
        function renderNavigationMode() {
          var mode = window.ForgeNavigationPolicy ? window.ForgeNavigationPolicy.getPreference() : "new-tab";
          navModeInputs.forEach(function (input) { input.checked = input.value === mode; });
        }
        navModeInputs.forEach(function (input) {
          input.addEventListener("change", function () {
            if (!input.checked) return;
            var mode = window.ForgeNavigationPolicy
              ? window.ForgeNavigationPolicy.setPreference(input.value)
              : input.value;
            if (!window.ForgeNavigationPolicy) {
              try { localStorage.setItem("learningContentOpenMode", mode); } catch (error) { }
            }
            hint.textContent = mode === "same-tab" ? "已设为当前标签页" : "已设为新标签页";
            hint.style.color = "#157a52";
          });
        });
        renderNavigationMode();

        /* 主题（深浅色）三态：跟随系统 / 浅色 / 深色 —— 与 theme-toggle.js 共用 forge-theme */
        var THEME_PILLS = [["system", "跟随系统"], ["light", "浅色"], ["dark", "深色"]];
        var themeBox = panel.querySelector("#fpr-theme");
        function getThemeMode() {
          try { var v = localStorage.getItem("forge-theme"); return v === "light" || v === "dark" ? v : "system"; }
          catch (e) { return "system"; }
        }
        function paintTheme() {
          var cur = getThemeMode();
          Array.prototype.forEach.call(themeBox.children, function (b) {
            var on = b.getAttribute("data-theme-val") === cur;
            b.style.background = on ? "#5654d4" : "#fbfcff";
            b.style.color = on ? "#fff" : "#334155";
            b.style.borderColor = on ? "#5654d4" : "#dfe4ee";
          });
        }
        function applyThemeMode(mode) {
          var root = document.documentElement;
          if (mode === "light" || mode === "dark") root.setAttribute("data-theme", mode);
          else root.removeAttribute("data-theme");
          try { localStorage.setItem("forge-theme", mode); } catch (e) { }
          paintTheme();
        }
        THEME_PILLS.forEach(function (pair) {
          var b = document.createElement("button");
          b.type = "button";
          b.textContent = pair[1];
          b.setAttribute("data-theme-val", pair[0]);
          b.style.cssText = "border:1px solid #dfe4ee;background:#fbfcff;color:#334155;border-radius:999px;padding:4px 12px;font:inherit;font-size:12px;cursor:pointer";
          b.addEventListener("click", function () { applyThemeMode(pair[0]); });
          themeBox.appendChild(b);
        });
        paintTheme();

        function renderAva(url) {
          avaBox.textContent = "";
          var makeInit = function () {
            var d = document.createElement("div");
            d.textContent = (me.nickname || me.username).slice(0, 1).toUpperCase();
            d.style.cssText = "width:48px;height:48px;border-radius:50%;display:flex;align-items:center;justify-content:center;" +
              "color:#fff;font-weight:700;background:#5654d4";
            avaBox.appendChild(d);
          };
          if (url) {
            var img = document.createElement("img");
            img.style.cssText = "width:48px;height:48px;border-radius:50%;object-fit:cover;border:1px solid #dfe4ee";
            img.onerror = makeInit;
            img.src = url;
            avaBox.appendChild(img);
          } else makeInit();
        }
        fetch("/api/avatar/" + encodeURIComponent(me.username) + "?t=" + Date.now())
          .then(function (r) {
            if (r.ok) r.blob().then(function (b) { renderAva(URL.createObjectURL(b)); });
            else renderAva(null);
          })
          .catch(function () { renderAva(null); });
        fetch("/api/profile", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (p) {
          if (profilePanel) panel.querySelector("#fpr-nick").value = p.nickname || "";
        });

    var LANGS = [["java", "Java"], ["cpp", "C++"], ["python", "Python"], ["go", "Go"], ["c", "C"]];
    var langBox = panel.querySelector("#fpr-lang");
    function currentLang() {
      try { return localStorage.getItem("forge-lang") || (me.lang || "java"); } catch (e) { return (me.lang || "java"); }
    }
    function renderLangPills() {
      langBox.textContent = "";
      LANGS.forEach(function (pair) {
        var b = document.createElement("button");
        b.type = "button";
        b.textContent = pair[1];
        var on = currentLang() === pair[0];
        b.style.cssText = "border:1px solid #dfe4ee;border-radius:999px;padding:4px 12px;font:inherit;font-size:12px;" +
          "cursor:pointer;background:" + (on ? "#5654d4" : "transparent") + ";" +
          "color:" + (on ? "#fff" : "#66748a") + ";" +
          "font-weight:" + (on ? "700" : "500");
        b.onclick = function () {
          try { localStorage.setItem("forge-lang", pair[0]); } catch (e) { }
          me.lang = pair[0];
          fetch("/api/profile", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ lang: pair[0] }) });
          document.dispatchEvent(new CustomEvent("forge-lang-change", { detail: { lang: pair[0] } }));
          renderLangPills();
          hint.textContent = "题解语言已设为 " + pair[1]; hint.style.color = "#157a52";
        };
        langBox.appendChild(b);
      });
    }
    renderLangPills();

        function callProfile(body) {
          return fetch("/api/profile", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); });
        }
        panel.querySelector("#fpr-save").onclick = function () {
          hint.textContent = "保存中…"; hint.style.color = "#66748a";
          callProfile({ nickname: panel.querySelector("#fpr-nick").value }).then(function (res) {
            if (!res.ok) { hint.textContent = res.data.error || "保存失败"; hint.style.color = "#b3372f"; return; }
            me.nickname = res.data.nickname;
            writeSessionSnapshot(me);
            name.textContent = me.nickname || me.username;
            hint.textContent = "已保存"; hint.style.color = "#157a52";
          });
        };
        panel.querySelector("#fpr-clear").onclick = function () {
          callProfile({ avatar: "" }).then(function (res) {
            if (!res.ok) { hint.textContent = res.data.error || "操作失败"; hint.style.color = "#b3372f"; return; }
            renderAva(null);
            hint.textContent = "头像已清除"; hint.style.color = "#157a52";
          });
        };
        panel.querySelector("#fpr-file").addEventListener("change", function () {
          var file = this.files && this.files[0];
          if (!file) return;
          hint.textContent = "处理中…"; hint.style.color = "#66748a";
          var reader = new FileReader();
          reader.onload = function () {
            var img = new Image();
            img.onload = function () {
              var canvas = document.createElement("canvas");
              canvas.width = 64; canvas.height = 64;
              var ctx = canvas.getContext("2d");
              var side = Math.min(img.width, img.height);
              ctx.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 64, 64);
              var dataUrl = canvas.toDataURL("image/jpeg", 0.85);
              callProfile({ avatar: dataUrl }).then(function (res) {
                if (!res.ok) { hint.textContent = res.data.error || "上传失败"; hint.style.color = "#b3372f"; return; }
                renderAva(dataUrl);
                hint.textContent = "头像已更新"; hint.style.color = "#157a52";
              });
            };
            img.src = reader.result;
          };
          reader.readAsDataURL(file);
        });
      }

      /* ===================== 胶囊本体 ===================== */
      var pill = document.createElement("div");
      pill.id = "forge-auth-pill";

      var chatLink = document.createElement("button");
      chatLink.type = "button";
      chatLink.setAttribute("aria-label", "打开聊天室");
      chatLink.setAttribute("aria-controls", "forge-chat-panel");
      chatLink.setAttribute("aria-expanded", "false");
      chatLink.className = "fap-chat";
      chatLink.textContent = "聊天室";
      chatLink.onclick = function () { toggleChat(); };
      var unreadBadge = document.createElement("span");
      unreadBadge.id = "fap-unread";
      unreadBadge.style.cssText = "display:none;background:#b3372f;color:#fff;border-radius:99px;padding:0 6px;font-size:10px;font-weight:700;margin-left:4px";
      chatLink.appendChild(unreadBadge);
      pill.appendChild(chatLink);
      var aiLink = document.createElement("button");
      aiLink.type = "button";
      aiLink.className = "fap-ai";
      aiLink.setAttribute("aria-label", "打开 AI 助手");
      aiLink.title = "打开 AI 助手";
      aiLink.textContent = "✦ AI";
      aiLink.onclick = function () {
        window.dispatchEvent(new Event("interviewforge:open-ai"));
      };
      pill.appendChild(aiLink);
      var sep0 = document.createElement("span");
      sep0.textContent = "·";
      sep0.style.color = "#dfe4ee";
      pill.appendChild(sep0);

      if (window.InterviewForgeRoles ? window.InterviewForgeRoles.isAdmin(me) : me.role === "admin") {
        var adminLink = document.createElement("a");
        adminLink.href = "/pages/admin.html";
        adminLink.className = "fap-admin-link";
        adminLink.target = "_blank";
        adminLink.rel = "noopener noreferrer";
        adminLink.textContent = "管理后台";
        pill.appendChild(adminLink);
        var sep = document.createElement("span");
        sep.textContent = "·";
        sep.style.color = "#dfe4ee";
        pill.appendChild(sep);
      }

      var name = document.createElement("button");
      name.type = "button";
      name.setAttribute("aria-label", "设置昵称与头像");
      name.setAttribute("aria-controls", "forge-profile");
      name.setAttribute("aria-expanded", "false");
      name.title = window.InterviewForgeRoles ? window.InterviewForgeRoles.label(me) : "";
      name.className = "fap-name";
      name.title = "点击设置昵称与头像";
      name.textContent = me.nickname || me.username;
      name.onclick = toggleProfile;
      pill.appendChild(name);

      var logout = document.createElement("button");
      logout.type = "button";
      logout.textContent = "退出";
      logout.onclick = function () {
        logout.disabled = true;
        clearSessionSnapshot();
        fetch("/api/logout", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}"
        }).finally(function () { window.location.assign("/index.html"); });
      };
      pill.appendChild(logout);

      (document.getElementById("workspaceAccount") || document.body).appendChild(pill);

      // 反馈按钮位于认证胶囊上方。胶囊内容会随角色、昵称和未读数变化，
      // 不能用固定 bottom 值，否则窄屏或管理员账号容易发生重叠。
      function updateFloatingReserve() {
        var height = Math.ceil(pill.getBoundingClientRect().height || 0);
        document.documentElement.style.setProperty("--forge-auth-reserve", (height + 28) + "px");
      }
      updateFloatingReserve();
      if (typeof ResizeObserver === "function") new ResizeObserver(updateFloatingReserve).observe(pill);
      window.addEventListener("resize", updateFloatingReserve, { passive: true });

      // ---- 聊天未读感知：面板关闭时每 15 秒探针一次；401 转为游客提示，不强制跳转 ----
      fetch("/api/chat/messages?after=-1&limit=1", { cache: "no-store" })
        .then(function (r) { if (r.status === 401) { authGone("继续使用聊天室", true); return null; } return r.json(); })
        .then(function (d) { if (d && d.items && d.items.length) seenId = d.items[0].id; })
        .catch(function () {});
      unreadTimer = setInterval(function () {
        if (document.hidden) return;
        if (document.getElementById("forge-chat-panel")) return;   // 面板自身在轮询
        if (unreadInFlight) return;
        unreadInFlight = true;
        fetch("/api/chat/messages?after=" + seenId + "&limit=50", { cache: "no-store" })
          .then(function (r) {
            if (r.status === 401) { authGone("继续使用聊天室", true); return null; }
            return r.json().then(function (d) { return { status: r.status, data: d }; });
          })
          .then(function (res) {
            if (!res || !res.data) return;
            var fromOthers = res.data.items.filter(function (m) { return m.username !== me.username; });
            if (fromOthers.length) setUnread(unread + fromOthers.length);
            if (res.data.items.length) seenId = res.data.items[res.data.items.length - 1].id;
          }).catch(function () {}).finally(function () { unreadInFlight = false; });
      }, 15000);
    });
})();
