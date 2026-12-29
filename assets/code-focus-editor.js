(() => {
  "use strict";

  const get = id => document.getElementById(id);
  const code = get("source-code");
  const language = get("language");
  const answers = get("answer-input");
  const answerBoxes = get("answer-boxes");
  const answerAdd = get("answer-add");
  const status = get("save-status");
  const publish = get("publish");
  const retry = get("retry");
  const conflict = get("conflict");
  const editor = get("editor");
  const draftKey = "hot100.codeFocus.publisher.draft.v1";
  const languageOptions = Array.from(language.options);
  const emptyPublication = Object.freeze({ version: 0, code: "", language: "auto", answers: "" });
  let published = null;
  let baseVersion = 0;
  let fieldSource = null;
  let activity = "loading";
  let errorMessage = "";
  let storageFailed = false;
  let composing = false;
  let loadSequence = 0;

  function fieldValue(field, previous) {
    // Textareas display CRLF as LF. Keep the original line endings in untouched fields.
    if (previous?.includes("\r") && field.value === previous.replace(/\r\n?/g, "\n")) return previous;
    return field.value;
  }


  function answerBoxInputs() {
    return Array.from(answerBoxes.querySelectorAll(".answer-box-input"));
  }

  function syncAnswers() {
    const values = answerBoxInputs().map(input =>
      (input.value.match(/[a-zA-Zａ-ｚＡ-Ｚ]+/g) || []).join("").normalize("NFKC").toUpperCase()
    );
    answers.value = values.join("\n");
    const label = values.length ? `共 ${values.length} 题` : "";
    const count = get("answer-count");
    if (count.textContent !== label) count.textContent = label;
  }

  function renumberAnswers() {
    answerBoxInputs().forEach((input, index) => {
      const number = input.closest(".answer-box")?.querySelector(".answer-box-number");
      if (number) number.textContent = `第${index + 1}题`;
    });
  }

  function addAnswerBox(value = "", index = 1, focus = false) {
    const box = document.createElement("label");
    box.className = "answer-box";
    const number = document.createElement("span");
    number.className = "answer-box-number";
    number.textContent = `第${index}题`;
    const field = document.createElement("span");
    field.className = "answer-box-field";
    const input = document.createElement("input");
    input.className = "answer-box-input";
    input.type = "text";
    input.value = value;
    input.placeholder = "可留空";
    input.autocomplete = "off";
    input.autocapitalize = "characters";
    input.spellcheck = false;
    input.addEventListener("input", () => {
      if (!published) return;
      input.value = input.value.toUpperCase();
      syncAnswers();
      edited();
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "answer-box-remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", "删除这题");
    remove.addEventListener("click", () => {
      if (!published || answerBoxInputs().length <= 1) return;
      box.remove();
      renumberAnswers();
      syncAnswers();
      edited();
    });
    field.append(input, remove);
    box.append(number, field);
    answerBoxes.append(box);
    if (focus) input.focus();
  }

  function renderAnswerBoxes(raw) {
    const values = window.CodeFocusDisplay.parseAnswers(raw);
    if (!values.length) values.push("");
    answerBoxes.replaceChildren();
    values.forEach((value, index) => addAnswerBox(value, index + 1));
    renumberAnswers();
    const label = `共 ${values.length} 题`;
    const count = get("answer-count");
    if (count.textContent !== label) count.textContent = label;
  }
  function draft() {
    return {
      version: baseVersion,
      code: fieldValue(code, fieldSource?.code),
      language: language.value,
      answers: fieldValue(answers, fieldSource?.answers),
    };
  }

  function valid(data) {
    return data && Number.isSafeInteger(data.version) && data.version >= 0 &&
      typeof data.code === "string" && typeof data.answers === "string" &&
      languageOptions.some(option => option.value === data.language);
  }

  function sameContent(a, b) {
    return a.code === b.code && a.language === b.language && a.answers === b.answers;
  }

  function storedDraft() {
    try {
      const data = JSON.parse(sessionStorage.getItem(draftKey));
      return valid(data) ? data : null;
    } catch {
      return null;
    }
  }

  function remember() {
    if (!published) return;
    const current = draft();
    try {
      // Even reverting to the old content is a new edit while a publish is in flight.
      if (activity || baseVersion !== published.version || !sameContent(current, published)) {
        sessionStorage.setItem(draftKey, JSON.stringify(current));
      } else {
        sessionStorage.removeItem(draftKey);
      }
      storageFailed = false;
    } catch {
      storageFailed = true;
    }
  }

  function loadFields(content) {
    fieldSource = content;
    baseVersion = content.version;
    code.value = content.code;
    language.value = content.language;
    answers.value = content.answers;
    renderAnswerBoxes(content.answers);
  }

  function render() {
    const loaded = Boolean(published);
    const differs = loaded && !sameContent(draft(), published);
    const needsReview = loaded && baseVersion !== published.version;
    for (const field of [code, language, answers]) field.disabled = !loaded;
    answerAdd.disabled = !loaded;
    for (const input of answerBoxInputs()) input.disabled = !loaded;
    for (const remove of answerBoxes.querySelectorAll(".answer-box-remove")) remove.disabled = !loaded;
    publish.disabled = Boolean(!loaded || !differs || composing || needsReview || activity);
    retry.hidden = activity !== "load-failed";
    retry.disabled = activity === "loading";
    conflict.hidden = !needsReview;
    get("use-remote").disabled = Boolean(!loaded || activity);
    get("use-local").disabled = Boolean(!loaded || activity);
    let message = errorMessage;
    if (activity === "loading") message = "正在读取已发布内容…";
    else if (activity === "publishing") message = "正在发布点击时的内容…";
    else if (!message && needsReview) message = "线上已有新版本。请核对内容后选择要保留的版本。";
    else if (!message && differs) message = storageFailed ? "有未发布的修改。浏览器无法保留草稿，离开前请备份。" : "有未发布的修改";
    else if (!message && published) message = published.version ? `已发布 · 版本 ${published.version}` : "尚未发布内容";
    if (status.textContent !== message) status.textContent = message;
    status.toggleAttribute("data-attention", Boolean(errorMessage || needsReview || (differs && storageFailed)));
    const state = loaded ? "ready" : (activity === "load-failed" ? "error" : "loading");
    if (editor.dataset.state !== state) editor.dataset.state = state;
    editor.setAttribute("aria-busy", String(state === "loading"));
    const placeholder = !loaded
      ? (state === "error" ? "无法读取已发布内容，请重试后再编辑" : "正在读取已发布内容…")
      : "输入或粘贴要公开的代码";
    if (code.placeholder !== placeholder) code.placeholder = placeholder;
  }

  async function request(url, options = {}, allowMissing = false) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(url, {
        credentials: "same-origin", cache: "no-store", ...options, signal: controller.signal,
      });
      if (allowMissing && (response.status === 204 || response.status === 404 || response.status === 410)) return null;
      if (!response.ok) {
        const error = new Error();
        error.status = response.status;
        throw error;
      }
      const data = await response.json();
      if (allowMissing && data === null) return null;
      if (!valid(data)) throw new Error("Invalid publication");
      return data;
    } finally {
      clearTimeout(timeout);
    }
  }

  function reason(error) {
    if (error.status === 401 || error.status === 403) return "请在另一标签页登录管理员账号后重试。";
    if (error.status === 413) return "内容过大，发布请求限 1 MiB。请缩短后再次点击发布。";
    if (error.status) return `服务器返回 ${error.status}，请重试。`;
    return "请检查网络连接后重试。";
  }

  async function load() {
    const requestId = ++loadSequence;
    activity = "loading";
    errorMessage = "";
    render();
    try {
      const remote = (await request("/api/code-focus/publication", {}, true)) || emptyPublication;
      if (requestId !== loadSequence) return false;
      if (!published) loadFields(storedDraft() || remote);
      published = remote;
      if (sameContent(draft(), remote)) baseVersion = remote.version;
      if (baseVersion !== remote.version) {
        get("remote-version").textContent = `查看线上版本 ${remote.version}`;
        get("remote-language").textContent = languageOptions.find(option => option.value === remote.language).text;
        get("remote-answers").textContent = remote.answers || "（空）";
        get("remote-code").textContent = remote.code || "（空）";
      }
      activity = "";
      errorMessage = "";
      remember();
    } catch (error) {
      if (requestId !== loadSequence) return false;
      activity = "load-failed";
      errorMessage = "无法读取已发布内容。" + reason(error);
    }
    render();
    return true;
  }

  publish.addEventListener("click", async () => {
    if (publish.disabled || !published || activity) return;
    const outgoing = draft();
    activity = "publishing";
    errorMessage = "";
    render();
    try {
      published = await request("/api/admin/code-focus/publish", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(outgoing),
      });
      baseVersion = published.version;
    } catch (error) {
      if (error.status === 409) {
        await load();
        return;
      }
      // A lost response can follow a successful commit. Check before dropping or retrying the draft.
      if (!error.status || error.status >= 500) {
        await load();
        if (activity || published.version !== outgoing.version) return;
      }
      errorMessage = "发布未确认。" + reason(error);
    }
    activity = "";
    remember();
    render();
  });

  function edited() {
    if (!published) return;
    if (!activity) errorMessage = "";
    remember();
    render();
  }

  for (const field of [code]) {
    field.addEventListener("compositionstart", () => {
      if (!published) return;
      composing = true;
      render();
    });
    field.addEventListener("compositionend", () => {
      if (!published) return;
      composing = false;
      edited();
    });
    field.addEventListener("input", event => {
      if (!published || event.isComposing || composing) return;
      edited();
    });
  }
  answerAdd.addEventListener("click", () => {
    if (!published || answerAdd.disabled) return;
    addAnswerBox("", answerBoxInputs().length + 1, true);
    syncAnswers();
    edited();
  });
  language.addEventListener("change", edited);
  retry.addEventListener("click", () => {
    if (activity !== "load-failed") return;
    load();
  });
  get("use-remote").addEventListener("click", () => {
    if (!published || activity) return;
    loadFields(published);
    edited();
  });
  get("use-local").addEventListener("click", () => {
    if (!published || activity) return;
    baseVersion = published.version;
    edited();
    publish.focus();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) remember();
  });
  window.addEventListener("pagehide", remember);
  window.addEventListener("beforeunload", event => {
    remember();
    if (storageFailed && published && (activity || !sameContent(draft(), published))) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  load();
})();
