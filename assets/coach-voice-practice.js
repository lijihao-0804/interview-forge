// Optional panel-only setup. Do not use chat drafts, page context or storage.
(function () {
  "use strict";
  const plans = Object.freeze({
    fundamentals:"概念与原理 → 易错边界 → 复盘",
    project:"职责 → 技术决策 → 验证与风险 → 复盘",
    mixed:"基础原理 → 项目取舍 → 验证与复盘"
  });
  const focus = Object.freeze({scope:"职责范围", principle:"基础原理", decision:"技术取舍",
    evidence:"实践验证", risk:"风险与边界", summary:"作答反馈"});
  const advice = Object.freeze({example:"举一个具体场景，说明自己的贡献。",
    tradeoff:"对比备选方案，说明选择依据和代价。", verify:"补充验证方法和可公开的结果。",
    boundary:"说明适用边界和失败时的处理。", continue:"沿着当前问题继续，讲清思路。"});
  const reviewSkills = Object.freeze({
    verify:"练习验证方法", boundary:"练习结论边界", tradeoff:"练习方案取舍"
  });
  const unsafe = /[\p{Cc}\p{Cf}\p{Cs}\u2028\u2029]|(?:sk-|ghp_|github_pat_)[\w-]{10,}|(?:api[ _-]?key|pass(?:word|wd)?|pwd|secret|cookie|token|密钥|密码|令牌|口令|私钥|手机号|身份证|住址|联系电话)["\x27\x60]?\s*(?:[:=是]|\bis\b)|\bbearer\s+\S+|[\w.+-]+@[\w.-]+\.[a-z]+|(?:https?|file|javascript|data):|(?:^|\D)(?:1[3-9]\d(?:[- ]?\d){8}|\d{17}[0-9x])(?:\D|$)|<\/?[a-z][^<>]*>/iu;

  // NFKC + line folding must not turn a pasted label and value into a
  // harmless-looking sentence. The server independently validates the frame.
  const labeled = /(?:姓名|家庭住址|住址|联系地址|现居地址|身份证件?|证件|护照|社保|银行卡|手机|电话|联系方式|微信|邮箱|工号|学号|出生日期|\b(?:full name|home address|date of birth|phone|mobile|e-?mail|ssn|passport|id card)\b)(?:号码?| number| no\.?)?["']?(?:\s+|[|,，、;:=是为-]\s*)\S/iu;
  const credential = /(?:api[ _-]?key|access[ _-]?key|pass(?:word|wd|phrase|code)|pwd|secret|cookie|token|authorization|密钥|验证码|口令|秘钥|密码|令牌|私钥|访问凭证)["'\x60]?\s*(?:[:=为是]|\bis\b)\s*\S|(?:sk-|gh[pousr]_|github_pat_|glpat-|hf_|xox[baprs]-|sk_live_|rk_live_)[\w-]{8,}|wxid_[\w-]{5,}|[\w.+%-]+\s*@\s*[\w-]+(?:\s*[.。]\s*[\w-]+)+/iu;
  function isPrivate(text) {
    const scan = text.normalize("NFKC").replace(/[‐‑‒–—−]/g, "-");
    return unsafe.test(scan) || labeled.test(scan) || credential.test(scan) ||
      /(?:^|\s)\p{M}|[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0]/u.test(text);
  }

  function exactFields(value, fields) {
    return value !== null && typeof value === "object" && !Array.isArray(value) &&
      Object.keys(value).length === fields.length && fields.every(key => Object.hasOwn(value,key));
  }

  function reviewTitle(review, lastQuestion) {
    if (!exactFields(review, ["scope","answered","rounds"])) throw new Error("invalid review");
    const {scope, answered, rounds} = review;
    if (!Number.isInteger(answered) || answered < 0 || answered > lastQuestion ||
        !Array.isArray(rounds) || rounds.length > answered) throw new Error("invalid review");
    let previous = 0;
    for (const number of rounds) {
      if (!Number.isInteger(number) || number <= previous || number > lastQuestion) throw new Error("invalid review");
      previous = number;
    }
    if (scope === "none" && answered === 0) return "复盘依据不足";
    if (scope === "latest" && rounds.length === 1) return "最近一答反馈 · 仅依据第 " + rounds[0] + " 题";
    if (scope === "session" && answered > 0 && rounds.length === answered) {
      return "全部已答题反馈 · 依据第 " + rounds.join("、") + " 题";
    }
    throw new Error("invalid review");
  }

  // Accept only a de-identified excerpt. Never follow a source reference or
  // use a file object, path or download URL as the text of a voice interview.
  const single = value => value.replace(/\r?\n/g," ");
  const fileReference = /(?:\b(?:[a-z][a-z0-9+.-]*:\/\/|www\.|blob:)|[a-z]:[\\/]|\\\\|(?:^|[\s:（(【】])(?:\.{1,2}\/|\/(?:\/|[\w.-]+[/?#]))|\.(?:docx?|pdf|rtf|pptx?|xlsx?|zip)(?:$|[\s?#，。)）]))/iu;
  function hasReference(text) {
    return fileReference.test(text.normalize("NFKC"));
  }
  function materialLimit(text) {
    const tools=window.ForgeProjects;
    // Mirror the relay's check. Validate a copy, leave approved bytes intact.
    if (!text.startsWith("【S") && !/【\s*[Ss]\s*\d|【[^【】]*】(?:本人|团队|非本人|待确认)[:：]/u.test(text.normalize("NFKC"))) return 800;
    return tools?.numbered?.(text.replace(/ +(?=【S)/gu,"")) ? tools.projectLimit : 0;
  }
  function validProject(role, material, requiresSources=false) {
    return typeof role === "string" && typeof material === "string" &&
      !!role.trim() && !!material.trim() && Array.from(role.trim()).length <= 60 &&
      (!requiresSources || material.startsWith("【S")) &&
      Array.from(single(material)).length <= materialLimit(single(material)) &&
      ![role,single(material)].some(text => isPrivate(text) || hasReference(text));
  }
  function mount(openTraining, endProject) {
    const el = id => document.getElementById("voice"+id);
    const dialog=el("Panel"), enabled=el("Interview"), setup=el("Setup"), role=el("Role");
    const style=el("Style"), material=el("Material"), agree=el("PracticeConsent");
    const formError=el("Warning"), action=el("Action"), progress=el("Progress");
    const ordinary = el("Context").textContent;
    const materialLabel = material.labels[0].firstChild, optional = materialLabel.nodeValue;
    const sources = document.createElement("details"), label = document.createElement("summary");
    const excerpt = document.createElement("p"), correction = document.createElement("p");
    sources.id = "voiceProjectSources";
    excerpt.id = "voiceProjectText";
    correction.id = "voiceProjectCorrection";
    sources.style.overflowWrap = "anywhere";
    label.style.cursor = "pointer";
    excerpt.style.whiteSpace = "pre-wrap";
    excerpt.style.maxHeight = "min(18dvh, 128px)";
    excerpt.style.overflow = "auto";
    excerpt.tabIndex = 0;
    sources.append(label,excerpt);
    let imported = false, approved = null, sourceReady = false, importedIds = "";
    const sourceIds = text => (text.match(/【S[0-9]+】/g) || []).join("");
    // Compare the exact outgoing brief and capture mode again at start.
    // Autofill and programmatic form restoration need not fire input.
    const approvalScope = () => JSON.stringify([
      role.value.trim(), single(material.value), style.value, el("Continuous").checked
    ]);

    function showSources(brief, locked) {
      const ids = [...new Set(brief.material.match(/【S[0-9]+】/g) || [])];
      label.textContent = (locked ? "本次摘要已锁定" : "核对本次发送内容") +
        (ids.length ? " " + ids.slice(0,3).join("") + (ids.length > 3 ? " 等" : "") : "");
      excerpt.textContent = brief.role + "\n" + brief.material;
      if (locked) {
        sources.open = false;
        correction.textContent = "职责有出入时，可口述「更正一下，我负责的是……」。";
        el("Advice").after(sources,correction);
      } else if (!sources.isConnected) material.after(sources);
    }
    function clearSources() {
      approved = null;
      sources.open = false;
      label.textContent = excerpt.textContent = correction.textContent = "";
      sources.remove();
      correction.remove();
    }
    const tools = document.createElement("div"), retry = document.createElement("button");
    const hint = document.createElement("p"), training = document.createElement("button");
    const continuation = document.createElement("p");
    continuation.id = "voiceContinueCue";
    continuation.setAttribute("role","status");
    continuation.hidden = true;
    const note = document.createElement("p");
    tools.id = "voicePracticeTools";
    retry.id = "voiceReanswer";
    retry.type = training.type = "button";
    retry.className = "button";
    hint.id = "voiceReanswerHint";
    hint.setAttribute("role","status");
    retry.setAttribute("aria-controls",hint.id);
    tools.append(el("ReviewCue"),retry);
    progress.append(continuation,tools,hint);
    training.id = "voicePracticeReview";
    training.className = "button primary";
    training.textContent = "练一次同类问题";
    note.id = "voicePracticeNotice";
    note.textContent = "先结束面试并撤销授权。只按复盘方向打开本地练习，不带入原文或录音。";
    training.setAttribute("aria-describedby",note.id);
    action.parentElement.before(note);
    action.after(training);
    retry.hidden = hint.hidden = training.hidden = note.hidden = true;
    training.onclick = event => {
      if (event.isTrusted && !training.hidden && dialog.open) openTraining();
    };

    // Local speaking cue only. The ordinary mic button / continuous VAD
    // remains the sole way to begin a turn, with no command added to it.
    let manualLabel = "";
    const example = "说「我想重答上一题」或「更正一下」，接着说出新回答。";
    function explain(open) {
      retry.setAttribute("aria-expanded",String(open));
      retry.textContent = open ? "取消重答" : "重答上一题";
      hint.hidden = !open;
      hint.textContent = open ? (manualLabel ? "点「开始录音」后，" : "连续收音中，") +
        example + "每次提交占一轮。" : "";
      continuation.hidden = open || !continuation.textContent;
      if (manualLabel) action.textContent = open ? "开始录音" : manualLabel;
    }
    retry.onclick = () => {
      if (!retry.hidden && dialog.open) explain(hint.hidden);
    };
    function display(p, state) {
      const waiting = state === "idle" || state === "listening";
      retry.hidden = !(waiting && p?.interview && !p.continuing && p.hasAnswer && p.sent < p.limit - 1 &&
        p.lastQuestion < 12 && !p.finished);
      manualLabel = !retry.hidden && state === "idle" ? action.textContent : "";
      if (!hint.hidden && p?.interview && (state === "opening" || state === "recording")) {
        hint.textContent = example;
      } else explain(false);
      training.hidden = note.hidden = !(state === "summary" && p?.finished && p.hasReview);
      training.textContent = Object.hasOwn(reviewSkills,p?.reviewSkill) ?
        reviewSkills[p.reviewSkill] : "练习项目举例";
      if (state === "summary") {
        clearSources();
        if (p?.continuing) el("Advice").textContent = "本次轮次已用完，无法继续作答。";
        clearPending();
      } else if (p?.continuing && state === "idle") {
        // A cancelled attempt can spend a turn without a new progress frame.
        cue(p);
      }
    }
    function check() {
      const text = single(material.value);
      const count = Array.from(text).length;
      const n = Array.from(role.value.trim()).length;
      const budget=materialLimit(text);
      const limit=imported && budget ? budget : 800;
      el("Count").textContent = count + " / " + limit;
      const reason = n > 60 ? "岗位请控制在 60 个字符以内。" :
        !budget ? "请检查来源编号和归属，每个编号只用一次，例如【S1】待确认：项目摘要。" :
        imported && importedIds && importedIds !== sourceIds(text) ?
          "请保留原来的来源编号和顺序。要增减依据，请返回项目材料重新选择。" :
        budget > 800 && !sourceReady ? "资料面试暂不可用，请稍后再试。尚未开启麦克风。" :
        budget > 800 && style.value !== "project" ? "带来源编号的摘要仅用于项目深挖，请切换面试方式。" :
        count > limit ? (imported && limit===800 ? "请保留每条事实的编号和归属，或精简到 800 字。" :
          "摘要超过 "+limit+" 个字符，请自行精简。") :
        imported && !material.value.trim() ? "请填写脱敏摘要，或退出岗位模拟面试。" :
        imported && [role.value,material.value].some(hasReference) ? "请移除文件路径和链接，只保留脱敏文字。" :
        [role.value,single(material.value)].some(isPrivate) ?
          "请移除姓名、地址、联系方式、凭据、链接或特殊控制字符。" : "";
      if (imported) {
        const brief = {role:role.value.trim(), material:single(material.value)};
        if (reason || !n || style.value !== "project") clearSources();
        else showSources(brief, false);
      }
      if (approved !== approvalScope()) {
        approved = null;
        agree.checked = false;
      }
      formError.textContent = reason;
      formError.hidden = !reason;
      action.disabled = enabled.checked && (!n || !!reason || !agree.checked);
      el("Plan").textContent = plans[style.value] + (el("Continuous").checked ?
        " · 最多 6 轮，含复盘" : " · 最多 12 题，另留 1 轮复盘");
    }
    function erase() {
      approved = null;
      importedIds = "";
      materialLabel.nodeValue = optional;
      role.value = material.value = "";
      style.value = "mixed";
      agree.checked = false;
      formError.textContent = "";
      formError.hidden = true;
      el("Count").textContent = "0 / 800";
      action.disabled = false;
    }
    function configure() {
      const active = enabled.checked;
      setup.hidden = !active;
      dialog.toggleAttribute("data-practice", active);
      el("Context").textContent = active ?
        "岗位和摘要仅在本面板临时使用。不自动读取其他资料。关闭面板即撤销本次授权。" : ordinary;
      el("State").textContent = active ? "准备模拟面试" : "想练什么？";
      if (imported && (!active || style.value !== "project")) {
        const direction = style.value;
        imported = false;
        clearSources();
        erase();
        if (active) style.value = direction;
        endProject();
      } else if (!active) erase();
      check();
    }
    function prepare(draft, available) {
      sourceReady = available;
      if (!draft) return;
      enabled.checked = true;
      role.value = draft.role;
      style.value = draft.style;
      agree.checked = false;
      configure();
      el("Context").textContent = "核对岗位和方向，确认后才会开麦。未读取简历或历史记录。";
      (role.value ? style : role).focus({preventScroll:true});
    }
    function prefill(brief) {
      imported = true;
      // Editable wording must not silently turn into an unsigned plain brief
      // or detach a numbered statement from its original position.
      importedIds = sourceIds(brief.material);
      enabled.checked = true;
      role.value = brief.role;
      material.value = brief.material;
      materialLabel.nodeValue = "从「我的资料」带入的摘要";
      style.value = "project";
      agree.checked = false;
      configure();
      el("State").textContent = "核对项目深挖资料";
      el("Context").textContent = "带入的脱敏摘要仅用于本次面试。可先编辑，关闭面板即清除。";
    }
    // reset() can be called without a panel (withdrawal or account change).
    // Keep only the live pending panel until its next result or withdrawal.
    let pending = null;
    function clearCue() {
      continuation.hidden = true;
      continuation.textContent = "";
    }
    function clearPending() {
      if (pending) pending.continuing = false;
      pending = null;
      clearCue();
    }
    function reset() {
      sourceReady = false;
      imported = false;
      setup.inert = false;
      clearSources();
      clearPending();
      display(null, "");
      erase();
      setup.hidden = progress.hidden = true;
      enabled.checked = false;
      dialog.removeAttribute("data-practice");
      el("Context").textContent = ordinary;
      el("Focus").textContent = el("Evidence").textContent = el("Advice").textContent = "";
      el("Plan").textContent = "";
      el("ReviewCue").textContent = "说「结束面试并复盘」听取建议";
      el("ReviewCue").hidden = false;
    }
    enabled.onchange = configure;
    for (const field of [role, style, material]) field.oninput = () => {
      if (field === style && imported && style.value !== "project") return configure();
      approved = null;
      agree.checked = false;
      check();
    };
    style.onchange = style.oninput;
    // Chrome can emit a trusted change after an untrusted click, including
    // a click on the wrapping label. Cancel that activation before change.
    agree.closest("label").addEventListener("click", event => {
      if (!event.isTrusted) event.preventDefault();
    });
    agree.onchange = event => {
      if (!event.isTrusted) agree.checked = false;
      approved = event.isTrusted && agree.checked ? approvalScope() : null;
      check();
    };
    el("Continuous").addEventListener("change",() => {
      approved = null;
      check();
    });
    function begin(p) {
      if (imported && (!enabled.checked || style.value !== "project")) return false;
      if (!enabled.checked) return true;
      check();
      if (action.disabled || !Object.hasOwn(plans,style.value)) return false;
      p.interview = Object.freeze({type:"interview", consent:true, role:role.value.trim(),
        material:single(material.value), style:style.value});
      if (imported) {
        showSources(p.interview, true);
        setup.inert = true;
        imported = false;
      }
      p.continuing = false;
      p.sent = 0;
      p.limit = el("Continuous").checked ? 6 : 13;
      el("Focus").textContent = plans[style.value];
      el("Evidence").textContent = "";
      el("Advice").textContent = "先说「开始面试」，再回答面试官的问题。";
      progress.hidden = false;
      setup.hidden = true;
      erase();
      return true;
    }
    function receive(p, value, intent) {
      const fields = ["advice","evidence","finished","focus","round"];
      const hasReview = value != null && Object.hasOwn(value,"review");
      const continuing = value != null && Object.hasOwn(value,"continuing");
      if (hasReview) fields.push("review");
      if (continuing) fields.push("continuing");
      if (!p.interview || !exactFields(value, fields) || (hasReview && !value.finished) ||
          (continuing && (value.continuing !== true || value.finished || hasReview)) ||
          !Number.isInteger(value.round) || value.round < 1 || value.round > 12 ||
          !Number.isInteger(value.evidence) || value.evidence < 0 || value.evidence > 12 ||
          typeof value.finished !== "boolean" || typeof value.focus !== "string" ||
          typeof value.advice !== "string" || !Object.hasOwn(focus,value.focus) ||
          !Object.hasOwn(advice,value.advice)) throw new Error("invalid interview result");
      // The wire round starts at one even before the first answer. Never
      // infer the review's sources from that counter or the clue heuristic.
      const title = value.finished ? "作答反馈 · 复盘范围未知" :
        "第 " + value.round + " 题 · " + focus[value.focus];
      const review = hasReview ? value.review : null;
      el("Focus").textContent = hasReview ? reviewTitle(review, value.round) : title;
      clearPending();
      p.continuing = continuing;
      if (continuing) pending = p;
      const clues = "累计 " + value.evidence + " 轮有实践线索（仅供参考）";
      el("Evidence").textContent = review?.scope === "none" ? "已回答 0 题，暂无有效作答。" :
        (review ? "已回答 " + review.answered + " 题 · " : "") + clues;
      el("Advice").textContent = continuing ? "仍在第 " + value.round + " 题，继续作答会使用新一轮。" :
        review?.scope === "none" ? "下次先回答一道题，再请求复盘。" : advice[value.advice];
      el("ReviewCue").hidden = value.finished;
      if (value.finished) {
        clearSources();
        p.hasReview = !!review && review.answered > 0 && review.rounds.length > 0;
        p.reviewSkill = p.hasReview && Object.hasOwn(reviewSkills,value.advice) ? value.advice : null;
        p.interview = null;
        p.finished = true;
      } else {
        // No answer count until the review. Offer a cue only after a question
        // and a subsequent response. A skip/control alone is not an answer.
        if (!continuing && p.lastQuestion &&
            (value.evidence > 0 || (intent === "tech" && value.round > p.lastQuestion))) {
          p.hasAnswer = true;
        }
        p.lastQuestion = value.round;
        cue(p);
      }
    }
    function cue(p) {
      if (!p.interview) return;
      const left = p.limit - p.sent;
      if (p.lastQuestion && left > 0 && (p.continuing || left > 1)) {
        const message = p.continuing ?
          "说「我接着说，……」并补充具体内容。只说「继续」不会合并。" :
          "没说完可说「我还没说完」，下一轮接着答。";
        if (continuation.textContent !== message) continuation.textContent = message;
        continuation.hidden = false;
      } else clearCue();
      el("ReviewCue").textContent = left <= 1 ?
        (p.continuing ? "仅剩一轮，可续答或说「结束面试并复盘」。" : "最后一轮，请说「结束面试并复盘」") :
        "随时可说「结束面试并复盘」";
    }
    return {begin, receive, cue, reset, display, prepare, prefill, validProject};
  }
  window.ForgeVoicePractice = Object.freeze({mount});
})();
