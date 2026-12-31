# -*- coding: utf-8 -*-
"""Build a PRIVATE study site for the personal structured interview QA.

Splits the maintained Markdown by top-level `## ` into one page per chapter,
keeps the in-chapter `### P0/P1/P2` importance tiers as colored badges, and
writes index.html + chapter-NN.html styled with the project's library.css.
The output is deployed to a private directory OUTSIDE the public repo and is
served only to the permanent super admin.
"""
from __future__ import annotations
import argparse, html, json, re, sys
from pathlib import Path
from bs4 import BeautifulSoup
from bs4.element import NavigableString

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.build.build_library import render_markdown, LIBRARY_CSS_VERSION, ASSET_VERSION, LIBRARY_MERMAID_VERSION  # noqa: E402

BOOK_TITLE = "AI 开发与算法面试问答"
BOOK_CATEGORY = "项目学习笔记"
BOOK_ABOUT = ("先选开发或算法，两条路线都包含通用题。按 P0 基础与高频、P1 进阶追问、"
              "P2 岗位选练的顺序学习，也可以按题型单独练习。")

HEADING = re.compile(r"^(#{1,6})\s+(\S.*)$")
TIER_H3 = re.compile(r'<h3 id="([^"]*)">(P[012])([^<]*)</h3>')


def split_chapters(text: str):
    """Fence-aware split by `## ` (H2). Also demote stray single `#` in body to `##`."""
    lines = text.replace("\r\n", "\n").split("\n")
    inf = False; f = ""; marks = []
    for i, l in enumerate(lines):
        s = l.lstrip()
        if s.startswith(("```", "~~~")):
            m = s[:3]
            if not inf: inf, f = True, m
            elif m == f: inf, f = False, ""
            continue
        if inf: continue
        if re.match(r"^##\s+(?!目录\s*$)\S", l):
            marks.append((i, re.sub(r"^##\s+", "", l).strip()))
    if not marks:  # fallback: whole doc one chapter
        return [(BOOK_TITLE, "\n".join(lines))]
    chapters = []
    for r, (idx, title) in enumerate(marks):
        e = marks[r + 1][0] if r + 1 < len(marks) else len(lines)
        body = "\n".join(lines[idx + 1:e]).strip()
        # demote stray top-level # in body (fence-aware not needed here: render only)
        chapters.append((title, body))
    return chapters


def demote_h1(body: str) -> str:
    out = []; inf = False; f = ""
    for l in body.split("\n"):
        s = l.lstrip()
        if s.startswith(("```", "~~~")):
            m = s[:3]
            if not inf: inf, f = True, m
            elif m == f: inf, f = False, ""
            out.append(l); continue
        if not inf and re.match(r"^#\s+\S", l):
            l = "## " + l[2:]
        out.append(l)
    return "\n".join(out)


_TITLE_MAP = None
_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")

def load_title_map():
    global _TITLE_MAP
    if _TITLE_MAP is not None:
        return _TITLE_MAP
    mp = {}
    try:
        manifest = json.loads((ROOT / "library" / "manifest.json").read_text(encoding="utf-8"))
        for mod in manifest.get("modules", []):
            for c in mod.get("chapters", []):
                u = c.get("url")
                if u:
                    mp[u] = c.get("title") or ""
    except Exception:
        pass
    _TITLE_MAP = mp
    return mp


def expand_read_links(text: str, mp: dict) -> str:
    """Rewrite `小林延伸阅读：[工具调用·18](url)、…` into a one-link-per-line list
    using the real article titles (resolved from the library manifest)."""
    out = []
    for line in text.split("\n"):
        if "小林延伸阅读" in line and "](" in line:
            links = _LINK_RE.findall(line)
            if links:
                out.append("**小林延伸阅读：**")
                out.append("")
                for label, url in links:
                    m = re.search(r"/library/([^)\s#?]+)", url)
                    key = m.group(1) if m else ""
                    title = mp.get(key) or label
                    out.append(f"- [{title}]({url})")
                out.append("")
                continue
        out.append(line)
    return "\n".join(out)


def topic_of(title: str) -> str:
    t = title
    if any(k in t for k in ("更新与长期维护", "使用说明", "第一轮", "模块目录", "衍生关系", "复习与自测")):
        return "导读与维护"
    if "项目专项" in t or "项目深挖" in t or t.startswith("三个项目"):
        return "项目专项深挖"
    if any(k in t for k in ("Agent 编排", "Agent 架构", "评测", "RAG", "Python", "FastAPI", "数据库", "Redis", "计算机网络", "Transformer", "手撕")):
        return "核心知识主线"
    return "其他"


def clean_intro(body: str) -> str:
    for line in body.split("\n"):
        s = line.strip()
        if not s or s.startswith(("#", "```", "|", ">", "-", "*", "<", "!", "本节题目", "本组题号", "本章题号")):
            continue
        s = re.sub(r"[`*_>#\[\]]", "", s)
        s = re.sub(r"\([^)]*\)", "", s).strip()
        if s:
            return s[:90]
    return ""


TIER_CSS = """<style>
.tier{display:inline-flex;align-items:center;gap:8px;margin:26px 0 12px;padding:8px 14px;border-radius:10px;font-weight:750;font-size:16px}
.tier-p0{background:#e7f6ee;color:#0f7a4b;border:1px solid #9bd9bb}
.tier-p1{background:#eef2ff;color:#3b45b5;border:1px solid #b9c1f2}
.tier-p2{background:#f4f5f8;color:#647188;border:1px solid #d6dded}
.tier .badge{font:700 12px/1 var(--font-mono,monospace);padding:2px 6px;border-radius:6px;background:rgba(0,0,0,.08)}
@media (prefers-color-scheme: dark){.tier-p0{background:#17382b;color:#79d8a8;border-color:#2c6b4c}.tier-p1{background:#242a55;color:#b9c1f2;border-color:#3b45b5}.tier-p2{background:#1c2431;color:#a7b2c4;border-color:#33405a}}
</style>"""


def tier_badges(body_html: str) -> str:
    def repl(m):
        hid, code, rest = m.group(1), m.group(2), m.group(3)
        cls = {"P0": "tier-p0", "P1": "tier-p1", "P2": "tier-p2"}[code]
        return f'<div class="tier {cls}" id="{hid}"><span class="badge">{code}</span>{html.escape(rest.strip())}</div>'
    return TIER_H3.sub(repl, body_html)


