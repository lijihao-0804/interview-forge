"""Book-jacket art direction and static shelf components.

The covers are separate SVG illustrations. Keep the full title and URL from
the manifest even when the jacket uses a short title for the small screen.
"""
import json
from html import escape
from pathlib import Path


COVERS = json.loads(Path(__file__).with_name("book_covers.json").read_text(encoding="utf-8"))
ICONS = {
    "grid": "M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 14h7v7h-7Z",
    "list": "M8 5h13M8 12h13M8 19h13M3 5h.1M3 12h.1M3 19h.1",
    "save": "M5 4q0-1 1-1h12q1 0 1 1v17l-7-5-7 5z",
    "search": "M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15M16 16l5 5",
    "book": "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
    "arrow": "M4 12h16m-6-6 6 6-6 6",
}


def icon(name: str) -> str:
    return (
        '<svg class="shelf-icon" width="20" height="20" aria-hidden="true" '
        'viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8" '
        f'stroke-linejoin="round" stroke-linecap="round"><path d="{ICONS[name]}"/></svg>'
    )


def jacket(key: str, category: str, number: int, *, prefix: str = "") -> str:
    # Keep future books accessible before the illustrator supplies the artwork.
    if key not in COVERS:
        return ""
    title, first, second, paper, ink = COVERS[key]
    units = sum(1 if ord(ch) > 127 else 0.62 for ch in title)
    size = min(11.7, 76 / units)
    return (
        f'<span class="book-jacket" aria-hidden="true" style="--paper:{paper};--ink:{ink};--type:{size:.2f}cqw">'
        f'<img src="{prefix}assets/covers/{escape(key)}.svg" width="240" height="160" alt="">'
        '<span class="jacket-type">'
        f'<span class="jacket-series">IF　/　{escape(category)}　{number:02d}</span>'
        f'<b>{escape(title)}</b><span>{escape(first)}<br>{escape(second)}</span>'
        '</span></span>'
    )


def card(module: dict, track: str, number: int, *, search_modules: str = "", keywords: str = "") -> str:
    key = str(module["id"])
    title, category, url = (escape(module[n]) for n in ("title", "category", "url"))
    search = " ".join([module["title"], module["category"], *COVERS.get(key, [])[:3], keywords])
    attrs = f'data-search-modules="{escape(search_modules)}" ' if search_modules else ""
    count = (f'{module["chapter_count"]} {module.get("unit", "章")}'
             if "chapter_count" in module else "编程题 · 选择题")
    art = jacket(key, module["category"], number)
    if not art:
        art = f'<span class="book-jacket forthcoming"><b>{title}</b></span>'
    ident = escape(key)
    link = f'href="{url}" target="_blank" rel="noopener noreferrer"'
    progress = "" if search_modules else f"""
      <div class="module-progress-row auth-private">
        <span class="module-progress-pct" data-module-pct="{ident}">0%</span>
        <div class="module-progress"><span data-module-progress="{ident}" style="width:0%"></span></div>
      </div>"""
    return f"""<article class="module-card" data-module-id="{ident}" data-category="{category}"
    data-track="{escape(track)}" {attrs}data-search="{escape(search.lower())}">
    <a class="module-link" {link} tabindex="-1" aria-label="打开{title}">{art}</a>
    <div class="book-info">
      <div class="card-head">
        <h2><a {link} title="{title}">{title}</a></h2>
        <button type="button" class="save-book" data-save-book="{ident}" aria-pressed="false"
          aria-label="收藏《{title}》" title="收藏整本书">{icon("save")}</button>
      </div>
      <div class="module-meta"><span>{category}</span><span>{count}</span>
        <span class="module-due-badge auth-private" data-module-due="{ident}" hidden></span>
      </div>{progress}
    </div>
  </article>"""


