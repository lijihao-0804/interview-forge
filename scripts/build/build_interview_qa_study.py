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
from scripts.build.build_library import render_markdown, LIBRARY_CSS_VERSION, ASSET_VERSION  # noqa: E402

BOOK_TITLE = "智能体开发与 AI 后端 结构化面试知识库"
BOOK_CATEGORY = "项目学习笔记"
BOOK_ABOUT = ("个人结构化面试答案与项目深挖知识库（持续维护）。按主题分章，章内按 P0 必学主干 / "
              "P1 重要延伸 / P2 非重点三级标注重点，便于先抓主干再补细节。仅本人可见。")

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


def tier_counts(body: str):
    def total(tag):
        s = 0
        for m in re.finditer(rf"(?m)^###\s*{tag}\b[^\n]*", body):
            nums = re.findall(r"(\d+)\s*(?:题|道)", m.group(0))
            s += int(nums[0]) if nums else 1
        return s
    p0, p1, p2 = total("P0"), total("P1"), total("P2")
    if p0 + p1 + p2 == 0:
        # 项目题用 `#### AH01｜P0｜…` 形式标注优先级
        for tag, name in (("P0", "p0"), ("P1", "p1"), ("P2", "p2")):
            n = len(re.findall(rf"(?m)^#{{4}}\s*[A-Z]{{2}}\d{{2}}\s*[｜|]\s*{tag}\b", body))
            if name == "p0": p0 = n
            elif name == "p1": p1 = n
            else: p2 = n
    return p0, p1, p2


def title_count(title: str) -> int:
    m = re.search(r"(\d+)\s*(?:题|道)", title)
    return int(m.group(1)) if m else 0


def topic_of(title: str) -> str:
    t = title
    if any(k in t for k in ("更新与长期维护", "使用说明", "第一轮", "模块目录", "衍生关系", "复习与自测")):
        return "导读与维护"
    if "项目专项" in t or "项目深挖" in t or t.startswith("三个项目"):
        return "项目专项深挖"
    if any(k in t for k in ("Agent 编排", "评测", "RAG", "Python", "计算机网络", "Transformer", "手撕")):
        return "核心知识主线"
    return "其他"


