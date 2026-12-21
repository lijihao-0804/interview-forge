"""Generate the engineering practice list and split-pane readers from local sources."""
from __future__ import annotations

import ast
import html
import json
import re
from pathlib import Path

MODULE = "ai-handwriting"
TRACKS = {"dev": "开发", "algo": "算法", "both": "通用"}
# Within a tier, put prerequisites before their applications. IDs never encode rank.
ORDER = [9001, 9002, 9004, 9005, 9022, 9006, 9007, 9025, 9028, 9012, 9011, 9009,
         9016, 9017, 9015, 9003, 9013, 9014, 9024, 9023, 9008, 9026, 9030, 9029,
         9031, 9010, 9032, 9033, 9018, 9019, 9021, 9020, 9027, 9034, 9035, 9036]


def starter(code: str) -> tuple[str, str]:
    """Separate public examples from the implementation to be filled in."""
    tree = ast.parse(code)
    output = []
    helpers = {"model", "guarded", "demo", "write", "divide", "first", "replay"}
    for item in tree.body:
        if getattr(item, "name", "") in helpers or not isinstance(
            item, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            examples = "\n".join(code.splitlines()[item.lineno - 1:])
            compile(examples, "<examples>", "exec")
            return "\n".join(output) + "\n", examples
        if isinstance(item, (ast.Import, ast.ImportFrom)):
            output.append(ast.unparse(item))
        elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            funcs = item.body if isinstance(item, ast.ClassDef) else [item]
            if isinstance(item, ast.ClassDef):
                item.body = [f for f in funcs if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]
                if not item.body:
                    item.body = [ast.Pass()]
            for f in funcs:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    f.body = [ast.Raise(exc=ast.Call(func=ast.Name(id="NotImplementedError"), args=[], keywords=[]))]
            output.append("\n" + ast.unparse(item))
    raise ValueError("Python exercises need at least one executable example")


def load(source: Path) -> list[dict]:
    records = {}
    for path in sorted(source.glob("*.md")):
        number, title = path.stem.split("-", 1)
        pid = int(number)
        first, body = path.read_text(encoding="utf-8-sig").split("\n", 1)
        meta = json.loads(first.removeprefix("<!--").removesuffix("-->").strip())
        if (meta["track"] not in TRACKS or meta["priority"] not in ("P0", "P1", "P2")
                or pid in records or meta["difficulty"] not in ("简单", "中等", "困难")):
            raise ValueError(f"Invalid exercise metadata: {path}")
        body = body.strip().removeprefix("### 题目与约束").strip()
        parts = re.split(r"(?m)(?=^### 思路推导\s*$)", body, maxsplit=1)
        if len(parts) != 2 or not all(parts):
            raise ValueError(f"Missing problem or explanation: {path}")
        cases = re.findall(r"(?ms)^```(python|sql)\s*\n(.*?)^```\s*$", parts[1])
        if not cases:
            raise ValueError(f"Missing implementation: {path}")
        lang, code = max(cases, key=lambda c: len(c[1]))
        if lang == "sql":
            schema = code.split(";\n\n", 1)[0] + ";"
            initial = "-- 在这里写查询语句\nSELECT "
            examples = {9032: "[(1,), (4,)]", 9033: "[(10, 1, 90), (10, 2, 90), (20, 4, 60)]"}[pid]
        else:
            schema = ""
            initial, examples = starter(code)
            if pid == 9035:
                initial = re.search(r"```text\n(.*?)```", body, re.S)[1]
        records[pid] = dict(**meta, number=pid, title=title, filename=f"chapter-{pid}.html",
                            question=parts[0], answer=parts[1], initial=initial, lang=lang,
                            schema=schema, examples=examples)
    if len(ORDER) != len(set(ORDER)) or set(records) != set(ORDER):
        raise ValueError(f"Check exercise order: {set(records) ^ set(ORDER)}")
    return sorted((records[i] for i in ORDER), key=lambda d: d["priority"])


def document(title: str, content: str, items: list[dict], current: int = 0) -> str:
    catalog = [{k: p[k] for k in ("number", "title", "filename", "category", "priority", "difficulty", "track")}
               for p in items]
    data = json.dumps(catalog, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""<!doctype html><html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · Interview Forge</title>
<link rel="stylesheet" href="../../assets/handwriting.css?v=1">
<script src="../../assets/guest-auth.js?v=3"></script>
<script defer src="../../assets/handwriting.js?v=1"></script>
</head><body data-problem="{current}">
<header class="site-bar"><a class="brand" href="../../index.html"><img width="26" height="26" src="../../assets/icons/icon-192.png" alt="">Interview Forge</a>
<nav><a href="../index.html">学习书架</a><a href="../../index.html">Hot 100</a>
<a href="../hot200-extra/index.html">补充 100</a>
<a href="index.html" aria-current="page" data-back>AI 与工程手写题</a></nav>
<div class="account-tools"><div id="workspaceUtilities"></div><div id="workspaceAccount"></div></div></header>
{content}
<script type="application/json" id="questions">{data}</script>
</body></html>
"""


def dashboard(items: list[dict]) -> str:
    cats = dict.fromkeys(p["category"] for p in items)
    buttons = "".join(f'<button data-cat="{html.escape(k)}">{html.escape(k)}</button>' for k in cats)
    content = f"""
<main class="desk">
<aside class="collection">
<div class="cover" aria-hidden="true"><svg viewBox="0 0 80 80" width="82" height="82">
<path d="M13 20H68V60H13Z" fill="#fff" opacity=".18"/><path d="M15 12H65Q70 12 70 17V63Q70 68 65 68H15Q10 68 10 63V17Q10 12 15 12ZM11 27H69M20 20H21M27 20H28M34 20H35M23 39L31 46L23 53M38 53H51" stroke="white" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
<h1>AI 与工程手写题</h1>
<p class="muted">{len(items)} 道练习 · {len(cats)} 个专题</p>
<p>按方向练习。先完成 P0 核心题，再做 P1 进阶题，最后按岗位选练 P2。</p>
<div class="actions"><a class="primary" id="start" href="{items[0]['filename']}">开始练习</a><button id="random">随机一题</button></div>
<div class="progress-card"><b>练习进度</b><strong id="count"></strong><progress id="meter" value="0" max="{len(items)}"></progress><div id="levels"></div><small class="muted" id="sync">仅在本机保存</small></div></aside>
<section class="bank" aria-label="筛选和题目">
<div class="toolbar"><div id="tracks" class="seg"><button data-track="">全部</button><button data-track="dev">开发</button><button data-track="algo">算法</button></div>
<input id="search" type="search" aria-label="搜索题目" placeholder="搜索题号、题名或专题"></div>
<div class="cats"><button data-cat="">全部专题</button>{buttons}</div>
<div class="filters">
<select id="tier" aria-label="优先级"><option value="">优先级</option><option>P0</option><option>P1</option><option>P2</option></select>
<select id="difficulty" aria-label="难度"><option value="">难度</option><option>简单</option><option>中等</option><option>困难</option></select>
<select id="status" aria-label="状态"><option value="">状态</option><option value="open">未完成</option><option value="done">已完成</option><option value="star">已收藏</option></select>
<button id="clear">重置</button><span class="muted" id="total" aria-live="polite"></span></div>
<div class="row legend"><span>状态</span><span>题目</span><span>专题</span><span>难度</span><span>优先级</span><span>收藏</span></div>
<div id="rows"></div></section></main>"""
    return document("AI 与工程手写题", content, items)


def problem(p: dict, items: list[dict], render) -> str:
    esc = html.escape
    name = f"{p['number']}. {p['title']}"
    schema = f'<details open><summary>样例数据</summary><pre id="schema">{esc(p["schema"])}</pre></details>' if p["schema"] else ""
    lang = "Python 3" if p["lang"] == "python" else "SQL · SQLite"
    content = f"""
<main class="reader">
<div class="breadcrumb"><a href="index.html" data-back>☰　题单</a>
<nav class="chapter-nav"><a href="index.html" data-back>全部练习</a><a id="prev">‹ 上一题</a><a id="next">下一题 ›</a></nav>
<div id="chapterStatus" role="status"></div><button id="star" aria-label="收藏本题">☆</button></div>
<div class="panes">
<section class="description panel">
<div class="tabs"><button data-tab="question" class="active">题目描述</button><button data-tab="answer">题解</button><button data-tab="notes">笔记</button></div>
<div class="copy"><h1>{esc(name)}</h1>
<div class="tags"><strong class="d{p['difficulty']}">{p['difficulty']}</strong><span>{esc(p['category'])}</span><span>{TRACKS[p['track']]}</span><span>{p['priority']}</span></div>
<article id="question">{render(p['question'])}{schema}
<details class="hint"><summary>提示 · 展开查看</summary><p>{esc(p['invariant'])}</p></details></article>
<article id="answer" hidden>{render(p['answer'])}</article>
<article id="notes" hidden><textarea aria-label="复盘笔记" placeholder="记录漏掉的边界、复杂度和下一次要验证的输入。"></textarea><small>笔记保存在当前设备。</small></article></div>
</section>
<section class="panel editor" data-lang="{p['lang']}"><div class="tabs"><b>代码</b><span>{lang}</span>
<button id="copyCode">复制</button><button id="reset">重置</button></div>
<div class="buffer"><pre id="lines" aria-hidden="true">1</pre><textarea id="code" aria-label="代码编辑器" spellcheck="false" wrap="off">{esc(p['initial'])}</textarea></div>
<div class="controls"><small id="saved">草稿保存在当前设备</small><button id="run">▷ 运行</button><button class="primary" id="finish">完成练习</button></div>
<div class="console"><div class="tabs"><button data-console="examples" class="active">{'预期输出' if p['schema'] else '样例测试'}</button><button data-console="input">自测输入</button><button data-console="result">运行结果</button>
<label><input id="check" type="checkbox" checked>运行样例</label></div>
<pre id="examples">{esc(p['examples'])}</pre>
<textarea hidden id="input" aria-label="标准输入" spellcheck="false" placeholder="按行输入 stdin。取消“运行样例”即可只执行编辑器中的代码。"></textarea>
<pre id="result" role="status" hidden></pre></div>
<small class="foot">运行需登录并使用站内沙箱，第三方库需环境支持。完成练习按自评记录。</small>
</section></div></main>"""
    return document(name, content, items, p["number"])


def build(notes: Path, library: Path, definition: dict, render):
    items = load(notes / MODULE / "source")
    folder = library / MODULE
    folder.mkdir(parents=True, exist_ok=True)
    chapters, routes, entries = [], {}, []
    for p in items:
        cid = f"{MODULE}:{p['number']}"
        url = f"{MODULE}/{p['filename']}"
        title = f"{p['number']}. {p['title']}"
        chapters.append(dict(id=cid, title=title, url=url, intro=p["invariant"],
                             category=p["category"], difficulty=p["difficulty"]))
        routes["/library/" + url] = dict(module_id=MODULE, content_id=cid)
        entries.append(dict(id=cid, module_id=MODULE, module_title=definition["title"],
                            title=title, url=url, kind="question",
                            text=" ".join((p["category"], p["method"], p["invariant"], p["question"][:450]))))
        (folder / p["filename"]).write_text(problem(p, items, render), encoding="utf-8")
    (folder / "index.html").write_text(dashboard(items), encoding="utf-8")
    module = dict(**definition, chapters=chapters, chapter_count=len(chapters), url=f"{MODULE}/index.html")
    return module, routes, entries
