(function () {
  "use strict";

  var embedded = new URLSearchParams(window.location.search).get("embedded") === "1";
  document.body.classList.toggle("embedded", embedded);
  if (!embedded) {
    function placeThemeButton() {
      var themeButton = document.getElementById("forge-theme-btn");
      if (themeButton) document.getElementById("themeSlot").appendChild(themeButton);
    }
    window.addEventListener("load", placeThemeButton);
    window.addEventListener("keydown", function (event) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if (event.target.closest("textarea,input,select,[contenteditable=true]") ||
          document.querySelector('dialog[open], [role="dialog"]:not([hidden])')) return;
      location.href = "../cockpit.html";
    });
  }
  var state = {
    sessions: [], current: null, controller: null, assistantNode: null,
    account: "", drafts: Object.create(null), phase: "loading", pending: null, pendingBySession: Object.create(null),
    recoveryTimer: null, pageContext: null, historyRevision: 0,
    pageContextWaiters: Object.create(null), contextRequestSerial: 0, sessionLoadSerial: 0,
    studyMode: "auto", autoFollow: true, scrollFrame: null,
    streamDiagnostics: { delta_count: 0, render_count: 0, max_render_ms: 0 }
  };
  var sessionCreate = null;
  var STREAM_RENDER_INTERVAL = 100;
  // Keep split Markdown openers in the original text. They should not use
  // the first immediate render slot before the first content actually arrives.
  var BODY_GLYPH = /[^\s\p{Cf}\p{Cc}\p{Cs}\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0\u{e0100}-\u{e01ef}#>*_~\x60|]/u;
  var voice = window.ForgeVoice?.mount(function () { return checkCurrentAccount(true); });
  var AUTO_FOLLOW_THRESHOLD = 120;
  var STREAM_DIAGNOSTICS_ENABLED = window.__INTERVIEW_FORGE_STREAM_DIAGNOSTICS__ === true;
  if (STREAM_DIAGNOSTICS_ENABLED) window.__interviewForgeStreamDiagnostics = state.streamDiagnostics;
  var list = document.getElementById("sessionList");
  var newSessionButton = document.getElementById("newSession");
  var quickNewButton = document.getElementById("quickNew");
  var retryConnection = document.getElementById("retryConnection");
  var sessionListSerial = 0, sessionListApplied = 0, selectionIntent = 0;
  var messages = document.getElementById("messages");
  var questions = window.ForgeCoachQuestion?.attach(document.getElementById("messageInput"), function () {
    if (state.phase !== "ready" || !state.current || (state.pending && !(state.pending.question && state.pending.reenter)))
      return false;
    if (attachment.checked || study?.attached() || study?.hasLevel()) {
      setError("请先移除练习附件或分层提示，再选择要追问的步骤。");
      return false;
    }
    setError("");
    return true;
  });
  var teaching = window.ForgeTeaching && window.ForgeTeaching.attach(messages, document.getElementById("messageInput"),questions);
  var title = document.getElementById("chatTitle");
  var welcome = typeof document.querySelector === "function" ? document.querySelector(".welcome") : null;
  var status = document.getElementById("status");
  var error = document.getElementById("error");
  var input = document.getElementById("messageInput");
  var draftGuide = window.ForgeCoachBasis?.guide(input, function () {
    return state.current && state.phase === "ready" && !state.pending &&
      !questions?.peek() && !questions?.waiting() && !attachment.checked &&
      !study?.attached() && !study?.hasLevel();
  });
  var attachment = document.getElementById("attachPractice");
  var intentLabel = document.getElementById("composeIntent");
  var projectDraft = document.getElementById("projectDraft");
  var send = document.getElementById("send");
  var stop = document.getElementById("stop");
  var retryTurn = document.getElementById("retryTurn");
  var editTurn = document.getElementById("editTurn");
  var memoryButton = document.getElementById("memoryButton");
  var memoryDialog = document.getElementById("memoryDialog");
  var memoryList = document.getElementById("memoryList");
  var memoryClose = document.getElementById("memoryClose");
  var authPromise = null;
  var study = window.ForgeCoachStudy && window.ForgeCoachStudy.create({api, state, attachment, input, error: setError});
  var profile = window.ForgeCoachProfile && window.ForgeCoachProfile.create({
    api, state, input, memoryDialog, selectMode, recheckAccess, setError
  });
  var toolLabels = { get_weather: "天气信息", get_learning_context: "学习情况", get_problem: "题目信息" };
  var memoryKinds = { preference: "偏好", goal: "目标", constraint: "约束", learning_context: "学习背景" };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function fitScrollableContent(parent) {
    parent.querySelectorAll(".markdown-table-wrap,.coach-math").forEach(function (wrap) {
      if (wrap.scrollWidth > wrap.clientWidth + 1) {
        wrap.setAttribute("tabindex", "0");
        wrap.setAttribute("role", "region");
        wrap.setAttribute("aria-label", (wrap.classList.contains("coach-math") ? "公式" : "表格") + "，可用左右方向键滚动");
      } else {
        ["tabindex", "role", "aria-label"].forEach(function (key) { wrap.removeAttribute(key); });
      }
    });
  }
  if (window.ResizeObserver) new window.ResizeObserver(function () { fitScrollableContent(messages); }).observe(messages);
  function renderAnswer(bubble, value) {
    const math = window.ForgeCoachMath?.prepare(String(value ?? ""));
    bubble.innerHTML = markdown(math ? math.source : value);
    if (math) math.mount(bubble);
    if (bubble.querySelector?.("table,.coach-math")) {
      window.requestAnimationFrame(function () { fitScrollableContent(bubble); });
    }
  }
  function markdown(value) {
    var lines = String(value == null ? "" : value).replace(/\r\n?/g, "\n").split("\n");
    var html = [];
    function isTableSeparator(line) { return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line); }
    function cells(line) {
      // Keep pipes inside inline code and escaped Markdown pipes in their cell.
      var text = line.trim().replace(/^\|/, ""), row = [], cell = "", start = 0, m;
      var tokens = /\\[\\|]|`[^`\n]+`|\|/g;
      while ((m = tokens.exec(text))) {
        cell += text.slice(start, m.index);
        if (m[0] === "|") { row.push(cell.trim()); cell = ""; }
        else cell += m[0] === "\\|" ? "|" : m[0];
        start = tokens.lastIndex;
      }
      if (cell || start < text.length || !row.length) row.push((cell + text.slice(start)).trim());
      return row;
    }
    function table(start) {
      var headers = cells(lines[start]); var row = start + 2; var rows = [];
      while (row < lines.length && lines[row].trim() && lines[row].indexOf("|") >= 0) {
        var items = cells(lines[row]);
        // If the model emits an extra separator, retain the full remaining
        // text instead of silently losing everything past the header width.
        if (items.length > headers.length) {
          var remainder = items.splice(headers.length - 1);
          items.push(remainder.join(" | "));
        }
        rows.push(items);
        row += 1;
      }
      var out = "<div class=\"markdown-table-wrap\"><table><thead><tr>" + headers.map(function (cell) { return "<th>" + inline(cell) + "</th>"; }).join("") + "</tr></thead><tbody>";
      out += rows.map(function (items) { return "<tr>" + headers.map(function (_, index) { return "<td>" + inline(items[index] || "") + "</td>"; }).join("") + "</tr>"; }).join("");
      return { html: out + "</tbody></table></div>", next: row };
    }
    // An isolated sign or comparison can carry the entire answer. Use the same
    // match to start and consume a block so an empty marker cannot stall the loop.
    function item(line) {
      if (/^\s*[+-]\s+\.?\d/.test(line)) return null;
      return line.match(/^\s*(?:(\d{1,9})[.)]|[-*+])\s+(\S.*)$/);
    }
    function quoteLine(line) {
      return /^\s*>/.test(line) && !/^\s*>\s*(?:[=>]|[+-]?\.?\d)/.test(line);
    }
    var i = 0;
    while (i < lines.length) {
      if (!lines[i].trim()) { i += 1; continue; }
      var fence = lines[i].match(/^[ \t]*(`{3,})([^`]*)$/);
      if (fence) {
        var lang = fence[2].trim(); var code = []; i += 1;
        // Shorter markers and lines with trailing prose are part of the sample.
        while (i < lines.length) {
          var end = lines[i].match(/^[ \t]*(`{3,})[ \t]*$/);
          if (end && end[1].length >= fence[1].length) { i += 1; break; }
          code.push(lines[i]); i += 1;
        }
        html.push('<div class="code-block"><div class="code-toolbar"><span>' + esc(lang || "代码") + '</span><button type="button" class="button copy-code" aria-live="polite">复制代码</button></div><pre><code' + (lang ? " data-language=\"" + esc(lang) + "\"" : "") + ">" + esc(code.join("\n")) + "</code></pre></div>"); continue;
      }
      var heading = lines[i].match(/^\s*(#{1,6})\s+(.+?)(?:\s+#+)?\s*$/);
      if (heading) { html.push("<h" + heading[1].length + ">" + inline(heading[2]) + "</h" + heading[1].length + ">"); i += 1; continue; }
      if (/^\s*(\*{3,}|-{3,}|_{3,})\s*$/.test(lines[i])) { html.push("<hr>"); i += 1; continue; }
      if (i + 1 < lines.length && lines[i].indexOf("|") >= 0 && isTableSeparator(lines[i + 1])) { var renderedTable = table(i); html.push(renderedTable.html); i = renderedTable.next; continue; }
      var entry = item(lines[i]);
      if (entry) {
        var ordered = !!entry[1], tag = ordered ? "ol" : "ul";
        html.push("<" + tag + ">");
        do {
          html.push((ordered ? '<li value="' + entry[1] + '">' : "<li>") + inline(entry[2]) + "</li>");
          i += 1;
          entry = i < lines.length && item(lines[i]);
        } while (entry && !!entry[1] === ordered);
        html.push("</" + tag + ">");
        continue;
      }
      if (quoteLine(lines[i])) {
        var quote = [];
        while (i < lines.length && quoteLine(lines[i])) { quote.push(lines[i].replace(/^\s*>\s?/, "")); i += 1; }
        html.push("<blockquote>" + inline(quote.join("\n")).replace(/\n/g, "<br>") + "</blockquote>"); continue;
      }
      var paragraph = [lines[i]]; i += 1;
      while (i < lines.length && lines[i].trim() && !/^\s*(#{1,6})\s+/.test(lines[i]) &&
             !/^\s*```/.test(lines[i]) && !item(lines[i]) && !quoteLine(lines[i])) { paragraph.push(lines[i]); i += 1; }
      html.push("<p>" + inline(paragraph.join("\n")).replace(/\n/g, "<br>") + "</p>");
    }
    return html.join("");
  }

  function inline(value) {
    var text = String(value), parts = [], literals = [], start = 0, match;
    var token = /`([^`\n]+)`|\[([^\]\n]+)\]\(([^)\s]+)(?:\s+[^)]*)?\)/g;
    while ((match = token.exec(text))) {
      // Escaped prose cannot contain a literal <number>. Keep code and link targets
      // out of the emphasis pass, including when the entire link or span is bold.
      parts.push(esc(text.slice(start, match.index)), "<" + literals.length + ">");
      start = token.lastIndex;
      if (match[1] !== undefined) {
        literals.push("<code>" + esc(match[1]) + "</code>");
      } else {
        var label = inline(match[2]), url = match[3];
        var safe = /^(https?:\/\/|mailto:|\/|#)/i.test(url) && !/^(javascript|data|vbscript):/i.test(url);
        literals.push(safe ? "<a href=\"" + esc(url) + "\" target=\"_blank\" rel=\"noopener noreferrer\">" + label + "</a>" : label);
      }
    }
    parts.push(esc(text.slice(start)));
    // Keep multiplication and exponentiation literal, even across adjacent equations.
    return parts.join("").replace(/(^|[^\w*)\]])\*\*(?![\s*])([^\n]*?)(?<![\s*])\*\*(?!\*)/g, "$1<strong>$2</strong>")
      .replace(/(^|[^\w])__([^_]+)__(?!\w)/g, "$1<strong>$2</strong>")
      .replace(/(^|[^\w*)\]])\*(?![\s*])([^*\n]+?)(?<!\s)\*(?![\w*])/g, "$1<em>$2</em>")
      .replace(/(^|[^\w])_([^_]+)_(?!\w)/g, "$1<em>$2</em>")
      .replace(/<(\d+)>/g, function (_, index) { return literals[index]; });
  }

  function authError() {
    var problem = new Error("登录后才能使用 AI 助手");
    problem.code = "AUTH_REQUIRED";
    return problem;
  }

  function renderChatPlaceholder(text, busy) {
    var placeholder = document.createElement("div");
    placeholder.className = "chat-loading";
    placeholder.setAttribute("role", "status");
    placeholder.setAttribute("aria-live", "polite");
    if (busy) {
      var spinner = document.createElement("span");
      spinner.className = "app-pending-spinner";
      spinner.setAttribute("aria-hidden", "true");
      placeholder.appendChild(spinner);
    }
    var label = document.createElement("span");
    label.textContent = text;
    placeholder.appendChild(label);
    if (welcome) welcome.hidden = true;
    messages.replaceChildren(placeholder);
    return placeholder;
  }

  function updateWelcome() {
    if (!welcome) return;
    welcome.hidden = !(state.phase === "ready" && !!state.current && !messages.childElementCount);
  }

  function sessionCreateAllowed() {
    return !!state.account && !sessionCreate && state.phase !== "loading" && state.phase !== "connectionFailed";
  }

  function syncNewSessionButton() {
    var disabled = !sessionCreateAllowed();
    newSessionButton.disabled = disabled;
    if (quickNewButton) quickNewButton.disabled = disabled;
  }

  function cancelSessionCreation() {
    var run = sessionCreate;
    if (!run) return;
    sessionCreate = null;
    try { run.controller.abort(); } catch (_) { }
  }

  function clearTranscript() {
    chatApps?.close();
    planner?.sync(false, false);
    materials?.close();
    retrain?.close();
    state.retrainDraft = false;
    draftGuide?.clear();
    dropPageWaiters();
    voice?.close();
    clearSearch();
    if (profile) profile.reset();
    if (study) study.reset();
    if (teaching) teaching.leave(true);
    state.sessionLoadSerial++;
    window.clearTimeout(state.recoveryTimer);
    if (state.assistantNode) cancelStreamRender(state.assistantNode.querySelector(".bubble"));
    if (state.controller) state.controller.abort();
    state.controller = null;
    state.current = null;
    state.pending = null;
    state.assistantNode = null;
    state.pageContext = null;
    attachment.checked = false;
    input.value = "";
    title.textContent = "学习助手";
    if (commands) { commands.hidden = true; commands.open = false; }
    messages.replaceChildren();
    setError("");
    setPhase("loading");
  }

  function setAccount(account) {
    if (state.account === account) return;
    cancelSessionCreation();
    if (state.account) {
      if (teaching) teaching.prune(state.account, new Set());
      sessionListApplied = ++sessionListSerial;
      selectionIntent++;
      clearTranscript();
      state.sessions = [];
      list.replaceChildren();
      accessSerial++;
      memorySerial++;
      memoryList.replaceChildren();
      if (memoryDialog.open) memoryDialog.close();
      if (learningState) learningState.textContent = "";
      if (learningAccess) learningAccess.hidden = true;
    }
    state.drafts = Object.create(null);
    state.pendingBySession = Object.create(null);
    state.current = null;
    input.value = "";
    clearSearch();
    state.account = account;
    syncNewSessionButton();
  }

  function showAuthGate() {
    chatApps?.cancelPending?.();
    setAccount("");
    if (document.getElementById("ai-auth-gate")) return;
    input.disabled = true;
    send.disabled = true;
    status.textContent = "游客模式";
    var next = location.pathname + location.search + location.hash;
    var gate = document.createElement("section");
    gate.id = "ai-auth-gate";
    gate.setAttribute("role", "dialog");
    gate.setAttribute("aria-modal", "true");
    gate.innerHTML = '<div class="ai-auth-card"><h2>登录后使用 AI 助手</h2>' +
      '<p>AI 对话、记忆和个人学习上下文属于账号私有数据。游客仍可返回题解、书架和搜索继续阅读。</p>' +
      '<div class="ai-auth-actions"><a href="/index.html">返回首页</a>' +
      '<a href="/pages/register.html?next=' + encodeURIComponent(next) + '">注册</a>' +
      '<a class="primary" href="/pages/login.html?next=' + encodeURIComponent(next) + '">登录</a></div></div>';
    docsBodyAppendGate(gate);
  }

  function docsBodyAppendGate(gate) {
    if (!document.getElementById("ai-auth-style")) {
      var style = document.createElement("style");
      style.id = "ai-auth-style";
      style.textContent = "#ai-auth-gate{position:fixed;inset:0;z-index:10020;display:grid;place-items:center;padding:20px;background:rgba(12,18,30,.58);backdrop-filter:blur(4px)}.ai-auth-card{width:min(100%,440px);padding:26px;border-radius:16px;background:var(--panel,#fff);color:var(--text,#182235);border:1px solid var(--line,#dce2ec);box-shadow:0 24px 70px rgba(10,14,22,.3);font:15px/1.65 system-ui,'Microsoft YaHei',sans-serif}.ai-auth-card h2{margin:0;font-size:21px}.ai-auth-card p{margin:10px 0 0;color:var(--muted,#647188)}.ai-auth-actions{display:flex;justify-content:flex-end;gap:9px;flex-wrap:wrap;margin-top:20px}.ai-auth-actions a{padding:8px 13px;border:1px solid var(--line,#dce2ec);border-radius:9px;color:inherit;text-decoration:none;font-weight:650}.ai-auth-actions a.primary{background:var(--brand,#5654d4);border-color:var(--brand,#5654d4);color:#fff}";
      document.head.appendChild(style);
    }
    document.body.appendChild(gate);
    gate.querySelector(".primary").focus();
  }

  function ensureAuthenticated() {
    if (!authPromise) {
      authPromise = fetch("/api/me", { credentials: "same-origin", cache: "no-store" })
        .then(function (response) {
          if (response.status === 401) return false;
          if (!response.ok) throw new Error("暂时无法确认登录状态，请稍后重试");
          return response.json().then(function (user) {
            setAccount(user && user.username || "");
            return !!state.account;
          });
        })
        .catch(function () {
          authPromise = null;
          throw new Error("暂时无法确认登录状态，请重新连接");
        });
    }
    return authPromise.then(function (authenticated) {
      if (!authenticated) showAuthGate();
      return authenticated;
    });
  }

  var checkingAccount = null;
  async function checkCurrentAccount(fresh) {
    if (!state.account) throw authError();
    if (fresh && checkingAccount) await checkingAccount;
    if (!checkingAccount) {
      var owner = state.account;
      checkingAccount = fetch("/api/me", { credentials: "same-origin", cache: "no-store",
        signal:window.AbortSignal?.timeout?.(10000) })
        .then(async function (res) {
          if (!res.ok && res.status !== 401) throw new Error("暂时无法确认登录状态");
          var user = res.ok ? await res.json() : null;
          if (state.account !== owner) throw authError();
          if (!user || user.username !== owner) {
            authPromise = Promise.resolve(false);
            showAuthGate();
            if (user && user.username && window.location.reload) window.location.reload();
            throw authError();
          }
        }).finally(function () { checkingAccount = null; });
    }
    return checkingAccount;
  }

  async function api(path, options) {
    if (!(await ensureAuthenticated())) throw authError();
    var owner = state.account;
    var accountScoped = path === "/api/chat/github" || path === "/api/chat/documents" || path === "/api/chat/materials" || path === "/api/chat/retrain" || path === "/api/chat/memories" || path === "/api/chat/learning-access" ||
      path === "/api/chat/learning-profile" || path === "/api/chat/sessions";
    accountScoped = accountScoped || path === "/api/chat/space" || path.endsWith("/intent");
    if (accountScoped || options && options.method && options.method !== "GET") await checkCurrentAccount();
    if (!owner || owner !== state.account) throw authError();
    var response = await fetch(path, Object.assign({ credentials: "same-origin", cache: "no-store" }, options || {}));
    if (response.status === 401) {
      authPromise = Promise.resolve(false);
      showAuthGate();
      throw authError();
    }
    var download = response.ok && path === "/api/chat/space" && options?.returnBlob === true;
    var payload = download ? await response.blob() : await (path.endsWith("/messages") && window.ForgeInteractive
      ? response.text().then(window.ForgeInteractive.parseReceipt)
      : response.json()).catch(function () { return {}; });
    // A cookie can change while an unscoped read is in flight, without a focus event.
    if (accountScoped) await checkCurrentAccount(true);
    if (!owner || owner !== state.account) throw authError();
    if (!response.ok) {
      var failure = new Error(payload.error || "请求失败");
      failure.status = response.status;
      failure.category = payload.error_category;
      if (path === "/api/chat/github" && failure.category === "github_file_blocked")
        failure.blockedIndex = payload.blocked_index;
      throw failure;
    }
    return payload;
  }

  function setError(value) { error.textContent = value || ""; }
  var deliveryNotice = document.getElementById("deliveryNotice");
  function setPhase(phase) {
    if (phase !== "ready") draftGuide?.clear();
    if (phase !== "ready" && projectDraft) projectDraft.hidden = true;
    var previous = state.phase;
    state.phase = phase;
    if (deliveryNotice) {
      // Never announce the entire transcript again after a history refresh.
      deliveryNotice.textContent = phase === "ready" && previous === "stream" ? "回答已完成，可在对话记录中阅读。" : "";
    }
    if (study) study.refresh();
    var ready = phase === "ready" && !!state.current;
    retrain?.sync(ready && !state.pending);
    materials?.sync(ready && !state.pending);
    voice?.sync(state.account, ready);
    input.disabled = !ready;
    planner?.sync(ready);
    chatApps?.sync();
    attachment.disabled = !ready;
    send.disabled = !ready;
    retryConnection.hidden = phase !== "connectionFailed" && phase !== "loadFailed";
    var working = phase === "preparing" || phase === "waiting" || phase === "stream";
    send.hidden = working || phase === "retry" || phase === "check" || !retryConnection.hidden;
    stop.hidden = !working;
    stop.title = phase === "preparing" ? "取消发送" : "停止生成";
    stop.setAttribute("aria-label", stop.title);
    stop.disabled = !!(state.pending && state.pending.cancelRequested);
    retryTurn.hidden = phase !== "retry" && phase !== "check";
    var resumeOnly = state.pending && state.pending.resumeOnly;
    retryTurn.textContent = phase === "retry" ? (resumeOnly ? "恢复原请求" : "重试原消息") : "检查状态";
    editTurn.hidden = phase !== "retry" || !!resumeOnly;
    var labels = { loading: "读取会话中…", connectionFailed: "暂时无法连接", loadFailed: "读取会话失败", ready: "已连接", preparing: "正在发送…",
      waiting: "等待回答…", stream: "正在回答…", checking: "正在核对原请求…", active: "原请求仍在处理…",
      retry: "等待重试", check: "等待核对" };
    status.textContent = labels[phase];
    if (hasChatControls) {
      status.dataset.phase = phase;
      examplePair.disabled = !ready;
      updateJump();
    }
    updateWelcome();
    syncNewSessionButton();
  }
  function resetStreamDiagnostics(event) {
    if (!STREAM_DIAGNOSTICS_ENABLED) return;
    state.streamDiagnostics.delta_count = 0;
    state.streamDiagnostics.render_count = 0;
    state.streamDiagnostics.max_render_ms = 0;
    state.streamDiagnostics.timings = {};
    var now = performance.now();
    // Use the browser's submit timestamp, including synchronous preparation.
    streamEpoch = event?.timeStamp > 0 && event.timeStamp <= now ? event.timeStamp : now;
  }
  var streamEpoch;
  function hasVisibleGlyph(node) {
    if (!node.isConnected || !messages.contains(node) || document.hidden || !node.getClientRects().length) return false;
    var walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    var area = messages.getBoundingClientRect();
    for (var text; (text = walker.nextNode()); ) {
      var match = BODY_GLYPH.exec(text.data);
      var parent = text.parentElement;
      if (!match || parent.closest("button,[hidden],[aria-hidden=true]")) continue;
      if (parent.checkVisibility && !parent.checkVisibility({opacityProperty:true, visibilityProperty:true})) continue;
      var range = document.createRange();
      const hit = (offset, length) => {
        range.setStart(text, offset);
        range.setEnd(text, offset + length);
        const box = range.getBoundingClientRect();
        const x = box.left + box.width / 2, y = box.top + box.height / 2;
        return box.width && box.height && x > area.left && x < area.right && y > area.top && y < area.bottom &&
          parent.contains(document.elementFromPoint(x, y));
      };
      if (hit(match.index, match[0].length)) return true;
      // A large initial delta or a final-only paragraph can wrap well above
      // the viewport. Probe the visible lines, then verify an actual glyph.
      // A line rectangle alone could just be indentation or Markdown syntax.
      range.selectNodeContents(text);
      for (const line of range.getClientRects()) {
        const y = line.top + line.height / 2;
        const left = Math.max(area.left,line.left), right = Math.min(area.right,line.right);
        if (y <= area.top || y >= area.bottom || right <= left) continue;
        for (const x of [left+1, (left+right)/2, right-1]) {
          const caret = document.caretPositionFromPoint?.(x,y) || document.caretRangeFromPoint?.(x,y);
          if (!caret || (caret.offsetNode || caret.startContainer) !== text) continue;
          const start = Math.max(0, (caret.offset ?? caret.startOffset)-1);
          const glyph = BODY_GLYPH.exec(text.data.slice(start));
          if (glyph && hit(start + glyph.index, glyph[0].length)) return true;
        }
      }
    }
    return false;
  }
  // Explicit local diagnostic mode only. No text, identity or network reporting.
  function measureStream(key, node) {
    if (!STREAM_DIAGNOSTICS_ENABLED || streamEpoch == null) return;
    var timings = state.streamDiagnostics.timings;
    if (Object.hasOwn(timings, key)) return;
    if (!node) { timings[key] = Math.round(performance.now() - streamEpoch); return; }
    var serial = state.sessionLoadSerial;
    window.requestAnimationFrame(function () {
      if (serial !== state.sessionLoadSerial || state.streamDiagnostics.timings !== timings || Object.hasOwn(timings, key)) return;
      if (hasVisibleGlyph(node)) timings[key] = Math.round(performance.now() - streamEpoch);
    });
  }
  var pendingTail = null;
  function updateAutoFollow() {
    var tail = pendingTail;
    pendingTail = null;
    // A preview scroll event can arrive after the final card has increased
    // scrollHeight. Only ignore our own exact position while a follow-up
    // frame is queued. A manual scroll and a session change always win.
    if (tail && state.autoFollow && state.scrollFrame != null &&
        tail.serial === state.sessionLoadSerial && messages.scrollTop === tail.top) return;
    var distance = messages.scrollHeight - messages.scrollTop - messages.clientHeight;
    state.autoFollow = distance <= AUTO_FOLLOW_THRESHOLD;
  }

  function scheduleScrollBottom() {
    if (!state.autoFollow || state.scrollFrame != null) return;
    var serial = state.sessionLoadSerial;
    var run = function () {
      state.scrollFrame = null;
      if (serial !== state.sessionLoadSerial) return scheduleScrollBottom();
      var selection = window.getSelection?.();
      if (selection && !selection.isCollapsed && messages.contains(selection.anchorNode)) return;
      if (!state.autoFollow || messages.querySelector?.(":focus-within")) return;
      // Keep the first control and its diagram together when a new composition
      // is taller than the chat. The explicit jump button still goes to the end.
      var card = messages.lastElementChild?.querySelector?.(".teach-reply > .coach-unit-card:first-child");
      if (card) {
        pendingTail = null;
        messages.scrollTop += card.getBoundingClientRect().top - messages.getBoundingClientRect().top - 12;
      } else {
        var old = messages.scrollTop;
        messages.scrollTop = messages.scrollHeight;
        if (old !== messages.scrollTop) pendingTail = {serial:serial, top:messages.scrollTop};
      }
    };
    state.scrollFrame = window.requestAnimationFrame
      ? window.requestAnimationFrame(run)
      : window.setTimeout(run, 16);
  }

  function cancelStreamRender(bubble) {
    if (!bubble || bubble._streamRenderTimer == null) return;
    window.clearTimeout(bubble._streamRenderTimer);
    bubble._streamRenderTimer = null;
  }

  function renderStreamPreview(bubble) {
    if (!bubble) return;
    var started = performance.now();
    // The live preview is append-only plain text. Parse Markdown once at the end.
    var text = bubble._rawText || "";
    if (bubble._previewText) bubble._previewText.appendData(text.slice(bubble._previewLength));
    else {
      bubble.textContent = text;
      bubble._previewText = bubble.firstChild;
    }
    bubble._previewLength = text.length;
    bubble._lastStreamRenderAt = Date.now();
    state.streamDiagnostics.render_count += 1;
    state.streamDiagnostics.max_render_ms = Math.max(
      state.streamDiagnostics.max_render_ms, performance.now() - started
    );
    scheduleScrollBottom();
    // A first fragment may have arrived off screen. Retry only on real renders.
    measureStream("answerFrame", bubble);
  }

  function scheduleStreamRender(bubble) {
    if (!bubble || bubble._streamRenderTimer != null) return;
    if (!bubble._lastStreamRenderAt) return renderStreamPreview(bubble);
    var elapsed = Date.now() - (bubble._lastStreamRenderAt || 0);
    var delay = Math.max(0, STREAM_RENDER_INTERVAL - elapsed);
    bubble._streamRenderTimer = window.setTimeout(function () {
      bubble._streamRenderTimer = null;
      renderStreamPreview(bubble);
    }, delay);
  }

  function finalizeAssistant(bubble) {
    if (!bubble) return;
    cancelStreamRender(bubble);
    bubble._previewText = null;
    renderAnswer(bubble, bubble._rawText || "");
    bubble.classList.remove("streaming");
    if (state.autoFollow) scheduleScrollBottom();
  }

  function actionHost(node) {
    if (node._actionHost) return node._actionHost;
    var host = document.createElement("div");
    host.className = "action-host";
    node.querySelector(".message-content").appendChild(host);
    node._actionHost = host;
    return host;
  }

  function setActionState(card, text) {
    var stateText = card.querySelector(".action-state");
    if (stateText) stateText.textContent = text;
  }

  function finishActionCard(card, className, text) {
    card.className = "action-card " + className;
    card.querySelectorAll("button").forEach(function (button) { button.disabled = true; });
    var actions = card.querySelector(".action-actions");
    if (actions) actions.hidden = true;
    setActionState(card, text);
  }

  function actionTaskId(payload) {
    var result = payload && payload.result;
    var data = result && result.data;
    return String(
      (data && data.task_id) ||
      (result && result.task_id) ||
      ""
    );
  }

  function notifyLearningDataUpdated() {
    try {
      window.parent.postMessage({ type: "interviewforge:learning-data-updated" }, window.location.origin);
    } catch (_) { /* 独立页面没有可通知的父页面 */ }
  }

  function watchLeetCodeSync(card, taskId) {
    var startedAt = Date.now();
    var maxWaitMs = 180000;
    setActionState(card, "⏳ 已确认，正在同步 LeetCode 数据…");

    function poll() {
      api("/api/leetcode/sync/status?task_id=" + encodeURIComponent(taskId)).then(function (payload) {
        var logs = Array.isArray(payload.logs) ? payload.logs : [];
        var lastLog = logs.length ? String((logs[logs.length - 1] || {}).text || "") : "";
        if (payload.running) {
          setActionState(card, "⏳ " + (lastLog || "正在同步 LeetCode 数据…"));
          if (Date.now() - startedAt >= maxWaitMs) {
            finishActionCard(card, "success", "✓ 同步仍在后台运行，完成后可刷新学习数据");
            return;
          }
          window.setTimeout(poll, 1000);
          return;
        }
        if (payload.error) {
          finishActionCard(card, "error", "× " + String(payload.error));
          return;
        }
        var result = payload.result || {};
        var added = Number(result.submissions_added || 0);
        var solved = Number(result.solved_added || 0);
        finishActionCard(card, "success", "✓ 同步完成：新增提交 " + added + " 条，新增已解决 " + solved + " 题");
        notifyLearningDataUpdated();
        reloadCurrentSession().catch(function () {});
      }).catch(function (err) {
        finishActionCard(card, "error", "× " + String(err.message || "同步状态读取失败"));
      });
    }

    poll();
  }

  function showActionReceipt(card, receipt) {
    var labels = { cancelled: "操作已取消", failed: "操作未完成", executing: "正在执行，请稍后查看记录。",
      expired: "确认已过期", succeeded: "操作已完成", unknown: "操作结果尚未核实。请先核对实际记录，不要重复提交。" };
    var style = { succeeded: "success", cancelled: "cancelled", failed: "error", expired: "error" };
    finishActionCard(card, style[receipt.status] || "unconfirmed",
      String(receipt.display || labels[receipt.status] || "请重新打开会话核对操作状态。"));
    if (receipt.status === "unknown" && card._actionId) {
      if (!card._check) {
        var check = document.createElement("button");
        check.type = "button"; check.className = "button"; check.textContent = "核对结果";
        check.addEventListener("click", async function () {
          check.disabled = true;
          try {
            var latest = await api("/api/chat/actions/" + encodeURIComponent(card._actionId));
            showActionReceipt(card, latest);
          } catch (_) { setActionState(card, "暂时无法核对结果，请勿重复提交。"); check.disabled = false; }
        });
        card._check = check;
        card.appendChild(check);
      }
      card._check.disabled = false;
    } else if (card._check) card._check.hidden = true;
  }

  function decideAction(card, actionId, decision, button) {
    if (button.disabled) return;
    card.querySelectorAll("button").forEach(function (button) { button.disabled = true; });
    setActionState(card, decision === "confirm" ? "正在确认操作…" : "正在取消操作…");
    api("/api/chat/actions/" + encodeURIComponent(actionId) + "/" + decision, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}"
    }).then(function (payload) {
      if (!payload.status) throw new Error("未收到操作回执");
      if (payload.status === "unknown" || payload.background_status) return showActionReceipt(card, payload);
      if (decision === "confirm" && payload.ok && payload.status === "succeeded") {
        var taskId = actionTaskId(payload);
        if (taskId && payload.result && payload.result.tool === "sync_leetcode") {
          card.className = "action-card success";
          var actions = card.querySelector(".action-actions");
          if (actions) actions.hidden = true;
          watchLeetCodeSync(card, taskId);
        } else {
          finishActionCard(card, "success", "✓ " + String(payload.display || "操作已完成"));
        }
      } else if (decision === "cancel" && payload.ok) {
        finishActionCard(card, "cancelled", "已取消");
      } else {
        finishActionCard(card, "error", "× " + String(payload.display || "操作未完成"));
      }
    }).catch(function (err) {
      if (err.code === "AUTH_REQUIRED") return;
      if (!err.status || err.status >= 500 || err.status === 408 || err.status === 429 || err.category === "in_progress") {
        if (card._proposal) {
          // Lost POST receipt: check the original action only. Never replay a decision automatically.
          api("/api/chat/actions/" + encodeURIComponent(actionId)).then(function (receipt) {
            if (receipt.status !== "pending") return showActionReceipt(card, receipt);
            setActionState(card, "尚未收到决定，请核对后再确认或取消。");
            card.querySelectorAll("button").forEach(function (item) { item.disabled = false; });
          }).catch(function () {
            finishActionCard(card, "error", "暂时无法核对结果。请重新打开会话查看记录，不要重复提交。");
          });
          return;
        }
        setActionState(card, err.category === "in_progress" ? "操作正在执行，可稍后重试以查看结果。" : "还没收到回执，可重试刚才的操作。");
        button.textContent = decision === "confirm" ? "重试确认" : "重试取消";
        button.disabled = false;
        return;
      }
      finishActionCard(card, "error", "× " + String(err.message || "操作暂时不可用"));
    });
  }

  function renderActionCard(action, host) {
    var card = document.createElement("div"); card.className = "action-card";
    card._proposal = Boolean(action.proposal);
    card._actionId = action.action_id;
    var receipt = action.status && action.status !== "pending";
    var heading = document.createElement("strong");
    heading.textContent = receipt ? "近期学习操作" : String(action.display_name || "需要确认的操作");
    var text = document.createElement("div"); text.className = "action-description";
    text.textContent = String(action.message || action.confirmation_text || "请核对操作");
    var stateText = document.createElement("div"); stateText.className = "action-state";
    if (receipt) {
      card.appendChild(heading); card.appendChild(text); card.appendChild(stateText);
      showActionReceipt(card, action);
      host.appendChild(card);
      return card;
    }
    var actions = document.createElement("div"); actions.className = "action-actions";
    var confirm = document.createElement("button"); confirm.className = "button primary"; confirm.type = "button"; confirm.textContent = "确认";
    var cancel = document.createElement("button"); cancel.className = "button"; cancel.type = "button"; cancel.textContent = "取消";
    confirm.addEventListener("click", function () { decideAction(card, action.action_id, "confirm", confirm); });
    cancel.addEventListener("click", function () { decideAction(card, action.action_id, "cancel", cancel); });
    if (action.cancel_only) stateText.textContent = "旧操作仅可取消。如需执行，请重新发送指令并核对新提议。";
    else actions.appendChild(confirm);
    actions.appendChild(cancel);
    card.appendChild(heading); card.appendChild(text); card.appendChild(stateText); card.appendChild(actions);
    host.appendChild(card);
    return card;
  }

  function renderPendingActions(items) {
    items.forEach(function (item) {
      var node = document.createElement("div"); node.className = "message assistant";
      var content = document.createElement("div"); content.className = "message-content";
      node.appendChild(content); messages.appendChild(node);
      renderActionCard(item, actionHost(node));
    });
  }

  function renderMemories(items) {
    if (!items.length) { memoryList.innerHTML = '<div class="memory-empty">暂时没有保存的长期记忆。</div>'; return; }
    memoryList.textContent = "";
    items.forEach(function (item) {
      var row = document.createElement("div"); row.className = "memory-item";
      var content = document.createElement("div"); content.className = "memory-item-content";
      var text = document.createElement("div"); text.className = "memory-item-text";
      text.textContent = (memoryKinds[item.kind] || "记忆") + "：" + String(item.display_text || "");
      var meta = document.createElement("div"); meta.className = "memory-item-meta";
      meta.textContent = (item.source_type === "explicit" ? "你明确告诉我的" : "根据对话推断") + " · " + (window.InterviewForgeTime ? InterviewForgeTime.formatDateTime(item.updated_at) : String(item.updated_at || ""));
      content.appendChild(text); content.appendChild(meta);
      var remove = document.createElement("button"); remove.className = "button"; remove.type = "button"; remove.textContent = "删除";
      remove.addEventListener("click", function () {
        remove.disabled = true;
        api("/api/chat/memories/" + encodeURIComponent(item.id), { method: "DELETE" })
          .then(function () { loadMemories(); })
          .catch(function () { remove.disabled = false; });
      });
      row.appendChild(content); row.appendChild(remove); memoryList.appendChild(row);
    });
  }

  var memorySerial = 0;
  async function loadMemories() {
    var serial = ++memorySerial;
    memoryList.replaceChildren();
    var payload = await api("/api/chat/memories");
    if (serial === memorySerial && memoryDialog.open) renderMemories(payload.items || []);
  }

  var learningAccess = document.getElementById("learningAccess");
  var learningGrant = document.getElementById("learningGrant");
  var learningRevoke = document.getElementById("learningRevoke");
  var learningState = document.getElementById("learningState");
  var changingAccess = false, accessSerial = 0;

  async function learningPermission(method) {
    if (!learningAccess || changingAccess) return;
    var serial = ++accessSerial;
    var profileLoad = profile && profile.reset();
    changingAccess = true;
    learningGrant.disabled = learningRevoke.disabled = true;
    try {
      var result = await api("/api/chat/learning-access", method === "GET" ? {} : {
        method: method, headers: { "Content-Type": "application/json" }, body: "{}"
      });
      if (serial !== accessSerial) return;
      if (profile) profile.offer(result, profileLoad);
      learningAccess.hidden = !result.available && !result.enabled && !result.pending;
      learningGrant.hidden = result.enabled || !result.available;
      learningRevoke.hidden = !result.enabled && !result.pending;
      learningRevoke.textContent = result.enabled ? "撤销授权" : "重试同步撤销";
      learningState.textContent = (result.enabled ? "已授权。请单独用一行提问，例如「我的第 146 题进度如何？」或「我的到期队列有哪些题？」。引用或多行示例不会读取记录。" : "未授权。") +
        (result.pending ? " 旧会话已在本站停用，平台撤销正在重试。" : "");
      if (method === "DELETE") {
        // Notify other tabs without putting a subject, session ID or facts in storage.
        try { localStorage.setItem("forge-ai:access-change", String(Date.now())); } catch (_) { }
        await recheckAccess(true);
      }
    } catch (_) {
      if (serial !== accessSerial) return;
      learningAccess.hidden = false;
      learningState.textContent = "暂时无法核对授权状态，请重新打开此窗口。";
    } finally {
      if (serial === accessSerial) {
        changingAccess = false;
        learningGrant.disabled = learningRevoke.disabled = false;
      }
    }
  }
  if (learningAccess) {
    learningGrant.addEventListener("click", function () { return learningPermission("POST"); });
    learningRevoke.addEventListener("click", function () { return learningPermission("DELETE"); });
    memoryButton.addEventListener("click", function () { return learningPermission("GET"); });
  }

  // This search indexes only the titles already authorized for the current page.
  var sessionSearch = document.getElementById("sessionSearch");
  var noMatches = document.getElementById("noMatches");
  var railToggle = document.getElementById("railToggle");
  var jumpLatest = document.getElementById("jumpLatest");
  var examplePair = document.getElementById("pairExample");
  var hasChatControls = !!(sessionSearch && sessionSearch.type === "search" && jumpLatest);

  function filterSessions() {
    if (!hasChatControls) return;
    var term = sessionSearch.value.trim().toLowerCase();
    var found = false;
    list.querySelectorAll("[data-session]").forEach(function (node) {
      node.hidden = !node.querySelector(".session-title").textContent.toLowerCase().includes(term);
      found = found || !node.hidden;
    });
    noMatches.hidden = !term || found || !state.sessions.length;
  }

  function clearSearch() {
    if (!hasChatControls) return;
    sessionSearch.value = "";
    noMatches.hidden = true;
    list.querySelectorAll("[data-session]").forEach(function (node) { node.hidden = false; });
  }

  function updateJump() {
    if (!hasChatControls) return;
    jumpLatest.hidden = !messages.childElementCount ||
      messages.scrollHeight - messages.scrollTop - messages.clientHeight <= AUTO_FOLLOW_THRESHOLD;
  }

  // Load the site's bundled highlighter only for fenced code in a finished answer.
  var highlighter;
  function colorCode(bubble) {
    var snippets = bubble.querySelectorAll("pre code[data-language]");
    if (!snippets.length) return;
    if (!highlighter) {
      highlighter = new Promise(function (resolve) {
        var script = document.createElement("script");
        script.src = "../assets/vendor/highlight-11.11.1.min.js";
        script.onload = function () { resolve(window.hljs); };
        script.onerror = function () { resolve(null); };
        document.head.appendChild(script);
      });
    }
    highlighter.then(function (hljs) {
      if (!hljs || !messages.contains(bubble)) return;
      snippets.forEach(function (code) {
        var lang = code.dataset.language.toLowerCase();
        if (!/^[a-z0-9+#.-]{1,24}$/.test(lang) || !hljs.getLanguage(lang)) return;
        var raw = code.textContent;
        if (raw.length > 24000) return;
        try {
          var tokens = document.createElement("template");
          tokens.innerHTML = hljs.highlight(raw, { language: lang, ignoreIllegals: true }).value;
          if (tokens.content.textContent === raw) code.replaceChildren(tokens.content);
        } catch (_) { /* Preserve the original, escaped source on unsupported input. */ }
      });
    });
  }

  function enhanceReply(bubble) {
    if (!bubble.textContent.trim()) return;
    var host = bubble.parentElement;
    if (!host || host.querySelector(".copy-reply")) return;
    colorCode(bubble);
    var control = document.createElement("button");
    control.type = "button";
    control.className = "button copy-reply";
    control.title = "复制回答";
    control.setAttribute("aria-label", control.title);
    control.innerHTML = '<svg class="glyph" width="20" height="20" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2" /><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" /></svg><span role="status"></span>';
    host.appendChild(control);
    retrain?.addEntry(host);
  }

  function renderSessions() {
    if (!state.sessions.length) { clearSearch(); list.innerHTML = '<div class="empty">还没有历史对话</div>'; return; }
    list.innerHTML = state.sessions.map(function (item) {
      var updated = window.InterviewForgeTime ? InterviewForgeTime.formatDateTime(item.updated_at) : String(item.updated_at || "");
      return '<button class="session-item ' + (item.id === state.current ? "active" : "") + '" type="button" data-session="' + esc(item.id) + '" aria-current="' + (item.id === state.current ? "true" : "false") + '" title="' + esc(item.title) + '">' +
        '<svg class="glyph" width="20" height="20" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" /><path d="M13 8H7" /><path d="M17 12H7" /></svg><span class="session-title">' + esc(item.title) + '</span><span class="session-time">' + esc(updated) + '</span></button>';
    }).join("");
    filterSessions();
    list.querySelectorAll("[data-session]").forEach(function (node) {
      node.addEventListener("click", function () {
        var id = node.getAttribute("data-session");
        selectionIntent++;
        closeDrawer();
        if (id !== state.current || state.phase === "loadFailed") {
          selectSession(id).catch(function (err) { if (id === state.current) setError(err.message); });
        }
      });
    });
  }

  function formatMessageTime(value) {
    if (!value) return "";
    try {
      return window.InterviewForgeTime
        ? InterviewForgeTime.formatDateTime(value)
        : String(value);
    } catch (_) {
      return String(value);
    }
  }

  function stamp(time, value) {
    var clock = window.InterviewForgeTime;
    time.title = formatMessageTime(value);
    time.textContent = value && clock?.formatDate && clock.formatTime &&
      clock.formatDate(value) === clock.formatDate(new Date()) ? clock.formatTime(value) : time.title;
    time.hidden = !time.textContent;
  }

  function setMessageTime(node, value) {
    if (!node || !value) return;
    var time = node.querySelector(".message-time");
    if (!time) return;
    stamp(time, value);
    time.setAttribute("title", time.textContent);
  }

  function librarySourceUrl(raw) {
    if (typeof raw !== "string" || !/^\/(?:library|books)\//.test(raw)) return "";
    try {
      var path = decodeURIComponent(raw);
      if (!path.endsWith(".html") || /[%?#\\:\u0000-\u001f\u007f]/.test(path)) return "";
      if (path.split("/").slice(1).some(function (part) { return !part || part[0] === "."; })) return "";
      return raw;
    } catch (_) { return ""; }
  }

  function renderLibrarySources(content, sources) {
    if (!Array.isArray(sources) || !sources.length || content.querySelector(".library-sources")) return;
    var links = document.createElement("ol");
    sources.forEach(function (source) {
      var url = source && librarySourceUrl(source.url);
      if (!url || typeof source.title !== "string" || !source.title) return;
      var link = document.createElement("a");
      link.href = url;
      if (typeof source.body_match === "string" && source.body_match.length && source.body_match.length <= 120) {
        link.href += "#:~:text=" + encodeURIComponent(source.body_match).replace(/-/g, "%2D");
        link.title = "在章节正文中定位“" + source.body_match + "”";
      }
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = (source.module_title ? source.module_title + " · " : "") + source.title;
      var row = document.createElement("li");
      row.appendChild(link);
      if (source.body_match === "") {
        var note = document.createElement("span");
        note.textContent = "（章节入口）";
        row.appendChild(note);
      }
      links.appendChild(row);
    });
    if (!links.childElementCount) return;
    var group = document.createElement("details");
    group.className = "library-sources";
    group.open = links.childElementCount <= 3;
    var summary = document.createElement("summary");
    summary.textContent = "本轮检索资料（" + links.childElementCount + "）";
    group.appendChild(summary);
    group.appendChild(links);
    content.insertBefore(group, content.querySelector(".message-time"));
  }

  function renderContextDetails(content, turnId) {
    if (!turnId || !state.current || content.querySelector(".context-details")) return;
    var sessionId = state.current;
    var details = document.createElement("details");
    details.className = "context-details";
    var summary = document.createElement("summary");
    summary.textContent = "上下文使用情况";
    var body = document.createElement("div");
    var labels = { learning: "学情", memory: "长期记忆", memory_persistence: "记忆保存状态",
      recent_actions: "操作状态", current_page: "当前页面", legacy_context: "参考资料", study_mode: "学习模式", practice_snapshot: "练习代码与运行结果" };
    details.append(summary, body);
    content.appendChild(details);

    function line(text) {
      var item = document.createElement("p");
      item.textContent = text;
      body.appendChild(item);
    }
    var loading = false, loaded = false;
    details.addEventListener("toggle", async function () {
      if (!details.open || loading || loaded) return;
      loading = true;
      body.textContent = "正在读取…";
      try {
        var report = await api("/api/chat/sessions/" + encodeURIComponent(sessionId) +
          "/turns/" + encodeURIComponent(turnId) + "/context");
        body.textContent = "";
        var prep = report.preparation || {};
        if (typeof prep.history_message_count === "number")
          line("准备上下文时，从 " + prep.history_message_count + " 条历史消息中选出 " + (prep.history_selected_count || 0) +
            " 条相关消息" + (prep.summary_present ? "，含历史摘要。" : "。"));
        if (prep.history_archived_count) line("较早的 " + prep.history_archived_count + " 条消息可按需回查。");
        if (prep.context_blocks && prep.context_blocks.length)
          line("准备阶段纳入：" + prep.context_blocks.map(function (key) { return labels[key]; }).join("、"));
        if (prep.context_blocks_shortened && prep.context_blocks_shortened.length)
          line("使用精简版：" + prep.context_blocks_shortened.map(function (key) { return labels[key]; }).join("、"));
        if (prep.context_blocks_rejected && prep.context_blocks_rejected.length)
          line("预算不足，未载入：" + prep.context_blocks_rejected.map(function (key) { return labels[key]; }).join("、"));
        (report.rounds || []).forEach(function (round) {
          var facts = [];
          if (typeof round.admitted_prompt_tokens === "number")
            facts.push((round.admitted === false ? "超过预算的输入估算 " : "输入估算 ") + round.admitted_prompt_tokens + " token");
          if (typeof round.provider_input_tokens === "number") facts.push("供应商报告 " + round.provider_input_tokens + " token");
          if (round.masked_tool_result_count) {
            var saved = round.tool_result_tokens_saved ? "，共节省约 " + round.tool_result_tokens_saved + " token" : "";
            facts.push("压缩 " + round.masked_tool_result_count + " 个旧工具结果" + saved);
          }
          if (round.budget_rejected_tool_result_count) facts.push(round.budget_rejected_tool_result_count + " 个工具结果超出预算");
          if (round.omitted_exchange_count) facts.push("省略 " + round.omitted_exchange_count + " 组历史");
          if (facts.length) line("第 " + round.round + " 次请求：" + facts.join("，"));
        });
        if (!body.childElementCount) line("这次回答没有详细的上下文指标。");
        loaded = true;
      } catch (err) {
        body.textContent = err.status === 404 ? "这次回答没有可用的上下文记录。" : "暂时未能读取，收起后展开可重试。";
        loaded = err.status === 404;
      } finally {
        loading = false;
      }
    });
  }

  function renderHistorySources(content, sources) {
    if (!Array.isArray(sources) || !sources.length || !state.current || content.querySelector(".history-source")) return;
    var session = state.current;
    sources.forEach(function (source) {
      if (!source || !Number.isSafeInteger(source.message_id) || !Number.isSafeInteger(source.offset) ||
          !Number.isInteger(source.length) || !/^[0-9a-f]{64}$/.test(source.sha256)) return;
      var details = document.createElement("details");
      details.className = "history-source";
      var summary = document.createElement("summary");
      summary.textContent = "核对原话 · 消息 #" + source.message_id;
      var quote = document.createElement("blockquote");
      details.append(summary, quote);
      content.insertBefore(details, content.querySelector(".message-time"));
      var loading = false, loaded = false;
      details.addEventListener("toggle", async function () {
        if (!details.open || loading || loaded) return;
        loading = true;
        quote.textContent = "正在读取原文…";
        try {
          var result = await api(sessionPath(session) + "/messages/" + source.message_id + "/excerpt?offset=" +
            source.offset + "&length=" + source.length + "&sha256=" + source.sha256);
          quote.textContent = result.excerpt;
          loaded = true;
        } catch (err) {
          loaded = err.status === 404;
          quote.textContent = loaded ? "这段原文已无法核对。" : "暂时无法读取，收起后展开可重试。";
        } finally { loading = false; }
      });
    });
  }

  function renderMessage(item, target) {
    var node = document.createElement("div");
    node.className = "message " + (item.role === "user" ? "user" : "assistant");
    var content = document.createElement("div");
    content.className = "message-content";
    var bubble = document.createElement("div");
    bubble.className = "bubble";
    if (item.role === "assistant") renderAnswer(bubble, item.content);
    else bubble.innerHTML = esc(item.content);
    var time = document.createElement("div");
    time.className = "message-time";
    stamp(time, item.created_at);
    content.appendChild(bubble);
    content.appendChild(time);
    if (item.role === "assistant" && item.metadata) {
      node._teachingAnchor = item.metadata.stream_message_id;
      if (item.session_id === state.current && typeof item.content === "string" && item.content.trim() &&
          ["agenthub","site_animation"].includes(item.metadata.usage?.backend)) {
        node._sitePlayer = item.metadata.usage.backend === "site_animation";
        node._teachingView = replyView(item.metadata);
      }
      renderLibrarySources(content, item.metadata.library_sources);
      renderHistorySources(content, item.metadata.history_sources);
      renderContextDetails(content, item.metadata.stream_message_id);
    }
    node.appendChild(content);
    if (item.role === "assistant") {
      if (item.session_id === state.current) window.ForgeCoachBasis?.render(node, item.metadata);
      if (item.session_id === state.current) materials?.cite(node,item.metadata.stream_message_id);
      enhanceReply(bubble);
    }
    if (study && item.role === "user" && item.session_id === state.current)
      study.showLevel(node, item.metadata?.teaching_step);
    (target || messages).appendChild(node);
    return node;
  }

  function renderAssistantTurn() {
    var node = renderMessage({ role: "assistant", content: "" });
    var content = node.querySelector(".message-content");
    var toolStatus = document.createElement("div");
    toolStatus.className = "tool-status";
    toolStatus.setAttribute("aria-live", "polite");
    content.appendChild(toolStatus);
    node._toolRows = Object.create(null);
    node._toolStatus = toolStatus;
    actionHost(node);
    return node;
  }

  // Only the user's own draft is visible here. Never put preview rows into
  // receipts, history, storage, or the assistant's context.
  function previewMessage(text) {
    input.value = "";
    if (intentLabel) intentLabel.textContent = "";
    var node = renderMessage({role: "user", content: text});
    var label = node.querySelector(".message-time");
    label.hidden = false;
    label.textContent = "发送中";
    node.dataset.delivery = "sending";
    // An explicit send returns to the conversation tail. Subsequent replies
    // respect scrolling and keyboard focus inside an interactive example.
    state.autoFollow = true;
    messages.scrollTop = messages.scrollHeight;
    return node;
  }

  function delivery(node, phase, text) {
    if (!node) return;
    node.dataset.delivery = phase;
    var label = node.querySelector(".message-time");
    label.hidden = false;
    label.textContent = text;
  }

  function restoreUnsent(node, text) {
    if (node) node.remove();
    input.value = text;
    setPhase("ready");
    if (intentLabel) intentLabel.textContent = intentNames[state.studyMode] || "";
  }

  function ensureAssistantNode() {
    if (!state.assistantNode) state.assistantNode = renderAssistantTurn();
    return state.assistantNode;
  }

  function updateToolStatus(name, payload) {
    if (!state.assistantNode || !state.assistantNode._toolStatus) return;
    var callKey = String(payload.call_id || name || "tool");
    var row = state.assistantNode._toolRows[callKey];
    if (!row) {
      row = document.createElement("div");
      row.className = "tool-status-item";
      state.assistantNode._toolRows[callKey] = row;
      state.assistantNode._toolStatus.appendChild(row);
    }
    var toolName = String(payload.name || "");
    var label = payload.display_name || row.dataset.label || toolLabels[toolName] || "工具";
    if (name === "tool.start") row.dataset.label = label;
    if (name === "tool.start") {
      row.className = "tool-status-item pending";
      row.textContent = "○ 正在查询" + label + "…";
    } else if (name === "tool.done") {
      row.className = "tool-status-item done";
      row.textContent = "✓ " + (payload.display || "已获取" + label);
    } else {
      row.className = "tool-status-item error";
      row.textContent = "× " + String(payload.message || "工具暂时不可用");
    }
  }

  function sessionPath(id) { return "/api/chat/sessions/" + encodeURIComponent(id); }

  function storageKey(sessionId) {
    var prefix = "forge-ai:" + encodeURIComponent(state.account);
    return sessionId ? prefix + ":pending:" + encodeURIComponent(sessionId) : prefix + ":selected";
  }

  function readPending(id) {
    if (state.pendingBySession[id]) return state.pendingBySession[id];
    try {
      var turn = JSON.parse(sessionStorage.getItem(storageKey(id)));
      if (turn && turn.sessionId === id && typeof turn.key === "string" && /^[A-Za-z0-9._:-]{1,128}$/.test(turn.key)) {
        // Old clients stored a complete request. Discard it on first read.
        var marker = { sessionId: id, key: turn.key, cancelRequested: !!turn.cancelRequested,
          mode: modes.indexOf(turn.mode) < 0 ? "auto" : turn.mode };
        if (turn.editor === true) marker.editor = true;
        if (turn.practice === true) marker.practice = true;
        if (turn.selection === true) marker.selection = true;
        if (turn.question === true) marker.question = true;
        if (turn.project === true) marker.project = true;
        state.pendingBySession[id] = marker;
        sessionStorage.setItem(storageKey(id), JSON.stringify(marker));
        return marker;
      }
    } catch (_) { /* Tab storage may be unavailable. */ }
    return null;
  }

  function rememberTurn(turn) {
    state.pendingBySession[turn.sessionId] = turn;
    state.pending = turn;
    // Frozen retry bytes stay in this page's memory. Reloads need only a receipt key.
    var marker = { sessionId: turn.sessionId, key: turn.key, cancelRequested: !!turn.cancelRequested,
      mode: turn.body ? JSON.parse(turn.body).study_mode || "auto" : turn.mode };
    if (turn.editor) marker.editor = true;
    if (turn.practice) marker.practice = true;
    if (turn.selection) marker.selection = true;
    if (turn.question) marker.question = true;
    if (turn.project) marker.project = true;
    try { sessionStorage.setItem(storageKey(turn.sessionId), JSON.stringify(marker)); } catch (_) { }
  }

  function forgetTurn(turn) {
    if (state.pending !== turn) return;
    state.pending = null;
    delete state.pendingBySession[turn.sessionId];
    try { sessionStorage.removeItem(storageKey(turn.sessionId)); } catch (_) { }
  }

  function isSelected(id, serial) { return state.current === id && state.sessionLoadSerial === serial; }

  async function reloadCurrentSession() {
    var id = state.current, serial = state.sessionLoadSerial;
    if (!id || state.controller) return;
    var revision = ++state.historyRevision;
    function current() { return isSelected(id, serial) && !state.controller && revision === state.historyRevision; }
    var path = sessionPath(id);
    var query = "&receipts=1";
    var results = await Promise.all([api(path + "/messages"), api(path + "/actions?status=pending" + query)]);
    if (!current()) return;
    var payload = results[0];
    if (payload.session?.id !== id || !Array.isArray(payload.items) ||
        payload.items.some(row => row.session_id && row.session_id !== id)) throw new Error("会话已变更，请重新连接。");
    // Cookie changes need not produce a storage or focus notification.
    await checkCurrentAccount(true);
    if (!current()) return;
    state.projectNarration = payload.session.project_narration === true;
    planner?.sync(state.phase === "ready", payload.session.intent_planning === true);
    title.textContent = payload.session.title;
    var selected = state.sessions.find(function (item) { return item.id === id; });
    if (selected) { selected.title = payload.session.title; renderSessions(); }
    var fragment = document.createDocumentFragment();
    (payload.items || []).forEach(function (item) { renderMessage(item, fragment); });
    if (payload.session.local_history) {
      var note = document.createElement("p");
      note.className = "status";
      note.textContent = "旧对话仅在本站保留。新教练从接管后的提问开始记忆，追问旧内容时请补充必要信息。";
      fragment.appendChild(note);
    }
    if (state.assistantNode) cancelStreamRender(state.assistantNode.querySelector(".bubble"));
    state.assistantNode = null;
    var teachingFocus = teaching && teaching.focused();
    messages.replaceChildren(fragment);
    if (study) {
      study.enable(id, results[1].proposals === true && payload.session.id === id);
      study.observe(currentPageContext());
    }
    if (commands) commands.hidden = !results[1].proposals;
    renderPendingActions((results[1].receipts || []).slice().reverse());
    renderPendingActions((results[1].items || []).map(function (item) {
      return Object.assign({}, item, { proposal: results[1].proposals });
    }));
    if (teaching) teaching.enter(state.account, id, teachingFocus);
    scheduleScrollBottom();
  }

  async function selectSession(id) {
    if (id === state.current && state.phase !== "loadFailed") return;
    planner?.sync(false, false);
    materials?.close();
    if (profile) profile.reset();
    if (study) study.reset();
    if (teaching) teaching.leave(false);
    if (state.current) {
      state.drafts[state.current] = {
        text: state.pending || projectNarration(input.value) ? "" : input.value,
        retrain: !state.pending && !!state.retrainDraft,
        mode: state.studyMode,
        attachPractice: attachment.checked
      };
    }
    state.projectNarration = false;
    var draft = state.drafts[id];
    var serial = ++state.sessionLoadSerial;
    window.clearTimeout(state.recoveryTimer);
    if (state.controller) state.controller.abort();
    state.controller = null;
    if (state.assistantNode) cancelStreamRender(state.assistantNode.querySelector(".bubble"));
    state.assistantNode = null;
    state.current = id;
    if (commands) { commands.hidden = true; commands.open = false; }
    attachment.checked = draft ? draft.attachPractice : false;
    state.pending = readPending(id);
    if (state.pending) restoreTurnOptions(state.pending.body ? JSON.parse(state.pending.body) : { study_mode: state.pending.mode });
    else selectMode(draft ? draft.mode : "auto");
    state.autoFollow = true;
    input.value = draft && !state.pending ? draft.text : "";
    state.retrainDraft = !!(input.value && draft?.retrain);
    messages.replaceChildren();
    setError("");
    setPhase("loading");
    if (!state.pending) renderChatPlaceholder("正在加载对话…", true);
    renderSessions();
    try { sessionStorage.setItem(storageKey(), id); } catch (_) { }
    try { localStorage.setItem(storageKey(), id); } catch (_) { }
    if (state.pending?.accessDenied) {
      setPhase("check");
      setError("原请求暂不可访问，请检查权限后再核对。");
    } else if (state.pending) {
      await recoverTurn(state.pending, serial);
    } else {
      try {
        await reloadCurrentSession();
        if (isSelected(id, serial)) setPhase("ready");
      } catch (err) {
        if (isSelected(id, serial)) {
          setPhase("loadFailed");
          renderChatPlaceholder("读取对话失败，请重新连接。", false);
        }
        throw err;
      }
    }
  }

  async function refreshSessionList() {
    var serial = ++sessionListSerial;
    var owner = state.account;
    var payload = await api("/api/chat/sessions");
    if (state.account !== owner) return false;
    // A newer in-flight request may fail. Only a newer applied list or an
    // explicit invalidation can supersede evidence of a removed session.
    if (serial < sessionListApplied) return false;
    sessionListApplied = serial;
    // A create acknowledgement only proves the new session exists. It must
    // never invalidate a concurrent denial for a previously visible session.
    var justCreated = state.sessions.filter(function (item) { return item._createdAfter >= serial; });
    state.sessions = payload.items || [];
    justCreated.reverse().forEach(function (item) {
      var listed = state.sessions.find(function (entry) { return entry.id === item.id; });
      if (listed) listed._createdAfter = item._createdAfter;
      else state.sessions.unshift(item);
    });
    var visible = new Set(state.sessions.map(function (item) { return item.id; }));
    if (teaching) teaching.prune(state.account, visible);
    Object.keys(state.drafts).concat(Object.keys(state.pendingBySession)).forEach(function (id) {
      if (!visible.has(id)) {
        delete state.drafts[id];
        delete state.pendingBySession[id];
        try { sessionStorage.removeItem(storageKey(id)); } catch (_) { }
      }
    });
    renderSessions();
    var current = state.sessions.find(function (item) { return item.id === state.current; });
    if (current) title.textContent = current.title;
    else if (state.current) {
      // The refresh after message.done is also an access check. A concurrent
      // withdrawal may have already been superseded by this response.
      clearTranscript();
      if (state.sessions.length) await selectSession(state.sessions[0].id);
      else { setPhase("ready"); setError("会话已停用。请新建会话。"); }
    }
    return true;
  }

  var withdrawalSerial = 0;
  async function recheckAccess(withdrawal) {
    if (!state.account) return;
    var original = state.current, owner = state.account;
    if (withdrawal) {
      ++withdrawalSerial;
      ++selectionIntent;
      sessionListApplied = ++sessionListSerial;
      clearTranscript();
      state.sessions = [];
      renderSessions();
    }
    var epoch = withdrawalSerial;
    if (withdrawal && profile) profile.reset();
    if (!withdrawal && learningAccess && !changingAccess) {
      learningState.textContent = "";
      if (memoryDialog.open) await learningPermission("GET");
      else if (profile) await profile.revalidate();
    }
    try {
      await checkCurrentAccount(true);
      if (epoch !== withdrawalSerial || owner !== state.account) return;
      var id = state.current;
      if (!withdrawal && !id) return;
      await refreshSessionList();
      if (withdrawal && epoch === withdrawalSerial && owner === state.account && !state.current) {
        var restore = state.sessions.find(item => item.id === original) || state.sessions[0];
        if (restore) await selectSession(restore.id);
        else { setPhase("ready"); setError("会话已停用。请新建会话。"); }
      }
    } catch (_) {
      if (epoch !== withdrawalSerial || owner !== state.account) return;
      if (withdrawal) {
        sessionListApplied = ++sessionListSerial;
        if (teaching) teaching.prune(state.account, new Set());
        clearTranscript();
        state.sessions = [];
        state.drafts = Object.create(null);
        state.pendingBySession = Object.create(null);
        renderSessions();
        setPhase("connectionFailed");
      }
      setError("暂时无法核对访问权限，请重新连接。");
    }
  }

  async function invalidateAccess() {
    planner?.close();
    materials?.close();
    retrain?.close();
    voice?.close();
    if (teaching) teaching.clearPrivate();
    accessSerial++;
    changingAccess = false;
    if (profile) profile.reset();
    if (learningAccess) {
      learningState.textContent = "";
      learningAccess.hidden = learningRevoke.hidden = learningGrant.hidden = true;
    }
    await recheckAccess(true);
    if (memoryDialog.open && state.account) await learningPermission("GET");
  }
  window.addEventListener("storage", function (event) {
    // auth-widget clears its snapshot before a logout finishes. A fresh /me
    // at that instant can still accept the old cookie. Immediately discard
    // the old transcript and attachments. Storage can never grant access.
    if (state.account && (event.key === "forge.auth.snapshot.v1" || event.key === null)) {
      let same = false;
      try { same = JSON.parse(event.newValue)?.user?.username === state.account; } catch (_) {}
      if (!same) {
        authPromise = Promise.resolve(false);
        showAuthGate();
      }
      return;
    }
    if (event.key === "forge-ai:access-change") return invalidateAccess();
  });
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) return invalidateAccess();
  });
  window.addEventListener("focus", function () { return recheckAccess(false); });
  if (document.addEventListener) document.addEventListener("visibilitychange", function () {
    if (!document.hidden) return recheckAccess(false);
  });

  async function loadSessions() {
    var owner = state.account;
    await refreshSessionList();
    if (state.account !== owner) return;
    if (!state.sessions.length) return newSession({ automatic: true });
    var saved = null;
    try { saved = sessionStorage.getItem(storageKey()); } catch (_) { }
    try { saved = saved || localStorage.getItem(storageKey()) || localStorage.getItem("forge-ai-session"); } catch (_) { }
    await selectSession(state.sessions.some(function (item) { return item.id === saved; }) ? saved : state.sessions[0].id);
    if (state.account === owner) syncNewSessionButton();
  }

  function currentPageContext() {
    if (state.pageContext) return state.pageContext;
    try {
      var context = window.InterviewForgeAI && window.InterviewForgeAI.getPageContext
        ? window.InterviewForgeAI.getPageContext() : null;
      if (context && context.selected_text &&
          ((teaching && teaching.containsSelection()) || (study && study.containsSelection()) ||
           (profile && profile.containsSelection()))) {
        context = Object.assign({}, context);
        delete context.selected_text;
      }
      return context;
    } catch (_) { return null; }
  }

  function dropPageWaiters() {
    Object.values(state.pageContextWaiters).forEach(function (resolve) { resolve(null); });
  }
  function requestFreshPageContext() {
    if (!embedded || !window.parent || window.parent === window) return Promise.resolve(currentPageContext());
    dropPageWaiters();
    var requestId = "page-context-" + Date.now() + "-" + (++state.contextRequestSerial);
    return new Promise(function (resolve) {
      var settled = false;
      var timer = window.setTimeout(function () {
        if (settled) return;
        settled = true;
        delete state.pageContextWaiters[requestId];
        // A cached selection may belong to the previous chapter or tab.
        resolve(null);
      }, 250);
      state.pageContextWaiters[requestId] = function (context) {
        if (settled) return;
        settled = true;
        window.clearTimeout(timer);
        delete state.pageContextWaiters[requestId];
        resolve(context || null);
      };
      window.parent.postMessage({
        type: "interviewforge:request-page-context",
        request_id: requestId
      }, window.location.origin);
    });
  }

  // Capture the latest editor and runner values when the learner sends an attached turn.
  function practiceDocument() {
    try {
      var parent = window.parent;
      if (embedded && parent.location.origin === window.location.origin &&
          parent.location.pathname === "/books/ai-exam/acm-playground.html") return parent.document;
    } catch (_) {}
    return null;
  }

  function practiceSnapshot(page) {
    function clip(value, limit) {
      var text = String(value || "");
      if (text.length <= limit) return text;
      var edge = Math.floor((limit - 10) / 2);
      return text.slice(0, edge).replace(/[\uD800-\uDBFF]$/, "") + "\n…已截断…\n" +
        text.slice(-edge).replace(/^[\uDC00-\uDFFF]/, "");
    }
    function field(id) {
      var el = page.getElementById(id);
      return el && (el.value == null ? el.textContent : el.value) || "";
    }
    var mirror = page.querySelector(".CodeMirror");
    var code = mirror && mirror.CodeMirror ? mirror.CodeMirror.getValue() : field("code-editor");
    if (!String(code || "").trim() && !field("run-status")) return "";
    var parts = ["当前练习 " + clip(field("problem-context"), 400), "语言 " + clip(field("language-select"), 60),
      "编辑器代码\n" + clip(code, 4200)];
    [["stdin-area", "当前输入"], ["expected-area", "期望输出"], ["run-status", "页面运行状态"],
      ["diff-result", "比较结果"], ["suite-summary", "用例汇总"]].forEach(function (entry) {
      var value = field(entry[0]);
      if (value) parts.push(entry[1] + "\n" + clip(value, 400));
    });
    if (field("run-status")) parts.push("输出区\n" + clip(field("stdout-area"), 600));
    return clip(parts.join("\n\n"), 8000);
  }

  var modes = ["auto", "hint", "review", "code"];
  function replyView(payload) {
    return Object.hasOwn(payload, "interactive_view")
      ? (Object.hasOwn(payload, "teaching_view") ? null : payload.interactive_view)
      : payload.teaching_view;
  }
  // Only classify this draft. No client inference can authorize personal facts,
  // submit source, run code or approve an action.
  function messageTooLong(text) {
    // Native maxlength truncates a paste before we can warn, and counts UTF-16
    // units. The server counts Unicode code points. Keep the draft editable.
    return text.length > 12000 && (text.length > 24000 || Array.from(text).length > 12000);
  }
  function routeDraft(raw) {
    const text = raw.normalize("NFKC").trim();
    if (state.pending) return {mode:state.studyMode};
    if (questions?.peek()) return {mode:"auto"};
    if (attachment.checked || study?.attached()) return {mode:"code"};
    if (text === "本题提示") return {mode:"hint"};
    if (study?.hasLevel()) return {mode:"hint"};
    if (!text || /[\r\n\x60“”「」]|^(?:>|#\s)|(?:别|不要|不用|无需|不必|拒绝|不需要|不想).{0,10}(?:提示|复盘|检查|代码|编辑器|走查|演示)/.test(text))
      return {mode:"auto"};
    if (/^(?:请|帮我|请帮我|我想|我想要)?(?:(?:打开|进入|使用|调出|启动)?(?:代码编辑器|代码面板|代码走查|代码实验室|编写与验证代码|粘贴代码|附上代码)|(?:检查|看看|分析|走查|调试|审查)(?:一下)?(?:我的|这段|我的这段)?代码)(?:吧|好吗|可以吗)?[。!?]?$/.test(text))
      return {mode:"code",local:"editor"};
    if (/^(?:请|帮我|请帮我|我想)?(?:打开|进入|使用|看看)?(?:算法演示|本地演示|试自己的例子)[。!！]?$/.test(text))
      return {mode:"auto",local:"examples"};
    // An explicit request for a hint stays limited even if it also asks
    // for a diagram. Only the user's demo level opts into a teaching view.
    const hintRequest = /(?:给|来|提供|需要|想要|只要|求)(?:我|这道题|本题|这题|第\s*\d+\s*题|解题|\s|[再下一个点条些小的份]){0,12}提示(?=$|[吧吗呢呀啊了就,。!?、;: ]|即可|就好|就行)/.test(text) ||
      /(?:^|[,。!?;: ])(?:能否|可以|能不能)?(?:请|再)?提示(?:我|一下|下|第\s*\d+\s*题|这道题|$|[吧吗呢呀啊,。!?;: ])/.test(text);
    if (hintRequest || /(?:给.{0,5}线索|引导我|只(?:给|讲).{0,4}思路|不要直接给.{0,3}答案|别直接告诉我|给我.{0,4}方向)/.test(text))
      return {mode:"hint"};
    // Labels inside a visual or a discussion of a technique aren't commands.
    if (/动画|动图|图解|可视化|表格|柱状?图|条形图|步骤序列|流程图|交互图|(?:演示|播放|画出|绘制|画一|用图|用表)|(?:table|bar chart|sequence|animat(?:e|ion))\b/i.test(text))
      return {mode:"auto"};
    const command = text.replace(/^(?:(?:麻烦你?|请你?|能否|能不能|可以|帮我|给我|我想(?:要|让你)?|带我|我们|一起|再|先|来|做|进行|一次|一下|个)\s*)+/, "");
    const target = /(?:我的|这段|以下|附件|这道题|本题|这题|第\s*\d+\s*题)/.test(text);
    const explain = /^(?:解释|介绍|说说|讲讲|谈谈|比较|对比|为什么|如何|怎么|什么是)|(?:是什么|什么意思|含义|定义|区别|差异|异同|相比|流程|原则|优缺点|作用|有什么|是否|必要性)/.test(command);
    if (explain && !target) return {mode:"auto"};
    // A named activity on its own is a shortcut. Inside a longer
    // question, look for an action or a concrete object to work on.
    if (/^(?:检查|分析|走查|调试|看看|看下|审查|评审|修改|贴出|附上).{0,12}(?:代码|程序|实现)|^(?:debug|review)\s+(?:my\s+)?code\b/i.test(command) ||
        /代码(?:报错|哪里|为什么)/.test(text) ||
        /^代码(?:走查|检查|审查|诊断|调试|编辑器)(?:一下)?[。!?]?$/.test(command) ||
        (target && /代码(?:走查|检查|审查|诊断|调试)/.test(command)))
      return {mode:"code"};
    if (study?.canOpen() && (/^(?:复盘|回顾.{0,6}错题|(?:分析|总结|梳理).{0,6}(?:错因|做错))/.test(command) ||
        (target && /复盘/.test(text)) || /^(?:(?:项目|错题)复盘|错题分析|错题总结)[。!?]?$/.test(command)))
      return {mode:"review"};
    return {mode:"auto"};
  }
  const intentNames = {hint:"本轮提示", review:"本轮复盘", code:"代码走查"};
  const formLabels = {interview:"准备面试 · 确认后开麦", resume:"打开简历 · 自选资料", library:"打开资料空间"};
  function formEntry(text) {
    return window.ForgeCoachBasis?.entry?.(text);
  }
  function projectNarration(text) {
    return state.projectNarration && window.ForgeProjects?.narration?.(text);
  }
  function narrationBlocked() {
    return state.pending || questions?.peek() || questions?.waiting() || attachment.checked ||
      study?.attached() || study?.hasLevel() || state.retrainDraft;
  }
  function suggestNarration() {
    if (!state.projectNarration || narrationBlocked() || messageTooLong(input.value)) return null;
    const text = input.value.trim();
    if (!/^(?:我们|团队|小组|我的项目|我在|我负责|我参与|我只|本项目).{4}/u.test(text) ||
        /[?？]|怎么|为什么|如何|是否|不想|不要|取消|禁止|读仓库|请帮我/.test(text) ||
        projectNarration(text) || projectRequest(text) || formEntry(text)) return null;
    const target = materials?.narrativeTarget?.();
    return target && {text,add:target.add};
  }
  projectDraft?.addEventListener("click", function () {
    const story = suggestNarration();
    if (story && String(story.add) === projectDraft.dataset.add) reviewNarration(input.value,story);
    else projectDraft.hidden = true;
  });
  input.addEventListener("input", function () {
    if (projectDraft) {
      const option = suggestNarration();
      projectDraft.hidden = !option;
      if (option) {
        projectDraft.dataset.add = String(option.add);
        projectDraft.textContent = option.add ? "用这段补充上轮" : "用这段练面试";
      }
    }
    if (state.phase !== "ready" || state.pending) return;
    if (messageTooLong(input.value)) {
      if (intentLabel) intentLabel.textContent = "超过 12000 个字符，请分段发送";
      return;
    }
    const story = projectNarration(input.value);
    if (story) {
      if (intentLabel) intentLabel.textContent = story.add ? "先核对补充，不直接发送" : "先核对项目，不读取资料";
      return;
    }
    const entry = formEntry(input.value);
    if (entry && !questions?.peek() && !attachment.checked && !study?.attached() && !study?.hasLevel()) {
      if (state.studyMode !== "auto") selectMode("auto");
      if (intentLabel) intentLabel.textContent = formLabels[entry.kind];
      return;
    }
    const route = routeDraft(input.value);
    if (route.mode !== state.studyMode) selectMode(route.mode);
    if (intentLabel) intentLabel.textContent = route.local ? "本地打开，不扣额度" : intentNames[route.mode] || "";
  });
  function restoreTurnOptions(body) {
    selectMode(body.study_mode || "auto");
    if (state.studyMode === "code") attachment.checked = Boolean(body.practice_snapshot && !body.practice_source);
  }
  var welcomeTitle = document.getElementById("welcomeTitle");
  var welcomeDetail = document.getElementById("welcomeDetail");
  var modeCopy = {
    auto: {title: welcomeTitle.textContent, detail: welcomeDetail.textContent, placeholder: input.placeholder},
    hint: {title: "卡在哪一步？", detail: "一次看一个线索，想好后再继续。", placeholder: "Hot 100 新会话可输入「本题提示」，或说说已想到哪一步…"},
    review: {title: "哪道题值得再做一次？", detail: "说说哪一步卡住了，可以写出预期和实际结果。", placeholder: "写下题号，或问问最近的练习…"},
    code: {title: "一起看看这段代码", detail: "AI 只作静态走查。请附上本轮代码，说明期望和实际现象。", placeholder: "描述运行时遇到的现象…"}
  };
  function selectMode(mode) {
    if (modes.indexOf(mode) < 0) mode = "auto";
    var copy = modeCopy[mode];
    state.studyMode = mode;
    if (mode !== "code") attachment.checked = false;
    welcomeTitle.textContent = copy.title;
    welcomeDetail.textContent = copy.detail;
    input.placeholder = copy.placeholder;
    document.getElementById("practiceOption").hidden = !(mode === "code" && practiceDocument());
    if (study) study.modeChanged();
    if (intentLabel) intentLabel.textContent = intentNames[mode] || "";
  }

  var commands = document.getElementById("coachCommands");
  var interviewOpen = document.getElementById("interviewOpen");
  interviewOpen?.addEventListener("click", function () {
    if (!state.pending && state.phase === "ready" && voice?.offer?.()) setError("");
  });
  var materials = window.ForgeMaterials?.mount({
    api:api, error:setError, train:function () { retrain?.projectEvidence(); },
    narrationEnabled:() => state.projectNarration,
    context:function () { return state.account && state.current ? JSON.stringify([state.account,state.current]) : ""; },
    ready:function () { return !!state.account && !!state.current && state.phase === "ready" && !state.pending; },
    empty:function () {
      return !input.disabled && !input.value.trim() && !questions?.peek() && !questions?.waiting() &&
        !attachment.checked && !study?.attached() && !study?.hasLevel();
    },
    send:function (message, project, onStart) {
      var key = Array.from(window.crypto.getRandomValues(new Uint8Array(16)), function (v) {
        return v.toString(16).padStart(2,"0");
      }).join("");
      selectMode("auto");
      setError("");
      resetStreamDiagnostics();
      var preview = previewMessage(message);
      measureStream("echoFrame", preview.querySelector(".bubble"));
      streamTurn({sessionId:state.current, key:key, project:true, mode:"auto", cancelRequested:false},
        {message:message, client_request_id:key, project:project}, preview, onStart);
    }
  });
  var retrain = window.ForgeRetrain?.mount({
    api:api, check:function () { return checkCurrentAccount(true); },
    ready:function () { return !!state.account && !!state.current && state.phase === "ready" && !state.pending; },
    draft:function (text) {
      if (input.disabled || state.pending || input.value.trim() || questions?.peek() || questions?.waiting() ||
          attachment.checked || study?.attached() || study?.hasLevel()) return false;
      selectMode("auto");
      setError("");
      state.retrainDraft = true;
      input.value = text;
      input.dispatchEvent(new Event("input", { bubbles:true }));
      return true;
    }
  });
  var planner = window.ForgeIntent?.mount({
    api:api, input:input, error:setError,
    check:() => checkCurrentAccount(true),
    scope:() => JSON.stringify([state.account,state.current,state.sessionLoadSerial]),
    path:() => sessionPath(state.current) + "/intent",
    ready:() => !!state.account && !!state.current && state.phase === "ready" && !state.pending && !input.disabled,
    attached:() => !!(narrationBlocked() || projectNarration(input.value) || suggestNarration()),
    // Streaming placeholders have a bubble too. Only a finalized answer has
    // the same reanswer entry the user could open from the message itself.
    hasHistory:() => !!messages.querySelector(".message.assistant .try-again:not([hidden])"),
    setDraft(text) {
      input.value = text;
      input.dispatchEvent(new Event("input", {bubbles:true}));
    },
    open(plan) {
      switch (plan.kind) {
        case "interview": return voice?.preview?.({role:plan.role,style:plan.style});
        case "voice": return voice?.preview?.();
        case "materials": return materials?.preview?.(plan.source === "github" ? "repo" : plan.source);
        case "practice": case "review": return retrain?.preview?.(plan.kind === "review");
        default: return false;
      }
    }
  });
  var chatApps = window.ForgeChatApps?.mount({
    unavailable:setError,
    ready:() => !!state.account && !!state.current && state.phase === "ready" && !state.pending,
    openDeepLink(destination) {
      if (!["library", "pdf"].includes(destination)) return Promise.resolve(false);
      return materials?.preview ? materials.preview(destination) : Promise.resolve(false);
    },
    browse(destination) {
      // Retained selections must go through the existing review and scope checks.
      if (!materials?.browse(destination)) document.getElementById("materialsOpen").click();
    }
  });
  input.addEventListener("input", function () {
    if (!input.value.trim()) state.retrainDraft = false;
  });
  ["coachPin", "coachMark", "coachGoal", "coachSync", "coachFull"].forEach(function (id) {
    var example = document.getElementById(id);
    if (!commands || !example) return;
    example.addEventListener("click", function () {
      if (commands.hidden || input.disabled || state.pending) return;
      if (questions?.peek() || questions?.waiting()) { setError("请先移除本次追问引用，再选择学习操作。"); return; }
      if (input.value.trim()) { setError("请先处理输入框中的草稿，再选择学习操作。"); return; }
      setError("");
      selectMode("auto");
      input.value = example.textContent;
      commands.open = false;
      input.focus();
    });
  });

  var drawer = document.getElementById("sessionDrawer");
  var panel = document.getElementById("sessionPanel");
  function closeDrawer() { if (drawer.open) drawer.close(); }
  document.getElementById("historyToggle").addEventListener("click", function () {
    drawer.appendChild(panel);
    drawer.showModal();
  });
  drawer.addEventListener("close", function () { drawer.parentNode.insertBefore(panel, drawer); });
  document.getElementById("drawerClose").addEventListener("click", closeDrawer);
  drawer.addEventListener("click", function (event) {
    if (event.target === drawer) closeDrawer();
  });
  if (window.matchMedia) window.matchMedia("(max-width: 760px)").addEventListener("change", closeDrawer);

  async function newSession(options) {
    var automatic = !!(options && options.automatic);
    if (sessionCreate || !state.account) return null;
    if (!automatic && !sessionCreateAllowed()) return null;
    var owner = state.account;
    var intent = selectionIntent;
    var controller = new AbortController();
    var run = { controller: controller };
    sessionCreate = run;
    syncNewSessionButton();
    if (automatic) renderChatPlaceholder("正在新建对话…", true);
    setError("");
    try {
      var item = await api("/api/chat/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
        signal: controller.signal
      });
      if (sessionCreate !== run || controller.signal.aborted || state.account !== owner) return null;
      if (!item || typeof item.id !== "string" || !item.id) throw new Error("创建会话失败，请稍后重试。");
      // A list requested before this acknowledgement can omit the new conversation.
      item._createdAfter = sessionListSerial;
      if (!state.sessions.some(function (session) { return session.id === item.id; })) state.sessions.unshift(item);
      if (intent !== selectionIntent) {
        renderSessions();
        return item;
      }
      closeDrawer();
      await selectSession(item.id);
      if (sessionCreate === run && state.account === owner && state.current === item.id &&
          intent === selectionIntent && !controller.signal.aborted) input.focus();
      return item;
    } catch (err) {
      if (controller.signal.aborted || state.account !== owner || intent !== selectionIntent ||
          err.name === "AbortError" || err.code === "AUTH_REQUIRED") return null;
      throw err;
    } finally {
      if (sessionCreate === run) {
        sessionCreate = null;
        syncNewSessionButton();
      }
    }
  }

  function requestNewSession() {
    if (!sessionCreateAllowed()) return;
    clearSearch();
    newSession().catch(function (err) { setError(err.message); });
  }

  async function readEvents(body, signal, onEvent) {
    var reader = body.getReader(), decoder = new TextDecoder();
    var buffer = "", name = "message", data = [], terminal = false;
    function consume(chunk, atEnd) {
      buffer += chunk;
      var start = 0, breaks = /\r\n|\r|\n/g, match;
      while ((match = breaks.exec(buffer))) {
        if (!atEnd && match[0] === "\r" && breaks.lastIndex === buffer.length) break;
        var line = buffer.slice(start, match.index);
        start = breaks.lastIndex;
        if (!line) {
          if (data.length) {
            const parse = name === "message.done" && window.ForgeInteractive
              ? window.ForgeInteractive.parseReceipt : JSON.parse;
            onEvent(name, parse(data.join("\n")));
            if (name === "message.done" || name === "error") { terminal = true; break; }
          }
          name = "message";
          data = [];
        } else if (line.indexOf("event:") === 0) {
          name = line.slice(6).trim();
        } else if (line.indexOf("data:") === 0) {
          data.push(line.slice(5).replace(/^ /, ""));
        }
      }
      buffer = buffer.slice(start);
    }
    function cancel() { reader.cancel().catch(function () {}); }
    signal.addEventListener("abort", cancel, { once: true });
    try {
      while (!signal.aborted && !terminal) {
        var part = await reader.read();
        if (part.done) { consume(decoder.decode(), true); break; }
        consume(decoder.decode(part.value, { stream: true }), false);
      }
    } finally {
      signal.removeEventListener("abort", cancel);
      cancel();
      reader.releaseLock();
    }
  }

  function deniedTurn(turn) {
    // A temporarily stale list may still contain a revoked session. Only
    // retain the receipt, and don't auto-select/recover in a request loop.
    turn.accessDenied = true;
    delete turn.body;
    delete turn.reenter;
    rememberTurn(turn);
    return invalidateAccess();
  }

  async function recoverTurn(turn, serial, attempt, reason) {
    function current() { return state.pending === turn && isSelected(turn.sessionId, serial); }
    if (!current()) return;
    if (teaching) teaching.clearPrivate();
    // A status lookup can itself fail or stall. Discard provisional text
    // first, retaining any separate action cards until receipt reconciliation.
    if (state.assistantNode) {
      var preview = state.assistantNode.querySelector(".bubble");
      cancelStreamRender(preview);
      if (state.assistantNode._actionHost?.childElementCount) preview.remove();
      else state.assistantNode.remove();
      state.assistantNode = null;
    }
    window.clearTimeout(state.recoveryTimer);
    setPhase("checking");
    try {
      var result;
      try {
        var statusPath = sessionPath(turn.sessionId) + "/requests/" + encodeURIComponent(turn.key);
        var cancelCoach = turn.cancelRequested;
        result = cancelCoach ? await api(statusPath + "/cancel", {
          method: "POST", headers: { "Content-Type": "application/json" }, body: "{}"
        }) : await api(statusPath);
      } catch (err) {
        if (err.status !== 404 || err.category !== "chat_request_not_found") throw err;
        result = { status: "retryable" };
      }
      if (!current()) return;
      delete turn.accessDenied;
      if (result.error_category === "coach_needs_attention") {
        turn.cancelRequested = false;
        turn.resumeOnly = true;
        delete turn.body;
        rememberTurn(turn);
        setPhase("check");
        setError("原请求需要人工核对，额度暂时保留。请联系站点管理员核对该会话，勿重新发送。");
        return;
      }
      if (result.status === "in_progress") {
        if (!attempt) await reloadCurrentSession();
        if (!current()) return;
        setPhase("active");
        setError(turn.cancelRequested ? "已请求停止，正在等服务器确认结果。" : "连接已中断，正在等待原请求的结果。");
        var next = (attempt || 0) + 1;
        state.recoveryTimer = window.setTimeout(function () {
          recoverTurn(turn, serial, next, reason);
        }, Math.min(1000 * Math.pow(2, Math.min(next - 1, 3)), 8000));
        return;
      }
      if (["completed", "retryable", "interrupted"].indexOf(result.status) < 0) throw new Error();
      // A terminal status is only useful once both committed messages and pending actions are visible.
      await reloadCurrentSession();
      if (!current()) return;
      if (STREAM_DIAGNOSTICS_ENABLED && turn.clock === state.streamDiagnostics.timings &&
          result.status === "completed" && result.message_id) {
        const restored = Array.from(messages.querySelectorAll(".message.assistant"))
          .find(node => node._teachingAnchor === result.message_id);
        if (restored) {
          // A recovered receipt never fabricates an SSE done or a preview.
          measureStream("recovered");
          measureStream("recoveredFrame", restored.querySelector(".bubble"));
        }
      }
      if (turn.project && result.resume_only && !turn.cancelRequested) {
        setPhase("check");
        setError("项目摘要未保存在重试记录中。只可核对原请求，请勿重复发送。");
        return;
      }
      if (!turn.body && (result.status === "retryable" || result.resume_only) && !turn.cancelRequested) {
        // No stored draft. Re-entering an ambiguous turn must use its old
        // key, so changed text or attachments cannot create another Run.
        attachment.checked = false;
        if (result.resume_only) {
          turn.reenter = true;
          turn.resumeOnly = true;
          setError(turn.question ? "未保留所选步骤。请在原回复重新选择相同步骤，并输入原问题，系统只核对原请求。" :
            turn.editor || turn.practice || turn.selection ? "未保留重试附件。请重新输入原消息并重新附上原代码或重新选择原文，系统只核对原请求。" :
            "未保存原文和附件。请重新输入原消息并按原样附加，系统会核对原请求。");
        } else {
          forgetTurn(turn);
          setError(turn.question && reason ? reason : "原请求未完成，浏览器未保存原文和附件，请重新输入。");
        }
        setPhase("ready");
        return;
      }
      if (result.resume_only) {
        turn.resumeOnly = true;
        rememberTurn(turn);
        setError(turn.cancelRequested ? "暂未收到运行编号，无法确认停止。请检查状态，勿重复发送。"
          : "尚未收到原请求的完整结果。恢复时会沿用原请求，不重复扣除额度。");
        setPhase(turn.cancelRequested ? "check" : "retry");
        return;
      }
      if (result.status === "retryable" && !turn.cancelRequested) {
        var draft = JSON.parse(turn.body);
        input.value = draft.message;
        restoreTurnOptions(draft);
        setError("发送失败。" + (reason ? reason.replace(/[。.!]+$/, "") + "。" : "") + "可重试原消息，或编辑后作为新消息发送。");
        setPhase("retry");
        return;
      }
      input.value = "";
      attachment.checked = false;
      forgetTurn(turn);
      setPhase("ready");
      if (result.error_category === "coach_cancelled") setError("已停止生成，额度已退回。");
      else if (result.error_category === "coach_empty") setError("未收到有效正文，额度已退回。");
      else if (result.error_category === "coach_rejected") setError("输入未通过校验，额度已退回。请检查后重新发送。");
      else if (result.error_category === "coach_failed") setError("本轮生成失败，额度已退回。");
      else if (result.status === "interrupted") {
        var details = [];
        if (result.action_recorded) details.push("此轮已记录操作，待确认的操作会显示在会话中。");
        if (result.memory_changed) details.push("长期记忆已更新，可在“记忆”中查看当前内容。");
        setError("本轮回答已中断。" + (details.join("") || "此轮已保存操作或记忆。"));
      }
      else if (turn.cancelRequested && result.status === "retryable") setError("已停止生成。");
      else setError("");
    } catch (err) {
      if (!current() || err.code === "AUTH_REQUIRED") return;
      if (err.status === 404 || err.status === 403) return deniedTurn(turn);
      setPhase("check");
      setError("暂时无法核对原请求，恢复连接后可检查状态。");
    }
  }

  // A direct project request belongs to the account-scoped picker. Never
  // enqueue it as chat, attach study history, or delegate repository names.
  function projectRequest(value) {
    const text=value.normalize("NFKC").trim();
    if (/^@(?:项目|github)\s+/i.test(text)) return true;
    if (!/[a-zA-Z0-9_][a-zA-Z0-9_.-]+/.test(text)) return false;
    const target=/(?:github|仓库|项目|[a-z0-9_.-]+\/[a-z0-9_.-]+)/i.test(text);
    const read=/(?:读取|读一[下读]|打开|看一下|查看|查阅|扫描|分析一下)/.test(text);
    const interview=/(?:深挖|面试我|问我|追问|项目面试|模拟面试|考我|准备面试)/.test(text);
    const directive=/^(?:请帮我|请你|请|帮我|麻烦你)?(?:先|优先|重点)?核验\s*(?:我的)?(?:(?:github\s*)?(?:仓库|项目)\s*[a-z0-9_]|[a-z0-9_.-]+\s*(?:项目|仓库|\/[a-z0-9_]))/i.test(text);
    const review=read && /(?:重点|优先|主要|着重|先)(?:问(?!题)|考(?!虑)|核验)/.test(text);
    const named=/^(?:请|帮我|请帮我|麻烦你)?(?:读一下|读取|读一读|打开)(?:一下)?\s*[a-z0-9_.-]+\s*$/i.test(text);
    if (!(named || directive || (target && (read || interview)) || ((interview || review) && /(?:用|围绕|根据|从|基于|拿|读|看下|查看|读取|分析).{0,24}[a-z0-9_]/i.test(text)))) return false;
    return !/不要|别读|不许|禁止|不想|不需要|无需|不必|别看|取消|算了|举例|例如|假如|假设|是什么意思|(?:如何|怎么|怎样)(?:去|才能|让.{0,8})?(?:读取?|查看|授权)|[“”「」"]/.test(text);
  }
  function reviewNarration(text, story) {
    // A narrated project is an editable manual fact, never a repository
    // command, a planning prompt or a chat message. Only consume the exact
    // draft once the scoped material panel is ready to display it.
    if (!story.text) return setError("请在冒号后写下本轮项目事实。");
    if (narrationBlocked()) return setError("请先处理待核对的回复、引用或附件。");
    const claim = () => {
      if (input.value !== text || narrationBlocked() || !state.projectNarration) return false;
      input.value = "";
      delete state.drafts[state.current];
      input.dispatchEvent(new Event("input",{bubbles:true}));
      setError("");
      return true;
    };
    if (!materials?.narrate?.({...story,claim})) {
      setError(story.add ? "没有可接续的口述材料。请从上一问补充，或用「项目口述：」重新开始。" :
        "请先核对或清空已选材料，再开始新的项目口述。");
    }
  }
  async function sendMessage(event) {
    event.preventDefault();
    if (!state.current || state.phase !== "ready" || (state.pending && !state.pending.reenter)) return;
    var text = input.value; if (!text.trim()) return;
    if (messageTooLong(text)) {
      setError("消息超过 12000 个字符，尚未发送。请缩短或分段发送。");
      input.focus({preventScroll:true});
      return;
    }
    if (questions?.waiting()) return setError("正在读取动画说明，请查看预览后再发送。");
    var question = questions?.peek();
    const story = projectNarration(text);
    if (story) return reviewNarration(text,story);
    const entry = formEntry(text);
    if (entry) {
      if (state.pending || question || attachment.checked || study?.attached() || study?.hasLevel()) {
        return setError("请先处理待核对的回复、引用或附件，再打开练习。");
      }
      const opened = entry.kind === "interview" ? voice?.offer?.(entry) :
        materials?.browse?.(entry.kind === "resume" ? "pdf" : "library", entry.role);
      if (!opened) return setError(entry.kind === "interview" ?
        "语音面试暂不可用。内容尚未发送，请稍后再试。" : "请先核对已选材料。内容尚未发送。");
      input.value = "";
      input.dispatchEvent(new Event("input",{bubbles:true}));
      setError("");
      return;
    }
    if (projectRequest(text)) {
      if (state.pending || question || attachment.checked || study?.attached() || study?.hasLevel()) {
        return setError("请先处理待核对的回复、引用或附件，再单独准备项目面试。");
      }
      const job = window.ForgeCoachBasis?.withRole?.(text);
      const split = job && projectRequest(job.request);
      const request = (split ? job.request : text).trim().replace(/^@(?:项目|github)\s+/i,"");
      if (!materials?.prepare?.(request, split ? job.role : "")) {
        return setError("请先核对或清空已选项目资料，再准备其他项目。");
      }
      input.value="";
      input.dispatchEvent(new Event("input",{bubbles:true}));
      setError("");
      return;
    }
    const profileQuestion = profile?.isQuestion(text);
    if (state.pending?.question && !question) return setError("请在原回复重新选择原步骤，再核对原问题。");
    if (question && (attachment.checked || study?.attached() || study?.hasLevel() || profileQuestion ||
        /加入明日学习计划|题标记为|清除第.{1,10}题的?标记|每日学习目标设置为|同步\s*(?:LeetCode|力扣)/i.test(text)))
      return setError("请先移除本次追问引用，再单独发送学习操作、授权请求或附件。");
    if (!state.pending && !question && !attachment.checked && !study?.attached() && !study?.hasLevel() &&
        draftGuide?.show(text)) {
      setError("");
      return;
    }
    var route = routeDraft(text);
    if (route.mode !== state.studyMode) selectMode(route.mode);
    var id = state.current, serial = state.sessionLoadSerial;
    var controller = new AbortController();
    state.controller = controller;
    state.historyRevision++;
    var keyboardSend = document.activeElement === input;
    setPhase("preparing");
    setError("");
    resetStreamDiagnostics(event);
    var preview = route.local || state.pending?.reenter ? null : previewMessage(text);
    if (preview) measureStream("echoFrame", preview.querySelector(".bubble"));
    function cancelPreparation() {
      dropPageWaiters();
      if (state.controller !== controller || !isSelected(id, serial)) return;
      state.controller = null;
      restoreUnsent(preview, text);
      setError("已取消，消息未发送。");
    }
    controller.signal.addEventListener("abort", cancelPreparation, {once:true});
    try {
      var decodingProfile = state.studyMode === "auto" && profileQuestion;
      var detached = state.retrainDraft && !study?.attached() && !study?.hasLevel() && !attachment.checked;
      var pageContext = decodingProfile || question || detached ? null : await requestFreshPageContext();
      if (!isSelected(id, serial) || controller.signal.aborted) return;
      measureStream("contextReady");
      if (!detached && !question && !decodingProfile && study && study.observe(pageContext)) throw new Error("题目已切换，请重新选择提示或代码。");
      if (route.local) {
        await checkCurrentAccount(true);
        if (!isSelected(id, serial) || controller.signal.aborted) return;
        if (route.local === "editor" && !study?.canOpen()) throw new Error("请在新教练会话中打开代码编辑器。");
        if (route.local === "examples" && !teaching) throw new Error("演示资源暂不可用，请刷新后再试。");
        input.value = "";
        setPhase("ready");
        selectMode(route.mode);
        if (route.local === "editor") document.getElementById("openCodeLab").click();
        else teaching.openExamples();
        return;
      }
      var recovery = state.pending && state.pending.reenter;
      var key = recovery ? state.pending.key : Array.from(window.crypto.getRandomValues(new Uint8Array(16)), function (byte) {
        return byte.toString(16).padStart(2, "0");
      }).join("");
      var requestBody = { client_request_id: key, message: text };
      if (state.studyMode !== "auto") requestBody.study_mode = state.studyMode;
      var practice = state.studyMode === "code" && attachment.checked && practiceDocument();
      var snapshot = practice && practiceSnapshot(practice);
      if (snapshot) requestBody.practice_snapshot = snapshot;
      if (question) requestBody.view_event = question;
      else if (study) study.decorate(requestBody);
      if (text.trim() === "本题提示" && !state.pending) delete requestBody.teaching_step;
      if (recovery && state.pending.editor && requestBody.practice_source !== "editor")
        throw new Error("请重新附上原代码，或先检查原请求状态。");
      attachment.checked = false;
      if (requestBody.practice_source === "editor" && pageContext) {
        pageContext = Object.assign({}, pageContext);
        delete pageContext.selected_text;
        delete pageContext.chapter_excerpt;
      }
      if (pageContext) requestBody.page_context = pageContext;
      var turn = { sessionId: id, key: key, cancelRequested: false, resumeOnly: !!recovery };
      // Both practice entry points and selected page excerpts are single-use.
      // The recovery marker carries only the kinds needed to re-enter the same request.
      if (requestBody.practice_source === "editor") turn.editor = true;
      else if (requestBody.practice_snapshot) turn.practice = true;
      if (pageContext && (pageContext.selected_text || pageContext.chapter_excerpt)) turn.selection = true;
      if (recovery && state.pending.practice && !turn.practice) throw new Error("请重新附上原练习代码和用例。");
      if (recovery && state.pending.selection && !turn.selection) throw new Error("请重新选择原文。");
      if (question) turn.question = true;
      if (turn.editor || turn.practice || turn.selection || turn.question) {
        turn.mode = requestBody.study_mode || "auto";
      } else turn.body = JSON.stringify(requestBody);
      state.retrainDraft = false;
      await streamTurn(turn, turn.body ? null : requestBody, preview);
      if (keyboardSend && isSelected(id, serial) && state.phase === "ready" && state.autoFollow &&
          document.activeElement === document.body && !document.hidden && !window.getSelection?.()?.toString()) {
        input.focus({preventScroll:true});
      }
    } catch (err) {
      if (isSelected(id, serial) && state.controller === controller) {
        restoreUnsent(preview, text);
        setError(err.message || "消息未发送，请检查后重试。");
      }
    } finally {
      controller.signal.removeEventListener("abort", cancelPreparation);
      if (state.controller === controller) {
        state.controller = null;
        setPhase("ready");
      }
    }
  }

  async function streamTurn(turn, upload, preview, onStart) {
    if (!turn.body && !upload) return recoverTurn(turn, state.sessionLoadSerial);
    if (STREAM_DIAGNOSTICS_ENABLED) turn.clock = state.streamDiagnostics.timings;
    var serial = state.sessionLoadSerial, controller = new AbortController();
    state.historyRevision++;
    state.controller = controller;
    var body = turn.resumeOnly ? null : upload || JSON.parse(turn.body);
    var userNode = preview || (body ? previewMessage(body.message) : null);
    input.value = "";
    if (body?.teaching_step) study?.showLevel(userNode, body.teaching_step);
    var dispatched = false, started = false;
    var completed = false, streamError = "";
    setPhase("preparing");
    setError("");
    function stopBeforeDispatch() {
      if (state.controller !== controller || !isSelected(turn.sessionId, serial)) return;
      state.controller = null;
      if (turn.resumeOnly) {
        turn.cancelRequested = false;
        rememberTurn(turn);
        setPhase("check");
        setError("已停止恢复，原请求仍可检查状态。");
      } else {
        forgetTurn(turn);
        restoreUnsent(userNode, turn.project ? "" : body.message);
        setError("已停止，消息未发送。");
      }
    }
    try {
      controller.signal.addEventListener("abort", stopBeforeDispatch, {once:true});
      measureStream("authStart");
      try { await checkCurrentAccount(true); }
      finally { controller.signal.removeEventListener("abort", stopBeforeDispatch); }
      if (state.controller !== controller || !isSelected(turn.sessionId, serial) || controller.signal.aborted) return;
      measureStream("authReady");
      if (turn.question) {
        if (!upload || questions?.peek() !== upload.view_event) {
          throw new Error("所选步骤已清除，请重新选择。");
        }
        questions.clear();
      }
      if (turn.editor && !study.canSend(turn.key)) throw new Error("原附件已移除。");
      if (turn.project && !materials?.valid(upload?.project)) throw new Error("项目资料已清空，请重新确认。");
      var wire = upload ? JSON.stringify(upload) : turn.body;
      // Record the replay key just before the first possible dispatch. A stop
      // during local preparation or login must never cancel a previous request.
      rememberTurn(turn);
      setPhase("waiting");
      delivery(userNode, "waiting", "等待回答");
      dispatched = true;
      measureStream("dispatch");
      var response = await fetch(sessionPath(turn.sessionId) + "/stream", {
        method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: wire, signal: controller.signal
      });
      if (state.controller !== controller) return;
      if (controller.signal.aborted) throw controller.signal.reason || new DOMException("已停止", "AbortError");
      if (response.status === 401) { authPromise = Promise.resolve(false); showAuthGate(); throw authError(); }
      if (!response.ok) {
        if (response.status === 403 && preview && !turn.resumeOnly && !turn.cancelRequested) {
          var refusal = await response.json().catch(function () { return {}; });
          if (state.controller !== controller || !isSelected(turn.sessionId, serial)) return;
          if (!controller.signal.aborted && refusal?.error_category === "learning_consent_required" &&
              refusal.not_dispatched === true) {
            state.controller = null;
            forgetTurn(turn);
            restoreUnsent(userNode, turn.project ? "" : body.message);
            setError("尚未授权读取学习数据。可在「记忆与授权」中开启后再发送。本次未扣额度。");
            return;
          }
        }
        if (response.status === 404 || response.status === 403) {
          await deniedTurn(turn);
          return;
        }
        var failed = await response.json().catch(function () { return {}; });
        if (response.status === 503 && failed?.error_category === "coach_material_unavailable" &&
            failed.not_dispatched === true && preview && !turn.resumeOnly &&
            !turn.cancelRequested && !controller.signal.aborted) {
          if (state.controller !== controller || !isSelected(turn.sessionId, serial)) return;
          state.controller = null;
          forgetTurn(turn);
          restoreUnsent(userNode, turn.project ? "" : body.message);
          setError("资料服务暂不可用。本次未发送给教练，也未扣额度。" +
            (turn.project ? "请稍后重新确认摘要。" : "请稍后再试。"));
          return;
        }
        if (response.status === 422 && failed?.error_category === "project_consent_required" &&
            failed.not_dispatched === true && preview && !turn.project && !turn.resumeOnly &&
            !turn.cancelRequested && !controller.signal.aborted) {
          if (state.controller !== controller || !isSelected(turn.sessionId, serial)) return;
          state.controller = null;
          forgetTurn(turn);
          restoreUnsent(userNode, body.message);
          setError("请在「我的资料与项目面试」重新确认本轮摘要后发起追问。本次未扣额度。");
          return;
        }
        var failure = new Error(failed.error || "发送失败");
        failure.category = failed.error_category;
        throw failure;
      }
      if (!response.body || !(response.headers.get("Content-Type") || "").includes("text/event-stream")) {
        throw new Error("服务器未返回对话流");
      }
      measureStream("headers");
      function onEvent(name, payload) {
        if (state.controller !== controller || controller.signal.aborted || completed || streamError) return;
        if (payload?.session_id && payload.session_id !== turn.sessionId) throw new Error("会话已变更，请核对原请求。");
        if (name === "message.start") {
          if (started) {
            if (payload?.message_id !== state.assistantNode._startId) throw new Error("回复编号已变更，请核对原请求。");
            return;
          }
          started = true;
          measureStream("start");
          if (userNode) {
            delete userNode.dataset.delivery;
            stamp(userNode.querySelector(".message-time"), payload?.created_at);
          }
          ensureAssistantNode();
          if (payload && (!payload.session_id || payload.session_id === turn.sessionId))
            state.assistantNode._startId = payload.message_id;
            if (turn.project && onStart) onStart(payload.message_id);
          var startedBubble = state.assistantNode.querySelector(".bubble");
          startedBubble._rawText = "";
          startedBubble.classList.add("streaming");
          startedBubble.textContent = "";
          scheduleScrollBottom();
        }
        else if (name === "message.delta") {
          if (!started || !state.assistantNode) throw new Error("缺少回复开始记录。");
          if (!payload?.delta) return;
          var first = state.phase !== "stream";
          var bubble = state.assistantNode.querySelector(".bubble");
          bubble._rawText = (bubble._rawText || "") + String(payload.delta || "");
          state.streamDiagnostics.delta_count += 1;
          if (first) {
            measureStream("firstDelta");
            if (!BODY_GLYPH.test(payload.delta)) return;
            measureStream("firstContent");
            setPhase("stream");
          }
          scheduleStreamRender(bubble);
        }
        else if (name === "tool.start" || name === "tool.done" || name === "tool.error") {
          ensureAssistantNode();
          updateToolStatus(name, payload || {});
          scheduleScrollBottom();
        }
        else if (name === "tool.receipt") {
          if (payload && payload.status && payload.status !== "pending") {
            renderActionCard(payload, actionHost(ensureAssistantNode()));
            scheduleScrollBottom();
          }
        }
        else if (name === "tool.confirmation_required") {
          // A confirmation is durable server state.  If a browser misses the
          // preceding message.start frame, still materialize the card instead
          // of silently dropping the only actionable event.
          renderActionCard(payload || {}, actionHost(ensureAssistantNode()));
          scheduleScrollBottom();
        }
        else if (name === "message.done") {
          if (!started) throw new Error("缺少回复开始记录。");
          if (payload?.usage?.backend === "agenthub" &&
              !BODY_GLYPH.test(state.assistantNode?.querySelector(".bubble")?._rawText || "")) {
            throw new Error("未收到有效正文，正在核对原请求。");
          }
          if (state.assistantNode?._startId && payload?.message_id && payload.message_id !== state.assistantNode._startId)
            throw new Error("回复编号不一致，请核对原请求。");
          completed = true;
          if (state.assistantNode) {
            state.assistantNode._teachingAnchor = payload && payload.message_id;
            var completedBubble = state.assistantNode.querySelector(".bubble");
            finalizeAssistant(completedBubble);
            measureStream("done");
            measureStream("answerFrame", completedBubble);
            measureStream("finalFrame", completedBubble);
            enhanceReply(completedBubble);
            setMessageTime(state.assistantNode, payload && payload.created_at);
            renderLibrarySources(state.assistantNode.querySelector(".message-content"), payload && payload.library_sources);
            renderHistorySources(state.assistantNode.querySelector(".message-content"), payload && payload.history_sources);
            renderContextDetails(state.assistantNode.querySelector(".message-content"), payload && payload.message_id);
            if (payload && payload.message_id && isSelected(turn.sessionId, serial) &&
                (!payload.session_id || payload.session_id === turn.sessionId) &&
                payload.message_id === state.assistantNode._startId &&
                ["agenthub","site_animation"].includes(payload.usage?.backend) &&
                state.assistantNode.querySelector(".bubble").textContent.trim()) {
              state.assistantNode._sitePlayer = payload.usage.backend === "site_animation";
              window.ForgeCoachBasis?.render(state.assistantNode, payload);
              if (turn.project) materials?.cite(state.assistantNode, payload.message_id);
              if (teaching) teaching.reply(state.assistantNode, replyView(payload), true, function (host, testFollow) {
                if (!state.autoFollow || !isSelected(turn.sessionId, serial) ||
                    !messages.lastElementChild?.contains(host) || messages.querySelector(".teach-reply:focus-within")) return;
                if (testFollow) return true;
                // Async catalog resolution may finish after the final scroll.
                // Keep the first controls in view even when a mixed reply is taller than the viewport.
                var offset = host.getBoundingClientRect().top - messages.getBoundingClientRect().top;
                if (offset > messages.clientHeight - 120) messages.scrollTop += offset - 12;
                updateJump();
              });
              if (study && !state.assistantNode._sitePlayer) study.annotation(state.assistantNode, turn, payload.code_annotation);
            }
            if (payload?.usage?.hint_backend && isSelected(turn.sessionId, serial)) {
              if (study) study.modeChanged();
            }
            scheduleScrollBottom();
          }
        }
        else if (name === "error") {
          if (payload.code === "session_not_found") { deniedTurn(turn); return; }
          streamError = payload.message || "AI 暂时不可用";
        }
      }
      await readEvents(response.body, controller.signal, onEvent);
    } catch (err) {
      if (state.controller !== controller) return;
      if (err.code === "AUTH_REQUIRED") { state.controller = null; return; }
      if (!dispatched) {
        state.controller = null;
        if (!turn.resumeOnly) forgetTurn(turn);
        restoreUnsent(userNode, turn.project ? "" : body?.message || upload?.message || "");
        if (turn.resumeOnly && !upload) setPhase("check");
        setError("消息未发送。" + (err.message || "请检查网络后重试。"));
        return;
      }
      if (err.category === "idempotency_conflict") {
        state.controller = null;
        if (turn.resumeOnly) {
          if (turn.body) turn.mode = JSON.parse(turn.body).study_mode || "auto";
          turn.reenter = true;
          delete turn.body;
          rememberTurn(turn);
        } else forgetTurn(turn);
        try { await reloadCurrentSession(); } catch (_) { }
        if (isSelected(turn.sessionId, serial)) {
          setPhase("ready");
          if (turn.body) {
            var draft = JSON.parse(turn.body);
            input.value = draft.message;
            restoreTurnOptions(draft);
          }
          setError("该请求标识已用于其他内容。请核对会话后再发送。");
        }
        return;
      }
      if (err.name !== "AbortError") streamError = err.name === "TypeError" ? "连接中断" : (err.message || "连接中断");
    }
    if (state.controller !== controller) return;
    state.controller = null;
    if (completed && state.assistantNode) {
      attachment.checked = false;
      state.assistantNode = null;
      forgetTurn(turn);
      setPhase("ready");
      try { await refreshSessionList(); } catch (_) { /* The committed reply is already displayed. */ }
    } else {
      if (!started) delivery(userNode, "checking", "正在核对");
      await recoverTurn(turn, serial, 0, streamError);
    }
  }

  if (hasChatControls) {
    sessionSearch.addEventListener("input", filterSessions);
    if (quickNewButton) quickNewButton.addEventListener("click", requestNewSession);
    railToggle.addEventListener("click", function () {
      var collapsed = document.body.classList.toggle("rail-hidden");
      railToggle.setAttribute("aria-expanded", String(!collapsed));
      railToggle.title = collapsed ? "展开侧栏" : "收起侧栏";
      railToggle.setAttribute("aria-label", railToggle.title);
    });
    examplePair.addEventListener("click", function () {
      if (input.disabled || input.value || state.pending || questions?.peek() || questions?.waiting()) {
        input.focus();
        return;
      }
      input.value = "演示一下两数之和怎么做的";
      input.dispatchEvent(new Event("input", {bubbles: true}));
      input.focus();
    });
    jumpLatest.addEventListener("click", function () {
      state.autoFollow = true;
      messages.focus({preventScroll: true});
      messages.scrollTop = messages.scrollHeight;
      updateJump();
    });
    messages.addEventListener("scroll", updateJump, { passive: true });
    if (window.ResizeObserver) new ResizeObserver(function () {
      updateJump();
      if (state.autoFollow) scheduleScrollBottom();
    }).observe(messages);
    // Some mobile browsers resize only the visual viewport for the keyboard.
    // Leave pinch zoom and parent-managed drawer bounds alone.
    var viewport = window.visualViewport;
    if (viewport && !embedded) {
      function fitKeyboard() {
        var covered = viewport.scale === 1 && window.innerHeight - viewport.height > 90;
        if (covered) document.body.style.setProperty("--chat-visible-height", Math.floor(viewport.height) + "px");
        else document.body.style.removeProperty("--chat-visible-height");
      }
      viewport.addEventListener("resize", fitKeyboard, {passive:true});
      window.addEventListener("pageshow", fitKeyboard);
      fitKeyboard();
    }

    function fitCommandMenu() {
      if (!commands.open) return;
      var top = commands.closest("form").getBoundingClientRect().top;
      commands.querySelector(".command-menu").style.maxHeight = Math.min(410, Math.max(80, top - 16)) + "px";
    }
    commands.addEventListener("toggle", fitCommandMenu);
    window.addEventListener("resize", fitCommandMenu);
    document.addEventListener("pointerdown", function (event) {
      if (commands.open && !commands.contains(event.target)) commands.open = false;
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && commands.open) {
        event.preventDefault();
        commands.open = false;
        commands.querySelector("summary").focus();
      }
    });
    commands.addEventListener("focusout", function (event) {
      if (event.relatedTarget && !commands.contains(event.relatedTarget)) commands.open = false;
    });
    messages.addEventListener("click", async function (event) {
      var button = event.target.closest(".copy-reply");
      if (!button || !messages.contains(button)) return;
      var bubble = button.parentElement.querySelector(".bubble");
      var feedback = button.querySelector("span");
      var copy = bubble.cloneNode(true);
      copy.querySelectorAll(".coach-math").forEach(function (node) { node.replaceWith(node.dataset.tex); });
      copy.querySelectorAll(".code-toolbar").forEach(function (node) { node.remove(); });
      copy.querySelectorAll("blockquote").forEach(function (node) { node.prepend("> "); });
      copy.querySelectorAll("li").forEach(function (node) {
        node.prepend(node.hasAttribute("value") ? node.value + ". " : "- ");
      });
      copy.querySelectorAll("p,li,h1,h2,h3,h4,h5,h6,blockquote,pre,tr,br").forEach(function (node) {
        node.after(node.matches("blockquote br") ? "\n> " : "\n");
      });
      copy.querySelectorAll("th,td").forEach(function (node) { node.after("\t"); });
      try {
        await navigator.clipboard.writeText(copy.textContent.replace(/\n$/, ""));
        feedback.textContent = "已复制";
      } catch (_) {
        feedback.textContent = "请选中文本复制";
      }
      window.clearTimeout(button._copyTimer);
      button._copyTimer = window.setTimeout(function () { feedback.textContent = ""; }, 2000);
    });
  }

  newSessionButton.addEventListener("click", requestNewSession);
  memoryButton.addEventListener("click", function () { memoryDialog.showModal(); loadMemories().catch(function (err) { memoryList.textContent = err.message || "读取失败"; }); });
  memoryClose.addEventListener("click", function () { memoryDialog.close(); });
  memoryDialog.addEventListener("close", function () {
    if (memoryDialog.open) return;
    memorySerial++;
    memoryList.replaceChildren();
  });
  document.getElementById("composer").addEventListener("submit", sendMessage);
  input.addEventListener("keydown", function (event) {
    if (event.isComposing || event.keyCode === 229) return;
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (event.repeat) return;
      document.getElementById("composer").requestSubmit();
    }
  });
  stop.addEventListener("click", function () {
    if (!state.controller) return;
    questions?.clear();
    if (state.pending && state.phase !== "preparing") {
      state.pending.cancelRequested = true;
      rememberTurn(state.pending);
    }
    stop.disabled = true;
    status.textContent = state.phase === "preparing" ? "正在取消…" : "正在停止…";
    state.controller.abort();
  });
  retryTurn.addEventListener("click", function () {
    if (!state.pending) return;
    if (state.phase === "check") recoverTurn(state.pending, state.sessionLoadSerial);
    else if (state.phase === "retry") {
      resetStreamDiagnostics();
      streamTurn(state.pending);
    }
  });
  editTurn.addEventListener("click", function () {
    if (state.phase !== "retry" || !state.pending || state.pending.resumeOnly) return;
    forgetTurn(state.pending);
    attachment.checked = false;
    setError("");
    setPhase("ready");
    input.focus();
  });
  window.addEventListener("online", function () {
    if (!retryConnection.hidden) reconnect();
    else if (state.pending && !state.pending.accessDenied && state.phase === "check") recoverTurn(state.pending, state.sessionLoadSerial);
  });
  messages.addEventListener("click", async function (event) {
    var button = event.target.closest(".copy-code");
    if (!button) return;
    var code = button.closest(".code-block").querySelector("code");
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "已复制";
    } catch (_) {
      button.textContent = "复制失败，请选中代码复制";
    }
    window.clearTimeout(button._copyTimer);
    button._copyTimer = window.setTimeout(function () { button.textContent = "复制代码"; }, 2400);
  });
  messages.addEventListener("scroll", updateAutoFollow, { passive: true });
  window.addEventListener("message", function (event) {
    if (event.source !== window.parent || event.origin !== window.location.origin || !event.data) return;
    if (event.data.type === "interviewforge:page-context") {
      if (event.data.request_id && !state.pageContextWaiters[event.data.request_id]) return;
      if (!event.data.request_id) dropPageWaiters();
      var topic = function (context) { return context && (context.problem_id || context.content_id || context.path); };
      if (teaching && topic(state.pageContext) !== topic(event.data.context)) teaching.clearPrivate();
      state.pageContext = event.data.context || null;
      if (study && study.observe(state.pageContext) && state.phase === "preparing") {
        state.controller?.abort();
        setError("题目已切换，请重新选择提示或代码。");
      }
      if (event.data.request_id && state.pageContextWaiters[event.data.request_id]) {
        state.pageContextWaiters[event.data.request_id](state.pageContext);
      }
    }
  });
  if (embedded) requestFreshPageContext();
  function reconnect() {
    if (state.phase === "loadFailed" && state.current) {
      var id = state.current;
      selectSession(id).catch(function (err) { if (state.current === id) setError(err.message); });
    } else if (state.phase === "connectionFailed") {
      connectChat();
    }
  }
  async function connectChat() {
    setError("");
    setPhase("loading");
    renderChatPlaceholder("正在加载历史对话…", true);
    var owner = "";
    try {
      if (!(await ensureAuthenticated())) {
        list.innerHTML = '<div class="empty">登录后可查看 AI 会话。</div>';
        return;
      }
      owner = state.account;
      await loadSessions();
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") return;
      if (owner && state.account !== owner) return;
      if (state.current && state.phase !== "loadFailed") return;
      setError(err.message || "读取会话失败");
      if (!state.current) {
        setPhase("connectionFailed");
        list.innerHTML = '<div class="empty">尚未载入会话。</div>';
        renderChatPlaceholder("暂时无法读取历史对话，请重新连接。", false);
      }
    }
  }
  retryConnection.addEventListener("click", reconnect);
  connectChat();
}());
