// Browser subset of the reader's MathMLParser (scripts/build/build_html_site.py).
// No TeX execution, extensions, HTML strings, remote assets or model-defined attributes.
(function () {
  "use strict";

  const symbols = {
    "times": "×", "cdot": "·", "oplus": "⊕", "rightarrow": "→", "to": "→",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "implies": "⇒",
    "alpha": "α", "Sigma": "Σ", "sum": "∑", "infty": "∞", "neq": "≠",
    "in": "∈", "notin": "∉", "mid": "|", "lvert": "|", "rvert": "|",
    "lVert": "‖", "rVert": "‖", "approx": "≈", "partial": "∂", "nabla": "∇",
    "prod": "∏", "Pi": "Π", "Delta": "Δ", "delta": "δ", "mu": "μ",
    "lambda": "λ", "theta": "θ", "sigma": "σ", "beta": "β", "gamma": "γ",
    "omega": "ω", "varepsilon": "ε", "varphi": "φ", "phi": "φ", "rho": "ρ",
    "tau": "τ", "eta": "η", "kappa": "κ", "pi": "π", "epsilon": "ε",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉", "cdots": "⋯",
    "dots": "…", "ne": "≠", "equiv": "≡", "subseteq": "⊆", "cup": "∪",
    "cap": "∩", "propto": "∝", "perp": "⊥", "odot": "⊙", "otimes": "⊗",
    "varnothing": "∅", "sim": "∼", "top": "⊤", "leftarrow": "←", "leftrightarrow": "↔",
    "vdots": "⋮", "ddots": "⋱"
  };
  const functions = new Set(["arg","cos","det","dim","exp","gcd","ker","ln","log","max","min","sin","tan"]);

  function compile(raw, budget) {
    const block = raw.startsWith("\\[") || raw.startsWith("$$");
    const cut = !block && raw[0] === "$" ? 1 : 2;
    const body = raw.slice(cut, -cut);
    // Only one complete display environment is supported. Keep all other
    // commands, groups, operator names and limits identical to inline math.
    const aligned = block && /^\s*\\begin\{aligned\}([\s\S]*)\\end\{aligned\}\s*$/.exec(body);
    const src = aligned ? aligned[1] : body;
    let pos = 0;
    function check(ok) {
      if (!ok) throw new SyntaxError("Unsupported equation");
    }
    function node(tag, ...children) {
      check(--budget.nodes >= 0);
      const element = document.createElementNS("http://www.w3.org/1998/Math/MathML", tag);
      element.append(...children); // String arguments are always text nodes.
      return element;
    }
    function skip() {
      while (pos < src.length && /\s/.test(src[pos])) pos++;
    }
    function group(depth) {
      skip();
      check(src[pos++] === "{");
      const body = row(depth + 1);
      check(src[pos++] === "}");
      return body;
    }
    function command(depth) {
      const match = /^[a-zA-Z]+|^./u.exec(src.slice(++pos));
      check(match);
      const name = match[0];
      pos += name.length;
      if (Object.hasOwn(symbols, name)) {
        const symbol = symbols[name];
        return node(/\p{L}/u.test(symbol) ? "mi" : "mo", symbol);
      }
      if (functions.has(name)) return node("mi", name);
      if (/^[%$#_{}&|]$/.test(name)) return node("mo", name);
      if (["left", "right", "big", "bigl", "bigr", "Big", "Bigl", "Bigr"].includes(name)) {
        check(depth < 20);
        return atom(depth + 1);
      }
      if ([" ", ",", ":", ";", "quad", "qquad"].includes(name)) {
        const space = node("mspace");
        space.setAttribute("width", name === "quad" ? "1em" : name === "qquad" ? "2em" : ".2em");
        return space;
      }
      if (["frac", "dfrac", "tfrac"].includes(name)) return node("mfrac", group(depth), group(depth));
      if (name === "sqrt") return node("msqrt", group(depth));
      if (name === "boxed") {
        const box = group(depth);
        box.setAttribute("class", "math-box");
        return box;
      }
      if (["text", "mathrm", "operatorname"].includes(name)) {
        skip();
        const arg = /^\{([^{}\\]*)\}/.exec(src.slice(pos));
        check(arg);
        pos += arg[0].length;
        return node("mtext", arg[1]);
      }
      throw new SyntaxError("Unsupported command");
    }
    function atom(depth, script = false) {
      skip();
      const c = src[pos];
      check(c && !"}^_$".includes(c));
      if (c === "{") return group(depth);
      if (c === "\\") return command(depth);
      const number = (script ? /^\d/ : /^\d+(?:\.\d+)?/).exec(src.slice(pos));
      if (number) {
        pos += number[0].length;
        return node("mn", number[0]);
      }
      const char = String.fromCodePoint(src.codePointAt(pos));
      pos += char.length;
      return node(/\p{L}/u.test(char) ? "mi" : "mo", char === "-" ? "−" : char === "'" ? "′" : char);
    }
    function row(depth, cell = false) {
      check(depth <= 20);
      const result = node("mrow");
      skip();
      while (pos < src.length && src[pos] !== "}") {
        if (cell && (src[pos] === "&" || src.startsWith("\\\\", pos))) break;
        // In top-level aligned cells, "{}" beside an operator is a TeX
        // spacing hint ("={}&..." or "&{}+..."), never an empty argument.
        if (cell && src.startsWith("{}", pos) &&
            (result.lastElementChild?.localName === "mo" || /^[+\-=]/.test(src.slice(pos + 2)))) {
          pos += 2;
          skip();
          continue;
        }
        const base = atom(depth);
        let sub, sup;
        skip();
        while (src[pos] === "^" || src[pos] === "_") {
          if (src[pos++] === "^") {
            check(!sup);
            sup = atom(depth, true);
          } else {
            check(!sub);
            sub = atom(depth, true);
          }
          skip();
        }
        if (sub && sup) result.append(node("msubsup", base, sub, sup));
        else if (sub || sup) result.append(node(sub ? "msub" : "msup", base, sub || sup));
        else result.append(base);
      }
      check(cell || result.childElementCount);
      return result;
    }
    function alignedTable() {
      const table = node("mtable");
      // Read separators only between top-level atoms. Splitting the raw
      // string on '&' would corrupt escaped ampersands and text groups.
      skip();
      while (pos < src.length) {
        check(table.childElementCount < 12);
        const line = node("mtr");
        // Up to three right/left pairs per line. In "a&=b && note" the
        // empty third cell keeps the note aligned with the other rows.
        for (;;) {
          check(line.childElementCount < 6);
          const left = row(0, true);
          line.append(node("mtd", left));
          if (src[pos] !== "&") {
            check(line.childElementCount === 1 && left.childElementCount);
            break;
          }
          // A relation at the column boundary otherwise gets different
          // trailing space when it appears alone on a continuation line.
          if (left.lastElementChild?.localName === "mo") left.lastElementChild.setAttribute("rspace", "0");
          pos++;
          const right = row(0, true);
          check(right.childElementCount);
          line.append(node("mtd", right));
          if (src[pos] !== "&") break;
          pos++;
        }
        table.append(line);
        if (pos === src.length) break;
        check(src.startsWith("\\\\", pos));
        pos += 2;
        skip();
        check(src[pos] !== "["); // No optional style or size parameters.
      }
      check(table.childElementCount);
      return table;
    }
    check(body.length <= 2048 && !/[\p{Cf}\x00-\x08\x0b-\x1f]/u.test(body));
    const math = node("math", aligned ? alignedTable() : row(0));
    check(pos === src.length);
    math.setAttribute("display", block ? "block" : "inline");
    const wrap = document.createElement("span");
    wrap.className = block ? "coach-math coach-math-block" : "coach-math";
    wrap.dataset.tex = raw; // Preserve the original delimiters for “复制回答”.
    wrap.append(math);
    return wrap;
  }

  // Protect complete equations before Markdown handles pipes, list markers and underscores.
  // Fenced/inline code, Markdown links and escaped dollars take precedence.
  // A new opening delimiter ends a failed match so an unclosed expression cannot
  // consume a later one or repeatedly scan the rest of the answer.
  // Fences inside quoted Markdown must not expose its literal equations.
  const token = /^[ \t]*(`{3,})[^`\n]*(?:\n(?![ \t]*\1`*[ \t]*\r?$)[^\n]*)*(?:\n[ \t]*\1`*[ \t]*\r?$)?|`[^`\n]+`|\[[^[\]\n]+\]\([^\n)]*\)|\\[\\$]|(\\\[(?:(?!\\\[)[^`])*?\\\]|\\\((?:(?!\\\()[^`])*?\\\)|\$\$[^`$]+?\$\$|\$(?![\s$])[^`$\n]*?[^\s`$\\]\$(?![\d$]))/gm;

  function prepare(raw) {
    if (!window.MathMLElement || !/[\\$]/.test(raw) || raw.includes("\uE000")) return null;
    const parts = [];
    const budget = {nodes: 2000};
    let remaining = 8192;
    const source = raw.replace(token, (original, fence, equation) => {
      if (!equation || parts.length >= 48 || (remaining -= equation.length) < 0) return original;
      let part;
      try {
        part = compile(equation, budget);
      } catch (err) {
        if (!(err instanceof SyntaxError)) throw err;
        part = document.createTextNode(original);
      }
      return "\uE000" + (parts.push(part) - 1) + "\uE001";
    });
    return parts.length ? {source, mount: bubble => mount(bubble, parts)} : null;
  }

  function mount(bubble, parts) {
    const walker = document.createTreeWalker(bubble, NodeFilter.SHOW_TEXT);
    const targets = [];
    while (walker.nextNode()) {
      if (walker.currentNode.data.includes("\uE000")) targets.push(walker.currentNode);
    }
    for (const target of targets) {
      const chunks = target.data.split(/\uE000(\d+)\uE001/g);
      target.replaceWith(...chunks.map((item, i) => i % 2 ? parts[item] : item));
    }
  }

  window.ForgeCoachMath = {prepare};
})();
