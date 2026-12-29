/* Bookmarks use a reserved content id, separate from the chapter ids. Personal
   data stays in memory and responses from earlier sessions are discarded. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const auth = window.InterviewForgeGuestAuth;
  const cards = [...document.querySelectorAll("#moduleGrid .module-card")];
  const resume = $("shelfResume");
  const book = resume.querySelector("[data-resume-book]");
  const start = resume.querySelector("[data-resume-open]");
  const chapter = resume.querySelector("[data-resume-chapter]");
  const stats = resume.querySelector(".resume-stats");
  const due = $("shelfDueSummary");
  const total = $("favEntryCount");
  const notice = $("shelfNotice");
  let account = null, generation = 0, revision = 0, hideNotice;

  function message(text) {
    clearTimeout(hideNotice);
    notice.textContent = text;
    notice.hidden = false;
    hideNotice = setTimeout(() => notice.hidden = true, 2700);
  }

  function paintLibrary(data) {
    resume.removeAttribute("aria-busy");
    resume.removeAttribute("aria-label");
    book.removeAttribute("aria-hidden");
    chapter.removeAttribute("aria-hidden");
    start.removeAttribute("aria-disabled");
    resume.dataset.state = data.resume ? "ready" : "empty";
    stats.hidden = true;
    book.textContent = chapter.textContent = "";
    book.removeAttribute("href");
    start.removeAttribute("href");
    stats.querySelector("span").textContent = "";
    if (data.resume) {
      resume.setAttribute("aria-label", "继续阅读");
      book.textContent = data.resume.book_title;
      book.href = data.resume.book_url;
      chapter.textContent = data.resume.chapter_title;
      start.href = data.resume.chapter_url;
      resume.hidden = false;
    } else {
      resume.hidden = true;
    }
    for (const card of cards) {
      const bar = card.querySelector("[data-module-progress]");
      if (!bar) continue;
      const info = data.modules?.[card.dataset.moduleId];
      const pct = info?.total ? Math.min(100, Math.round(100 * info.completed / info.total)) : 0;
      bar.style.width = pct + "%";
      card.querySelector("[data-module-pct]").textContent = pct + "%";
      if (data.resume && info?.total && card.querySelector("h2 a").href === book.href) {
        stats.querySelector("span").textContent = "全书进度　" + pct + "%";
        stats.querySelector(".module-progress span").style.width = pct + "%";
        stats.hidden = false;
      }
    }
  }

  function setResumePending() {
    resume.hidden = false;
    resume.dataset.state = "pending";
    resume.setAttribute("aria-busy", "true");
    resume.setAttribute("aria-label", "正在读取最近阅读记录");
    book.textContent = chapter.textContent = "\u00a0";
    book.setAttribute("aria-hidden", "true");
    chapter.setAttribute("aria-hidden", "true");
    book.removeAttribute("href");
    start.removeAttribute("href");
    start.setAttribute("aria-disabled", "true");
    stats.hidden = true;
  }

  function setResumeError() {
    resume.hidden = false;
    resume.dataset.state = "error";
    resume.removeAttribute("aria-busy");
    resume.setAttribute("aria-label", "最近阅读暂时无法读取");
    book.removeAttribute("aria-hidden");
    chapter.removeAttribute("aria-hidden");
    chapter.textContent = "最近阅读暂未同步";
    book.textContent = "请刷新页面重试";
    book.removeAttribute("href");
    start.removeAttribute("href");
    start.setAttribute("aria-disabled", "true");
    stats.hidden = true;
  }

  function setDuePending() {
    due.hidden = false;
    due.dataset.state = "pending";
    due.setAttribute("aria-busy", "true");
    due.textContent = "正在读取复习安排…";
  }

  function paintDue(summary = {}, showEmpty = true) {
    due.removeAttribute("aria-busy");
    if (summary.contents) {
      due.hidden = false;
      due.dataset.state = "ready";
      due.textContent = "待复习 " + summary.contents + " 章" +
        (summary.overdue_contents ? "，其中 " + summary.overdue_contents + " 章已逾期" : "");
    } else if (showEmpty) {
      due.hidden = false;
      due.dataset.state = "empty";
      due.textContent = "今日暂无待复习章节";
    } else {
      due.hidden = true;
      due.dataset.state = "empty";
      due.textContent = "";
    }
    for (const card of cards) {
      const badge = card.querySelector("[data-module-due]");
      const n = summary.modules?.[card.dataset.moduleId]?.due;
      badge.hidden = !n;
      badge.textContent = n ? "待复习 " + n : "";
    }
  }

  function bookmark(card, saved) {
    const button = card.querySelector("[data-save-book]");
    card.dataset.saved = String(saved);
    button.setAttribute("aria-pressed", String(saved));
    button.title = saved ? "取消收藏" : "收藏整本书";
    button.setAttribute("aria-label", button.title + "《" + card.querySelector("h2").textContent + "》");
  }

  function savedChanged(detail) {
    document.dispatchEvent(new CustomEvent("shelf-saved-change", {detail}));
  }

  function updateCount(n) {
    total.textContent = n > 0 ? n + " 条" : "";
    total.hidden = !n;
  }

  function paintSaved(data) {
    const keys = new Set(data.ids || []);
    for (const card of cards) {
      bookmark(card, keys.has("content:" + card.dataset.moduleId + ":@book"));
    }
    updateCount(data.stats?.__total__ || keys.size);
    $("shelfNoBooks").textContent = "还没有收藏整本书。点击书名旁的书签即可收藏。";
    savedChanged();
  }

  $("moduleGrid").addEventListener("click", async event => {
    const button = event.target.closest("[data-save-book]");
    if (!button || button.disabled) return;
    const card = button.closest("[data-module-id]");
    const link = card.querySelector("h2 a");
    const id = button.dataset.saveBook;
    const key = account;
    button.disabled = true;
    try {
      await auth.requireUser("收藏书籍");
      if (!key || key !== account) return;
      const response = await auth.request("/api/favorites/toggle", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({target_type:"content", target_id:id + ":@book", module_id:id,
          module_title:link.textContent, title:link.textContent, url:new URL(link.href).pathname})
      }, "收藏书籍");
      if (!response.ok) throw new Error("favorites");
      const data = await response.json();
      if (key !== account) return;
      ++revision;
      const previous = card.dataset.saved === "true";
      bookmark(card, data.favorited);
      updateCount(Math.max(0, (parseInt(total.textContent, 10) || 0) + Number(data.favorited) - Number(previous)));
      savedChanged();
      message(data.favorited ? "已收藏整本书" : "已取消收藏");
      if (card.hidden) $("shelfSaved").focus({preventScroll:true});
    } catch (err) {
      if (key === account && err.code !== "AUTH_REQUIRED") message("收藏未保存，请重试");
    } finally {
      button.disabled = false;
    }
  });

  function paintAuth(session) {
    const status = session?.status || "error";
    document.body.classList.remove("auth-checking", "is-authenticated", "is-guest", "auth-error");
    document.body.classList.add(status === "authenticated" ? "is-authenticated" : status === "guest" ? "is-guest" : "auth-error");
    $("shelfGuestMode").hidden = status === "authenticated";
    if (status !== "authenticated") {
      resume.hidden = true;
      due.hidden = true;
      resume.removeAttribute("aria-busy");
      due.removeAttribute("aria-busy");
    }
    $("shelfGuestCopy").textContent = status === "error" ?
      "暂时无法确认登录状态，仍可浏览书籍。" : "登录后可同步阅读进度和收藏。";
    const page = location.pathname + location.search + location.hash;
    $("shelfGuestLogin").href = auth.authHref("../pages/login.html", page);
    $("shelfGuestRegister").href = auth.authHref("../pages/register.html", page);
  }

  async function load(session, refresh = false) {
    if (session?.status === "checking") return;
    paintAuth(session);
    const key = session?.status === "authenticated" && session.user
      ? String(session.user.id ?? session.user.username) : null;
    if (!refresh && key === account) return;
    const token = ++generation;
    if (key !== account) {
      notice.hidden = true;
      paintLibrary({});
      paintDue({}, false);
      if (key !== null) {
        setResumePending();
        setDuePending();
      }
      for (const card of cards) {
        bookmark(card, false);
        card.querySelector("[data-save-book]").disabled = !!key;
      }
      updateCount(0);
      savedChanged("clear");
    }
    account = key;
    if (key === null) return;
    const version = revision;
    async function read(path, draw, failed) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 12000);
      try {
        const res = await auth.request(path, {cache:"no-store", signal:controller.signal});
        if (!res.ok) throw new Error(path);
        const data = await res.json();
        if (token === generation) draw(data);
      } catch (_) {
        if (token === generation) failed();
      } finally {
        clearTimeout(timer);
      }
    }
    read("/api/library", paintLibrary, () => {
      setResumeError();
      message("暂时无法读取进度，请刷新重试");
    });
    read("/api/daily", data => paintDue(data.summary), () => {
      due.removeAttribute("aria-busy");
      due.dataset.state = "error";
      due.textContent = "暂时无法读取复习安排，";
      const retry = document.createElement("button");
      retry.textContent = "重试";
      retry.onclick = () => load(auth.getState(), true);
      due.append(retry);
      due.hidden = false;
    });
    await read("/api/favorites", data => {
      if (version === revision) paintSaved(data);
    }, () => {
      $("shelfNoBooks").textContent = "暂时无法加载书籍收藏，请刷新重试。";
    });
    if (token === generation) {
      for (const card of cards) card.querySelector("[data-save-book]").disabled = false;
    }
  }

  document.addEventListener("interviewforge:auth-change", event => load(event.detail));
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") load(auth.getState(), true);
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) load(auth.getState(), true);
  });
  auth.ready().then(() => load(auth.getState()));
})();