QA_CSS = """<style>
.reader-body.qa-page{background:#f5f7fa;padding:16px 18px 40px;border-radius:14px;max-width:none}
@media(min-width:1441px){.chapter-shell.site-shell-cols{width:calc(100% - 40px)!important}}
@media(min-width:1800px){.chapter-shell.site-shell-cols{grid-template-columns:240px minmax(0,1fr) 300px!important}}
.qa-toolbar{position:sticky;top:0;z-index:6;display:flex;gap:16px;flex-wrap:wrap;align-items:center;background:rgba(245,247,250,.94);backdrop-filter:blur(6px);padding:10px 4px;margin:-6px 0 14px;border-bottom:1px solid var(--line)}
.qa-toolbar .grp{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.qa-toolbar .lbl{font-size:12px;color:var(--muted)}
.qa-toolbar button{border:1px solid var(--line);background:var(--panel);color:var(--text);border-radius:8px;padding:6px 11px;font:inherit;font-size:13px;cursor:pointer}
.qa-toolbar button.active{background:var(--brand);border-color:var(--brand);color:#fff}
.qa-card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:22px 26px;margin:22px 0;box-shadow:0 6px 20px rgba(31,42,68,.05)}
.qa-card[hidden]{display:none}
.qa-header{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:4px}
.qa-id{font-family:var(--font-mono,monospace);font-size:12px;font-weight:700;color:var(--brand);background:var(--brand-soft);border-radius:6px;padding:3px 8px}
.qa-priority{font-size:12px;font-weight:700;border-radius:999px;padding:3px 10px;border:1px solid}
.qa-priority.p0{color:#0f7a4b;background:#e7f6ee;border-color:#9bd9bb}
.qa-priority.p1{color:#3b45b5;background:#eef2ff;border-color:#b9c1f2}
.qa-priority.p2{color:#647188;background:#f4f5f8;border-color:#d6dded}
.qa-actions{margin-left:auto;display:flex;gap:6px}
.qa-actions button{font-size:12px;color:var(--muted);background:transparent;border:1px solid var(--line);border-radius:7px;padding:3px 9px;cursor:pointer}
.qa-title{font-size:20px;font-weight:700;line-height:1.5;margin:10px 0 16px}
.qa-answer{font-size:16px;line-height:1.85}
.qa-answer p{margin:12px 0}
.qa-answer :is(p,li,td,th,.qa-followup){overflow-wrap:anywhere}
.qa-answer :is(ul,ol){margin-block:10px 16px}
.qa-answer li::marker{color:var(--brand);font-weight:650}
.qa-answer li>p{margin:6px 0}
.qa-answer .qa-followup{display:block;margin-block:18px 5px}
.qa-answer :is(pre,table,.codehilite){max-width:100%;overflow-x:auto}
.qa-answer ul,.qa-answer ol{padding-left:1.5em}
.qa-answer li{margin:8px 0}
.qa-answer strong{color:var(--brand)}
.qa-references{margin-top:16px;border-top:1px dashed var(--line);padding-top:12px}
.qa-references summary{cursor:pointer;font-size:13px;color:var(--brand);font-weight:600;list-style:none}
.qa-references summary::-webkit-details-marker{display:none}
.qa-references summary::before{content:'\\25B9  ';font-size:12px}
.qa-references[open] summary::before{content:'\\25BF  '}
.qa-references ul{margin:8px 0 0;padding-left:1.2em}
.qa-related{margin-top:12px;border-top:1px solid var(--line);padding-top:12px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:13px}
.qa-related .rlabel{color:var(--muted)}
.qa-related a{display:inline-block;padding:4px 10px;border-radius:8px;background:var(--brand-soft);color:var(--brand);text-decoration:none;font-size:12.5px;font-weight:600;line-height:1.45;max-width:100%}
.qa-related.proj a{background:#fdf0df;color:#b5701a}
.qa-group{font-size:1.05em;font-weight:750;margin:30px 0 10px;color:var(--text)}
.reader-body.qa-page[data-mode="recite"] .qa-answer{display:none}
.reader-body.qa-page[data-mode="recite"] .qa-card.open .qa-answer{display:block}
.reader-body.qa-page[data-mode="recite"] .qa-references,.reader-body.qa-page[data-mode="recite"] .qa-related{display:none}
.reader-body.qa-page[data-mode="recite"] .qa-card.open .qa-references,.reader-body.qa-page[data-mode="recite"] .qa-card.open .qa-related{display:block}
.qa-card.collapsed .qa-answer{display:none}
.qa-fav.on{color:#c2410c !important;border-color:#f0b892 !important;background:#fff4ea !important}
.qa-track{margin-top:14px;border-top:1px solid var(--line);padding-top:12px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;font-size:13px}
.qa-track .rlabel{color:var(--muted)}
.qa-track .qa-mark{border:1px solid var(--line);background:var(--panel);color:var(--muted);border-radius:999px;padding:2px 10px;font-size:12.5px;cursor:pointer}
.qa-track .qa-mark.active[data-mark="weak"]{color:#b91c1c;background:#fdecec;border-color:#f3b4b4}
.qa-track .qa-mark.active[data-mark="reviewing"]{color:#3b45b5;background:#eef2ff;border-color:#b9c1f2}
.qa-track .qa-mark.active[data-mark="mastered"]{color:#0f7a4b;background:#e7f6ee;border-color:#9bd9bb}
.qa-preview{position:absolute;z-index:60;width:min(360px,86vw);background:var(--panel);border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 32px rgba(20,30,55,.18);padding:14px 16px;font-size:13px}
.qa-preview-title{font-weight:700;font-size:14px;color:var(--text);margin-bottom:6px}
.qa-preview-snip{white-space:pre-line;overflow-wrap:anywhere;color:var(--muted);line-height:1.6;max-height:120px;overflow:auto}
.qa-preview-open{display:inline-block;margin-top:8px;color:var(--brand);font-weight:600;text-decoration:none}
.sol-rail-right .toc a{font-size:13.5px;line-height:1.55;padding:5px 8px}
.sol-rail-right .toc li.q-p0>a{font-weight:700}
.shell>#chapterGrid.chapter-grid{grid-template-columns:repeat(auto-fill,minmax(min(380px,100%),1fr));gap:16px;padding:14px 0;border:0;background:transparent}
.shell>#chapterGrid.chapter-grid .chapter-card{border:1px solid var(--line);border-radius:12px;padding:16px 18px;background:var(--panel)}
@media(prefers-color-scheme:dark){.reader-body.qa-page{background:var(--bg)}.qa-priority.p0{background:#17382b;color:#79d8a8;border-color:#2c6b4c}.qa-priority.p1{background:#242a55;color:#b9c1f2;border-color:#3b45b5}.qa-priority.p2{background:#1c2431;color:#a7b2c4;border-color:#33405a}.qa-related.proj a{background:#3a2a12;color:#ffc474}}
@media(max-width:640px){.qa-card{padding:16px 15px;border-radius:9px;margin:14px 0}.qa-title{font-size:18px}.reader-body.qa-page{padding:12px 10px 30px}.qa-toolbar{gap:10px}}
</style>"""

STUDY_CSS = """<style>
@view-transition{navigation:none}
.study-row.study-jump{display:none}
@media(max-width:1100px){.study-row.study-jump{display:flex;margin-top:8px}.study-jump select{width:100%;max-width:100%;flex:auto}}
.study-panel{margin:16px 0;padding:14px 0;border-block:1px solid var(--line)}
.study-row,.study-pri{display:flex;align-items:center;flex-wrap:wrap;gap:8px;min-width:0}
.study-row{gap:10px 16px;font-size:14px}
.study-row label,.study-meta,.study-status{font-size:13px;color:var(--muted);overflow-wrap:anywhere}
.study-row label{display:flex;align-items:center;gap:6px;min-width:0;white-space:nowrap}
.study-row select,.study-row button{min-width:0;max-width:18em;font:inherit;padding:7px 10px;
 border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--text);cursor:pointer}
.study-pri button[aria-pressed=true]{background:var(--brand-soft);border-color:var(--brand);color:var(--brand)}
.study-status{margin-top:10px}
.study-next,.study-status a{font-weight:650;color:var(--brand);margin-left:auto;overflow-wrap:anywhere}
.study-status a{margin-inline-start:12px}
.qa-card{scroll-margin-top:78px}
.shell [hidden]{display:none!important}
.mk-wrap,.mk-chip,.mk-q,.qa-page,.qa-title,.chapter-card{min-width:0;overflow-wrap:anywhere}
.mk-chip,.mk-row>*{max-width:100%}
@media(max-width:640px){
 .study-row{gap:10px}.study-row label{flex:1 1 125px}.study-row select{flex:1;width:0}
 .study-status a{display:block;margin:6px 0 0}.qa-actions{flex-wrap:wrap;margin-left:0}
 .chapter-shell .chapter-nav{display:flex;flex-wrap:wrap;gap:10px}
}
</style>"""


def study_panel(index):
    # Share only navigation metadata across private pages.
    rows = [{"id": key, **{k: v[k] for k in ("f", "a", "p", "track", "type", "devOrder", "algoOrder") if k in v}}
            for key, v in index.items()]
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    buttons = "".join(f'<button type="button" data-pri="{p}">{p}</button>' for p in PRIORITIES)
    return f"""<section class="study-panel" aria-label="学习筛选">
<div class="study-row">
<label>路线<select id="studyTrack"><option value="">全部</option><option value="dev">开发</option><option value="algo">算法</option></select></label>
<label>题型<select id="studyType"><option value="">全部</option></select></label>
<div class="study-pri" role="group" aria-label="优先级"><button type="button" data-pri="">全部级别</button>{buttons}</div>
<label><input type="checkbox" id="studyFirst">先学前 20 题</label>
</div><div class="study-status" aria-live="polite"></div></section>
<script type="application/json" id="studyData">{payload}</script>"""


STUDY_JS = r"""<script>
(function(){
  const one = selector => document.querySelector(selector);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const rows = JSON.parse(one('#studyData').textContent);
  const track = one('#studyTrack'), kind = one('#studyType');
  const current = one('.shelf-topic-link.current')?.getAttribute('href');
  const params = new URLSearchParams(location.search);
  const firstSet = one('#studyFirst');
  firstSet.checked = params.get('first') === '20';
  firstSet.onchange = () => refresh(true);
  const jump=one('#studyJump');
  if(jump) jump.onchange=()=>{
    if(jump.value) location.hash=encodeURIComponent(jump.value);
    jump.selectedIndex=0;
  };
  for(const type of new Set(rows.map(q=>q.type))) kind.add(new Option(type,type));
  for(const [el,key] of [[track,'track'],[kind,'type']]){
    el.value=params.get(key)||'';
    if(el.selectedIndex<0) el.selectedIndex=0;
    el.onchange=()=>refresh(true);
  }
  const priorities = new Set((params.get('priority')||'').split(',').filter(p=>/^P[012]$/.test(p)));
  for(const b of all('[data-pri]')) b.onclick=()=>{
    const p=b.dataset.pri;
    if(!p) priorities.clear();
    else if(priorities.has(p)) priorities.delete(p);
    else priorities.add(p);
    if(priorities.size===3) priorities.clear();
    refresh(true);
  };
  const chapterLinks=all('.shelf-topic-link,.chapter-card a,.breadcrumb a[href="index.html"],.nav-toc,.mock-entry,#mkReport a');
  const files=new Map(chapterLinks.map(a=>[a,a.getAttribute('href')]));
  function refresh(change){
    const query=new URLSearchParams();
    if(track.value) query.set('track',track.value);
    if(kind.value) query.set('type',kind.value);
    if(firstSet.checked) query.set('first','20');
    if(priorities.size) query.set('priority',[...priorities].sort().join(','));
    if(params.get('embedded')==='1') query.set('embedded','1');
    const filtered=!!(track.value||kind.value||priorities.size||firstSet.checked);
    const suffix=query.size?'?'+query:'';
    const url=q=>q.f+suffix+'#'+encodeURIComponent(q.a);
    if(change) {
      const href = new URL(location.href);
      href.search = suffix;
      href.hash = '';
      history.replaceState(null,'',href.href);
    }
    for(const b of all('[data-pri]'))
      b.setAttribute('aria-pressed',b.dataset.pri?priorities.has(b.dataset.pri):!priorities.size);
    const matches=rows.filter(q=>(!track.value||q.track==='both'||track.value===q.track)
      && (!kind.value||kind.value===q.type) && (!priorities.size||priorities.has(q.p)));
    if(track.value) {
      const key=track.value+'Order';
      matches.sort((a,b)=>a.p.localeCompare(b.p)||(a[key]??Infinity)-(b[key]??Infinity));
    }
    if(firstSet.checked) matches.splice(20);
    const byFile=new Map(), positions=new Map();
    matches.forEach((q,i)=>{
      if(!byFile.has(q.f)) byFile.set(q.f,[]);
      byFile.get(q.f).push(q);
      positions.set(q.id,i);
    });
    const local=current?(byFile.get(current)||[]):matches;
    const status=one('.study-status');
    status.textContent=(current?'本章 '+local.length+' 题 · ':'')+
      (matches.length?'共 '+matches.length+' 题 · 按优先级、顺序学习':'没有匹配的题目，请调整筛选');
    if(!one('#mkSetup') && matches.length){
      const first=local[0]||matches[0], a=document.createElement('a');
      a.href=url(first);
      a.textContent=(local.length?'开始学习':'前往匹配章节')+' · '+first.id+' '+first.type+' →';
      status.append(a);
    }
    for(const [a,file] of files){
      a.href=file+suffix;
      if(a.matches('.shelf-topic-link')) a.hidden=filtered&&!byFile.has(file);
    }
    for(const card of all('.chapter-card')){
      const list=byFile.get(files.get(card.querySelector('a')))||[];
      card.hidden=filtered&&!list.length;
      for(const p of ['P0','P1','P2']) card.querySelector('.tier-'+p.toLowerCase()).textContent=p+' '+list.filter(q=>q.p===p).length;
      const link=card.querySelector('.chapter-link');
      if(list.length){
        link.href=url(list[0]);
        link.textContent=list[0].id+' · '+list[0].type+' →';
      }
    }
    const chapters=all('.chapter-card,.shelf-topic-link').filter(el=>!el.hidden);
    if(one('.module-stats')){
      // Chapter order follows the book. Only the study links follow question priority.
      const stats=all('.module-stats strong');
      stats[0].textContent=chapters.length;
      stats[1].textContent=matches.length;
    }
    if(current){
      if(jump){
        jump.length=1;
        const ordered=all('.toc li[data-qid]').sort((a,b)=>
          (positions.get(a.dataset.qid)??Infinity)-(positions.get(b.dataset.qid)??Infinity));
        for(const item of ordered){
          item.parentNode.append(item);
          if(positions.has(item.dataset.qid)) jump.add(new Option(item.textContent,item.querySelector('a').getAttribute('href').slice(1)));
        }
        jump.disabled=!local.length;
      }
      one('.shelf-topic-count').textContent=chapters.length+' 章';
      const rail=all('.shelf-topic-link');
      const i=rail.findIndex(a=>files.get(a)===current);
      for(const a of all('[data-chapter-nav]')){
        const target=(a.dataset.chapterNav==='prev'?rail.slice(0,i).reverse():rail.slice(i+1)).find(el=>!el.hidden);
        a.hidden=!target;
        if(target) a.href=target.href;
      }
      for(const el of all('.qa-card,.toc li[data-qid]')){
        const pos=positions.get(el.dataset.qid);
        el.hidden=pos===undefined;
        const next=el.querySelector('.study-next');
        if(next && !el.hidden){
          const q=matches[pos+1];
          next.hidden=false;
          next.href=q?url(q):'index.html'+suffix;
          next.textContent=q?'下一题 · '+q.id+' →':'返回目录';
        }
        const meta=el.querySelector('.study-meta');
        if(meta && !el.hidden){
          if(!meta.dataset.title) meta.dataset.title=meta.textContent.split(' · 顺序 ')[0];
          meta.textContent=meta.dataset.title+' · 第 '+(pos+1)+' / '+matches.length+' 题';
        }
      }
    }
    window.studySelection={positions,suffix};
    document.dispatchEvent(new Event('studychange'));
  }
  refresh(false);
})();
</script>"""