def body(topbar: str, tracks: str, categories: str, cards: str, count: int) -> str:
    return f"""<div class="shell" id="shelfEdition">
  <div class="shelf-head">
    {topbar}
    <button type="button" id="shelfMore" aria-label="更多工具与账号" aria-expanded="false" aria-controls="shelfExtras">•••</button>
    <div id="shelfExtras">
      <div class="workspace-account" id="workspaceAccount" role="group" aria-label="账号与协作"></div>
      <div class="workspace-utilities" id="workspaceUtilities" role="group" aria-label="页面工具"></div>
    </div>
  </div>
  <div class="shelf-nav" aria-label="书架导航">
    <div class="shelf-tools">
      <h1>学习书架</h1>
      <label class="shelf-search" data-phone-before="shelfTracks">{icon("search")}
        <input id="shelfSearch" aria-label="搜索书籍、章节和题目" type="search" placeholder="搜索书名、章节或题目" autocomplete="off">
      </label>
    </div>
    <section id="shelfGuestMode" class="guest-mode" hidden aria-live="polite">
      <span id="shelfGuestCopy">登录后可同步阅读进度和收藏。</span>
      <div class="guest-mode-actions"><a id="shelfGuestLogin" href="../pages/login.html">登录</a>
        <a id="shelfGuestRegister" href="../pages/register.html">注册</a></div>
    </section>
    <section id="shelfResume" class="shelf-resume auth-private" data-state="pending" aria-label="正在读取最近阅读记录" aria-busy="true">
      <span class="resume-icon" aria-hidden="true">{icon("book")}</span>
      <div class="resume-info"><strong data-resume-chapter aria-hidden="true">&nbsp;</strong><a data-resume-book aria-hidden="true">&nbsp;</a></div>
      <div class="resume-stats" hidden><span></span><div class="module-progress"><span></span></div></div>
      <a class="resume-open" data-resume-open aria-disabled="true">继续阅读 {icon("arrow")}</a>
    </section>
    <div id="shelfDueSummary" class="auth-private" data-state="pending" aria-live="polite" aria-busy="true">正在读取复习安排…</div>
    <div class="track-row" id="shelfTracks" aria-label="书架分组">
      <button type="button" data-track-filter="">全部<span class="all-count">{count}</span></button>
      {tracks}
      <button type="button" id="shelfSaved" aria-pressed="false">{icon("save")}已收藏</button>
    </div>
    <div class="shelf-layout" role="group" aria-label="书架视图">
      <button data-view="covers" aria-label="封面视图" title="封面视图" aria-pressed="true">{icon("grid")}</button>
      <button data-view="list" aria-label="列表视图" title="列表视图" aria-pressed="false">{icon("list")}</button>
    </div>
    <div class="chip-row" id="chipRow" aria-label="分类筛选" hidden>
      <button type="button" data-cat-filter="" class="active">本类全部<span class="chip-n" id="chipAllCount"></span></button>{categories}
    </div>
    <label id="shelfScopeLabel" hidden><input type="checkbox" id="shelfScope"> 仅搜索当前分类</label>
    <p class="shelf-result" id="shelfResult" aria-live="polite"></p>
    <p id="shelfNoBooks" hidden>还没有收藏整本书。点击书名旁的书签即可收藏。</p>
  </div>
  <h2 id="shelfBookHeading" hidden>书籍</h2>
  <main class="module-grid" id="moduleGrid">{cards}</main>
  <section id="chapterHits" class="chapter-hits" aria-label="章节和题目搜索结果" hidden></section>
  <section class="fav-entry" aria-label="收藏中心">
    <a class="fav-entry-card" href="../pages/favorites.html">{icon("save")}我的收藏
      <span class="fav-entry-count" id="favEntryCount" hidden></span>{icon("arrow")}</a>
  </section>
  <div id="shelfNotice" hidden role="status"></div>
</div>
<script src="../assets/shelf-filters.js?v=5"></script>
<script src="../assets/shelf-reading.js?v=2"></script>
<link rel="stylesheet" href="../assets/guide/tour.css?v=1">
<script src="../assets/guide/tour.js?v=1" defer></script>"""
