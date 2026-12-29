(() => {
  "use strict";

  const get = id => document.getElementById(id);
  const languageNames = {
    plaintext: "纯文本", python: "Python", java: "Java", cpp: "C++", c: "C",
    go: "Go", javascript: "JavaScript", typescript: "TypeScript", rust: "Rust", kotlin: "Kotlin", sql: "SQL"
  };


  // 显示时压缩行首缩进：4 个空格压成 2 个，层级仍可辨认，但少占行宽，减少长行被缩进挤成两行。
  function compactIndent(source) {
    return source.split("\n").map(line => {
      const match = line.match(/^[ \t]+/);
      if (!match) return line;
      const rest = line.slice(match[0].length);
      if (!rest) return "";
      const width = match[0].replace(/\t/g, "    ").length;
      return " ".repeat(Math.max(1, Math.ceil(width / 2))) + rest;
    }).join("\n");
  }

  const answerPattern = /[a-zA-Zａ-ｚＡ-Ｚ]+/g;

  function cleanAnswer(value) {
    return (String(value).match(answerPattern) || []).join("").normalize("NFKC").toUpperCase();
  }

  // 新格式每行一题，空行表示“这题暂不知道答案”；同时兼容旧的空格/逗号分隔输入。
  function parseAnswers(raw) {
    const text = String(raw ?? "");
    if (!text) return [];
    if (text.includes("\n")) {
      return text.replace(/\r\n?/g, "\n").split("\n").map(cleanAnswer);
    }
    if (/[,，、;；]/.test(text)) {
      return text.split(/[,，、;；]/).map(cleanAnswer);
    }
    if (!text.trim()) return [];
    return (text.match(answerPattern) || []).map(cleanAnswer);
  }

  function renderAnswers(raw) {
    const groups = get("answer-groups");
    const answers = parseAnswers(raw);
    const fragment = document.createDocumentFragment();
    for (let start = 0; start < answers.length; start += 5) {
      const group = document.createElement("ol");
      group.className = "answer-group";
      group.start = start + 1;
      const end = Math.min(start + 5, answers.length);
      group.setAttribute("aria-label", `第 ${start + 1} 至 ${end} 题`);
      for (let i = start; i < end; i++) {
        const item = document.createElement("li");
        item.className = "answer-item" + (answers[i] ? "" : " blank");
        item.setAttribute("aria-label", `第 ${i + 1} 题${answers[i] ? "，答案 " + answers[i] : "，未填写"}`);
        const number = document.createElement("span");
        number.className = "answer-number";
        number.textContent = String(i + 1);
        const value = document.createElement("span");
        value.className = "answer-value";
        value.textContent = answers[i] || "—";
        item.append(number, value);
        group.append(item);
      }
      fragment.append(group);
    }
    groups.replaceChildren(fragment);
    groups.hidden = answers.length === 0;
    const label = answers.length ? `共 ${answers.length} 题` : "";
    const count = get("answer-count");
    if (count.textContent !== label) count.textContent = label;
    return answers.length;
  }

  function mountReader() {
    const reader = get("reader");
    const sheet = get("sheet");
    const fontKey = "hot100.codeFocus.fontSize";
    const mobile = matchMedia("(max-width: 600px)");
    let originalSource, originalSyntax;
    mobile.addEventListener("change", () => renderCode(originalSource, originalSyntax));
    let rows = [];
    let size = 16;
    let autoFit = true;
    let autoFitPasses = 0;
    let fitLow = 14;
    let fitHigh = 0;
    let frame = 0;

    function setSize(next, manual = false) {
      if (manual) autoFit = false;
      size = Math.max(12, Math.min(32, next));
      document.documentElement.style.setProperty("--code-size", size + "px");
      get("size-value").textContent = size + " px";
      get("smaller").disabled = size === 12;
      get("larger").disabled = size === 32;
      queueLayout();
    }

    // A highlighted string can span several original lines. Walk its text nodes
    // and carry token classes across newlines, keeping one readable row per line.
    function renderCode(source, syntax) {
      originalSource = source;
      originalSyntax = syntax;
      if (!source) {
        rows = [];
        sheet.replaceChildren();
        return;
      }
      const normalized = source.replace(/\r\n?/g, "\n");
      const text = mobile.matches ? normalized : compactIndent(normalized);
      const highlighter = window.hljs;
      if (syntax === "auto" && highlighter && text.length <= 120000) {
        const subset = Object.keys(languageNames).filter(name => name !== "plaintext" && highlighter.getLanguage(name));
        syntax = highlighter.highlightAuto(text.slice(0, 4096), subset).language || "plaintext";
      }
      let highlighted = null;
      if (highlighter && highlighter.getLanguage(syntax) && syntax !== "plaintext" && text.length <= 120000) {
        const template = document.createElement("template");
        template.innerHTML = highlighter.highlight(text, { language: syntax, ignoreIllegals: true }).value;
        highlighted = template.content;
      }
      rows = [];
      let lineText;
      // These grammars leave ordinary calls and many operators as unscoped text.
      // Keep the extra spans within typical snippets; large pastes retain native scopes.
      const accentCalls = (syntax === "python" || syntax === "java") && text.length <= 32000;
      // Consume other words whole so an identifier suffix cannot masquerade as a call.
      const callOrOperator = /([$_\p{ID_Start}][$_\p{ID_Continue}]*)(?=[ \t]*\()|([!%&*+\-/<=>^|~]+)|[$_\p{ID_Continue}]+/gu;
      function newLine() {
        const row = document.createElement("div");
        row.className = "code-line";
        row.dataset.line = String(rows.length + 1);
        lineText = document.createElement("span");
        lineText.className = "line-text";
        row.append(lineText);
        rows.push(row);
      }
      function appendText(value, classes) {
        const pieces = value.split("\n");
        pieces.forEach((piece, index) => {
          if (index) newLine();
          if (!piece) return;
          if (!classes) { lineText.append(piece); return; }
          const span = document.createElement("span");
          span.className = classes;
          span.textContent = piece;
          lineText.append(span);
        });
      }
      function walk(node, classes) {
        if (node.nodeType === Node.TEXT_NODE) {
          const value = node.data;
          if (accentCalls && (!classes || classes === "hljs-params")) {
            let offset = 0;
            for (const match of value.matchAll(callOrOperator)) {
              if (!match[1] && !match[2]) continue;
              appendText(value.slice(offset, match.index), classes);
              appendText(match[0], match[1] ? "hljs-title function_" : "hljs-operator");
              offset = match.index + match[0].length;
            }
            appendText(value.slice(offset), classes);
          } else {
            appendText(value, classes);
          }
          return;
        }
        const nested = node.nodeName === "SPAN" ? node.className || classes : classes;
        for (const child of node.childNodes) walk(child, nested);
      }
      newLine();
      if (highlighted) walk(highlighted, "");
      else appendText(text, "");
      const col = document.createElement("div");
      col.className = "code-column";
      for (const row of rows) col.append(row);
      sheet.replaceChildren(col);
      sheet.style.setProperty("--gutter", (String(rows.length).length + .5) + "ch");
      get("syntax").textContent = languageNames[syntax] || "纯文本";
      get("line-count").textContent = rows.length + " 行";
      // 新发布可能更长：重新启用自适应，避免手动放大的字号把新增行裁掉。
      autoFit = true;
      autoFitPasses = 0;
      fitLow = 14;
      fitHigh = 0;
      layout();
    }

    // Balance by rendered height. A wrapped 200-character line and an empty line
    // occupy different space; both must stay intact when the next column starts.
    function partition(heights, count) {
      let remaining = heights.reduce((sum, h) => sum + h, 0);
      const ends = [];
      let start = 0;
      let tallest = 0;
      for (let c = 0; c < count; c++) {
        const left = count - c;
        const limit = heights.length - left + 1;
        const target = remaining / left;
        let end = start;
        let used = 0;
        while (end < limit) {
          const next = heights[end];
          if (left > 1 && end > start && Math.abs(used - target) <= Math.abs(used + next - target)) break;
          used += next;
          end++;
        }
        ends.push(end);
        tallest = Math.max(tallest, used);
        remaining -= used;
        start = end;
      }
      return { ends, tallest };
    }

    function layout(depth = 0) {
      if (reader.hidden || !rows.length) return;
      const style = getComputedStyle(sheet);
      const width = sheet.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const gap = parseFloat(style.columnGap);
      // 平板/笔记本默认固定 3 栏，让字号尽量放大；窄屏再退回 2/1 栏。
      const desiredColumns = mobile.matches ? 1 : window.innerWidth >= 700 ? 3 : 2;
      const columns = Math.max(1, Math.min(desiredColumns, rows.length));
      sheet.style.setProperty("--columns", columns);
      const best = partition(rows.map(row => row.getBoundingClientRect().height), columns);
      let start = 0;
      const changed = sheet.children.length !== columns || best.ends.some((end, i) => sheet.children[i]?.lastElementChild !== rows[end - 1]);
      if (changed) {
        const fragment = document.createDocumentFragment();
        for (const end of best.ends) {
          const col = document.createElement("div");
          col.className = "code-column";
          for (; start < end; start++) col.append(rows[start]);
          fragment.append(col);
        }
        sheet.replaceChildren(fragment);
      }
      get("column-status").textContent = columns === 1 ? "单栏" : columns + " 栏 · 从左列向右读";

      // 按可用高度做有界二分：fitLow 是已知能放下的字号，fitHigh 是已知放不下的字号，
      // 逐步逼近“最大可容纳字号”，避免一次按比例放大后因换行而溢出。
      if (autoFit && autoFitPasses < 16 && window.innerWidth > 600) {
        let contentBottom = 0;
        for (const column of Array.from(sheet.children)) {
          const lines = column.querySelectorAll('.code-line');
          if (lines.length) {
            contentBottom = Math.max(contentBottom, lines[lines.length - 1].getBoundingClientRect().bottom);
          }
        }
        const paddingTop = parseFloat(style.paddingTop);
        const paddingBottom = parseFloat(style.paddingBottom);
        const sheetTop = sheet.getBoundingClientRect().top + paddingTop;
        const used = contentBottom ? contentBottom - sheetTop : 0;
        const space = sheet.clientHeight - paddingTop - paddingBottom;
        const lineHeight = parseFloat(style.lineHeight) || size * 1.6;
        let wrapped = 0;
        for (const row of sheet.querySelectorAll('.code-line')) {
          if (row.getBoundingClientRect().height > lineHeight * 1.25) wrapped += 1;
        }
        let next = size;
        if (used > space + 1 || wrapped > 0) {
          fitHigh = size;
          next = fitLow > 0 ? (fitLow + fitHigh) / 2 : Math.max(14, size * space / used);
        } else {
          fitLow = size;
          if (fitHigh > 0) {
            next = fitHigh - fitLow <= 0.5 ? fitLow : (fitLow + fitHigh) / 2;
          } else if (used < space * 0.90 && size < 32) {
            next = Math.min(32, size * space / used * 0.96);
          } else {
            autoFitPasses = 16;
          }
        }
        next = Math.max(12, Math.min(32, Math.round(next * 2) / 2));
        if (Math.abs(next - size) >= 0.5) {
          size = next;
          document.documentElement.style.setProperty("--code-size", size + "px");
          get("size-value").textContent = (Number.isInteger(size) ? size : size.toFixed(1)) + " px";
          get("smaller").disabled = size <= 12;
          get("larger").disabled = size >= 32;
          autoFitPasses += 1;
          layout(0);
          return;
        }
        autoFitPasses = 16;
      }
    }

    function queueLayout() {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(function () { layout(0); });
    }

    try {
      const stored = Number.parseInt(localStorage.getItem(fontKey), 10);
      if (Number.isFinite(stored)) size = stored;
    } catch { /* Use the initial size. */ }
    setSize(size);
    for (const [id, delta] of [["smaller", -1], ["larger", 1]]) {
      get(id).addEventListener("click", () => {
        setSize(size + delta, true);
        try { localStorage.setItem(fontKey, String(size)); } catch { /* Size still applies in memory. */ }
      });
    }
    window.addEventListener("resize", function () { autoFitPasses = 0; fitLow = 12; fitHigh = 0; queueLayout(); });
    function refit() {
      autoFitPasses = 0;
      fitLow = 12;
      fitHigh = 0;
      queueLayout();
    }
    window.addEventListener("load", refit);
    const answerStrip = get("answer-strip");
    if (answerStrip && window.ResizeObserver) new ResizeObserver(refit).observe(answerStrip);
    document.fonts?.ready.then(refit);
    return renderCode;
  }

  window.CodeFocusDisplay = { mountReader, renderAnswers, parseAnswers };
})();