QA_JS = r"""<script>(function(){
  var page=document.querySelector('.qa-page'); if(!page) return;
  var CFG=window.__QA||{module:'interview-qa-study',title:''};
  var cards=[].slice.call(page.querySelectorAll('.qa-card'));
  var byQid={}; cards.forEach(function(c){byQid[c.getAttribute('data-qid')]=c;});
  function setMode(m){
    page.setAttribute('data-mode',m);
    document.querySelectorAll('[data-qa-mode]').forEach(function(b){b.classList.toggle('active',b.getAttribute('data-qa-mode')===m)});
    cards.forEach(function(c){ if(m==='read') c.classList.add('open'); else c.classList.remove('open'); });
  }
  function markUI(card,mark){ card.setAttribute('data-mark',mark||''); card.querySelectorAll('.qa-mark').forEach(function(b){b.classList.toggle('active', b.getAttribute('data-mark')===mark)}); }
  function jget(u){ return fetch(u,{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}); }
  function jpost(u,b){ return fetch(u,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){if(!r.ok)throw 0;return r.json();}); }
  document.querySelectorAll('[data-qa-mode]').forEach(function(b){b.addEventListener('click',function(){setMode(b.getAttribute('data-qa-mode'))})});
  var idxP=null;
  function loadIdx(){ if(!idxP){ idxP=fetch('qa-index.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():{};}).catch(function(){return {};}); } return idxP; }
  function showPreview(anchorEl,q){
    loadIdx().then(function(idx){
      var info=idx[q]||null; var old=document.getElementById('qaPreview'); if(old&&old.parentNode) old.parentNode.removeChild(old);
      var box=document.createElement('div'); box.id='qaPreview'; box.className='qa-preview';
      var t=document.createElement('div'); t.className='qa-preview-title'; t.textContent=info?info.t:q;
      var s=document.createElement('div'); s.className='qa-preview-snip'; s.textContent=(info&&info.s)?info.s:'（暂无预览）';
      var a=document.createElement('a'); a.className='qa-preview-open'; a.textContent='打开该题 →'; a.href=info?(info.f+'#'+info.a):(anchorEl.getAttribute('href')||'#');
      box.appendChild(t); box.appendChild(s); box.appendChild(a); document.body.appendChild(box);
      var r=anchorEl.getBoundingClientRect();
      box.style.top=(window.pageYOffset+r.bottom+8)+'px';
      box.style.left=Math.max(12,Math.min(window.pageXOffset+r.left, window.pageXOffset+document.documentElement.clientWidth-370))+'px';
      setTimeout(function(){document.addEventListener('click',function h(ev){ if(!box.contains(ev.target)){ if(box.parentNode)box.parentNode.removeChild(box); document.removeEventListener('click',h);} });},0);
    });
  }
  function answerText(answer){
    // Hidden answers lose paragraph breaks in innerText. Read a rendered copy
    // without revealing the original card or including code copy buttons.
    var copy=answer.cloneNode(true);
    copy.setAttribute('aria-hidden','true');
    copy.style.cssText='position:fixed;left:-10000px;top:0;display:block;pointer-events:none';
    copy.querySelectorAll('button').forEach(function(b){b.remove();});
    copy.querySelectorAll('ul,ol').forEach(function(list){
      var num=list.start||1;
      Array.from(list.children).forEach(function(item){
        if(item.tagName!=='LI')return;
        var first=item.querySelector(':scope > p:first-child')||item;
        first.prepend(list.tagName==='OL'?(num++)+'. ':'• ');
      });
    });
    document.body.appendChild(copy);
    try{return copy.innerText.trim();}finally{copy.remove();}
  }
  page.addEventListener('click',function(e){
    var cp=e.target.closest&&e.target.closest('.qa-copy');
    if(cp){
      var card=cp.closest('.qa-card');
      var txt=card.querySelector('.qa-id').textContent+' '+card.querySelector('.qa-title').textContent+
        '\n\n'+answerText(card.querySelector('.qa-answer'));
      function copied(ok){
        cp.textContent=ok?'已复制':'复制失败';
        setTimeout(function(){cp.textContent='复制';},1200);
      }
      if(navigator.clipboard)navigator.clipboard.writeText(txt).then(function(){copied(true);},function(){copied(false);});
      else copied(false);
      return;
    }
    var co=e.target.closest&&e.target.closest('.qa-collapse');
    if(co){var c=co.closest('.qa-card');c.classList.toggle('collapsed');co.textContent=c.classList.contains('collapsed')?'展开':'收起';return;}
    var fav=e.target.closest&&e.target.closest('.qa-fav');
    if(fav){var fc=fav.closest('.qa-card');var q=fc.getAttribute('data-qid');var ft=fc.querySelector('.qa-title');jpost('/api/favorites/toggle',{target_type:'content',target_id:CFG.module+':'+q,module_id:CFG.module,module_title:CFG.title,title:q+' · '+(ft?ft.textContent:''),url:location.pathname+'#'+(fc.id||q)}).then(function(d){fav.classList.toggle('on',!!d.favorited);fav.textContent=d.favorited?'★ 已收藏':'☆ 收藏';}).catch(function(){});return;}
    var mk=e.target.closest&&e.target.closest('.qa-mark');
    if(mk){var mc=mk.closest('.qa-card');var mq=mc.getAttribute('data-qid');var nm=mk.getAttribute('data-mark');var cur=mc.getAttribute('data-mark')||'';var target=(cur===nm)?'':nm;jpost('/api/mark',{target_type:'content',target_id:CFG.module+':'+mq,mark:target}).then(function(){markUI(mc,target);}).catch(function(){});return;}
    var ra=e.target.closest&&e.target.closest('.qa-related a');
    if(ra){var rq=(ra.textContent||'').split(' · ')[0].trim(); if(rq){e.preventDefault(); showPreview(ra,rq); return;}}
    if(page.getAttribute('data-mode')==='recite'){var h=e.target.closest&&(e.target.closest('.qa-header')||e.target.closest('.qa-title'));if(h&&!e.target.closest('a')&&!e.target.closest('button')){h.closest('.qa-card').classList.toggle('open');}}
  });
  jget('/api/favorites?type=content&module='+encodeURIComponent(CFG.module)).then(function(d){var pre='content:'+CFG.module+':'; ((d.ids)||[]).forEach(function(k){ if(k.indexOf(pre)===0){var c=byQid[k.slice(pre.length)];if(c){var b=c.querySelector('.qa-fav');if(b){b.classList.add('on');b.textContent='★ 已收藏';}}}});}).catch(function(){});
  jget('/api/marks?module='+encodeURIComponent(CFG.module)).then(function(d){var m=d.marks||{};Object.keys(m).forEach(function(q){if(byQid[q])markUI(byQid[q],m[q]);});}).catch(function(){});
  setMode('read');
  var links={};document.querySelectorAll('.sol-rail-right .toc a[href^="#"]').forEach(function(a){links[a.getAttribute('href').slice(1)]=a;});
  if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting){for(var k in links)links[k].classList.remove('active');var a=links[en.target.id];if(a)a.classList.add('active');}})},{rootMargin:'-8% 0px -82% 0px'});cards.forEach(function(c){if(c.id)io.observe(c)})}
})();</script>"""

