/* Source data belongs to this tab, this login and the selected chat only. */
(function () {
  "use strict";
  const $ = id=>document.getElementById("materials"+id);
  function el(tag, text="", cls="") {
    const n = document.createElement(tag);
    if (text) n.textContent=text;
    if (cls) n.className=cls;
    return n;
  }
  function button(label, click, cls="button") {
    const b=el("button",label,cls);
    b.type="button"; b.addEventListener("click", click);
    return b;
  }
  function input(label, value="", area=false) {
    const box=el(area?"textarea":"input");
    box.autocomplete="off"; box.spellcheck=false; box.value=value;
    box.setAttribute("aria-label",label); box.placeholder=label;
    return box;
  }
  function mount(opts) {
    const dialog=$("Panel"), tools=window.ForgeProjects;
    if (!dialog || !tools) return;
    const api="/api/chat/materials", source=$("Source"), review=$("Review"), nav=$("Nav");
    const prompt="请根据本次确认的项目材料追问我一个问题。";
    let epoch=0, tab="", scope="", doc=null, repo=null, rows=[], chosen=[], picked=[], page=1;
    let approval, summary, count, compared, role, roleName="后端开发", wait=false, timer, lease, owner="";
    let scanReset=null, connected=false, authorizedGithub=false, slug="", verifiedAt=0;
    let canRemember=false, remembered=false, connection="";
    let fromCallback=window.location.hash==="#github-linked";
    let generation=0, snapshots=new Map(), verifying=false;
    const ctx=()=>opts.context();
    const note=text=>{ $("Status").textContent=text; };
    const sync=ready=>{
      for (const b of [$("Open"),$("Menu")]) {b.hidden=!ready; b.disabled=!ready;}
      if ($("Space")) $("Space").hidden=!ready;
      if (ready && fromCallback) {
        fromCallback=false;
        window.history.replaceState(null,"",window.location.pathname+window.location.search);
        queueMicrotask(()=>open("repo"));
      }
    };
    const change=r=>r.kind==="pull"||r.kind==="commit";
    const location = r=>r.kind==="manual" ? "手动补充" : r.kind==="pdf" ? "简历 · 第 "+r.page+" 页 · "+(r.scan?"识别后核对行 ":"提取行 ")+r.line :
      change(r) ? (r.kind==="commit"?"提交 "+r.number.slice(0,9):"PR #"+r.number)+" · "+r.status :
      r.path+" · L"+r.start+"–"+r.end+" · "+r.sha.slice(0,9);

    const vault=el("section"); vault.id="projectLibrary";
    let changes;
    try {
      changes=new BroadcastChannel("forge-materials-invalidated");
      changes.onmessage=e=>{if(scope && (e.data==="github" ? repo?.app || tab==="repo" : tab==="library" || allRefs().length)) close();};
    } catch { /* check by version on focus, while in use and before every handoff */ }
    function refs(items) {
      return items.filter(r=>r.kind==="document").map(({id,revision,page,start,end})=>({id,revision,page,start,end}));
    }
    function allRefs() {return refs(chosen.concat(...snapshots.values()));}
    function forget(id) {
      snapshots.delete(id);
      document.querySelectorAll(".pm-follow").forEach(n=>{if (n.dataset.anchor===id) n.remove();});
    }
    function dropDocument(id) {
      changes?.postMessage("refresh");
      if (!scope) return;
      chosen=chosen.filter(r=>r.kind!=="document"||r.id!==id);
      for (const [anchor,items] of snapshots) {
        if (!refs(items).some(r=>r.id===id)) continue;
        forget(anchor);
      }
      refreshSelection();
    }
    function refreshSelection(){
      const b=$("Actions").querySelector("button.primary");
      if (tab!=="library" || !b) return;
      b.disabled=!chosen.length;
      b.textContent="核对所选 · "+chosen.length;
      nav.querySelector('[data-tab="review"]').textContent="确认摘要"+(chosen.length?" · "+chosen.length:"");
    }
    const library=window.ForgeDocuments?.mount({
      host:vault,api:opts.api,scope:()=>scope,note,revoke:dropDocument,
      choose(row) {
        if (tab!=="library" || !scope || !dialog.open) return false;
        if (chosen.length>=8) {note("每次最多选 8 条。");return false;}
        if (chosen.some(r=>r.id===row.id && r.page===row.page && r.start===row.start && r.end===row.end)) {
          note("此段已经选取，请在确认摘要中查看。");return false;
        }
        chosen.push({...row,kind:"document",owner:"待确认",raw:row.text,
          text:tools.allowed(row.text) && !row.text.includes("\n") ? row.text : ""});
        refreshSelection();
        note("已加入摘要。请核对出处、责任归属和脱敏情况。");return true;
      }
    });
    async function authorized(key,records) {
      const privateRows=records.filter(r=>r.repositoryRef);
      if (privateRows.length && (privateRows.some(r=>r.repositoryRef!==repo?.ref) || !await verifyRepo(key))) return false;
      const list=refs(records);
      if (!list.length) return current(key);
      try {
        const result=await opts.api("/api/chat/documents",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({op:"verify",scope,refs:list})});
        if (result.valid===true && current(key)) return true;
      } catch { /* fail closed on revision, login or connectivity changes */ }
      if (current(key)) {close();opts.error("资料来源已变化或暂时无法核验。请重新选取。");}
      return false;
    }
    const isRepo=r=>!!r.sha && (!!r.path || change(r));
    function dropRepo() {
      if (repo?.ref) gitRequest({op:"release",ref:repo.ref},true).catch(()=>{});
      chosen=chosen.filter(r=>!isRepo(r));
      for (const [id,items] of snapshots) {
        if (!items.some(isRepo)) continue;
        forget(id);
      }
      repo=null; picked=[]; verifiedAt=0;
    }
    function hide() {
      scanReset?.();scanReset=null;
      for (const n of [nav,source,review,$("Actions")]) n.replaceChildren();
      approval=summary=count=compared=role=null; note("");
      if (dialog.open) dialog.close();
    }
    function close() {
      ++epoch; ++generation;
      library?.close();
      window.ForgeProjectVoice?.cancelProject?.();
      clearInterval(timer); clearTimeout(lease);
      hide();
      dropRepo();
      doc?.destroy(); doc=null; scope=""; owner=""; repo=null; chosen=[]; rows=[]; picked=[]; page=1;
      snapshots.clear(); roleName="后端开发"; wait=false; verifying=false;
      document.querySelectorAll(".pm-follow").forEach(n=>n.remove());
    }
    function renew() {
      clearTimeout(lease);
      lease=setTimeout(close,15*60*1000);
    }
    function current(key) {return key===epoch && scope && ctx()===owner;}
    async function check(key, submission) {
      let notify=false;
      try {
        const data=await opts.api(api);
        if (current(key) && data.scope===scope && (!(repo?.app || tab==="repo" && authorizedGithub) ||
            data.authorized===true && (data.connection||"")===connection)) return true;
      } catch (error) {
        // Only a scoped HTTP failure after the fresh account check is conclusive.
        // Polls, stale drafts and failures after handoff must never claim "unsent".
        notify=error?.status>=500 && error.status<600 && submission===generation &&
          current(key) && wait && dialog.open && approval?.checked && opts.ready();
      }
      if (key===epoch) close();
      if (notify) opts.error("本轮未发送，材料暂时无法核对，请重新选择并确认。");
      return false;
    }
    async function poll() {
      if (!scope || verifying || document.hidden) return;
      const key=epoch;
      verifying=true;
      try {
        if (repo?.ref && Date.now()-verifiedAt>=45000 && !await verifyRepo(key)) return;
        if (repo?.app && !await check(key)) return;
        if (tab!=="library" && !allRefs().length) {
          if (!repo?.app) await check(key);
          return;
        }
        const data=await opts.api("/api/chat/documents");
        if (!current(key)) return;
        if (data.scope!==scope || !Array.isArray(data.documents) ||
            (tab==="library" && library?.unchanged?.(data.documents)===false) ||
            allRefs().some(r=>!data.documents.some(d=>d.id===r.id && d.enabled && d.revision===r.revision))) {
          close(); opts.error("资料或授权已变化，请重新选择。");
        }
      } catch {if (key===epoch) close();}
      finally {if (key===epoch) verifying=false;}
    }
    async function open(destination, request="", requestedRole="", turn=null, narrative=null) {
      if (typeof request!=="string") request="";
      if (wait || dialog.open || !ctx() || !opts.ready()) return;
      const key=epoch, session=ctx();
      const records=turn ? snapshots.get(turn.id) : chosen;
      if (!records || (turn?.add && turn.id!==lastTurn())) return;
      wait=true;
      document.getElementById("coachCommands").open=false;
      try {
        const data=await opts.api(api);
        if (key!==epoch || session!==ctx() || !opts.ready() || !data.scope) return;
        if (scope && (scope!==data.scope || session!==owner || (repo?.app &&
            (!data.authorized || (data.connection||"")!==connection)))) {close();return;}
        // A retained selection can outlive a document revision or a repository
        // grant. Check before displaying it, as well as at submission time.
        if (records.length && !await authorized(key,records)) return;
        if (key!==epoch || session!==ctx() || !opts.ready() ||
            (turn ? records!==snapshots.get(turn.id) || !turn.node.isConnected : records!==chosen)) return;
        // The user may still be typing or have switched tabs during the GET.
        if (narrative && (document.hidden || !narrative.claim())) return;
        owner=session; scope=data.scope; connected=data.github===true; renew();
        if (requestedRole) roleName=requestedRole;
        authorizedGithub=connected && data.authorized===true;
        canRemember=data.can_remember===true;
        remembered=data.remembered===true;
        connection=data.connection||"";
        slug=connected && /^[a-z0-9][a-z0-9-]{0,99}$/.test(data.slug||"") ? data.slug : "";
        clearInterval(timer); timer=setInterval(poll,5000);
        dialog.showModal(); $("Title").focus();
        // Render fresh, unchecked controls only after the access check is over.
        wait=false;
        if (turn?.add) {
          restore(records);
          addFact(turn.node.querySelector(".bubble")?.innerText,narrative);
        } else if (narrative) {
          addFact("",narrative);
        } else if (turn) {
          showReceipt(turn.node,turn.id,records);
        } else {
          show(["library","repo","pdf"].includes(destination) ? destination : chosen.length ? "review" : doc ? "pdf" : repo ? "repo" : "pdf");
        }
      } catch (_) { if (key===epoch) {close();opts.error("请重新登录后打开项目资料。");} }
      finally {if (key===epoch) wait=false;}
      if (request && current(key) && dialog.open && tab==="repo") {
        const box=$("Request");
        if (!authorizedGithub || !box) return note("请先关联 GitHub，再说出项目名和练习方向。");
        box.value=request;
        await prepare(request);
      }
    }
    async function prepare(request) {
      if (chosen.length || repo) return note("已有材料未清除，请先核对或清空，避免混入别的项目。");
      if (!request.trim() || Array.from(request).length>240) return note("请用 240 字以内写出项目名和方向。");
      await github({op:"prepare",request:request.trim(),consent:true},true);
    }
    function show(next) {
      approval=summary=count=compared=role=null;
      scanReset?.();scanReset=null;
      for (const canvas of dialog.querySelectorAll("canvas")) canvas.width=canvas.height=0;
      library?.close();
      ++generation; tab=next; note(""); renew();
      $("Title").textContent=tab==="repo" ? "GitHub 仓库" : tab==="library" ? "资料空间" : "简历与项目面试";
      nav.replaceChildren();
      for (const [value,label] of [["pdf","简历 PDF"],["repo",connected?"GitHub":"公开仓库"],["library","资料空间"],["review","确认摘要"+(chosen.length?" · "+chosen.length:"")]]) {
        const n=button(label,()=>show(value)); n.dataset.tab=value;
        n.setAttribute("aria-pressed",String(value===tab)); nav.append(n);
      }
      source.replaceChildren(); review.replaceChildren(); $("Actions").replaceChildren();
      $("Scroll").scrollTop=0;
      if (tab==="receipt") {nav.replaceChildren();return;}
      if (tab==="review") return renderReview();
      if (tab==="library") {
        source.append(vault);
        library?.open();
      } else if (tab==="pdf") renderPdf(); else renderRepo();
      const nextBtn=button("核对所选 · "+chosen.length,()=>show("review"),"button primary");
      nextBtn.disabled=!chosen.length || !!(repo?.pending && chosen.some(isRepo)); $("Actions").append(nextBtn);
      if (!chosen.length && next!=="repo") note("先选择一条经历或一段证据。");
    }
    function choose(row) {
      const i=chosen.findIndex(r=>r.ref===row);
      if (i>=0) chosen.splice(i,1);
      else if (chosen.length<8) chosen.push({...row,ref:row});
      else {note("每次最多选 8 条。");return;}
      const y=$("Scroll").scrollTop;
      show(tab); $("Scroll").scrollTop=y;
    }
    function choice(r) {
      const on=chosen.some(item=>item.ref===r);
      const n=button("",()=>choose(r),"pm-select");
      n.setAttribute("aria-pressed",String(on));
      n.append(el("strong",on?"已选":"选取"),el("span",r.kind==="pdf"?r.tag+" · "+r.text:change(r)?"用这条"+(r.kind==="pull"?" PR ":"提交")+"作为依据":"用这段代码作为依据"));
      return n;
    }
    function renderPdf() {
      const file=el("input"); file.type="file"; file.accept="application/pdf,.pdf";
      file.id="projectPDF"; file.hidden=true; file.addEventListener("change",()=>readPdf(file.files[0]));
      if (!doc) {
        const box=el("div","","pm-start");
        box.append(el("strong","在浏览器里解析简历"),el("p","最多 20 页、5 MiB。原件留在本页，可逐页对照并修改。"),
                   button("选择 PDF",()=>file.click(),"button primary"),file);
        source.append(box);
      } else {
        const pages=el("div","","pm-pages");
        const missing=doc.pages.filter(p=>p.needsOCR).map(p=>p.page);
        if (missing.length) source.append(el("p","第 "+missing.join("、")+" 页文字不足，可能有遗漏。可在原页识别文字或手动补充。","pm-warn"));
        for (const p of doc.pages) {
          const n=button("第 "+p.page+" 页"+(p.needsOCR?" · 待核":"")+(p.columns?" · 分栏":""),()=>{page=p.page;show("pdf");});
          n.setAttribute("aria-pressed",String(page===p.page)); pages.append(n);
        }
        source.append(pages);
        const lines=rows.filter(r=>r.page===page);
        const preview=el("details"), header=el("summary","对照第 "+page+" 页原件");
        const canvas=el("canvas"); canvas.setAttribute("aria-label","第 "+page+" 页简历");
        preview.append(header,canvas); source.append(preview);
        preview.addEventListener("toggle",async()=>{
          if (!preview.open || !doc || !preview.isConnected) return;
          try {
            await doc.render(page,canvas);
            if (preview.isConnected && preview.open && !scanReset) {
              scanReset=window.ForgeScan.attach(preview,canvas,"加入本页候选",text=>{
                if (!preview.isConnected || tab!=="pdf" || !scope) return false;
                const imported=tools.extract([{page,text,columns:true}]).rows;
                const fresh=imported.filter(r=>!lines.some(s=>s.text===r.text));
                if (!fresh.length || rows.length+fresh.length>3000) {
                  note("没有新候选。请检查重复内容、个人信息和长度。");return false;
                }
                rows.push(...fresh.map(r=>({...r,scan:true,owner:"待确认",tag:"识别 · 待核"})));
                show("pdf");note("已加入 "+fresh.length+" 条候选。请选择需要的内容，逐条核对。");
              });
            }
          } catch {if (preview.isConnected) note("预览失败，请对照原文件。");}
        });
        source.append(el("p",lines.length ? "按原文顺序展示可选行。已略过疑似敏感、过长或不安全的行。":"本页无可直接选取的行。"));
        let title="";
        for (const r of lines) {
          if (r.project && r.project!==title) {title=r.project; source.append(el("h3",title));}
          source.append(choice(r));
        }
      }
      const manual=el("div","","pm-manual");
      manual.append(el("span",doc?"原文有遗漏？":"不上传简历，也可以直接讲项目。"),button("手动补充事实",()=>addFact()));
      source.append(manual);
      if (narrationOn() && !doc) source.append(el("small","也可以在聊天框输入「项目口述：…」，先核对摘要，再决定是否发送。"));
    }
    function addFact(question="",narrative=null) {
      if (chosen.length>=8) return note("每次最多选 8 条。");
      const text=narrative?.text || "";
      chosen.push({kind:"manual",text,owner:narrative?tools.narrativeOwner(text):"待确认",
        ...(narrative?{suggested:true}:{})});
      show("review");
      const box=review.querySelector("article:last-of-type");
      if (question) {
        const quote=el("blockquote","","pm-question");
        quote.append(el("strong","上一问 · 仅供对照"),el("p",question));
        box.prepend(quote);
      }
      if (!text) box.querySelector("textarea").focus({preventScroll:true});
      box.scrollIntoView({block:"start"});
    }
    function narrativeTarget() {
      if (!narrationOn() || wait || dialog.open || !opts.ready() || !ctx() || doc || repo) return null;
      if (!chosen.length) return {add:false};
      const id=lastTurn(), records=snapshots.get(id);
      const node=Array.from(document.querySelectorAll("#messages .message.assistant")).at(-1);
      // Typed supplements are limited to the latest manual-only turn.
      // A request to work from spoken facts must never refresh an outside source.
      if (!records || records.length>=8 || records.some(r=>r.kind!=="manual") ||
          node?.querySelector(".pm-supplement")?.parentElement.dataset.anchor!==String(id)) return null;
      return {node,id,add:true};
    }
    function narrate(draft) {
      const target=narrativeTarget();
      if (!target || target.add!==draft.add || !draft.text) return false;
      const turn=target.add ? target : null;
      open("review","","",turn,draft);
      return true;
    }
    async function readPdf(file) {
      if (!file || !scope) return;
      const key=epoch, ticket=++generation;
      note("正在本机逐页读取…");
      try {
        const result=await window.ForgeCoachPDF.parse(file);
        if (!current(key) || ticket!==generation || !await check(key) || ticket!==generation || !current(key)) { result.destroy();return; }
        doc=result; rows=tools.extract(doc.pages).rows; page=1; show("pdf");
      } catch (e) {if (current(key) && ticket===generation) note(e.message||"无法读取，请换一份 PDF。");}
    }
    function gitRequest(body, app) {
      return opts.api(app?"/api/chat/github":api,{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...body,scope})});
    }
    async function verifyRepo(key) {
      const saved=repo;
      if (!saved?.ref) return false;
      try {
        const result=await gitRequest({op:"verify",ref:saved.ref},true);
        if (result.valid===true && current(key) && saved===repo) {
          verifiedAt=Date.now();return true;
        }
      } catch { /* all errors invalidate this source */ }
      if (current(key) && saved===repo) {close(); opts.error("无法核实仓库授权或版本，请重新选择。");}
      return false;
    }
    function delta(before, after, items) {
      const old=new Map(before.files.map(f=>[f.path,f.blob]));
      const fresh=new Map(after.files.map(f=>[f.path,f.blob]));
      const same=[], changed=[], absent=[];
      for (const item of items) {
        if (!fresh.has(item.path)) absent.push(item);
        else if (old.get(item.path) && old.get(item.path)===fresh.get(item.path)) same.push(item);
        else changed.push(item);
      }
      return {same,changed,absent};
    }
    async function github(body,app=!!repo?.app,onBlocked=null) {
      if (wait || tab!=="repo" || !scope) return;
      const key=epoch, ticket=++generation;
      const active=()=>current(key) && ticket===generation && dialog.open;
      const load=obj=>gitRequest(obj,app);
      wait=true; note(body.op==="recommend"?"正在比较授权范围内的项目…":"正在核对仓库和版本…");
      if (body.op==="prepare") note("正在授权仓库里查找相关实现和变更，尚未发送给面试官…");
      try {
        if (body.op==="update") {
          const next=repo.pending, {same,changed,absent}=delta(repo,next,picked);
          let ref, fresh=[];
          if (changed.length) {
            const r=await load({op:"read",repo:next.repo,sha:next.sha,paths:changed.map(s=>s.path+"#L"+s.start)});
            if (r.repo!==next.repo || r.sha!==next.sha || r.sources.length!==changed.length) throw new Error();
            fresh=r.sources; ref=r.ref;
          } else if (app && same.length) {
            ref=(await load({op:"repin",repo:next.repo,sha:next.sha})).ref;
          }
          if (!active()) {
            if (ref && current(key)) gitRequest({op:"release",ref},true).catch(()=>{});
            return;
          }
          if (app && (same.length || fresh.length) && !ref) throw new Error();
          const kept=same.map(({kind,path,start,end,raw,review_notes})=>({kind,path,start,end,text:raw,review_notes}));
          dropRepo();
          repo={...next,app,ref}; verifiedAt=Date.now();
          picked=filesForReview(kept.concat(fresh));
          show("repo");
          note("已更新。请重新选择并核对摘要。"+(absent.length?"有文件不在新目录，已移除。":""));
          return;
        }
        const result=await load(body);
        if (!active()) {
          if (result.ref && current(key)) gitRequest({op:"release",ref:result.ref},true).catch(()=>{});
          return;
        }
        if (body.op==="prepare") {
          if (result.clarify) {
            note(({name:"无法唯一匹配已授权项目。请写完整仓库名，例如 组织名/项目名。",
              direction:"没有找到能核对的相关实现。请换个模块名、技术关键词或使用下方的手动选择。"
            })[result.clarify]||"请只填写要读取的项目名和方向，不要粘贴密钥或链接。");
            return;
          }
          if (!result.ref || !result.sources?.length || chosen.length || repo) throw new Error();
          repo={repo:result.repo,sha:result.sha,ref:result.ref,app:true,automatic:true,truncated:result.truncated};
          verifiedAt=Date.now();
          picked=filesForReview(result.sources);
          chosen=picked.map(r=>({...r,ref:r,text:r.suggestion||""}));
          show("review");
          return;
        }
        if (body.op==="disconnect") {
          changes?.postMessage("github");
          close();opts.error("本站已断开 GitHub。若要撤销应用安装，请前往 GitHub 设置。");return;
        }
        if (body.op==="begin") {
          const link=el("a","前往 GitHub 确认只读授权 ↗");
          const url=new URL(result.authorize);
          if (url.origin!=="https://github.com" || url.pathname!=="/login/oauth/authorize" || url.username || url.password)
            throw new Error();
          link.href=url.href;link.rel="noreferrer noopener";
          source.replaceChildren(link,el("p","将在 GitHub 网页完成授权并返回本站，无需下载。离开会清空临时选材。"));
          note("仅在 GitHub 完成授权，请勿粘贴令牌。");return;
        }
        if (body.op==="repositories") {
          const list=el("div","","pm-pages");
          for (const name of result.repositories) list.append(button(name,()=>github({op:"catalog",repo:name},true)));
          source.replaceChildren(el("p",list.childElementCount?"选择仓库，只读取你指定的文件片段。":"没有已授权的只读仓库。"),list,
            button("返回",()=>show("repo")),disconnectButton());
          note("");return;
        }
        if (body.op==="recommend" && result.clarify) {
          note(({no_match:"没有匹配的只读仓库，请更换语言或手动选择。",ambiguous:"有几个项目都适合。可以指定语言，或手动选一个。",
            too_many:"候选超过 20 个。请先指定语言或手动选择。"})[result.clarify]||"可比较的线索不足，请手动选择仓库。");
          return;
        }
        if (["catalog","sync","recommend"].includes(body.op)) {
          if (repo) {
            if (result.repo!==repo.repo) throw new Error();
            if (result.sha===repo.sha) {repo.pending=null;show("repo");note("已是当前版本。");return;}
            repo.pending=result;
          } else repo={...result,app,recommended:body.op==="recommend"};
        } else {
          if (repo.sha!==result.sha || repo.repo!==result.repo || app && !result.ref) throw new Error();
          repo.ref=result.ref; verifiedAt=Date.now();
          picked=filesForReview(result.sources);
        }
        show("repo");
      } catch (e) {
        if (!active()) return;
        if (app && body.op==="read" && onBlocked && e.status===422 && e.category==="github_file_blocked" &&
            Number.isInteger(e.blockedIndex) && e.blockedIndex>=0 && e.blockedIndex<body.paths.length) {
          onBlocked(e.blockedIndex);
        } else if (app && e.status===504 && e.category==="github_timeout") {
          if (repo) {close();opts.error("GitHub 响应超时，未能核实当前版本。请重新选择仓库。");}
          else note("GitHub 响应超时，请稍后重试。无需重新授权。");
        } else if ([401,403].includes(e.status) || app && repo) {
          close();opts.error("仓库访问或版本核验未通过，请重新选择。");
        } else if (body.op==="recommend") {
          note("暂时无法核实推荐。可手动选仓或重新连接 GitHub。");
        } else if (!app && e.status===429) {
          note("公开仓库读取繁忙或已达限额，请稍后再试。已选材料仍在本页。");
        } else if (!app && (e.status>=500 || !e.status)) {
          note("暂时无法读取 GitHub，请稍后再试。已选材料仍在本页。");
        } else note("请核对仓库名称、只读授权、文件版本及行号后再试。");
      } finally {
        if (key===epoch) {
          wait=false;
          if (dialog.open && approval) update();
        }
      }
    }
    function filesForReview(items) {
      return items.map(r=>({...r,sha:repo.sha,repo:repo.repo,raw:r.text,text:"",owner:"待确认",
        ...(repo.app?{repositoryRef:repo.ref}:{})}));
    }
    function disconnectButton() {return button("断开本站授权",()=>github({op:"disconnect"},true));}
    function excerpt(r, host) {
      if (r.kind==="document") {
        const d=el("details");
        d.append(el("summary",r.title+" · 版本 "+r.version+" · 第 "+r.page+" 页 · L"+r.start+"–"+r.end),el("pre",r.raw));
        host.append(d);return;
      }
      if (r.kind==="manual") {
        host.append(el("small",narrationOn() && tab==="review" ?
          "一条只选一种归属，个人贡献请与团队结果分开填写。换行仍算一条。" :
          "手动补充 · 换行合并为一条，不附外部证据"));
        return;
      }
      const d=el("details");
      d.append(el("summary",location(r)));
      if (r.kind==="pdf") {
        const canvas=el("canvas"); d.append(el("p",r.raw), canvas);
        d.addEventListener("toggle",()=>{if (doc && d.open && d.isConnected) doc.render(r.page,canvas).catch(()=>{});});
      } else {
        const link=el("a",r.kind==="pull"?"在 GitHub 查看 PR 最新状态 ↗":"在 GitHub 查看固定版本 ↗");
        link.target="_blank"; link.rel="noreferrer noopener";
        if (change(r)) {
          link.href="https://github.com/"+r.repo+"/"+r.kind+"/"+r.number;
          d.append(el("pre",r.raw),link,el("small","仅供核对。PR 说明不能证明已经部署，提交记录也不等于个人贡献。"));
          host.append(d);return;
        }
        link.href="https://github.com/"+r.repo+"/blob/"+r.sha+"/"+r.path.split("/").map(encodeURIComponent).join("/")+"#L"+r.start+"-L"+r.end;
        const code=el("pre");
        const lines=r.raw.split("\n");
        lines.forEach((v,i)=>{
          const line=i+r.start;
          const active=!r.repositoryRef && r.review_notes?.some(n=>r.text.includes(n.text) && line>=n.start && line<=n.end);
          code.append(el(active?"mark":"span",line+"  "+v+(i<lines.length-1?"\n":"")));
        });
        d.append(code,link,el("small","切到其他标签会清空临时选材，请优先在这里核对。"));
      }
      host.append(d);
    }
    function historyPicker(host, choices) {
      const activeRepo=repo, key=epoch, ticket=generation;
      const live=()=>current(key) && activeRepo===repo && ticket===generation && host.isConnected;
      const controls=el("div","","pm-pages"), results=el("div","","pm-history");
      const summary=el("small");
      const refresh=()=>{
        summary.textContent=[...choices.values()].map(r=>r.label).join(" · ")||"每类可选一条，核对变更后再写摘要。";
      };
      async function load(kind, page) {
        if (!live() || wait) return;
        wait=true;
        results.replaceChildren(el("small","正在读取 GitHub 记录…"));
        try {
          const data=await gitRequest({op:"history", repo:repo.repo, sha:repo.sha, kind, page},true);
          if (!live()) return;
          results.replaceChildren();
          for (const row of data.entries) {
            const label=kind==="commit"?"提交 "+row.number.slice(0,9):"PR #"+row.number;
            const option=el("label"), c=el("input");
            c.type="checkbox";
            c.checked=choices.get(kind)?.number===row.number;
            c.onchange=()=>{
              if (!live()) return;
              for (const check of results.querySelectorAll("input")) if (check!==c) check.checked=false;
              if (c.checked) choices.set(kind,{...row,label});else choices.delete(kind);
              refresh();
            };
            option.append(c,el("span",label+" · "+row.title));results.append(option);
          }
          if (!data.entries.length) results.append(el("small","当前没有可选记录。"));
          const pager=el("div","","pm-pages");
          if (page>1) pager.append(button("上一页",()=>load(kind,page-1)));
          if (data.more) pager.append(button("下一页",()=>load(kind,page+1)));
          pager.append(button("收起记录",()=>results.replaceChildren()));
          results.append(pager);
        } catch (_) {
          if (live()) {close();opts.error("无法核实 GitHub 历史，请重新检查授权与版本。");}
        } finally { if (key===epoch) wait=false; }
      }
      if (repo.history.includes("commit")) controls.append(button("查看提交",()=>load("commit",1)));
      if (repo.history.includes("pull")) controls.append(button("查看 PR",()=>load("pull",1)));
      controls.append(button("取消历史选择",()=>{
        choices.clear();results.replaceChildren();refresh();
      }));
      refresh();host.append(controls,summary,results);
    }
    function renderRepo() {
      if (!repo) {
        const name=input("组织或用户/仓库名"); name.id="projectRepo";
        const picker=el("div","","pm-repo-picker"), manual=el("section"), entry=el("div","","pm-repo-entry");
        source.append(picker);
        const readDir=button("读取目录",()=>github({op:"sync",repo:name.value.trim()}),"button primary");
        entry.append(name,readDir);
        manual.append(el("h3","打开公开仓库"),entry,
          el("p","无需令牌，只读访问。代码和测试取自同一次提交。"),
          el("small","可从公开 Python 代码中提取部分分支条件和测试断言，其他内容请手动概括。"));
        picker.append(manual);
        if (connected) {
          const account=el("section"), heading=el("div","","pm-row");
          heading.append(el("h3",authorizedGithub?"已连接 GitHub":"关联我的 GitHub"));
          account.append(heading);
          const manage=el("a",authorizedGithub?"更换授权仓库 ↗":"在 GitHub 选择仓库 ↗");
          manage.href="https://github.com/apps/"+slug+"/installations/new";
          manage.target="_blank"; manage.rel="noreferrer noopener";
          if (!authorizedGithub) {
            picker.append(account);
            if (slug) heading.append(manage);
            account.append(el("p","首次使用请先在 GitHub 选择仓库，保存后回到这里连接。已选过仓库可直接授权。"));
            function option(text) {
              const box=el("input"), label=el("label","","pm-agree");
              box.type="checkbox";box.autocomplete="off";
              label.append(box,el("span",text));account.append(label);return box;
            }
            const consent=option("同意本站只读访问我在 GitHub 授权的仓库。切换标签会清空当前选材。");
            const keep=canRemember && option("保持关联。凭据加密保存，今后登录可按需续期，直到断开或授权失效。");
            const all=option("也允许 GitHub 中已选择 All repositories 的安装，包括以后新增的仓库。");
            const begin=button("连接 GitHub App",()=>{
              if (consent.checked) github({op:"begin",consent:true,...(keep?.checked?{remember:true}:{}),
                ...(all.checked?{include_all:true}:{})},true);
            },"button primary");
            begin.disabled=true;consent.onchange=()=>{begin.disabled=!consent.checked;};
            account.append(begin);
          } else {
            picker.prepend(account);
            if (slug) heading.append(manage);
            const actions=el("div","","pm-row");
            actions.append(button("查看已授权仓库",()=>github({op:"repositories"},true),"button primary"),disconnectButton());
            account.append(el("p",remembered?"已保持关联，按需续期。断开后，所有设备都要重新授权。":"本次为临时连接，有效期最长 15 分钟。"),actions);
            const request=input("项目名和面试方向");
            request.id="materialsRequest";
            request.placeholder="例如，读一下 Atlas，重点问缓存过期";
            request.addEventListener("keydown",event=>{
              if (event.key==="Enter" && !event.isComposing) {event.preventDefault();prepare(request.value);}
            });
            const practice=el("section"), prompt=el("div","","pm-repo-entry");
            prompt.append(request,button("自动准备面试",()=>prepare(request.value)));
            practice.append(el("h3","想练哪个项目？"),prompt,
              el("small","也可以在聊天框说「用 Atlas 深挖缓存过期」。只读授权范围内的相关片段与变更，核对摘要后才发给面试官。"));
            const lang=el("select"), options=el("div","","pm-repo-entry");
            lang.setAttribute("aria-label","推荐项目的语言");
            for (const [value,text] of [["","不限语言"],["python","Python"],["java","Java"],["typescript","TypeScript"],
              ["javascript","JavaScript"],["go","Go"],["rust","Rust"],["cpp","C++"],["c","C"],["csharp","C#"],
              ["kotlin","Kotlin"],["swift","Swift"],["php","PHP"],["ruby","Ruby"],["scala","Scala"],
              ["dart","Dart"],["shell","Shell"],["vue","Vue"],["html","HTML"]]) lang.add(new Option(text,value));
            options.append(lang,button("让 AI 选仓并打开目录",()=>github({op:"recommend",consent:true,tie_break:"latest_push",
              ...(lang.value?{language:lang.value}:{})},true)));
            const recommend=el("section");
            recommend.append(el("h3","从授权仓库中推荐项目"),
              el("p","最多比较最近推送的 20 个项目。得分接近时，优先打开最近推送的项目。"),
              el("small","AI 只收到临时代号、语言、规模和活跃度分档、推送先后顺序，看不到仓库名、具体时间和源码。"),
              options);
            picker.append(practice,recommend);
          }
        } else manual.append(el("p","本站未启用 GitHub App，只能读取公开仓库。"));
        return;
      }
      if (repo.recommended) source.append(el("small","AI 已选出这个项目。"+
        (repo.tie_break==="latest_push"?"几个候选得分接近，优先打开了最近推送的项目。":"")+
        "请选择要核实的文件、提交或 PR，也可清除后手动选仓。"));
      source.append(el("strong",repo.repo),el("p","提交 "+repo.sha,"pm-sha"));
      const tools=el("div","","pm-pages");
      if (!repo.automatic) tools.append(button("检查更新",()=>github({op:repo.app?"catalog":"sync",repo:repo.repo})));
      tools.append(button("清除此仓库",()=>{if (!wait) {dropRepo();show("repo");}}));
      if (repo.app) tools.append(disconnectButton());
      source.append(tools);
      if (repo.pending) {
        const next=repo.pending, {same,changed,absent}=delta(repo,next,picked);
        source.append(el("p","新版本 "+next.sha.slice(0,9)+" · 沿用 "+same.length+" 段，重读 "+changed.length+
          " 段，移除 "+absent.length+" 段。"+(next.truncated?"新目录未列全。":"")+"更新会清除旧代码选择与引用，请重新确认。","pm-warn"),
          button("更新并重新核对",()=>github({op:"update"}),"button primary"));
        return;
      }
      if (repo.truncated) source.append(el("p","目录不完整，未列出不代表文件不存在。","pm-warn"));
      if (picked.length) {
        source.append(el("p","打开文件核对行号，添加后请自己概括证据。源码不会随摘要发送。"));
        for (const r of picked) {excerpt(r,source);source.append(choice(r));}
        return;
      }
      const files=el("div","","pm-files"), selected=new Map(), changes=new Map();
      if (repo.app && repo.history?.length) historyPicker(source,changes);
      source.append(el("p","最多选 4 个文件。可指定起始行，每段最多 80 行或 3,000 字符。"));
      for (const f of repo.files) {
        const pair=el("div"), label=el("label"), check=el("input");
        check.type="checkbox"; check.autocomplete="off";
        label.append(check,document.createTextNode(({test:"测试",code:"实现"})[f.kind]||"文档"),el("span",f.path));
        const line=input("起始行","1"); line.type="number"; line.min=1;line.max=99999;
        check.onchange=()=>{ if (check.checked) selected.set(f.path,line);else selected.delete(f.path); };
        pair.append(label,line); files.append(pair);
      }
      const read=button("读取所选片段",()=>{
        if ((!selected.size && !changes.size) || selected.size>4 || [...selected.values()].some(n=>!n.value||!n.checkValidity()))
          return note("请选择文件或历史记录，并检查起始行。");
        const requestFiles=[...selected];
        github({op:"read",repo:repo.repo,sha:repo.sha,paths:requestFiles.map(([path,n])=>path+"#L"+n.value),
          ...(changes.size?{changes:[...changes.values()].map(r=>r.key)}:{})},repo.app,index=>{
            const [path,line]=requestFiles[index];
            selected.delete(path);
            const row=line.parentElement, box=row.querySelector('input[type="checkbox"]');
            box.checked=false;box.disabled=true;line.disabled=true;
            row.querySelector("label").append(el("small","已拦截","pm-warn"));
            note("已取消选择「"+path+"」。文件格式不支持或可能含敏感信息。其余选择已保留，请核对后再读取。");
          });
      },"button primary");
      const filter=input("筛选文件名");
      filter.oninput=()=>{
        const search=filter.value.trim().toLowerCase();
        for (const row of files.children) row.hidden=!row.textContent.toLowerCase().includes(search) && !row.querySelector("input").checked;
      };
      source.append(filter,files,read);
    }

    function update() {
      if (!approval) return;
      const material=tools.summary(chosen);
      const used=tools.chars(material), left=tools.projectLimit-used;
      count.textContent=material ? used+" / "+tools.projectLimit+" 字（含编号） · "+
        (left<0?"超出 "+(-left)+" 字":"还能写 "+left+" 字") : "最多 8 条，共 "+tools.projectLimit+" 字（含编号）";
      summary.textContent=material||"请逐条填写脱敏事实，去除联系方式、地址、凭据、路径与指令。";
      compared.replaceChildren(...tools.compare(chosen).map(s=>el("p",s)));
      const stale=repo?.pending && chosen.some(isRepo);
      const valid=!stale && !!material && left>=0;
      // Consent belongs to exactly this draft, including while an access
      // check is in flight. A changed draft needs a fresh click after it.
      approval.disabled=wait || !valid;
      $("Actions").querySelectorAll("button").forEach(b=>{b.disabled=!valid || !approval.checked || wait;});
      note(stale ? "仓库版本已变化，请先更新或清除仓库。" : valid ? "" : material ?
        "请精简 "+(-left)+" 字。优先保留你做的工作、关键条件和验证结果。" : "请补全或修改上方事实。");
    }
    function prioritize(i) {
      if (i<=0 || !chosen[i]) return;
      chosen.unshift(chosen.splice(i,1)[0]);
      show("review");
    }
    function evidence(host,items,editable=false,citations=[]) {
      if (items.length<2) return;
      function focus(i) {
        const box=review.querySelectorAll(":scope > article")[i];
        if (box) {
          const details=box.querySelector("details");
          if (details) details.open=true;
          box.tabIndex=-1;box.focus({preventScroll:true});box.scrollIntoView({block:"start"});
        }
      }
      window.ForgeEvidenceMap.render(host,items,{focus,...(editable && items===chosen?{prioritize}:{citations})});
    }
    function codeNotes(box,r,t,invalidate) {
      if (!Array.isArray(r.review_notes) || r.repositoryRef || !isRepo(r)) return;
      const notes=r.review_notes.filter(n=>n && Number.isInteger(n.start) && Number.isInteger(n.end) &&
        n.start>=r.start && n.end>=n.start && n.end<=r.end && typeof n.text==="string" &&
        tools.chars(n.text)<=370 && tools.allowed(n.text));
      if (!notes.length) return;
      const view=el("section","","pm-hints"), choose=el("select"), fact=el("p");
      choose.setAttribute("aria-label","选择代码线索");
      for (const n of notes) choose.add(new Option("L"+n.start+"–"+n.end+" · "+n.text.split("：")[0]));
      const selected=()=>notes[choose.selectedIndex];
      const use=button("采用线索",()=>{
        const value=selected().text;
        if (!box.isConnected || chosen.indexOf(r)<0 || r.text.includes(value)) return;
        r.text=t.value=r.text.trim()+value;
        invalidate();paint();t.focus();
      },"button pm-code-facts");
      const paint=()=>{
        fact.textContent=selected().text;
        const lines=box.querySelectorAll("pre > span, pre > mark");
        const lineRange=selected();
        for (const [i,node] of lines.entries()) {
          const line=r.start+i;
          node.classList.toggle("pm-relevant", line>=lineRange.start && line<=lineRange.end);
        }
        use.disabled=r.text.includes(selected().text);
        use.textContent=use.disabled?"已采用":r.text?"追加线索":"采用线索";
      };
      const original=box.querySelector("details");
      original?.addEventListener("toggle",()=>{
        if (!original.open) return;
        const mark=original.querySelector(".pm-relevant");
        if (mark) mark.scrollIntoView({block:"nearest"});
      });
      choose.onchange=paint;
      t.addEventListener("input",paint);
      view.append(choose,fact,el("small","仅提取局部语句。请对照原文核实，采用后会将标识符和数值写入摘要。"),use);
      paint();box.append(view);
    }
    function renderReview() {
      const auto=repo?.automatic && chosen.length && chosen.every(isRepo);
      if (!auto) {
        review.append(el("h3",chosen.length>1 ? "这次从哪条事实问起？" : "说说项目里发生了什么"));
        if (chosen.some(isRepo)) review.append(el("p","请核实实现条件和验证结果。仓库记录不能证明个人贡献。"));
      }
      if (!chosen.length) {
        review.append(button("选一条简历经历",()=>show("pdf")),button("找一段仓库证据",()=>show("repo")));return;
      }
      // The first numbered fact is the preferred starting point for both channels.
      // Reorder the evidence itself. Do not forward the raw repository command.
      const priority=document.createDocumentFragment();
      if (chosen.length>1) {
        const label=el("label","优先核验","pm-row");
        const select=el("select"), kinds={code:"代码",test:"测试",commit:"提交",pull:"PR",pdf:"经历",manual:"补充"};
        select.id="projectPriority";
        select.setAttribute("aria-label","优先核验的依据");
        for (const [i,row] of chosen.entries()) {
          select.add(new Option("S"+(i+1)+" · "+(kinds[row.kind]||"材料"),String(i)));
        }
        select.onchange=()=>{
          if (!review.contains(select)) return;
          prioritize(select.selectedIndex);
          select.selectedIndex=0;
          document.getElementById("projectPriority")?.focus({preventScroll:true});
        };
        label.append(select,el("small","所选依据排在 S1，切换后需重新确认。"));
        priority.append(label);
      }
      const graph=el("div");review.append(graph);
      evidence(graph,chosen,true);
      function invalidate(){approval.checked=false;update();evidence(graph,chosen,true);}
      const fields=[];
      let approvedRole;
      // A restored field can change without an input event. Do not submit the
      // previous value or treat the restored value as already approved.
      function matchesReview() {
        let changed=role.value!==approvedRole;
        for (const {row,text,who} of fields) {
          if (row.text===text.value && row.owner===who.value) continue;
          row.text=text.value;
          row.owner=who.value;
          if (row.suggested && row.owner==="团队" && tools.narrativeOwner(row.text)!=="团队")
            who.value=row.owner="待确认";
          changed=true;
        }
        if (!changed && summary.textContent===tools.summary(chosen)) return true;
        invalidate();
        note("材料或岗位有变化，请核对更新后的预览并重新确认。");
        return false;
      }
      for (const [i,r] of chosen.entries()) {
        const box=el("article"), head=el("div","","pm-row"), who=el("select");
        for (const value of tools.owners) who.append(new Option(value,value,false,r.owner===value));
        who.setAttribute("aria-label","S"+(i+1)+" 的责任归属");
        who.onchange=()=>{r.owner=who.value;delete r.suggested;invalidate();};
        head.append(el("strong","S"+(i+1)),who);
        if (i) head.append(button("设为重点",()=>prioritize(i)));
        head.append(button("移除",()=>{chosen.splice(i,1);show("review");}));
        const t=input(r.kind==="manual"?"写下项目事实，例如哪一批记录验证了哪个结果":r.kind==="pdf"?"请核对经历":r.kind==="commit"?"概括具体对象、改动前后的差异":r.kind==="pull"?"概括 PR 的意图或测试要求，不推断上线情况":"概括本条事实或测试条件，不贴原始代码",r.text,true);
        t.oninput=()=>{
          r.text=t.value;
          if (r.suggested && r.owner==="团队" && tools.narrativeOwner(r.text)!=="团队") {
            who.value=r.owner="待确认";
          }
          invalidate();
        };
        fields.push({row:r,text:t,who});
        box.append(head); excerpt(r,box); codeNotes(box,r,t,invalidate);
        if (r.kind==="test") {
          box.append(el("small","这段测试在什么条件下检查了什么？断言代表预期，不能单凭测试代码认定线上结果。"));
        }
        box.append(t);review.append(box);
      }
      if (chosen.length<8) review.append(button("补充一条事实",()=>addFact()));
      compared=el("aside"); summary=el("p","","pm-summary"); count=el("small");
      summary.tabIndex=0;
      count.setAttribute("aria-live","polite");
      approval=el("input"); approval.type="checkbox";approval.autocomplete="off";approval.id="projectConsent";
      approval.onchange=()=>{approvedRole=role.value;update();};
      const agree=el("label","","pm-agree");
      const attest=chosen.length>1 ? "我确认所选材料属于同一项目且版本可对照。" : "我已核实这条事实，责任归属以上方选择为准。";
      const external=chosen.some(r=>r.kind!=="manual");
      agree.append(approval,el("span",attest+"同意本轮将上方摘要发给面试服务。"+
        (external?"包含保留的原句和采用的线索，不附原文件、路径和行号。":"")+
        "文字问答保留在本人历史。语音另需确认岗位和麦克风权限。"));
      role=input("语音面试岗位",roleName); role.oninput=()=>{roleName=role.value;invalidate();};
      const job=el("label","语音岗位","pm-row");job.append(role);
      if (auto) {
        const edit=button("核对原文或修改",()=>(chosen.length===1?review.querySelector("article"):graph)?.scrollIntoView({block:"start"}));
        const header=el("div","","pm-row");
        header.append(el("strong",repo.repo+" · 摘要草稿"),edit);
        const warning=el("small",repo.truncated?"目录未列全。以下仅为片段线索。":"根据相关片段整理，未运行代码。");
        review.prepend(header,warning,priority,summary,compared,agree,job,count);
      } else {
        graph.before(priority);
        review.append(compared,el("h3","发送前预览"),summary,count,el("p",prompt),job,agree);
      }
      $("Actions").append(button("请用文字追问",()=>send(false,matchesReview),"button primary"),button("进入语音面试",()=>send(true,matchesReview)));
      update();
    }
    async function send(voice,matchesReview) {
      if (wait || !opts.ready() || !scope || !approval.checked || approval.disabled || !matchesReview()) return;
      const key=epoch, ticket=generation, material=tools.summary(chosen);
      const job=role.value.trim();
      wait=true; update();
      try {
        if (!material || tools.chars(material)>tools.projectLimit || !await check(key,ticket) || !current(key) ||
            ticket!==generation || !approval?.checked || !dialog.open || !opts.ready() || !matchesReview()) return;
        if (!await authorized(key,chosen) || !current(key) || ticket!==generation || !approval?.checked ||
            !dialog.open || !opts.ready() || !matchesReview() || tools.summary(chosen)!==material || role.value.trim()!==job) return;
        const selected=refs(chosen), repositoryRef=chosen.find(r=>r.repositoryRef)?.repositoryRef;
        if (voice) {
          const accepted=window.ForgeProjectVoice?.start({role:job,material,...(repositoryRef?{repositoryRef}:{}),...(selected.length?{refs:selected}:{}),onEnd:()=>{if (current(key)) close();}});
          if (!accepted) {note("请检查语音可用性、岗位和摘要，或先结束已有语音。");return;}
          hide(); return;
        }
        if (!opts.empty()) {note("请先处理输入框的草稿或附件。");return;}
        const ticketRows=chosen.map(({ref,...r})=>({...r}));
        hide();
        // Closing a native dialog restores focus to the previous question's
        // button. Let this explicit send follow its reply, without stealing
        // focus when the user is reading a card or just closes the dialog.
        document.activeElement?.closest(".pm-follow")?.closest("#messages")?.focus({preventScroll:true});
        opts.send(prompt,{material,scope,consent:true,...(repositoryRef?{repository_ref:repositoryRef}:{}),...(selected.length?{document_refs:selected}:{})},id=>{
          if (current(key)) {
            snapshots.set(id,ticketRows);
            if (snapshots.size>16) {
              const expired=snapshots.keys().next().value;
              forget(expired);
            }
          }
        });
      } finally {
        if (current(key)) {
          wait=false;
          if (dialog.open && approval) {
            const msg=$("Status").textContent;
            update(); if (msg) note(msg);
          }
        }
      }
    }
    function restore(records) {
      chosen=records.map(r=>({...r,ref:rows.concat(picked).find(s=>s.kind===r.kind&&s.path===r.path&&s.number===r.number&&s.page===r.page&&s.line===r.line)}));
    }
    function showReceipt(node,id,records) {
      const submitted=tools.factTexts(records);
      if (submitted.length!==records.length) {close();return;}
      show("receipt");
      const numbers=[...(node.querySelector(".bubble")?.textContent||"").matchAll(/【S([1-9][0-9]?)】/g)].map(m=>Number(m[1]));
      const graph=el("div");
      review.append(el("h3","这次发送的事实"),graph);
      evidence(graph,records,false,numbers);
      for (const [i,r] of records.entries()) {
        const cited=numbers.includes(i+1);
        const box=el("article","",cited ? "pm-cited" : "");
        box.append(el("strong","S"+(i+1)+" · "+r.owner+(cited?" · 问题引用":" · 已提交")),el("p",submitted[i],"pm-sent"));
        excerpt(r,box);review.append(box);
      }
      $("Actions").append(button("练习说明个人贡献",()=>{close();opts.train();}),button("重新核对后再问",()=>{
        if (records!==snapshots.get(id)) return;
        restore(records);
        show("review");
      }));
    }
    function lastTurn() {return Array.from(snapshots.keys()).at(-1);}
    function cite(node,id) {
      if (!id || !snapshots.has(id) || node.querySelector(".pm-follow")) return;
      const actions=el("div","","pm-follow");
      actions.dataset.anchor=id;
      const revisit=add=>open("review","","",{node,id,add});
      if (id===lastTurn()) {
        document.querySelectorAll(".pm-supplement,.pm-supplement-tip").forEach(b=>b.remove());
        if (snapshots.get(id).length<8) {
          actions.append(button("补充后追问",()=>revisit(true),"button pm-supplement"));
          if (narrationOn() && snapshots.get(id).every(r=>r.kind==="manual"))
            actions.append(el("small","也可输入「项目补充：…」","pm-supplement-tip"));
        }
      }
      actions.append(button("查看这次的项目依据",()=>revisit(false),"button project-citation"));
      node.querySelector(".message-content")?.append(actions);
    }
    $("Open").onclick=$("Menu").onclick=open;
    if ($("Space")) $("Space").onclick=()=>open("library");
    $("Clear").onclick=close;
    $("Close").onclick=close;
    dialog.addEventListener("cancel",close);
    window.addEventListener("pagehide",close);
    window.addEventListener("focus",poll);
    document.addEventListener("visibilitychange",()=>{if(document.hidden) close();else poll();});
    function canBrowse(destination) {
      return !wait && !dialog.open && opts.ready() && ["pdf","library","repo"].includes(destination) &&
        (destination==="library" || !(chosen.length || repo || doc));
    }
    async function preview(destination) {
      if (!canBrowse(destination)) return false;
      const key=epoch;
      await open(destination);
      return current(key) && dialog.open && tab===destination;
    }
    function narrationOn() {return opts.narrationEnabled?.()===true;}
    return {close, sync, cite, preview, narrate, narrativeTarget, browse:(destination,job)=>{
      if (!canBrowse(destination)) return false;
      open(destination,"",job); return true;
    }, prepare:(request,job)=>{
      if (wait || repo || chosen.length || doc || dialog.open) return false;
      open("repo", request, job); return true;
    },valid:entry=>entry?.scope===scope && ctx()===owner};
  }
  window.ForgeMaterials=Object.freeze({mount});
})();
