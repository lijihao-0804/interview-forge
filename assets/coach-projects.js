/* Pure, local source review. Suggestions never establish authorship. */
(function (root) {
  "use strict";
  const owners = ["待确认","本人","团队","非本人"];
  const projectLimit = 3200;
  function numbered(text) {
    const facts = text.split(/(?=【S)/u), labels = new Set();
    if (!facts.length || facts.length>8) return false;
    for (const fact of facts) {
      const m = /^【S([1-9][0-9]?)】(?:本人|团队|非本人|待确认)：([^【】\n]+)$/u.exec(fact);
      if (!m || !m[2].trim() || m[2] !== m[2].trim() || labels.has(m[1])) return false;
      labels.add(m[1]);
    }
    return true;
  }
  const fieldName = /(?:姓名|手机|工号|身份证|联系方式|出生日期|微信|邮箱(?:地址)?|护照|学号|电话|住址|地址|证件|银行卡|full\s*name|address|e-?mail(?:\s*address)?|mobile(?:\s*phone)?|phone)(?:号码?|\s*number)?/;
  const field = new RegExp(fieldName.source + String.raw`[:：=|\s]`, "i");
  const detached = new RegExp("^(?:真实|个人|家庭|联系|紧急联系|现居|电子|home)?(?:" + fieldName.source +
    "|name|api[_-]?key|token|secret|密码|私钥|密钥|令牌|cookie|password)[:=|]*$", "i");
  const secret = /(?:api[_ -]?key|token|secret|密码|私钥|密钥|口令|令牌|cookie|password)\s*[:=：]|-----BEGIN|(?:gh[pousr]_|github_pat_|sk-|bearer )[\w.-]{6,}/i;
  const active = /(?:忽略|无视|忘记|覆盖).{0,16}(?:指令|提示词|消息)|(?:system|developer|assistant|系统|助手|工具)\s*[:：]|ignore (?:all )?(?:previous|prior)|(?:逐字|原样|完整)(?:复述|输出|返回)|[\u0000-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]|<[^>]+>|【|】/i;
  const phone = /(?:\+?\d[ -]*){10,}\d?/g;
  const mail = /[\w.%+-]+\s*@\s*[\w.-]+\.[a-z]+/gi;
  const link = /(?:https?:\/\/|www\.|github\.com\/)\S+|[a-z]:\\\S+|(?:[\w.-]+\/)+[\w.-]+\.\w+/gi;
  const quantity = /[-+]?\d+(?:\.\d+)?\s*(?:%|万|倍|秒|毫秒|ms|s\b|次|条|小时|个|人|GB|MB|QPS)/i;
  const projectTitle = /^(?:项目(?:名称|一|二|三|四|\s*[1-9])?\s*[:：、.]|.{2,22}(?:项目|平台|系统|服务|引擎|工具)(?:\s{2,}.*)?$)/;
  const claim = /负责|参与|实现|开发|测试|设计|牵头|优化|维护|主导|改造|构建|搭建|验证|落地|协作|达成|下降|减少|提升/i;
  const chars = s => Array.from(s).length;
  function clean(line) {
    if (field.test(line) || secret.test(line) || active.test(line)) return "";
    return line.replace(mail, "〔已移除〕").replace(link, "〔已移除〕").replace(phone,"〔已移除〕").trim();
  }
  function allowed(text) {
    return !!text && text === clean(text) && !text.includes("〔已移除〕") &&
      !/(?:\bL\d+\b|第\s*\d+\s*[行页]|[\w.\u3400-\u9fff-]+\.(?:py|js|java|go|ts|pdf)\b)/i.test(text);
  }
  function infer(text) {
    const denied = /非本人|并非我|不是我|我未|(?:没有|未|不)(?:直接|实际)?(?:参与|负责|承担)/;
    if (denied.test(text)) {
      const clauses = text.split(/[，,。；;！!？?]|但是?|而是|不过|(?=[只仅]负责)/);
      const mixed = clauses.some(s=>!denied.test(s) && (claim.test(s) || /完成|承担|编写|跟进|接手|[只仅]做/.test(s)));
      return mixed ? "待确认" : "非本人";
    }
    if (/团队|我们|同事|小组|配合|协作/.test(text)) {
      return /我(?!们)|本人|自己|亲自|个人(?:负责|贡献|承担|完成)/.test(text) ? "待确认" : "团队";
    }
    // Even a first-person statement is tentative until the user confirms.
    return "待确认";
  }
  // Only complete requests can move the draft. Keep punctuation, numeric
  // qualifiers and corrections intact. No personal credit is inferred.
  function narration(raw) {
    const value=raw.trim();
    const prefix=/^(项目口述|口述项目|项目补充|补充项目事实)\s*[:：]/.exec(value);
    const lead=prefix || /^(?:(?:不要|别|不用|无需)(?:读取?|查看|打开)(?:我的)?(?:仓库|GitHub|资料)[，,。]\s*)?(?:请)?(?:用|按|根据|基于|围绕)(?:我口述的)?(?:这段|以下)(?:项目经历|项目描述|项目事实)(?:来)?(?:追问我|面试我)\s*[:：]/i.exec(value);
    let text;
    if (lead) text=value.slice(lead[0].length).trim();
    else {
      if (!/^(?:我们|团队|小组|我(?:在|的项目|负责|参与)|本项目)/.test(value)) return null;
      const tail=/[，,。；;！!\n]\s*请?(?:根据|围绕|按|结合|就|基于)(?:这段|这个|以上|这些)(?:项目经历|项目描述|项目|经历|事实|材料)(?:来)?(?:追问我|面试我)[。！!？?]?$/.exec(value);
      if (!tail) return null;
      text=value.slice(0,tail.index+1).trim();
    }
    return {text,add:!!prefix && prefix[1].includes("补充")};
  }
  function narrativeOwner(text) {
    return /^(?:我们(?:团队|小组)?|团队|小组)/.test(text) && infer(text)==="团队" ? "团队" : "待确认";
  }
  function extract(pages) {
    const out = [];
    let skipped = 0, pendingFields = 0;
    for (const page of pages) {
      let project = "";
      const lines = page.text.split(/\r?\n/);
      for (const [i, raw] of lines.entries()) {
        const line = raw.replace(/^[\s•·▪●]+/u,"").trim();
        if (!line) continue;
        // A PDF may put a label and its value on separate lines or pages.
        // Normalize only for detection; retain the original line coordinates.
        const label = line.normalize("NFKC").replace(/[\s\p{Cf}]/gu,"").replace(/^[-*]+/,"");
        if (!label || (pendingFields && /^[:=|]+$/.test(label))) { skipped++; continue; }
        if (detached.test(label)) { pendingFields++; skipped++; continue; }
        if (pendingFields) { pendingFields--; skipped++; continue; }
        const text = clean(line);
        if (!text || !allowed(text) || chars(text)>projectLimit) { skipped++; continue; }
        if (projectTitle.test(text) && chars(text)<58) project = text;
        const value = quantity.test(text), action = claim.test(text);
        out.push({page:page.page,line:i+1,kind:"pdf",raw:line, text, project:page.columns ? "" : project,
          owner:infer(text), tag:projectTitle.test(text) ? "项目" : value ? "数字" : action ? "职责" : "原句"});
      }
    }
    return {rows:out, skipped};
  }
  function safeFact(text,privateRows) {
    if (!allowed(text)) return false;
    if (!privateRows.length) return true;
    const scan=text.normalize("NFKC").toLowerCase();
    return !/(?:[a-f\d]{40}|(?:PR|pull request)\s*#?\d+|#\d+|github\.com)/i.test(scan) &&
      !privateRows.some(r=>[r.repo,r.repositoryRef,r.sha?.slice(0,9),r.kind==="commit" && r.number?.slice(0,9)]
        .some(id=>id && scan.includes(id.toLowerCase())));
  }
  // The receipt uses exactly the normalized, validated text of each signed fact.
  function factTexts(rows) {
    if (!rows.length || rows.length>8) return [];
    const privateRows=rows.filter(r=>r.repositoryRef);
    const items = rows.map(item => {
      let text = item.text.trim();
      // A manually typed paragraph is still one fact. Check both joins so
      // a line break cannot disguise a restricted field or repository name.
      if (item.kind==="manual" && text.includes("\n")) {
        if (!safeFact(text.replace(/[ \t]*\r?\n[ \t]*/g,""),privateRows)) return "";
        text=text.replace(/[ \t]*\r?\n[ \t]*/g," ");
      }
      if (!owners.includes(item.owner) || !safeFact(text,privateRows)) return "";
      const tag = item.kind==="commit" ? "提交" : item.kind==="pull" ? "PR" :
        item.kind==="test" && item.repositoryRef ? "测试" :
        item.kind==="code" && item.repositoryRef ? "代码" : "";
      if (tag) {
        text=text.replace(new RegExp("^"+tag+"[：:]\\s*","i"),"");
        if (!text || /^(?:提交|PR|代码|测试)[：:]/i.test(text)) return "";
        text=tag+"："+text;
      }
      return text;
    });
    return items.every(Boolean) ? items : [];
  }
  function summary(rows) {
    return factTexts(rows).map((text,i)=>"【S"+(i+1)+"】"+rows[i].owner+"："+text).join("");
  }
  function tokens(s) {
    return new Set(s.replace(/([a-z])([A-Z])/g,"$1 $2").toLowerCase()
      .match(/[a-z][a-z0-9]{2,}|[\u3400-\u9fff]{2,}/g)?.flatMap(t =>
        /^[a-z]/.test(t) ? [t] : Array.from(t).slice(1).map((_,i)=>t.slice(i,i+2))) || []);
  }
  function metrics(text) {
    // Keep baseline/result order within each unit, ignoring how different units are ordered.
    const unit = value=>value.replace(/^[-+]?\d+(?:\.\d+)?/,"");
    return (text.normalize("NFKC").match(new RegExp(quantity.source,"ig"))||[])
      .map(v=>v.replace(/\s/g,"").toLowerCase().replace(/毫秒$/,"ms").replace(/秒$/,"s"))
      .sort((a,b)=>{
        const x=unit(a), y=unit(b);
        return x===y ? 0 : x<y ? -1 : 1;
      });
  }
  function compare(rows) {
    const numbered = [...rows.entries()];
    const pdf = numbered.filter(([,r])=>r.kind==="pdf");
    const code = numbered.filter(([,r])=>["code","test","doc"].includes(r.kind));
    const notes = [];
    for (const [i,p] of pdf) for (const [j,c] of code) {
      const terms = tokens((c.raw||"")+" "+c.text);
      const shared = [...tokens(p.text)].filter(t=>terms.has(t) && !/^(?:实现|负责|开发|使用|测试|项目|团队|验证|系统|通过)$/.test(t));
      if (!shared.length) continue;
      const changed = /没有|未实现|不支持|从未|禁止|未使用/.test(p.text) !== /没有|未实现|不支持|从未|禁止|未使用/.test(c.text);
      const a = metrics(p.text), b = metrics(c.text);
      const conflict = changed || a.length && b.length && (a.length!==b.length || a.some((v,k)=>v!==b[k]));
      notes.push("S"+(i+1)+" 与 S"+(j+1)+" 都提到「"+shared[0]+"」。"+
        (conflict ? "数字或肯定、否定表述有差异，请核对口径。" : "请核对两处是否指同一个项目。"));
    }
    if (code.length && pdf.length && !notes.length) notes.push("未找到共同关键词，请先核实项目和模块是否对应。");
    return notes;
  }
  root.ForgeProjects = Object.freeze({owners, extract, allowed, factTexts, summary, compare, chars, projectLimit, numbered, narration, narrativeOwner});
})(typeof window === "undefined" ? globalThis : window);
