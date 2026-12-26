// Personal library in the existing materials panel. Documents are always plain text.
(function () {
  "use strict";
  const path = "/api/chat/documents";
  const maxChars = 120000;
  const kinds = ["pdf", "md", "txt"];
  const chars = text => [...text].length;
  const ref = ({id, revision}) => ({id, revision});
  const present = value => typeof value === "string" && !!value.trim();
  const normalize = text => text.normalize("NFKC").replace(/[‐‑‒–—−]/g, "-");
  const markup = /<\s*(?:[!?/]|[a-z][^<>]*>)|(?:javascript|vbscript)\s*:|data\s*:[^,\n]{0,128};base64,|^\s*%PDF-|[\p{Cf}\p{Cs}\p{Zl}\p{Zp}\u0000-\u0008\u000b-\u001f\u007f-\u009f]/iu;
  const personal = /(?:\d[ .-]*){10,}|[\w.+%-]{1,64}\s*@\s*[\w.-]{1,253}\s*[.。]\s*[\w-]+|(?:姓名|住址|地址|身份证|银行卡|证件|手机号?|电话|联系方式|邮箱|微信|学号|工号|护照|出生日期|full name|home address|passport|phone|e-?mail)(?:号码?)?[\s:=是为|,;]+\S/i;
  const secret = /-----BEGIN|(?:密码|验证码|密钥|秘钥|私钥|口令|令牌|凭证|token|secret|pass(?:word|wd|phrase|code)|pwd|authorization|cookie|(?:forge|leetcode)_session|session[_ -]?id|(?:api|access|private|secret)[_ -]?key(?:[_ -]?id)?)["'\x60]?\s*(?:[:=是为]|\bis\b)\s*\S|(?:gh[pousr]_|github_pat_|sk-|glpat-|xox[baprs]-|[sr]k_live_|hf_|bearer\s+)[\w.-]{6,}|eyJ[\w-]+\.[\w-]+\.[\w-]+|\b(?:AKIA|ASIA)[A-Z0-9]{16}|AIza[\w-]{35}|:\/\/[^\s/:@]*:[^\s/@]+@/i;
  function unsafe(text) {
    const value = normalize(text);
    return markup.test(value) || personal.test(value) || secret.test(value);
  }
  function titleOK(value) {
    return present(value) && chars(value) <= 100 && !/[\n\t/\\<>]/.test(value) && !unsafe(value);
  }
  function node(tag, text = "", cls = "") {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  }
  function row(...children) {
    const box = node("div", "", "cd-row");
    box.append(...children);
    return box;
  }
  function field(type, label) {
    const input = node(type === "textarea" ? type : "input");
    if (type !== "textarea") input.type = type;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.setAttribute("aria-label", label);
    return input;
  }
  function labelFor(input, text) {
    const label = node("label", "", "cd-check");
    label.append(input, node("span", text));
    return label;
  }

  function catalog(data) {
    if (!Array.isArray(data.documents) || data.documents.length > 20) throw new Error();
    const docs = new Map();
    for (const {id, revision, version, title, pages, kind, enabled} of data.documents) {
      if (!present(id) || docs.has(id) || !present(revision) || !Number.isSafeInteger(version) ||
          version < 1 || !present(title) || !Number.isInteger(pages) || pages < 1 || pages > 60 ||
          !kinds.includes(kind) || typeof enabled !== "boolean") throw new Error();
      docs.set(id, {id, revision, version, title, pages, kind, enabled});
    }
    return docs;
  }

  function excerpts(hits, allow, docs) {
    if (!Array.isArray(hits) || hits.length > 12) throw new Error();
    return hits.map(({id, revision, page, start, end, text}) => {
      const doc = docs.get(id);
      if (!doc?.enabled || doc.revision !== revision ||
          !allow.some(r => r.id === id && r.revision === revision) ||
          !Number.isInteger(page) || page < 1 || page > 60 || !Number.isSafeInteger(start) ||
          start < 1 || !Number.isSafeInteger(end) || end < start || !present(text) ||
          chars(text) > 350 || unsafe(text)) throw new Error();
      return {id, revision, page, start, end, text, title:doc.title, version:doc.version};
    });
  }

  function mount({host, api, scope, choose, note, revoke}) {
    let active;
    // Compare the actual displayed versions, not whatever a newer search
    // response happens to contain. New and previously disabled rows are inert.
    function stillEnabled(shown, documents) {
      return shown.every(old => Array.isArray(documents) && documents.some(doc =>
        doc?.id === old.id && doc.enabled === true && doc.revision === old.revision &&
        (doc.version === undefined || doc.version === old.version)));
    }
    function unchanged(documents) {
      return !active || active.busy || stillEnabled(active.shown, documents);
    }
    function close() {
      const s = active;
      active = null;
      host.replaceChildren();
      if (!s) return;
      s.resetScan?.();
      s.abort.abort();
      s.pdf?.destroy();
      s.pdf = null;
      s.docs.clear();
      s.shown = [];
      // A dispatched write can have committed even if its response was lost.
      if (s.changing && s.key === scope()) revoke(s.changing);
    }
    function current(s) {
      if (active !== s) return false;
      if (scope() === s.key) return true;
      close();
      return false;
    }
    function listen(el, event, handler) {
      const s = active;
      el.addEventListener(event, e => {
        if (current(s) && !s.busy && host.contains(el)) return handler(e);
      });
    }
    function button(text, click, kind = "") {
      const el = node("button", text, "button " + kind);
      el.type = "button";
      listen(el, "click", click);
      return el;
    }
    function screen(s) {
      s.resetScan?.(); s.resetScan=null;
      const box = node("div", "", "coach-documents");
      host.replaceChildren(box);
      s.box = box;
      s.shown = [];
      note("");
      return box;
    }
    function reset(s, message) {
      s.pdf?.destroy();
      s.pdf = null;
      screen(s).append(node("p", message), button("重新读取个人库", open));
      note(message);
    }
    async function request(s, body, show) {
      if (!current(s) || s.busy) return;
      s.busy = s.box.inert = true;
      s.changing = body?.id && body.op !== "grant" ? body.id : null;
      const options = {method:"GET", signal:s.abort.signal, cache:"no-store", redirect:"error"};
      if (body) Object.assign(options, {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...body, scope:s.key})});
      note(body?.op === "search" ? "正在查找片段…" : "正在核对个人库…");
      try {
        const data = await api(path, options);
        if (!current(s)) return;
        if (data.scope !== undefined && data.scope !== s.key) { close(); return; }
        const docs = catalog(data);
        const changed = s.changing;
        if (body?.op === "save" && (!docs.has(data.saved) || docs.get(data.saved).enabled ||
            (body.id && (body.id !== data.saved || docs.get(data.saved).version !== s.docs.get(body.id).version + 1)))) {
          throw new Error();
        }
        if (body?.id) {
          const updated = docs.get(body.id);
          if (body.op === "drop" ? !!updated : !updated || updated.revision === body.revision ||
              updated.enabled !== (body.op === "grant")) throw new Error();
        }
        s.changing = null;
        for (const old of s.docs.values()) {
          if ((old.id === changed || old.enabled) && docs.get(old.id)?.revision !== old.revision) revoke(old.id);
        }
        if (!current(s)) return;
        s.docs = docs;
        show(data);
      } catch (error) {
        if (!current(s)) return;
        const changed = s.changing;
        s.changing = null;
        if (changed) revoke(changed);
        if (!current(s)) return;
        if ([401,403].includes(error.status)) {
          close();
          note("登录已变化，请重新打开资料面板。");
        } else {
          reset(s, error.status === 409 ? "文档版本或授权已变化，请重新核对。" :
            "暂时无法确认个人库状态，请重新读取后核对。");
        }
      } finally {
        if (current(s)) s.busy = s.box.inert = false;
      }
    }
    function open() {
      close();
      const key = scope();
      if (!key) { note("请登录后再打开个人库。"); return; }
      const s = active = {key, abort:new AbortController(), docs:new Map()};
      screen(s).append(node("p", "正在读取个人库…"));
      return request(s, null, () => library(s));
    }

    function picker(s, target) {
      const input = field("file", target ? "选择新版文件" : "选择文档");
      input.accept = ".pdf,.md,.txt";
      input.hidden = true;
      listen(input, "change", () => {
        const file = input.files[0];
        input.value = "";
        if (file) return read(s, file, target);
      });
      const pick = button(target ? "更新版本" : "添加文档", () => input.click(), target ? "" : "primary");
      pick.disabled = !target && s.docs.size >= 20;
      return [pick, input];
    }
    function library(s, message = "") {
      s.pdf?.destroy();
      s.pdf = null;
      const box = screen(s);
      s.shown = [...s.docs.values()].filter(doc => doc.enabled);
      box.append(row(node("strong", "我的文档 · " + s.docs.size + " / 20"), ...picker(s)),
        node("p", "PDF、MD 或 TXT，单份最多 5 MiB、12 万字。先在本机核对，只保存标题和文字。"));
      if (!s.docs.size) {
        box.append(node("p", "还没有文档。保存后可逐份授权搜索，只有选中的片段会加入本次资料。", "cd-hint"));
        return;
      }
      const selected = new Map();
      const count = node("span", "", "cd-count");
      const query = field("search", "查找关键词");
      query.placeholder = "输入关键词，留空浏览";
      const results = node("div", "", "cd-results");
      const search = button("查找片段", find, "primary");
      function refresh() {
        count.textContent = "已选 " + selected.size + " / 5";
        results.replaceChildren();
        search.disabled = !selected.size;
        note("");
      }
      function find() {
        const allow = [...selected.values()];
        const term = query.value.trim();
        if (!allow.length || allow.length > 5) return note("请先勾选 1 至 5 份已授权文档。");
        if (chars(term) > 120 || unsafe(term) || (term && !/[\u3400-\u9fffa-z0-9_+#.-]/i.test(term))) {
          return note("请用 120 字以内的脱敏中文或英文关键词查找。");
        }
        results.replaceChildren();
        return request(s, {op:"search", query:term, allow}, data => {
          if (!stillEnabled(s.shown, data.documents)) {
            return library(s, "搜索范围已变化，请重新勾选。");
          }
          const hits = excerpts(data.hits, allow, s.docs);
          note(hits.length ? "已找到 " + hits.length + " 个片段，请核对出处。" : "没有找到片段，试试其他关键词。");
          results.append(node("strong", hits.length ? "查找结果 · " + hits.length : "没有匹配的片段"));
          for (const hit of hits) {
            const item = node("div", "", "cd-hit");
            const add = button("加入本次资料", () => {
              if (!choose({...hit}) || !current(s)) return;
              add.disabled = true;
              add.textContent = "已加入本次资料";
            });
            const lines = hit.start === hit.end ? hit.start : hit.start + "–" + hit.end;
            item.append(node("strong", hit.title + " · v" + hit.version),
              node("small", "第 " + hit.page + " 页 · 第 " + lines + " 行"),
              node("div", hit.text, "cd-text"), add);
            results.append(item);
          }
        });
      }
      listen(query, "input", refresh);
      listen(query, "keydown", e => {
        if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); return find(); }
      });
      const bar = row(query, search);
      bar.className += " cd-search";
      box.append(row(node("strong", "勾选本次搜索范围"), count), bar, results);
      for (const doc of s.docs.values()) {
        const item = node("div", "", "cd-item");
        const check = field("checkbox", "搜索范围 · " + doc.title);
        check.disabled = !doc.enabled;
        listen(check, "change", () => {
          if (check.checked && selected.size >= 5) {
            check.checked = false;
            return note("每次最多选择 5 份文档。");
          }
          if (check.checked) selected.set(doc.id, ref(doc)); else selected.delete(doc.id);
          refresh();
        });
        const meta = node("div", "", "cd-meta");
        meta.append(node("strong", doc.title), node("small", doc.kind.toUpperCase() + " · " + doc.pages +
          " 页 · v" + doc.version + (doc.enabled ? " · 已授权" : " · 未授权")));
        const label = node("label", "", "cd-check");
        label.append(check, meta);
        item.append(label, row(button(doc.enabled ? "撤销授权" : "授权搜索",
          () => confirm(s, doc, doc.enabled ? "revoke" : "grant")), ...picker(s, doc),
          button("删除", () => confirm(s, doc, "drop"), "cd-delete")));
        box.append(item);
      }
      refresh();
      note(message || "仅搜索本次勾选的已授权文档。");
    }

    function confirm(s, doc, op) {
      const box = screen(s);
      const grant = op === "grant";
      const lines = {
        grant:"授权后，仍需每次勾选才能在本站搜索。片段由你逐条选取。",
        revoke:"撤销后将移除本次选中的相关片段，已保存的文档仍会保留。",
        drop:"将永久删除这份文档和相关搜索授权，移除本次选中的相关片段。"
      };
      const labels = {grant:"确认授权", revoke:"确认撤销", drop:"确认删除"};
      const success = {grant:"已授权，请勾选搜索范围。", revoke:"已撤销授权。", drop:"已删除文档。"};
      box.append(node("strong", doc.title + " · v" + doc.version), node("p", lines[op]));
      const agree = field("checkbox", "同意授权搜索");
      const submit = button(labels[op], () => {
        if (grant && !agree.checked) return;
        return request(s, {op, ...ref(doc), ...(grant ? {consent:true} : {})}, () => library(s, success[op]));
      }, op === "drop" ? "cd-delete" : "primary");
      if (grant) {
        submit.disabled = true;
        listen(agree, "change", () => { submit.disabled = !agree.checked; });
        box.append(labelFor(agree, "我同意本站在我勾选时搜索这个版本的文字。"));
      }
      box.append(row(button("取消", () => library(s)), submit));
    }

    async function read(s, file, target) {
      const kind = file.name.split(".").at(-1).toLowerCase();
      if (!file.name.includes(".") || !kinds.includes(kind) || !file.size || file.size > 5 * 1024 * 1024) {
        return note("请选择不超过 5 MiB 的 PDF、MD 或 TXT 文件。");
      }
      const box = screen(s);
      box.append(node("p", "正在本机读取文字…"), button("取消读取", () => library(s)));
      const valid = () => current(s) && s.box === box;
      let pages;
      try {
        if (kind === "pdf") {
          const pdf = await window.ForgeCoachPDF.parse(file);
          if (!valid()) { pdf.destroy(); return; }
          s.pdf = pdf;
          pages = pdf.pages.map(({page, text, columns, needsOCR}) => ({page, text, columns, needsOCR}));
          if (!pages.length || pages.length > 20 || pages.some((p,i) => !Number.isInteger(p.page) ||
              p.page > 20 || p.page <= (pages[i-1]?.page ?? 0) || typeof p.text !== "string")) throw new Error();
        } else {
          const data = await file.arrayBuffer();
          if (!valid()) return;
          const text = new TextDecoder("utf-8", {fatal:true}).decode(data).replace(/\r\n?/g, "\n");
          if (text.length > 2 * maxChars || !text.trim() || markup.test(normalize(text))) throw new Error();
          pages = [{page:1, text}];
        }
      } catch {
        if (valid()) library(s, kind === "pdf" ? "请检查 PDF 是否完整、未加密且不超过 20 页。" :
          "请使用非空的 UTF-8 纯文本，去掉 HTML 标签与控制字符。");
        return;
      }
      if (pages.reduce((n, p) => n + chars(p.text), 0) > maxChars) {
        return library(s, "每份文档最多 12 万字，请精简后重新选择。");
      }
      const name = file.name.slice(0, file.name.lastIndexOf(".")).trim();
      preview(s, target, kind, target?.title ?? (titleOK(name) ? name : ""), pages);
    }

    function preview(s, target, kind, name, pages) {
      const box = screen(s);
      const title = field("text", "文档标题");
      title.value = name;
      title.placeholder = "输入脱敏标题";
      box.append(row(node("strong", target ? "更新版本 · v" + (target.version + 1) : "保存前核对"),
        button("取消", () => library(s))), node("strong", "文档标题"), title);
      if (target) box.append(node("p", "更新将替换旧版文字，关闭搜索授权并移除已选旧片段。", "cd-hint"));
      const missing = pages.filter(p => p.needsOCR || !p.text.trim()).map(p => p.page);
      if (missing.length) box.append(node("p", "第 " + missing.join("、") +
        " 页可能缺字或为扫描件，可在原页识别文字或手动补充。", "cd-hint"));
      if (pages.some(p => p.columns)) box.append(node("p", "已尝试按栏提取，请核对分栏顺序。"));
      const area = field("textarea", "待保存文字");
      const warning = node("p", "", "cd-hint");
      const amount = node("span", "", "cd-count");
      const agree = field("checkbox", "同意保存文字");
      const submit = button(target ? "确认更新" : "确认保存", () => {
        if (!agree.checked || !validate()) return;
        return request(s, {op:"save", consent:true, title:title.value.trim(), kind,
          pages:pages.map(({page,text}) => ({page,text})), ...(target ? ref(target) : {})},
        () => library(s, "已保存。搜索默认关闭，需要时请单独授权。"));
      }, "primary");
      let index = 0;
      const select = node("select");
      select.setAttribute("aria-label", "核对页码");
      const original = node("details");
      const caption = node("summary"), canvas = node("canvas");
      original.append(caption, canvas);
      function validate() {
        const size = pages.reduce((n, p) => n + chars(p.text), 0);
        const whole = pages.map(p => p.text).join("\n");
        const bad = size <= maxChars && pages.find(p => unsafe(p.text));
        amount.textContent = size + " / " + maxChars + " 字";
        const issue = !titleOK(title.value.trim()) ? "请填写 1 至 100 字的脱敏标题，去掉路径。" :
          size > maxChars ? "文字超过 12 万字，请精简。" :
          !whole.trim() ? "没有可保存的文字，请手动补充。" :
          bad ? "请核对第 " + bad.page + " 页，去除个人信息、凭据或标签。" :
          unsafe(whole) ? "请核对跨页内容，去除个人信息、凭据或标签。" : "";
        warning.textContent = issue;
        warning.hidden = !issue;
        agree.disabled = !!issue;
        submit.disabled = !!issue || !agree.checked;
        return !issue;
      }
      function edit() {
        pages[index].text = area.value;
        agree.checked = false;
        validate();
      }
      function pageAt(i) {
        s.resetScan?.();
        index = i;
        area.value = pages[i].text;
        original.open = false;
        canvas.width = canvas.height = 0;
        caption.textContent = "对照第 " + pages[i].page + " 页原件";
      }
      if (s.pdf) {
        for (const p of pages) {
          const item = node("option", "第 " + p.page + " 页" + (missing.includes(p.page) ? " · 待核对" : ""));
          item.value = String(p.page);
          select.append(item);
        }
        listen(select, "change", () => pageAt(select.selectedIndex));
        listen(original, "toggle", async () => {
          if (!original.open) return;
          const shown = index;
          try {
            await s.pdf.render(pages[index].page, canvas);
            if (current(s) && s.box===box && index===shown && original.open && !s.resetScan) {
              s.resetScan=window.ForgeScan.attach(original, canvas, "追加到本页文字", text=>{
                if (!current(s) || s.box!==box) return false;
                area.value=[area.value.trimEnd(),text].filter(Boolean).join("\n");
                edit();area.focus();
              });
            }
          }
          catch {
            if (current(s) && s.box === box && index === shown) note("预览失败，请对照本机原件。");
          }
        });
        box.append(row(select, original));
      }
      listen(area, "input", edit);
      listen(title, "input", edit);
      listen(agree, "change", validate);
      box.append(row(node("strong", "待保存文字"), amount), area, warning,
        labelFor(agree, "我已核对并同意将以上标题和文字保存到本站个人库。原件留在本机。"), submit);
      pageAt(0);
      validate();
    }

    return {open, close, unchanged};
  }
  window.ForgeDocuments = Object.freeze({mount});
})();
