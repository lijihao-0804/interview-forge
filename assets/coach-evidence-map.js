/* Local comparison of the selected cards. No source excerpts in the DOM or in callbacks. */
(function () {
  "use strict";
  const kinds = new Map([
    ["pdf", "简历"], ["manual", "补充"], ["code", "实现"],
    ["test", "测试"], ["doc", "文档"], ["document", "资料"], ["commit", "提交"], ["pull", "PR"]
  ]);
  const owners = new Set(["本人", "团队", "非本人", "待确认"]);
  const repository = new Set(["code", "test", "doc", "commit", "pull"]);
  const action = /本人|团队|我们|负责|参与|维护|设计|优化|开发|实现|改造|建设|验证|测试|检查|支持|使用|采用|完成|新增|模块|接口|功能|的|其中|通过|针对|关于|确认/g;
  const generic = /^(?:系统|平台|服务|项目|性能|数据|代码|结果|逻辑|问题|方案|指标|业务|方法|工具|工作|任务|单元|集成|自动化|需求|版本|文档|操作|用户|负责|时间|项目名称|开发|团队|测试|实现|test|assert|true|false|return|function|const|class|public|private|static|async|await|main|print|log|for|while|new|def|void|int|string|import|from|require|expect|describe|data|result|setup|value)$/i;
  const unsafe = /[<>@/\\\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]|\d{7}|姓名|联系|手机|电话|邮箱|住址|身份证|口令|密钥|密码|令牌|secret|password|token|api[_ -]?key|cookie|https?:|github_pat_|gh[pousr]_|sk-/i;
  const metric = /(?:[pP]\d{2,3}(?:延迟|耗时|响应时间)?|吞吐量?|[qQ][pP][sS]|延迟|时延|耗时|响应时间|成功率|失败率|命中率|准确率|覆盖率|错误率|重复率|速度|容量|数量|用时|成本|占比)/;
  const measure = /^(.*?)(降低到|提升到|下降到|提高到|降至|升至|达到|降到|增至|变为|下降|降低|减少|提升|增加|提高|增长|为|是|=|[:：])?\s*([+-]?\d{1,6}(?:\.\d{1,4})?)\s*(%|％|毫秒|秒|ms|s|QPS|倍|次|条|个|MB|GB|小时|分钟|人|台)[。.]?$/;
  const name = s => typeof s === "string" && s.length <= 20 && !unsafe.test(s) &&
    /^(?:[\u3400-\u9fff][\u3400-\u9fffA-Za-z0-9_]{1,11}|[a-zA-Z][\u3400-\u9fffA-Za-z0-9_]{2,19})$/.test(s) && !generic.test(s);
  const title = /^(?:项目(?:名称|[一二三四五六七八\d])?\s*[:：、.]\s*)/;

  // Match whole short phrases or symbols, never arbitrary substrings.
  // A symbol found only in raw code is compared privately and never printed.
  function describe(row) {
    const {kind, owner} = row;
    const text = typeof row.text === "string" && row.text.length <= 1024 && !unsafe.test(row.text) ? row.text.trim() : "";
    const project = typeof row.project === "string" && row.project.length <= 64 && row.project.trim() ? row.project.trim().replace(title, "") :
      title.test(text) ? text.split(/[，,；;。]/, 1)[0].replace(title, "") : "";
    const terms = new Set(), symbols = new Set(), numbers = new Map();
    const add = term => { if (name(term) && !metric.test(term)) terms.add(term); };
    for (const part of text.split(/[，,；;。！？、]/)) {
      const m = measure.exec(part.trim());
      const phrase = (m ? m[1] : part).split(action).map(t => t.trim()).filter(Boolean);
      for (const term of phrase) {
        for (const word of term.match(/[a-zA-Z][\w]*|[\u3400-\u9fff]+/g) || []) add(word);
      }
      if (!m || !phrase.length) continue;
      const label = phrase.at(-1).replace(/\s+/g, "");
      const what = label.match(metric)?.[0];
      const subject = what ? label.slice(0, label.indexOf(what)) : label;
      if (!name(label) || (!what && !m[2]) || /从|约|最多|至少|超过|低于|区间|不超过/.test(label)) continue;
      if (subject) add(subject);
      const unit = m[4].replace("％", "%").replace("毫秒", "ms").replace("秒", "s");
      const mode = /^(?:下降|降低|减少)$/.test(m[2]) ? "下降" :
        /^(?:提升|增加|提高|增长)$/.test(m[2]) ? "提升" : "";
      const key = [what && label.endsWith(what) ? what : label, mode, unit].join("/");
      // Two measurements in the same card may be a baseline and a result.
      numbers.set(key, numbers.has(key) ? null : {label:what || label, subject, value:Number(m[3]), unit, mode});
    }
    if (repository.has(kind) && typeof row.raw === "string") {
      for (const hit of row.raw.slice(0, 3000).matchAll(/\b([A-Za-z]\w*)\s*\(/g)) {
        if (name(hit[1])) symbols.add(hit[1]);
      }
    }
    const type = repository.has(kind) ? kinds.get(kind) :
      title.test(text) || (text && text === row.project) ? "项目" :
      /负责|分工|主导|参与|职责|牵头/.test(text) ? "职责" : kinds.get(kind);
    return {type, owner:owners.has(owner) ? owner : "待确认", terms, symbols, numbers, project};
  }

  function same(a, b, key) {
    return typeof a[key] === "string" && a[key].trim() !== "" && a[key] === b[key];
  }
  function provenance(a, b) {
    if (repository.has(a.kind) && repository.has(b.kind) && same(a,b,"repo") && same(a,b,"sha")
        && same(a,b,"repositoryRef")) {
      const [delta,file] = ["commit","pull"].includes(a.kind) ? [a,b] : [b,a];
      if (["commit","pull"].includes(delta.kind) && typeof file.path==="string" &&
          Array.isArray(delta.matched_paths) && delta.matched_paths.includes(file.path)) {
        return "同路径有相同新增行，来源待核";
      }
    }
    if (repository.has(a.kind) && repository.has(b.kind) && same(a,b,"repo") && same(a,b,"path")) {
      if (same(a,b,"sha") && /^(?:[a-f\d]{40}|[a-f\d]{64})$/i.test(a.sha)) return "同文件同提交";
      return "路径相同，版本待核";
    }
    if (a.kind === "document" && b.kind === "document") {
      if (same(a,b,"id") && same(a,b,"revision")) return "同资料同版本";
      if (same(a,b,"title")) return "同名资料，版本待核";
    }
    return "";
  }

  function relate(a, b, left, right) {
    const source = provenance(left, right);
    const fixed = source === "同文件同提交" || source === "同资料同版本";
    const different = a.project && b.project && a.project !== b.project;
    const project = !different && ((a.project && a.project === b.project) ||
      a.terms.has(b.project) || b.terms.has(a.project)) ? a.project || b.project : "";
    const common = [...a.terms].filter(t => t !== project && b.terms.has(t));
    const word = common.concat([...a.terms].filter(t => b.symbols.has(t)), [...b.terms].filter(t => a.symbols.has(t)))
      .sort((x,y) => y.length-x.length)[0];
    const symbol = [...a.symbols].some(s => b.symbols.has(s));
    const reasons = [];
    if (source) reasons.push(source);
    if (different) {
      if (!source) return;
      reasons.push("项目名不同");
    } else {
      if (word || symbol) reasons.push(word ? "同对象候选「"+word+"」" : "同名符号，对象待核");
      if (project && project !== word) reasons.push(name(project) ? "项目同名「"+project+"」" : "项目同名");
    }
    if (!reasons.length) return;
    // A shared file alone cannot align two metrics. Compare only a matching
    // subject/label, direction and unit. The user still has to check scope.
    let difference;
    if (!different && (common.length || (project && !a.terms.size && !b.terms.size))) {
      for (const [key, x] of a.numbers) {
        const y = b.numbers.get(key);
        if (!x || !y || x.value === y.value || (x.subject && !common.includes(x.subject)) ||
            (y.subject && !common.includes(y.subject)) || (x.subject && y.subject && x.subject !== y.subject)) continue;
        difference = [x.label+x.mode, x.value+x.unit, y.value+y.unit];
        break;
      }
    }
    return {fixed, reasons, difference, rank:difference ? 0 : word || symbol ? 1 : fixed ? 2 : 3};
  }

  function graph(rows) {
    const cards = rows.map(describe);
    const nodes = cards.map(({type, owner},i) => ({kind:kinds.get(rows[i].kind), type, owner, links:[]}));
    for (let i=0; i<cards.length; i++) {
      for (let j=i+1; j<cards.length; j++) {
        const edge = relate(cards[i], cards[j], rows[i], rows[j]);
        if (!edge) continue;
        nodes[i].links.push({...edge, j});
        const [label, from, to] = edge.difference || [];
        nodes[j].links.push({...edge, j:i, difference:label && [label,to,from]});
      }
    }
    for (const node of nodes) node.links.sort((a,b) => a.rank-b.rank || a.j-b.j);
    return nodes;
  }

  function el(tag, cls, text) {
    const item = document.createElement(tag);
    item.className = cls;
    if (text) item.textContent = text;
    return item;
  }

  function render(host, rows, {focus, prioritize, citations} = {}) {
    host.replaceChildren();
    if (!Array.isArray(rows) || !rows.length) return;
    if (rows.length > 8 || Array.from(rows).some(r => !r || !kinds.has(r.kind))) {
      host.append(el("div","em-notice","请核对来源，每次可对照 1 至 8 条依据。"));
      return;
    }
    // A question can cite sources even when their local terms do not overlap.
    // Keep that fact separate from inferred links and metric comparisons.
    const cited = new Set(Array.isArray(citations) ? citations : []);
    mount(host, graph(rows), focus, prioritize, cited);
  }

  function mount(host, cards, focus, prioritize, cited) {
    const root = el("section","forge-evidence-map");
    root.setAttribute("aria-label","项目证据关联");
    const top = el("div","em-head");
    const strip = el("div","em-nodes");
    const detail = el("div","em-detail");
    detail.setAttribute("aria-live","polite");
    detail.setAttribute("aria-atomic","true");
    const count = cards.reduce((n,c) => n+c.links.filter(e => e.difference).length, 0)/2;
    top.append(el("strong","","证据关联"), count
      ? el("span","em-warn",count+" 组数字待核") : el("span","","选择编号查看关联"));
    root.append(top);
    const refs = cards.flatMap((_, i) => cited.has(i+1) ? ["S"+(i+1)] : []);
    if (refs.length) root.append(el("div","em-receipt","本题引用 "+refs.join("、")));
    root.append(strip, detail);
    host.append(root);
    function button(action, label, i, click) {
      const b = el("button","em-"+action,label);
      b.type = "button";
      b.setAttribute("data-index",String(i));
      b.setAttribute("data-action",action);
      b.addEventListener("click", () => {
        if (root.isConnected && host.contains(root) && root.contains(b)) click(i);
      });
      return b;
    }
    const nodes = cards.map((card,i) => {
      const b = button("node","S"+(i+1)+" "+card.type, i, select);
      if (card.links.some(e => e.difference)) {
        b.setAttribute("data-check","true");
        b.setAttribute("aria-label",b.textContent+"，数字待核");
      }
      strip.append(b);
      return b;
    });
    function jump(i) {
      select(i);
      nodes[i].focus();
    }
    function select(i, expanded = false) {
      const card = cards[i], links = card.links;
      for (const [j, node] of nodes.entries()) {
        node.setAttribute("aria-pressed",String(i === j));
        node.setAttribute("data-related",String(links.some(e => e.j === j)));
      }
      const info = el("div","em-info");
      info.append(el("span","","S"+(i+1)+" "+card.kind+" · 标注 "+card.owner));
      if (typeof focus === "function") info.append(button("focus","回看原卡",i,focus));
      if (i && typeof prioritize === "function") info.append(button("prioritize","设为重点",i,prioritize));
      detail.replaceChildren(info);
      const group = el("div","em-links");
      for (const {j, fixed, reasons, difference} of links.slice(0, expanded ? links.length : 2)) {
        const link = button("link","",j,jump);
        link.setAttribute("data-source",fixed ? "fixed" : "candidate");
        link.append(el("b","","S"+(j+1)+" "+cards[j].type));
        const why = el("span","em-reasons",reasons.join(" · "));
        if (difference) {
          const [label, from, to] = difference;
          why.append(el("span","em-warn",label+" "+from+" / "+to+"，口径待核"));
        }
        link.append(why);
        group.append(link);
      }
      detail.append(group);
      if (links.length > 2) {
        const toggle = button("expand",expanded ? "收起关联" : "另有 "+(links.length-2)+" 条关联",i,() => {
          select(i,!expanded);
          detail.querySelector(".em-expand").focus();
        });
        toggle.setAttribute("aria-expanded",String(expanded));
        detail.append(toggle);
      }
      const tip = links.some(e => e.difference) ? "先核对采样时间、条件和单位。代码不能证明个人贡献。" :
        links.length ? "同名或同文件只作线索，请核实对象、职责和测试范围。" :
        cards.length > 1 ? "本页未匹配到共同名称或文件，请对照原卡核实。" : "再选一条依据，可对照实现、测试和数字。";
      detail.append(el("div","em-hint",tip));
    }
    select(0);
  }
  window.ForgeEvidenceMap = Object.freeze({render});
})();
