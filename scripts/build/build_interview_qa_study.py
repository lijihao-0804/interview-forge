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
    copy_js = """<script>(function(){document.querySelectorAll('.reader-body pre').forEach(function(pre){if(pre.classList.contains('mermaid'))return;pre.style.position='relative';var b=document.createElement('button');b.type='button';b.className='copy-btn';b.textContent='复制';b.addEventListener('click',function(){var c=pre.querySelector('code');var t=(c||pre).innerText;var done=function(ok){b.textContent=ok?'已复制':'失败';setTimeout(function(){b.textContent='复制';},1200);};if(navigator.clipboard){navigator.clipboard.writeText(t).then(function(){done(true)},function(){done(false)});}else{done(false);}});pre.appendChild(b);});document.querySelectorAll('.toc a[href^="#"]').forEach(function(a){a.addEventListener('click',function(e){var el=document.getElementById(a.getAttribute('href').slice(1));if(el){e.preventDefault();el.scrollIntoView({behavior:'smooth',block:'start'});}}});})();</script>"""
    return ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">'
            f'<title>{html.escape(title)} · {html.escape(BOOK_TITLE)}</title>'
            f'<link rel="stylesheet" href="../assets/library.css?v={LIBRARY_CSS_VERSION}">'
            f'{TIER_CSS}</head><body><div class="shell chapter-shell site-shell-cols">'
            f'{topbar()}{left}'
            f'<main class="reader" data-page-type="library/chapter"><nav class="breadcrumb" aria-label="章节导航">'
            f'<a href="index.html">{html.escape(BOOK_TITLE)}</a><span aria-hidden="true">›</span>'
            f'<a href="index.html">{html.escape(topic)}</a><span aria-hidden="true">›</span>'
            f'<span aria-current="page">{html.escape(title)}</span></nav>'
            f'<div class="module-meta">{html.escape(BOOK_CATEGORY)} · 第 {idx} / {total} 章 · <span class="muted">仅本人可见</span></div>'
            f'<h1>{html.escape(title)}</h1><div class="reader-grid"><div class="reader-body">{body_html}</div></div>'
            f'<nav class="chapter-nav" aria-label="章节导航">{prev}<a class="nav-toc" href="index.html">目录</a>{nxt}</nav>'
            f'</main>{right}</div>{copy_js}</body></html>\n')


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
    for c in chapters:
        body_html = tier_badges(render_markdown(demote_h1(c["body"])))
        toc = toc_from_html(body_html)
        (outdir / c["href"]).write_text(
            chapter_page(c["index"], len(chapters), c["title"], c["topic"], body_html, toc, chapters),
            encoding="utf-8")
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