_QID_RE = re.compile(r"^\s*([A-Z]{1,2}\d{2})\s*[｜|]")


_QA_LIST = re.compile(r"^( *)([-+*]|\d+[.)])\s+(.*)$")
_QA_CIRCLE = re.compile(r"[①-⑳]")
_QA_RELATED = re.compile(r"关联[：:]\s*((?:`[A-Z]{1,3}\d{2,3}`[、，,。\s]*)+)$")


def _expand_steps(line: str) -> list[str]:
    """Only convert complete, consecutive groups. Preserve literal examples."""
    if line.startswith(("|", ">", "#", "    ")) or "①" not in line:
        return [line]
    parts = _QA_CIRCLE.split(line)
    markers = _QA_CIRCLE.findall(line)
    if (len(markers) < 2 or any(m != chr(ord("①") + i) for i, m in enumerate(markers))
            or "`" in line and any(_QA_CIRCLE.search(t) for t in line.split("`")[1::2])
            or not all(t.strip() for t in parts[1:])):
        return [line]
    intro = parts[0].rstrip()
    parent = _QA_LIST.match(intro)
    indent = " " * (len(parent[1]) + 4) if parent else ""
    return ([intro] if intro else []) + [
        f"{indent}{n}. {item.strip().rstrip('；;')}" for n, item in enumerate(parts[1:], 1)
    ]