def clean_intro(body: str) -> str:
    for line in body.split("\n"):
        s = line.strip()
        if not s or s.startswith(("#", "```", "|", ">", "-", "*", "<", "!")):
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
.reader-body.qa-page{background:#f5f7fa;padding:16px 18px 40px;border-radius:14px}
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
.qa-related a{display:inline-block;padding:2px 9px;border-radius:999px;background:var(--brand-soft);color:var(--brand);text-decoration:none;font-size:12.5px;font-weight:600}
.qa-related.proj a{background:#fdf0df;color:#b5701a}
.qa-tier-divider{margin:28px 0 8px;display:flex;align-items:center;gap:10px;font-weight:750;color:var(--muted);font-size:14px}
.qa-tier-divider .badge{font:700 12px/1 var(--font-mono,monospace);padding:3px 8px;border-radius:6px;background:var(--brand-soft);color:var(--brand)}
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
.qa-preview-snip{color:var(--muted);line-height:1.6;max-height:120px;overflow:auto}
.qa-preview-open{display:inline-block;margin-top:8px;color:var(--brand);font-weight:600;text-decoration:none}
.sol-rail-right .toc li.q-p0>a{font-weight:700}
@media(prefers-color-scheme:dark){.reader-body.qa-page{background:var(--bg)}.qa-priority.p0{background:#17382b;color:#79d8a8;border-color:#2c6b4c}.qa-priority.p1{background:#242a55;color:#b9c1f2;border-color:#3b45b5}.qa-priority.p2{background:#1c2431;color:#a7b2c4;border-color:#33405a}.qa-related.proj a{background:#3a2a12;color:#ffc474}}
@media(max-width:640px){.qa-card{padding:16px 15px;border-radius:9px;margin:14px 0}.qa-title{font-size:18px}.reader-body.qa-page{padding:12px 10px 30px}.qa-toolbar{gap:10px}}
</style>"""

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
  function setFilter(f){
    page.setAttribute('data-filter',f);
    document.querySelectorAll('[data-qa-filter]').forEach(function(b){b.classList.toggle('active',b.getAttribute('data-qa-filter')===f)});
    cards.forEach(function(c){ c.hidden = !(f==='all' || c.getAttribute('data-priority')===f); });
  }
  function markUI(card,mark){ card.setAttribute('data-mark',mark||''); card.querySelectorAll('.qa-mark').forEach(function(b){b.classList.toggle('active', b.getAttribute('data-mark')===mark)}); }
  function jget(u){ return fetch(u,{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}); }
  function jpost(u,b){ return fetch(u,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(function(r){if(!r.ok)throw 0;return r.json();}); }
  document.querySelectorAll('[data-qa-mode]').forEach(function(b){b.addEventListener('click',function(){setMode(b.getAttribute('data-qa-mode'))})});
  document.querySelectorAll('[data-qa-filter]').forEach(function(b){b.addEventListener('click',function(){setFilter(b.getAttribute('data-qa-filter'))})});
  var idxP=null;
  function loadIdx(){ if(!idxP){ idxP=fetch('qa-index.json',{credentials:'same-origin',cache:'force-cache'}).then(function(r){return r.ok?r.json():{};}).catch(function(){return {};}); } return idxP; }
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
  page.addEventListener('click',function(e){
    var cp=e.target.closest&&e.target.closest('.qa-copy');
    if(cp){var card=cp.closest('.qa-card');var id=card.querySelector('.qa-id');var ttl=card.querySelector('.qa-title');var ans=card.querySelector('.qa-answer');var txt=(id?id.textContent+' ':'')+(ttl?ttl.textContent:'')+'\n\n'+(ans?ans.innerText:'');if(navigator.clipboard)navigator.clipboard.writeText(txt);cp.textContent='已复制';setTimeout(function(){cp.textContent='复制'},1200);return;}
    var co=e.target.closest&&e.target.closest('.qa-collapse');
    if(co){var c=co.closest('.qa-card');c.classList.toggle('collapsed');co.textContent=c.classList.contains('collapsed')?'展开':'收起';return;}
    var fav=e.target.closest&&e.target.closest('.qa-fav');
    if(fav){var fc=fav.closest('.qa-card');var q=fc.getAttribute('data-qid');var ft=fc.querySelector('.qa-title');jpost('/api/favorites/toggle',{target_type:'content',target_id:CFG.module+':'+q,module_id:CFG.module,module_title:CFG.title,title:q+' · '+(ft?ft.textContent:''),url:location.pathname+'#'+(fc.id||q)}).then(function(d){fav.classList.toggle('on',!!d.favorited);fav.textContent=d.favorited?'★ 已收藏':'☆ 收藏';}).catch(function(){});return;}
    var mk=e.target.closest&&e.target.closest('.qa-mark');
    if(mk){var mc=mk.closest('.qa-card');var mq=mc.getAttribute('data-qid');var nm=mk.getAttribute('data-mark');var cur=mc.getAttribute('data-mark')||'';var target=(cur===nm)?'':nm;jpost('/api/mark',{target_type:'content',target_id:CFG.module+':'+mq,mark:target}).then(function(){markUI(mc,target);}).catch(function(){});return;}
    var ra=e.target.closest&&e.target.closest('.qa-related a');
    if(ra){var rq=(ra.textContent||'').trim(); if(rq){e.preventDefault(); showPreview(ra,rq); return;}}
    if(page.getAttribute('data-mode')==='recite'){var h=e.target.closest&&(e.target.closest('.qa-header')||e.target.closest('.qa-title'));if(h&&!e.target.closest('a')&&!e.target.closest('button')){h.closest('.qa-card').classList.toggle('open');}}
  });
  jget('/api/favorites?type=content&module='+encodeURIComponent(CFG.module)).then(function(d){var pre='content:'+CFG.module+':'; ((d.ids)||[]).forEach(function(k){ if(k.indexOf(pre)===0){var c=byQid[k.slice(pre.length)];if(c){var b=c.querySelector('.qa-fav');if(b){b.classList.add('on');b.textContent='★ 已收藏';}}}});}).catch(function(){});
  jget('/api/marks?module='+encodeURIComponent(CFG.module)).then(function(d){var m=d.marks||{};Object.keys(m).forEach(function(q){if(byQid[q])markUI(byQid[q],m[q]);});}).catch(function(){});
  setMode('read');
  var links={};document.querySelectorAll('.sol-rail-right .toc a[href^="#"]').forEach(function(a){links[a.getAttribute('href').slice(1)]=a;});
  if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting){for(var k in links)links[k].classList.remove('active');var a=links[en.target.id];if(a)a.classList.add('active');}})},{rootMargin:'-8% 0px -82% 0px'});cards.forEach(function(c){if(c.id)io.observe(c)})}
})();</script>"""

_QID_RE = re.compile(r"^\s*[A-Z]{1,2}\d{2}\s*[｜|]")


def _card_priority_label(p):
    return {"P0": "P0 · 必学主干", "P1": "P1 · 重要延伸", "P2": "P2 · 非重点"}.get(p, p)


def render_question_cards(body_html: str):
    """Turn a rendered chapter body into <article class=qa-card> per question.
    Content is untouched; only wrapping + moving 延伸阅读/关联知识 into the card
    footer. Returns (html, questions)."""
    soup = BeautifulSoup('<div id="__wrap">' + body_html + "</div>", "html.parser")
    wrap = soup.find(id="__wrap")

    # An empty <p><a id="a13"></a></p> sits just before its question heading;
    # attach that anchor id to the following h4 and drop the empty paragraph.
    anchor_for = {}
    for p in list(wrap.find_all("p")):
        a = p.find("a", id=True)
        if a is not None and not p.get_text(strip=True):
            nxt = p.next_sibling
            while isinstance(nxt, NavigableString) and not nxt.strip():
                nxt = nxt.next_sibling
            if nxt is not None and getattr(nxt, "name", "") == "h4":
                anchor_for[id(nxt)] = a.get("id")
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
            label = el.get_text(" ", strip=True)
            label = re.sub(r"\s*[（(]\s*\d+\s*题\s*[）)]", "", label)
            if code:
                label = re.sub(r"^\s*" + re.escape(code) + r"\s*[·:：]?\s*", "", label)
            out.append(f'<div class="qa-tier-divider"><span class="badge">{code or ""}</span>{html.escape(label)}</div>')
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
            prio = prio or "P1"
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
            answer, refs, related, proj = [], None, None, None
            k = 0
            while k < len(nodes):
                n = nodes[k]
                strong = n.find("strong") if hasattr(n, "find") else None
                st = strong.get_text(strip=True) if strong else ""
                if "小林延伸阅读" in st:
                    if k + 1 < len(nodes) and getattr(nodes[k + 1], "name", "") == "ul":
                        refs = nodes[k + 1].find_all("a")
                        k += 1
                    else:
                        refs = n.find_all("a")
                    k += 1
                    continue
                if "关联知识" in st:
                    related = n.find_all("a")
                    k += 1
                    continue
                if "项目关联" in st:
                    proj = n.find_all("a")
                    k += 1
                    continue
                answer.append(n)
                k += 1
            anchor = anchor_for.get(id(el)) or el.get("id") or qid
            hid = el.get("id") or ""
            if hid == anchor:
                hid = anchor + "-h"
            ans_html = "".join(str(n) for n in answer)
            ref_html = ""
            if refs:
                lis = "".join(f"<li>{str(a)}</li>" for a in refs)
                ref_html = (f'<details class="qa-references"><summary>小林延伸阅读（{len(refs)} 篇）</summary>'
                            f'<ul>{lis}</ul></details>')
            rel_html = ""
            if related:
                tags = "".join(f'<a href="{html.escape(a.get("href", "#"))}">{html.escape(a.get_text(strip=True))}</a>' for a in related)
                rel_html = f'<div class="qa-related"><span class="rlabel">关联知识</span>{tags}</div>'
            proj_html = ""
            if proj:
                tags = "".join(f'<a href="{html.escape(a.get("href", "#"))}">{html.escape(a.get_text(strip=True))}</a>' for a in proj)
                proj_html = f'<div class="qa-related proj"><span class="rlabel">项目关联</span>{tags}</div>'
            snippet = re.sub(r"\s+", " ", "".join(n.get_text(" ", strip=True) for n in answer)).strip()[:160]
            pcls = prio.lower()
            htitle = html.escape(title)
            card = (
                f'<article class="qa-card" id="{html.escape(anchor)}" data-qid="{html.escape(qid)}" data-priority="{prio}" data-mark="">'
                f'<header class="qa-header"><span class="qa-id">{html.escape(qid)}</span>'
                f'<span class="qa-priority {pcls}">{_card_priority_label(prio)}</span>'
                f'<span class="qa-actions"><button type="button" class="qa-fav" title="收藏">☆ 收藏</button>'
                f'<button type="button" class="qa-copy">复制</button>'
                f'<button type="button" class="qa-collapse">收起</button></span></header>'
                f'<h4 class="qa-title" id="{html.escape(hid)}">{htitle}</h4>'
                f'<div class="qa-answer">{ans_html}</div>{ref_html}{rel_html}{proj_html}'
                f'<div class="qa-track"><span class="rlabel">状态</span>'
                f'<button type="button" class="qa-mark" data-mark="weak">薄弱</button>'
                f'<button type="button" class="qa-mark" data-mark="reviewing">复习中</button>'
                f'<button type="button" class="qa-mark" data-mark="mastered">已掌握</button></div></article>'
            )
            out.append(card)
            questions.append({"anchor": anchor, "qid": qid, "title": title, "priority": prio,
                              "group": group, "snippet": snippet})
            i = j
            continue
        out.append(str(el))
        i += 1
    return "\n".join(out), questions


def questions_toc(questions):
    if not questions:
        return None
    lis = []
    for q in questions:
        label = f'{q["qid"]} · {q["title"]}'
        lis.append(f'<li class="lv2 q-{q["priority"].lower()}"><a href="#{q["anchor"]}">{html.escape(label)}</a></li>')
    return "<ul>" + "".join(lis) + "</ul>"


def topbar() -> str:
    return ('<header class="topbar"><a class="topbar-back" href="../../cockpit.html">← 中控台</a>'
            '<a class="brand" href="../index.html">学习书架</a><nav aria-label="主导航">'
            '<a href="../../pages/favorites.html">我的收藏</a><a href="../search.html">全文搜索</a>'
            '<a href="../../index.html">Hot 100</a></nav></header>')


def chapter_page(idx, total, title, topic, body_html, toc_html, chapters):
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
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">'
            f'<title>{html.escape(title)} · {html.escape(BOOK_TITLE)}</title>'
            f'<link rel="stylesheet" href="../assets/library.css?v={LIBRARY_CSS_VERSION}">'
            f'{TIER_CSS}{QA_CSS}</head><body><div class="shell chapter-shell site-shell-cols">'
            f'{topbar()}{left}'
            f'<main class="reader" data-page-type="library/chapter"><nav class="breadcrumb" aria-label="章节导航">'
            f'<a href="index.html">{html.escape(BOOK_TITLE)}</a><span aria-hidden="true">›</span>'
            f'<a href="index.html">{html.escape(topic)}</a><span aria-hidden="true">›</span>'
            f'<span aria-current="page">{html.escape(title)}</span></nav>'
            f'<div class="module-meta">{html.escape(BOOK_CATEGORY)} · 第 {idx} / {total} 章 · <span class="muted">仅本人可见</span></div>'
            f'<h1>{html.escape(title)}</h1><div class="reader-grid"><div class="reader-body qa-page" data-mode="read" data-filter="all">{body_html}</div></div>'
            f'<nav class="chapter-nav" aria-label="章节导航">{prev}<a class="nav-toc" href="index.html">目录</a>{nxt}</nav>'
            f'</main>{right}</div>{copy_js}{qa_cfg}{QA_JS}</body></html>\n')


def index_page(chapters):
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
           '.chapter-foot{margin-top:auto;padding-top:10px}.chapter-link{font-size:13px;font-weight:600;color:var(--brand);text-decoration:none}</style>')
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<meta name="color-scheme" content="light dark"><title>{html.escape(BOOK_TITLE)}</title>'
            f'<link rel="stylesheet" href="../assets/library.css?v={LIBRARY_CSS_VERSION}">{css}</head><body><div class="shell">'
            f'{topbar()}<header class="module-hero"><div><h1>{html.escape(BOOK_TITLE)}</h1>'
            f'<div class="module-sub">{html.escape(BOOK_CATEGORY)} · {len(chapters)} 章 · 仅本人可见</div>'
            f'<div class="module-about">{html.escape(BOOK_ABOUT)}</div></div>'
            f'<div class="module-stats"><div class="stat"><span>章节</span><strong>{len(chapters)}</strong></div>'
            f'<div class="stat"><span>题目</span><strong>{sum(c["p0"]+c["p1"]+c["p2"] for c in chapters)}</strong></div></div></header>'
            f'<section class="chapter-grid" id="chapterGrid">{"".join(cards)}</section></div></body></html>\n')


def toc_from_html(body_html):
    items = re.findall(r'<h([234]) id="([^"]+)"[^>]*>(.*?)</h\1>', body_html, re.S)
    lis = []
    for lv, hid, txt in items:
        txt = re.sub("<[^>]+>", "", txt).replace("*", "")
        lis.append(f'<li class="lv{lv}"><a href="#{hid}">{txt}</a></li>')
    return "<ul>" + "".join(lis) + "</ul>" if lis else '<ul><li class="toc-empty">本页暂无小节</li></ul>'


def build(source: Path, outdir: Path):
    text = source.read_text(encoding="utf-8")
    raw = split_chapters(text)
    # 1–5 节是导读/维护/目录/入口题/知识衍生关系等“非学习正文”，按用户要求不显示。
    HIDE_PREFIX = ("更新与长期维护", "使用说明", "第一轮：32", "模块目录与题量", "核心知识的衍生关系", "逐章归并索引", "复习与自测记录")
    raw = [(t, b) for (t, b) in raw if not any(p in t for p in HIDE_PREFIX)]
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
        p0, p1, p2 = tier_counts(body)
        if p0 + p1 + p2 == 0:
            p0 = title_count(title)  # 项目专项等无 P 分级的章，用标题里的题量兜底
        chapters.append({"index": i, "title": title, "topic": topic_of(title),
                        "intro": clean_intro(body), "href": f"chapter-{i:02d}.html",
                        "p0": p0, "p1": p1, "p2": p2, "body": body})
    outdir.mkdir(parents=True, exist_ok=True)
    TOOLBAR = ('<div class="qa-toolbar">'
               '<span class="grp"><span class="lbl">模式</span>'
               '<button type="button" data-qa-mode="read" class="active">阅读</button>'
               '<button type="button" data-qa-mode="recite">背诵</button></span>'
               '<span class="grp"><span class="lbl">优先级</span>'
               '<button type="button" data-qa-filter="all" class="active">全部</button>'
               '<button type="button" data-qa-filter="P0">P0</button>'
               '<button type="button" data-qa-filter="P1">P1</button>'
               '<button type="button" data-qa-filter="P2">P2</button></span>'
               '</div>')
    qa_index = {}
    for c in chapters:
        body_html = tier_badges(render_markdown(demote_h1(c["body"])))
        content_html, questions = render_question_cards(body_html)
        if questions:
            content_html = TOOLBAR + content_html
            toc_html = questions_toc(questions)
            for q in questions:
                qa_index[q["qid"]] = {"f": c["href"], "a": q["anchor"], "t": q["title"], "s": q.get("snippet", "")}
        else:
            toc_html = toc_from_html(body_html)
        (outdir / c["href"]).write_text(
            chapter_page(c["index"], len(chapters), c["title"], c["topic"], content_html, toc_html, chapters),
            encoding="utf-8")
    (outdir / "qa-index.json").write_text(json.dumps(qa_index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (outdir / "index.html").write_text(index_page(chapters), encoding="utf-8")
    print(f"built {len(chapters)} chapters -> {outdir}")
    for c in chapters:
        print(f"  {c['index']:02d} P0={c['p0']} P1={c['p1']} P2={c['p2']}  {c['title']}")
    return chapters


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--output", type=Path, default=Path("output/interview-qa-study"))
    a = ap.parse_args()
    build(a.source, a.output)


if __name__ == "__main__":
    main()