def prepare_answer_markdown(body: str) -> str:
    """Restore Markdown list boundaries without changing code, math or tables."""
    out = []
    fence = ""
    previous_list = False
    for raw in body.splitlines():
        stripped = raw.strip()
        if fence:
            out.append(raw)
            if stripped == fence or (fence != "$$" and len(stripped) >= len(fence)
                                     and not stripped.rstrip(fence[0])):
                fence = ""
            continue
        start = re.match(r"^(`{3,}|~{3,})", stripped)
        if start or stripped == "$$":
            fence = start[1] if start else "$$"
            previous_list = False
            out.append(raw)
            continue
        if not stripped:
            out.append("")
            continue
        related = _QA_RELATED.fullmatch(stripped)
        if related:
            qids = re.findall(r"`([A-Z]{1,3}\d{2,3})`", related[1])
            raw = "**关联知识：** " + "、".join(f"[{q}](#{q.lower()})" for q in qids)
        for line in _expand_steps(raw):
            item = _QA_LIST.match(line)
            if item:
                indent, marker, text = item.groups()
                if indent and previous_list:
                    # Python-Markdown expects four spaces per nested level.
                    indent = " " * (4 * ((len(indent) + 3) // 4))
                if not indent and not previous_list and out and out[-1].strip():
                    out.append("")
                line = indent + marker.replace(")", ".") + " " + text
            elif previous_list and line and not line[0].isspace() and out[-1].strip():
                out.append("")
            previous_list = bool(item)
            out.append(line)
    return "\n".join(out)


def _answer_preview(nodes) -> str:
    """Keep separate reasoning steps distinct in mock hints and hover previews."""
    parts = []
    for node in nodes:
        if node.name in ("pre", "table", "figure") or "codehilite" in node.get("class", []):
            continue
        for block in (node.find_all("li") if node.name in ("ul", "ol") else [node]):
            # Each nested step has its own line. Do not also read it into its parent.
            words = (s.strip() for s in block.strings
                     if block.name != "li" or s.find_parent("li") is block)
            text = re.sub(r"\s+", " ", " ".join(words)).strip()
            if text:
                parts.append(text)
    summary = "\n".join(parts)
    return summary if len(summary) <= 160 else summary[:159].rstrip() + "…"


def _card_priority_label(p):
    return {"P0": "P0 · 必学主干", "P1": "P1 · 重要延伸", "P2": "P2 · 非重点"}.get(p, p)


TRACKS = {"dev": "开发", "algo": "算法", "both": "通用"}
PRIORITIES = ("P0", "P1", "P2")


def load_plan(path):
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("学习计划应为按题号索引的 JSON 对象")
    plan = {}
    for qid, fields in data.items():
        if fields is None or (isinstance(fields, str) and not fields.strip()):
            continue
        if not isinstance(fields, dict):
            raise ValueError(f"{qid} 应为对象")
        row = plan[qid.strip()] = {}
        for key in ("track", "type", "priority", "order", "devOrder", "algoOrder"):
            value = fields.get(key)
            if isinstance(value, str):
                value = value.strip()
            if value is None or value == "":
                continue
            is_order = key in ("order", "devOrder", "algoOrder")
            if (is_order and type(value) is not int or
                    not is_order and not isinstance(value, str) or
                    key == "track" and value not in TRACKS or
                    key == "priority" and value not in PRIORITIES):
                raise ValueError(f"{qid} 的 {key} 无效")
            row[key] = value
    return plan


def render_question_cards(body_html: str, plan=None, offset=0):
    """Turn a rendered chapter body into <article class=qa-card> per question.
    Content is untouched; only wrapping + moving 延伸阅读/关联知识 into the card
    footer. Returns (html, questions)."""
    soup = BeautifulSoup('<div id="__wrap">' + body_html + "</div>", "html.parser")
    wrap = soup.find(id="__wrap")

    # An empty <p><a id="a13"></a></p> sits just before its question heading;
    # attach that anchor id to the following h4 and drop the empty paragraph.
    anchor_for = {}
    question_ids = {m[1].lower() for h in wrap.find_all("h4", recursive=False)
                    if (m := _QID_RE.match(h.get_text(" ", strip=True)))}
    for p in list(wrap.find_all("p", recursive=False)):
        a = p.find("a", id=True)
        if a is not None and not p.get_text(strip=True):
            nxt = p.next_sibling
            while isinstance(nxt, NavigableString) and not nxt.strip():
                nxt = nxt.next_sibling
            if nxt is not None and getattr(nxt, "name", "") == "h4":
                anchor_for[id(nxt)] = a.get("id")
                p.decompose()
            elif a["id"] in question_ids:
                # Reordering can leave a duplicate question anchor above a tier heading.
                a.decompose()
                if not p.find(True):
                    p.decompose()

    def squelch(cs):
        return [c for c in cs if not (isinstance(c, NavigableString) and not c.strip())]

    children = squelch(list(wrap.contents))
    out, questions = [], []
    tier = None
    group = ""
    i = 0
    while i < len(children):
        el = children[i]
        cls = el.get("class") or []
        if el.name == "div" and "tier" in cls:
            code = next((c for c in ("P0", "P1", "P2") if ("tier-" + c.lower()) in cls), None)
            tier = code
            i += 1
            continue
        if el.name == "h3":
            group = el.get_text(" ", strip=True)
            out.append(str(el))
            i += 1
            continue
        if el.name == "h4" and _QID_RE.match(el.get_text(" ", strip=True)):
            raw = el.get_text(" ", strip=True)
            parts = re.split(r"\s*[｜|]\s*", raw)
            qid = parts[0].strip()
            prio = tier
            if len(parts) >= 2 and parts[1].strip() in ("P0", "P1", "P2"):
                prio = parts[1].strip()
                title = "｜".join(parts[2:]).strip()
            else:
                title = "｜".join(parts[1:]).strip()
            meta = (plan or {}).get(qid, {})
            prio = meta.get("priority", prio or "P1")
            track = meta.get("track", "both")
            kind = meta.get("type", "综合题")
            order = meta.get("order", offset + len(questions) + 1)
            # collect nodes until next question / tier / group heading
            j = i + 1
            nodes = []
            while j < len(children):
                nx = children[j]
                ncls = nx.get("class") or []
                if (nx.name == "h4" and _QID_RE.match(nx.get_text(" ", strip=True))) or \
                   (nx.name == "div" and "tier" in ncls) or nx.name == "h3":
                    break
                nodes.append(nx)
                j += 1
            answer, refs, related, proj = [], [], [], []
            evidence = []
            ref_title = "小林延伸阅读"
            k = 0
            while k < len(nodes):
                n = nodes[k]
                strong = n.find("strong") if hasattr(n, "find") else None
                st = strong.get_text(strip=True) if strong else ""
                if n.name == "p" and re.match(r"^(?:证据|参考|依据|来源)[：:]", n.get_text(strip=True)) and n.find("a"):
                    evidence.append(n)
                    k += 1
                    continue
                if st.rstrip("：:") in ("小林延伸阅读", "延伸阅读") and n.name == "p" and (
                    n.find("a") or (k + 1 < len(nodes) and nodes[k + 1].name == "ul" and nodes[k + 1].find("a"))
                ):
                    if not st.startswith("小林"):
                        ref_title = "延伸阅读"
                    if k + 1 < len(nodes) and getattr(nodes[k + 1], "name", "") == "ul":
                        refs.extend(nodes[k + 1].find_all("a"))
                        k += 1
                    else:
                        refs.extend(n.find_all("a"))
                    k += 1
                    continue
                if st.rstrip("：:") == "关联知识" and n.find("a"):
                    related.extend(n.find_all("a"))
                    k += 1
                    continue
                if st.rstrip("：:") == "项目关联" and n.find("a"):
                    proj.extend(n.find_all("a"))
                    k += 1
                    continue
                answer.append(n)
                k += 1
            # A reordered question must not inherit its former neighbour's QID.
            legacy = anchor_for.get(id(el), "")
            anchor = legacy if legacy and not re.fullmatch(r"[A-Za-z]{1,3}\d{2,3}", legacy) else qid.lower()
            hid = el.get("id") or ""
            if hid == anchor:
                hid = anchor + "-h"
            for node in answer:
                if node.name != "p":
                    continue
                lead = node.find("strong", recursive=False)
                if (lead and not lead.find_previous_sibling()
                        and re.match(r"^(?:继续)?追问[：:]|^.{1,80}[？?]$", lead.get_text(strip=True))
                        and not any(str(part).strip() for part in lead.previous_siblings)):
                    lead["class"] = ["qa-followup"]
            ans_html = "".join(str(n) for n in answer)
            ref_html = ""
            if refs:
                def _ext_link(a):
                    href = html.escape(a.get("href", "#"))
                    label = html.escape(a.get_text(strip=True))
                    return f'<li><a href="{href}" target="_blank" rel="noopener noreferrer">{label}</a></li>'
                lis = "".join(_ext_link(a) for a in refs)
                ref_html = (f'<details class="qa-references"><summary>{ref_title}（{len(refs)} 篇）</summary>'
                            f'<ul>{lis}</ul></details>')
            if evidence:
                ref_html += ('<details class="qa-references"><summary>资料与依据</summary>'
                             + "".join(map(str, evidence)) + "</details>")
            rel_html = ""
            if related:
                tags = "".join(f'<a href="{html.escape(a.get("href", "#"))}">{html.escape(a.get_text(strip=True))}</a>' for a in related)
                rel_html = f'<div class="qa-related"><span class="rlabel">关联知识</span>{tags}</div>'
            proj_html = ""
            if proj:
                tags = "".join(f'<a href="{html.escape(a.get("href", "#"))}">{html.escape(a.get_text(strip=True))}</a>' for a in proj)
                proj_html = f'<div class="qa-related proj"><span class="rlabel">项目关联</span>{tags}</div>'
            snippet = _answer_preview(answer)
            pcls = prio.lower()
            htitle = html.escape(title)
            card = (
                f'<article class="qa-card" id="{html.escape(anchor)}" data-qid="{html.escape(qid)}" data-track="{track}" data-type="{html.escape(kind)}" data-order="{order}" data-priority="{prio}" data-mark="">'
                f'<header class="qa-header"><span class="qa-id">{html.escape(qid)}</span>'
                f'<span class="qa-priority {pcls}">{_card_priority_label(prio)}</span>'
                f'<span class="study-meta">{TRACKS[track]} · {html.escape(kind)} · 顺序 {order}</span>'
                f'<span class="qa-actions"><button type="button" class="qa-fav" title="收藏">☆ 收藏</button>'
                f'<button type="button" class="qa-copy">复制</button>'
                f'<button type="button" class="qa-collapse">收起</button></span></header>'
                f'<h4 class="qa-title" id="{html.escape(hid)}">{htitle}</h4>'
                f'<div class="qa-answer">{ans_html}</div>{ref_html}{rel_html}{proj_html}'
                f'<div class="qa-track"><span class="rlabel">状态</span>'
                f'<button type="button" class="qa-mark" data-mark="weak">薄弱</button>'
                f'<button type="button" class="qa-mark" data-mark="reviewing">复习中</button>'
                f'<button type="button" class="qa-mark" data-mark="mastered">已掌握</button><a class="study-next" hidden></a></div></article>'
            )
            out.append(len(questions))
            questions.append({"anchor": anchor, "qid": qid, "title": title, "priority": prio,
                              "group": group, "snippet": snippet, "track": track, "type": kind,
                              "order": order, "card": card})
            i = j
            continue
        # Replace the old tier lists of bare IDs with the filtered directory.
        if el.name == "p" and tier and el.find("a") and all(
                re.fullmatch(r"[A-Z]{1,2}\d{2}", a.get_text(strip=True)) for a in el.find_all("a")
        ) and re.fullmatch(r"(?:[^：:]{1,10}[：:])?[、，,·|\s]*",
                           "".join(el.find_all(string=True, recursive=False)).strip()):
            i += 1
            continue
        out.append(str(el))
        i += 1
    # Keep prose and subsection headings in place. Sort each run of cards
    # locally, while the directory and next links follow the full plan.
    def key(q):
        return q["priority"], q["order"]

    start = 0
    for end in range(len(out) + 1):
        if end < len(out) and isinstance(out[end], int):
            continue
        run = sorted((questions[k] for k in out[start:end]), key=key)
        out[start:end] = [q.pop("card") for q in run]
        start = end + 1
    return "\n".join(out), sorted(questions, key=key)


def questions_toc(questions):
    if not questions:
        return None
    lis = []
    for q in questions:
        label = f'{q["priority"]} · {q["qid"]} · {q["type"]} · {q["title"]}'
        lis.append(f'<li data-qid="{q["qid"]}" class="lv2 q-{q["priority"].lower()}"><a href="#{html.escape(q["anchor"])}">{html.escape(label)}</a></li>')
    return "<ul>" + "".join(lis) + "</ul>"


def topbar() -> str:
    return ('<header class="topbar"><a class="topbar-back" href="../../cockpit.html">← 中控台</a>'
            '<a class="brand" href="../index.html">学习书架</a><nav aria-label="主导航">'
            '<a href="../../pages/favorites.html">我的收藏</a><a href="../search.html">全文搜索</a>'
            '<a href="../../index.html">Hot 100</a></nav></header>')


def chapter_page(idx, total, title, topic, body_html, toc_html, chapters, study):
    rail = []
    for c in chapters:
        cur = ' class="shelf-topic-link current" aria-current="page"' if c["index"] == idx else ' class="shelf-topic-link"'
        rail.append(f'<a{cur} href="{c["href"]}"><span class="shelf-topic-number">{c["index"]:02d}</span>'
                    f'<span class="shelf-topic-label">{html.escape(c["title"])}</span></a>')
    left = (f'<details class="shelf-topic-rail" open><summary><span>本专题目录</span>'
            f'<span class="shelf-topic-count">{total} 章</span></summary>'
            f'<nav class="shelf-topic-links">{"".join(rail)}</nav></details>')
    right = (f'<aside class="sol-rail sol-rail-right shelf-page-rail" aria-label="本页目录">'
             f'<div class="sol-rail-title">本页目录</div><div class="toc">{toc_html}</div></aside>')
    prev = f'<a class="nav-prev" data-chapter-nav="prev" href="{chapters[idx-2]["href"]}">← 上一章</a>' if idx > 1 else ''
    nxt = f'<a class="nav-next" data-chapter-nav="next" href="{chapters[idx]["href"]}">下一章 →</a>' if idx < total else ''
    copy_js = """<script>(function(){
document.querySelectorAll('.reader-body pre').forEach(function(pre){
  if(pre.classList.contains('mermaid'))return;
  pre.style.position='relative';
  var b=document.createElement('button');b.type='button';b.className='copy-btn';b.textContent='复制';
  b.addEventListener('click',function(){
    var c=pre.querySelector('code');var t=(c||pre).innerText;
    var done=function(ok){b.textContent=ok?'已复制':'失败';setTimeout(function(){b.textContent='复制';},1200);};
    if(navigator.clipboard){navigator.clipboard.writeText(t).then(function(){done(true);},function(){done(false);});}else{done(false);}
  });
  pre.appendChild(b);
});
document.querySelectorAll('.toc a[href^="#"]').forEach(function(a){
  a.addEventListener('click',function(e){var el=document.getElementById(a.getAttribute('href').slice(1));if(el){e.preventDefault();el.scrollIntoView({behavior:'smooth',block:'start'});}});
});
})();</script>"""
    qa_cfg = ('<script>window.__QA=' + json.dumps({"module": "interview-qa-study", "title": BOOK_TITLE}, ensure_ascii=False) + ';</script>')
    glossary_head = f'<link rel="stylesheet" href="../assets/term-tooltip.css?v={ASSET_VERSION}">'
    glossary_scripts = (
        f'<script src="../assets/term-tooltip.js?v={ASSET_VERSION}"></script>'
        '<script>(function(){function go(){if(!window.GlossaryEngine)return;'
        'GlossaryEngine.init({root:document.querySelector(".reader-body"),'
        'glossaryUrl:"../assets/glossary.json",style:"underline",trigger:"hover",'
        'scopeKey:"interview-qa-study"});}'
        'if(document.readyState==="loading"){document.addEventListener("DOMContentLoaded",go);}'
        'else{go();}})();</script>'
    )
    diagram_scripts = (f'<script src="../assets/mermaid-11.16.1.min.js?v={LIBRARY_MERMAID_VERSION}"></script>'
                       f'<script src="../assets/library-mermaid.js?v={LIBRARY_MERMAID_VERSION}"></script>') if 'class="mermaid-diagram"' in body_html else ''
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">'
            f'<title>{html.escape(title)} · {html.escape(BOOK_TITLE)}</title>'
            f'<link rel="stylesheet" href="../assets/library.css?v={LIBRARY_CSS_VERSION}">'
            f'{glossary_head}'
            f'{TIER_CSS}{QA_CSS}{STUDY_CSS}</head><body><div class="shell chapter-shell site-shell-cols">'
            f'{topbar()}{left}'
            f'<main class="reader" data-page-type="library/chapter"><nav class="breadcrumb" aria-label="章节导航">'
            f'<a href="index.html">{html.escape(BOOK_TITLE)}</a><span aria-hidden="true">›</span>'
            f'<a href="index.html">{html.escape(topic)}</a><span aria-hidden="true">›</span>'
            f'<span aria-current="page">{html.escape(title)}</span></nav>'
            f'<div class="module-meta">{html.escape(BOOK_CATEGORY)} · 第 {idx} / {total} 章 · <span class="muted">仅本人可见</span></div>'
            f'<h1>{html.escape(title)}</h1>{study}<div class="reader-grid"><div class="reader-body qa-page" data-mode="read">{body_html}</div></div>'
            f'<nav class="chapter-nav" aria-label="章节导航">{prev}<a class="nav-toc" href="index.html">目录</a><a class="nav-toc" href="mock.html">模拟</a>{nxt}</nav>'
            f'</main>{right}</div>{STUDY_JS}{copy_js}{qa_cfg}{QA_JS}{glossary_scripts}{diagram_scripts}</body></html>\n')


def index_page(chapters, version, study):
    version_label = f" · {html.escape(version)}" if version else ""
    cards = []
    for c in chapters:
        p0, p1, p2 = c["p0"], c["p1"], c["p2"]
        cards.append(
            f'<article class="chapter-card"><div class="chapter-head"><span class="chapter-num">{c["index"]:02d}</span>'
            f'<span class="chapter-topic">{html.escape(c["topic"])}</span></div>'
            f'<h2><a href="{c["href"]}">{html.escape(c["title"])}</a></h2>'
            f'<p class="chapter-intro">{html.escape(c["intro"])}</p>'
            f'<p class="chapter-tier">'
            f'<span class="tier-p0 badge">P0 {p0}</span> <span class="tier-p1 badge">P1 {p1}</span> <span class="tier-p2 badge">P2 {p2}</span></p>'
            f'<div class="chapter-foot"><a class="chapter-link" href="{c["href"]}">开始阅读 →</a></div></article>')
    css = ('<style>.chapter-card{display:flex;flex-direction:column}.chapter-head{display:flex;align-items:center;gap:8px;margin-bottom:8px}'
           '.chapter-num{font:700 12px/1 var(--font-mono,monospace);padding:3px 7px;border-radius:6px;background:var(--brand-soft);color:var(--brand)}'
           '.chapter-topic{font-size:12px;color:var(--muted)}.chapter-tier{margin:6px 0 0;display:flex;gap:6px;flex-wrap:wrap}'
           '.chapter-tier .badge{font:700 11px/1 var(--font-mono,monospace);padding:3px 7px;border-radius:6px}'
           '.chapter-tier .tier-p0{background:#e7f6ee;color:#0f7a4b}.chapter-tier .tier-p1{background:#eef2ff;color:#3b45b5}.chapter-tier .tier-p2{background:#f4f5f8;color:#647188}'
           '.chapter-foot{margin-top:auto;padding-top:10px}.chapter-link{font-size:13px;font-weight:600;color:var(--brand);text-decoration:none}'
           '.mock-entry{display:inline-block;margin-top:6px;padding:9px 16px;border-radius:10px;background:var(--brand);color:#fff;font-weight:700;text-decoration:none}</style>')
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light dark"><title>{html.escape(BOOK_TITLE)}</title>'
            f'<link rel="stylesheet" href="../assets/library.css?v={LIBRARY_CSS_VERSION}">{css}{STUDY_CSS}</head><body><div class="shell">'
            f'{topbar()}<header class="module-hero"><div><h1>{html.escape(BOOK_TITLE)}</h1>'
            f'<div class="module-sub">{html.escape(BOOK_CATEGORY)}{version_label} · 仅本人可见</div>'
            f'<div class="module-about">{html.escape(BOOK_ABOUT)}</div>'
            f'<div><a class="mock-entry" href="mock.html">模拟练习 →</a></div></div>'
            f'<div class="module-stats"><div class="stat"><span>章节</span><strong>{len(chapters)}</strong></div>'
            f'<div class="stat"><span>题目</span><strong>{sum(c["p0"]+c["p1"]+c["p2"] for c in chapters)}</strong></div></div></header>'
            f'{study}<section class="chapter-grid" id="chapterGrid">{"".join(cards)}</section></div>{STUDY_JS}</body></html>\n')


def toc_from_html(body_html):
    items = re.findall(r'<h([234]) id="([^"]+)"[^>]*>(.*?)</h\1>', body_html, re.S)
    lis = []
    for lv, hid, txt in items:
        txt = re.sub("<[^>]+>", "", txt).replace("*", "")
        lis.append(f'<li class="lv{lv}"><a href="#{hid}">{txt}</a></li>')
    return "<ul>" + "".join(lis) + "</ul>" if lis else '<ul><li class="toc-empty">本页暂无小节</li></ul>'


def mock_page(study):
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">
<title>模拟练习 · 面试题库</title>
<link rel="stylesheet" href="../assets/library.css">
<style>
.mk-wrap{max-width:900px;margin:0 auto;padding:18px}
.mk-panel{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px 24px;margin:16px 0;box-shadow:0 8px 24px rgba(31,42,68,.06)}
.mk-row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0}
.mk-row .lbl{font-size:13px;color:var(--muted);min-width:52px}
.mk-module-row{align-items:flex-start}
.mk-module-row>.lbl{padding-top:4px}
.mk-modules{display:flex;flex:1;min-width:0;flex-wrap:wrap;align-content:flex-start;gap:7px;
  height:68px;min-height:68px;max-height:68px;overflow-y:auto;padding:1px 4px 3px 1px;scrollbar-width:thin}
.mk-modules>.mk-note{width:100%;padding:4px 0}
.mk-modules .mk-chip{max-width:100%;overflow-wrap:anywhere;text-align:left}
.mk-seg button,.mk-chip{border:1px solid var(--line);background:var(--panel);color:var(--text);border-radius:9px;padding:7px 13px;font:inherit;font-size:13px;cursor:pointer}
.mk-seg button.active,.mk-chip.on{background:var(--brand);border-color:var(--brand);color:#fff}
.mk-chip{font-size:12.5px;padding:5px 11px}
.mk-select{border:1px solid var(--line);background:var(--panel);color:var(--text);border-radius:9px;padding:7px 10px;font:inherit}
.mk-start{background:var(--brand);color:#fff;border:0;border-radius:10px;padding:11px 22px;font:inherit;font-weight:700;cursor:pointer}
.mk-note{color:var(--muted);font-size:13px}
.mk-runner-head{display:flex;gap:16px;align-items:center;flex-wrap:wrap;font-size:14px;margin-bottom:10px}
.mk-timer{font-variant-numeric:tabular-nums;font-weight:700;color:var(--brand)}
.mk-q{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:26px 28px;min-height:180px}
.mk-q .qid{font-family:var(--font-mono,monospace);color:var(--brand);background:var(--brand-soft);border-radius:6px;padding:3px 8px;font-size:12px;font-weight:700}
.mk-q h2{font-size:20px;line-height:1.5;margin:12px 0 14px}
.mk-hint{white-space:pre-line;overflow-wrap:anywhere;color:var(--muted);font-size:14px;line-height:1.7;border-left:3px solid var(--line);padding-left:12px;margin:12px 0}
.mk-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}
.mk-actions button{border:1px solid var(--line);background:var(--panel);border-radius:9px;padding:9px 16px;font:inherit;cursor:pointer}
.mk-actions .primary{background:var(--brand);color:#fff;border-color:var(--brand)}
.mk-actions .ghost{color:var(--muted)}
.mk-card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px 24px}
.mk-tag{font-size:12px;color:var(--muted);margin-left:8px}
  .mk-summary{line-height:1.9;overflow-wrap:anywhere}
  .mk-summary b{font-variant-numeric:tabular-nums}
  .mk-report-reason{margin:6px 0 0;color:var(--muted);font-size:14px}
  .mk-report-group{margin-top:16px}
  .mk-report-group h3{margin:0 0 6px;font-size:15px}
  .mk-report-group h3 span{color:var(--muted);font-size:13px;font-weight:500}
  .mk-report-group ul{margin:0;padding-left:1.25em;line-height:1.85}
  .mk-report-group li{padding-left:2px;overflow-wrap:anywhere}
  .mk-report-group.done h3{color:var(--success)}
  .mk-report-group.skipped h3{color:var(--warning)}
  .mk-report-group.unanswered h3{color:var(--muted)}
  .mk-dialog{width:min(440px,calc(100vw - 24px));max-width:calc(100vw - 24px);max-height:calc(100vh - 24px);overflow:auto;padding:20px;border:1px solid var(--line);border-radius:14px;color:var(--text);background:var(--panel);box-shadow:0 24px 70px rgba(10,14,22,.28);overflow-wrap:anywhere}
  .mk-dialog::backdrop{background:rgba(10,14,22,.52)}
  .mk-dialog h2{margin:0;font-size:20px;line-height:1.4}
  .mk-dialog p{margin:10px 0 0;color:var(--muted);line-height:1.7}
  .mk-dialog-actions{display:flex;justify-content:flex-end;gap:10px;flex-wrap:wrap;margin-top:20px}
  .mk-dialog-actions button{min-height:42px;border:1px solid var(--line);border-radius:9px;padding:9px 15px;font:inherit;font-size:14px;cursor:pointer}
  .mk-dialog-actions .mk-continue{background:var(--panel);color:var(--text)}
  .mk-dialog-actions .mk-end-confirm{border-color:var(--brand);background:var(--brand-soft);color:var(--text);font-weight:650}
@media(max-width:640px){.mk-wrap{padding:10px}.mk-panel,.mk-q{padding:16px}
  .mk-modules{height:98px;min-height:98px;max-height:98px}}
  @media(max-width:400px){.mk-dialog{padding:16px}.mk-dialog-actions{flex-direction:column}.mk-dialog-actions button{width:100%}}
</style>""" + STUDY_CSS + """</head>
<body><div class="shell">__TOPBAR__
<main class="mk-wrap">
  <h1>模拟练习</h1>
  <p class="mk-note">选择「力扣 Hot 100」或「面试题」出题；面试题按学习顺序出题，可按路线、题型、优先级和模块筛选，倒计时作答、完成后出报告。</p>

  <section class="mk-panel" id="mkSetup">
    <div class="mk-row"><span class="lbl">来源</span>
      <span class="mk-seg"><button type="button" data-src="qa" class="active">面试题</button><button type="button" data-src="hot100">力扣 Hot100</button></span>
    </div>
    <div id="mkQaOpts">""" + study + """
      <div class="mk-row mk-module-row"><span class="lbl">模块</span><div id="mkModules" class="mk-modules" role="group" aria-label="模块筛选" aria-live="polite" aria-busy="true"><span class="mk-note">正在读取模块…</span></div></div>
      <label class="mk-note"><input type="checkbox" id="mkShuffle"> 随机抽题</label>
    </div>
    <div class="mk-row"><span class="lbl">题量</span>
      <select id="mkCount" class="mk-select"><option value="5">5 题</option><option value="10" selected>10 题</option><option value="20">20 题</option><option value="50">50 题</option></select>
      <span class="lbl">时长</span>
      <select id="mkTime" class="mk-select"><option value="5">5 分钟</option><option value="10" selected>10 分钟</option><option value="20">20 分钟</option><option value="30">30 分钟</option><option value="0">不限时</option></select>
    </div>
    <div class="mk-row"><button type="button" class="mk-start" id="mkStart">开始模拟</button><span id="mkPool" class="mk-note"></span></div>
  </section>

  <section id="mkRunner" hidden>
    <div class="mk-runner-head"><span id="mkProg">第 1 / 1 题</span><span class="mk-timer" id="mkTimer">--:--</span><span style="flex:1"></span><button type="button" class="mk-chip" id="mkEnd">提前结束</button></div>
    <div class="mk-q" id="mkQ"></div>
    <div class="mk-actions"><button type="button" class="primary" id="mkDone">完成，下一题</button><button type="button" class="ghost" id="mkSkip">跳过</button></div>
  </section>

  <section id="mkReport" hidden><div class="mk-card" id="mkReportBody"></div><div class="mk-actions"><button type="button" class="primary" id="mkAgain">再来一次</button><a class="mk-chip" href="index.html">返回题库</a></div></section>
  <dialog id="mkEndDialog" class="mk-dialog" role="dialog" aria-modal="true" aria-labelledby="mkEndTitle" aria-describedby="mkEndDesc">
    <h2 id="mkEndTitle">提前结束本次模拟？</h2>
    <p id="mkEndDesc">尚未作答的题目会记为未作答，并保留本次已完成和已跳过的记录。</p>
    <div class="mk-dialog-actions">
      <button type="button" class="mk-continue" id="mkContinue" autofocus>继续作答</button>
      <button type="button" class="mk-end-confirm" id="mkEndConfirm">结束并查看总结</button>
    </div>
  </dialog>
</main></div>""" + STUDY_JS + """
<script>
(function(){
  var S={src:'qa',qa:null,hot:null,modsOff:Object.create(null),queue:[],idx:0,left:0,limit:0,timer:null,done:[],skipped:[],total:0,finished:false};
  function $(id){return document.getElementById(id)}
  function esc(s){var d=document.createElement('div');d.textContent=s==null?'':s;return d.innerHTML}
  document.querySelectorAll('.mk-seg button').forEach(function(b){b.addEventListener('click',function(){
    document.querySelectorAll('.mk-seg button').forEach(function(x){x.classList.remove('active')});b.classList.add('active');S.src=b.getAttribute('data-src');
    $('mkQaOpts').style.display=(S.src==='qa')?'':'none'; updatePool();
  })});
  document.addEventListener('studychange', updatePool);
  $('mkShuffle').onchange=updatePool;
  let loading;
  function moduleState(state,text){
    var box=$('mkModules');
    box.setAttribute('aria-busy',state==='loading'?'true':'false');
    if(state==='loading'||state==='error'){
      var note=document.createElement('span');note.className='mk-note';note.textContent=text;
      box.replaceChildren(note);
    }
  }
  function loadQA(){ if(loading) return loading; moduleState('loading','正在读取模块…'); return loading=fetch('qa-index.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw new Error('qa-index');return r.json()}).then(function(d){
    S.qa=Object.keys(d).map(qid=>{
      const v=d[qid];
      return {qid,title:v.t,hint:v.s,file:v.f,anchor:v.a,pri:v.p,mod:v.c||'',type:v.type,order:v.order};
    });
    var buttons=[];
    for(const mod of new Set(S.qa.map(q=>q.mod))){
      const b=document.createElement('button');
      b.type='button'; b.className='mk-chip on'; b.dataset.mod=mod;
      b.onclick=()=>{S.modsOff[mod]=!b.classList.toggle('on'); updatePool();};
      buttons.push(b);
    }
    $('mkModules').replaceChildren.apply($('mkModules'),buttons);
    $('mkModules').setAttribute('aria-busy','false');
    return S.qa;
  }).catch(error=>{loading=null; moduleState('error','模块读取失败，点击开始模拟重试'); throw error;})}
  function loadHot(){ if(S.hot) return Promise.resolve(S.hot); return fetch('/library/manifest.json',{credentials:'same-origin',cache:'force-cache'}).then(function(r){return r.json()}).then(function(d){
    var m=(d.modules||[]).filter(function(x){return x.id==='hot100'})[0];var chs=(m&&m.chapters)||[];
    S.hot=chs.map(function(c){var u=c.url;if(u.indexOf('http')!==0){u=new URL(u,location.origin+'/library/').href;}return {qid:String(c.id).replace(/^hot100:/,''),title:c.title,url:u,pri:'',mod:'Hot100'}});
    return S.hot;
  })}
  function pool(){
    if(S.src==='hot100') return (S.hot||[]).slice();
    const {positions,suffix}=window.studySelection;
    const eligible=(S.qa||[]).filter(q=>positions.has(q.qid))
      .sort((a,b)=>positions.get(a.qid)-positions.get(b.qid));
    const counts=new Map();
    for(const q of eligible) counts.set(q.mod,(counts.get(q.mod)||0)+1);
    for(const b of $('mkModules').children){
      const count=counts.get(b.dataset.mod)||0;
      b.hidden=!count;
      b.textContent=b.dataset.mod+' ('+count+')';
    }
    return eligible.filter(q=>!S.modsOff[q.mod]).map((q,i)=>({...q,order:i+1,url:q.file+suffix+'#'+encodeURIComponent(q.anchor)}));
  }
  function updatePool(){
    const loaded=S.src==='qa'?S.qa:S.hot;
    const n=pool().length;
    if(S.src==='qa' && loaded){
      document.querySelector('.study-status').textContent=n
        ? ($('mkShuffle').checked?'随机抽题':'按优先级、顺序学习')
        : '没有匹配的题目，请调整筛选或模块';
    }
    $('mkPool').textContent=loaded?'可选 '+n+' 题':'';
    $('mkStart').disabled=!!loaded&&!n;
  }
  function fmt(t){var m=Math.floor(t/60),s=t%60;return (m<10?'0':'')+m+':'+(s<10?'0':'')+s}
  function start(){
    var load=S.src==='hot100'?loadHot():loadQA();
    load.then(function(){ var p=pool(); if(!p.length){alert('当前筛选没有题目');return;}
      var n=parseInt($('mkCount').value,10)||10; if(S.src==='hot100'||$('mkShuffle').checked) for(var i=p.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1));var t=p[i];p[i]=p[j];p[j]=t;}
      S.queue=p.slice(0,n); S.total=S.queue.length; S.idx=0; S.done=[]; S.skipped=[]; S.finished=false;
      var mins=parseInt($('mkTime').value,10)||0; S.limit=mins*60; S.left=S.limit;
      var dialog=$('mkEndDialog'); if(dialog.open) dialog.close('restart');
      $('mkSetup').hidden=true; $('mkReport').hidden=true; $('mkRunner').hidden=false;
      if(S.timer){clearInterval(S.timer);S.timer=null;}
      if(S.left>0){ $('mkTimer').textContent=fmt(S.left); S.timer=setInterval(function(){ if(S.finished)return; S.left=Math.max(0,S.left-1); $('mkTimer').textContent=fmt(S.left); if(S.left<=0)finish('timeout');},1000);} else { $('mkTimer').textContent='不限时'; }
      render();
    }).catch(function(){alert('加载题目失败，请检查网络后重试');});
  }
  function render(){ var q=S.queue[S.idx]; if(!q){finish();return;} $('mkProg').textContent='第 '+(S.idx+1)+' / '+S.total+' 题';
    var html='<div><span class="qid">'+esc(q.qid)+'</span>'+(q.pri?'<span class="mk-tag">'+esc(q.pri+' · '+q.type+' · 顺序 '+q.order)+'</span>':'')+'</div><h2>'+esc(q.title)+'</h2>';
    if(S.src==='qa'){ html+='<button type="button" class="mk-chip" id="mkHintBtn">显示要点提示</button><div class="mk-hint" id="mkHint" hidden>'+esc(q.hint||'')+'</div>'; }
    html+='<div class="mk-actions"><a class="mk-chip" target="_blank" rel="noopener" href="'+esc(q.url)+'">打开'+(S.src==='qa'?'答案/原题':'题面')+'</a></div>';
    $('mkQ').innerHTML=html;
    var hb=$('mkHintBtn'); if(hb) hb.addEventListener('click',function(){var h=$('mkHint'); if(h.hidden){h.hidden=false;hb.textContent='隐藏要点提示';}else{h.hidden=true;hb.textContent='显示要点提示';}});
  }
  function next(skip){ if(S.finished)return; var q=S.queue[S.idx]; if(!q)return; (skip?S.skipped:S.done).push(q); S.idx++; if(S.idx>=S.total){finish('complete');}else{render();} }
  function finish(reason){
    if(S.finished||!S.total)return;
    S.finished=true;
    if(S.timer){clearInterval(S.timer);S.timer=null;}
    var dialog=$('mkEndDialog'); if(dialog.open)dialog.close('finished');
    var usedTxt=S.limit?fmt(S.limit-Math.max(0,S.left)):'—';
    var unanswered=S.queue.slice(S.idx);
    function group(kind,label,items,mark){
      if(!items.length)return '';
      return '<section class="mk-report-group '+kind+'"><h3>'+label+' <span>'+items.length+' 题</span></h3><ul>'+items.map(function(q){return '<li>'+mark+' '+esc(q.qid)+' '+esc(q.title)+'</li>'}).join('')+'</ul></section>';
    }
    var heading=reason==='complete'?'模拟完成':'模拟结束';
    var note=reason==='timeout'?'<p class="mk-report-reason">时间到，已自动结束本次模拟。</p>':reason==='early'?'<p class="mk-report-reason">已提前结束本次模拟。</p>':'';
    var groups=group('done','已完成',S.done,'✔')+group('skipped','已跳过',S.skipped,'⏭')+group('unanswered','未作答',unanswered,'○');
    $('mkRunner').hidden=true; $('mkReport').hidden=false;
    $('mkReportBody').innerHTML='<h2 id="mkReportTitle" tabindex="-1">'+heading+'</h2>'+note+'<p class="mk-summary">完成 <b>'+S.done.length+'</b> 题 · 跳过 <b>'+S.skipped.length+'</b> 题 · 未作答 <b>'+unanswered.length+'</b> 题 · 用时 <b>'+usedTxt+'</b></p>'+groups;
    $('mkReportTitle').focus();
  }
  function openEndDialog(){
    if(S.finished||$('mkRunner').hidden)return;
    var dialog=$('mkEndDialog');
    $('mkEndDesc').textContent='已完成 '+S.done.length+' 题，已跳过 '+S.skipped.length+' 题，还有 '+S.queue.slice(S.idx).length+' 题未作答。结束后会生成总结，未作答题目将单独列出。';
    if(typeof dialog.showModal==='function'){if(!dialog.open)dialog.showModal();}
    else if(window.confirm($('mkEndDesc').textContent)){finish('early');}
  }
  function continueMock(){
    var dialog=$('mkEndDialog'); if(dialog.open)dialog.close('continue');
  }
  function confirmEnd(){
    if(S.finished)return;
    var dialog=$('mkEndDialog'); if(dialog.open)dialog.close('end');
    finish('early');
  }
  $('mkStart').addEventListener('click',start);
  $('mkDone').addEventListener('click',function(){next(false)});
  $('mkSkip').addEventListener('click',function(){next(true)});
  $('mkEnd').addEventListener('click',openEndDialog);
  $('mkContinue').addEventListener('click',continueMock);
  $('mkEndConfirm').addEventListener('click',confirmEnd);
  $('mkAgain').addEventListener('click',function(){ $('mkReport').hidden=true; $('mkSetup').hidden=false; updatePool(); });
  loadQA().then(updatePool).catch(()=>{$('mkPool').textContent='加载失败，点击开始模拟重试';});
})();
</script></body></html>"""


def build(source: Path, outdir: Path, study_plan: Path | None = None):
    plan = load_plan(study_plan)
    text = source.read_text(encoding="utf-8")
    version_match = re.search(r"^>\s*(v\d+\.\d+(?:\.\d+)?)\s*[｜|]", text, re.MULTILINE | re.IGNORECASE)
    version = version_match[1].lower() if version_match else ""
    raw = split_chapters(text)
    # 导读、版本维护、索引和复习记录不占用学习章节编号。
    HIDE_PREFIX = ("更新与长期维护", "使用说明", "第一轮：", "模块目录与题量", "核心知识的衍生关系", "逐章归并索引", "复习与自测记录")
    raw = [(t, b) for t, b in raw
           if not any(p in t for p in HIDE_PREFIX) and not re.match(r"^v\d+\.\d+\b", t, re.IGNORECASE)]
    # 把「三个项目专项深挖」按项目拆成三章（一个项目一章）
    split_raw = []
    done = False
    for t, b in raw:
        if (not done) and ("三个项目专项深挖" in t):
            lines = b.split("\n")
            def _find(prefix):
                return next((i for i, l in enumerate(lines) if l.startswith(prefix)), None)
            i4 = _find("### 四、Interview-Forge")
            i6 = _find("### 六、VoltEdu")
            if i4 is not None and i6 is not None:
                split_raw.append(("AgentHub 项目专项深挖", "\n".join(lines[:i4]).strip()))
                split_raw.append(("Interview-Forge 项目专项深挖", "\n".join(lines[i4:i6]).strip()))
                split_raw.append(("VoltEdu 项目专项深挖", "\n".join(lines[i6:]).strip()))
                done = True
                continue
        split_raw.append((t, b))
    raw = split_raw
    chapters = []
    # build chapter metadata first (for rail/href)
    mp = load_title_map()
    for i, (title, body) in enumerate(raw, 1):
        body = expand_read_links(body, mp)
        chapters.append({"index": i, "title": title, "topic": topic_of(title),
                        "intro": clean_intro(body), "href": f"chapter-{i:02d}.html",
                        "body": body})
    outdir.mkdir(parents=True, exist_ok=True)
    TOOLBAR = ('<div class="qa-toolbar">'
               '<span class="grp"><span class="lbl">模式</span>'
               '<button type="button" data-qa-mode="read" class="active">阅读</button>'
               '<button type="button" data-qa-mode="recite">背诵</button></span>'
               '</div>')
    qa_index = {}
    rendered_chapters = []
    for c in chapters:
        body_html = tier_badges(render_markdown(prepare_answer_markdown(demote_h1(c["body"]))))
        content_html, questions = render_question_cards(body_html, plan, len(qa_index))
        for p in PRIORITIES:
            c[p.lower()] = sum(q["priority"] == p for q in questions)
        if questions:
            if not c["intro"] or re.search(r"(?:[A-Z]{1,3}\d{2}、){2}", c["intro"]):
                c["intro"] = " · ".join(q["title"].rstrip("？") for q in questions[:2])[:88]
            content_html = (TOOLBAR + '<div class="study-row study-jump"><select id="studyJump" aria-label="本章题目">'
                            '<option value="">跳转到本章题目…</option></select></div>' + content_html)
            toc_html = questions_toc(questions)
            for q in questions:
                if q["qid"] in qa_index:
                    raise ValueError(f"重复题号 {q['qid']}")
                qa_index[q["qid"]] = {"f": c["href"], "a": q["anchor"], "t": q["title"],
                                      "s": q.get("snippet", ""), "p": q["priority"], "c": c["title"],
                                      "track": q["track"], "type": q["type"], "order": q["order"]}
                for field in ("devOrder", "algoOrder"):
                    if field in plan.get(q["qid"], {}):
                        qa_index[q["qid"]][field] = plan[q["qid"]][field]
        else:
            toc_html = toc_from_html(body_html)
        anchors = {html.unescape(anchor) for anchor in re.findall(r'\sid="([^"]+)"', content_html)}
        rendered_chapters.append((c, content_html, toc_html, anchors))

    qa_index = dict(sorted(qa_index.items(), key=lambda item: (item[1]["p"], item[1]["order"])))
    study = study_panel(qa_index)
    anchor_pages = {}
    for c, _, _, anchors in rendered_chapters:
        for anchor in anchors:
            anchor_pages.setdefault(anchor, []).append(c["href"])
    for c, content_html, toc_html, anchors in rendered_chapters:
        def resolve_fragment(match):
            anchor = html.unescape(match[1])
            if anchor == "模块目录与题量":
                return 'href="index.html"'
            target = qa_index.get(anchor.upper())
            if target:
                page = "" if target["f"] == c["href"] else target["f"]
                return f'href="{page}#{html.escape(target["a"])}"'
            pages = anchor_pages.get(anchor, [])
            if anchor not in anchors and len(pages) == 1:
                return f'href="{pages[0]}#{match[1]}"'
            return match[0]

        content_html = re.sub(r'href="#([^"\s]+)"', resolve_fragment, content_html)

        def enrich_related_block(block_match):
            block = block_match.group(0)
            def _repl_link(lm):
                href, text = lm.group(1), html.unescape(lm.group(2)).strip()
                info = qa_index.get(text)
                if info and info.get("t"):
                    full = f"{text} · {info['t']}"
                    return f'<a href="{href}" title="{html.escape(full)}">{html.escape(full)}</a>'
                return lm.group(0)
            return re.sub(r'<a href="([^"]+)">([^<]+)</a>', _repl_link, block)

        content_html = re.sub(r'<div class="qa-related[^"]*">.*?</div>', enrich_related_block, content_html, flags=re.S)
        (outdir / c["href"]).write_text(
            chapter_page(c["index"], len(chapters), c["title"], c["topic"], content_html, toc_html, chapters, study),
            encoding="utf-8")
    (outdir / "qa-index.json").write_text(json.dumps(qa_index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (outdir / "mock.html").write_text(mock_page(study).replace("__TOPBAR__", topbar()), encoding="utf-8")
    (outdir / "index.html").write_text(index_page(chapters, version, study), encoding="utf-8")
    print(f"built {len(chapters)} chapters -> {outdir}")
    for c in chapters:
        print(f"  {c['index']:02d} P0={c['p0']} P1={c['p1']} P2={c['p2']}  {c['title']}")
    return chapters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--output", type=Path, default=Path("output/interview-qa-study"))
    ap.add_argument("--study-plan", type=Path, metavar="PATH", help="按卡号配置路线、题型、顺序与优先级的 JSON")
    a = ap.parse_args()
    build(a.source, a.output, a.study_plan)


if __name__ == "__main__":
    main()
