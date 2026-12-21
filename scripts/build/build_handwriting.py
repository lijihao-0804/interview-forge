"""Generate the engineering practice list and Hot 100 readers from local sources."""
from __future__ import annotations

import ast
import html
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from bs4.formatter import HTMLFormatter

from interview_forge.core.paths import ROOT
from scripts.build.asset_version import ASSET_VERSION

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


def catalog_script(items: list[dict]) -> str:
    fields = ("number", "title", "filename", "category", "priority", "difficulty", "track", "method")
    catalog = [{k: p[k] for k in fields} for p in items]
    data = json.dumps(catalog, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="questions">{data}</script>'


class DashboardFormatter(HTMLFormatter):
    """Preserve the dashboard template's attribute order for static link checks."""
    def attributes(self, tag):
        return tag.attrs.items()


def dashboard(items: list[dict]) -> str:
    """Use the Hot 100 shell, but keep study data on the library content API."""
    template = (ROOT / "tools/templates/dashboard.tpl").read_text(encoding="utf-8")
    shell, separator, _ = template.partition("const problems=__HOT100_PROBLEMS__;")
    if not separator:
        raise ValueError("Missing problem data slot in dashboard.tpl")
    # Preserve the styles and static UI. The Hot 100 client assumes LeetCode IDs,
    # language-specific AC events and account-wide exports, none of which apply here.
    shell = shell.rsplit("<script>", 1)[0]
    shell = re.sub(r'((?:href|src)="|url\(")(?!(?:#|/))', r"\1../../", shell)
    shell = shell.replace("Hot 100 算法题库", "AI 与工程手写题")
    shell = shell.replace("__ASSET_VERSION__", ASSET_VERSION).replace("__PROBLEM_COUNT__", str(len(items)))
    page = BeautifulSoup(shell, "html.parser")
    page.head.append(page.new_tag("link", rel="stylesheet", href="../../assets/handwriting.css?v=2"))

    def fragment(markup):
        return BeautifulSoup(markup, "html.parser")

    def replace(selector, markup):
        page.select_one(selector).replace_with(fragment(markup))

    def field(name, label, options):
        values = "".join(f'<option value="{html.escape(k)}">{html.escape(v)}</option>'
                         for k, v in options.items())
        return (f'<div class="field"><label for="{name}">{label}</label>'
                f'<select id="{name}">{values}</select></div>')

    home = page.select_one('.nav-primary a[href$="/ai-handwriting/index.html"]')
    home["href"], home.string = "../../index.html", "Hot 100 题库"
    replace("#leetcodeSyncBtn", '<button class="lc-button" id="random" type="button">随机一题</button>')
    example = page.select_one(".example")
    example["href"] = "chapter-9001.html"
    example["aria-label"] = "查看稳定 Softmax 题解。每个输入减去最大值 1000，归一化结果不变。"
    example.select_one(".example-title").string = "稳定 Softmax"
    for cell, value in zip(example.select(".example-cell"), range(997, 1001), strict=True):
        cell["class"] = ["example-cell"] + (["is-sum"] if value == 1000 else [])
        cell.string = str(value)
    replace(".example-result", '<span class="example-result">减去最大值 <b>−3，−2，−1，0</b></span>')

    for selector in ('[href="#practice"]', '[href="#activity"]', "#practice", "#activity",
                     ".export-buttons", "#weakness .review-summary", "#remindButton",
                     "#reviewForecast", "#leetcodeSyncModal", "#serverNotice",
                     '[href$="/leetcode-connect.html"]', '[src*="/uplot."]', '[href*="/uplot."]'):
        for node in page.select(selector):
            node.decompose()
    page.select_one("#shelfDueLink").string = "学习书架 →"
    page.select_one("#guestModeCopy").string = "游客进度保存在本机，登录后可与学习书架同步。"
    stats = page.select(".stats .stat")
    stats[0].clear()
    stats[0].append(fragment('<span>累计练习</span><strong id="rounds"></strong>'
                             '<span class="metric-note" id="dueCount"></span>'))
    stats[1]["title"] = "至少完成一轮的手写题"
    page.select_one("#progressLabel").string = "首轮进度"
    stats[1].select_one(".metric-note").decompose()
    for index, (node, name) in enumerate(zip(stats[2:], ("简单", "中等", "困难"), strict=True)):
        node.clear()
        node.append(fragment(f'<span>{name}</span><strong id="level{index}"></strong>'
                             '<span class="metric-note">已完成 / 全部</span>'))

    replace(".controls .field:has(#progressLanguage)",
            field("track", "方向", {"": "全部方向", "dev": "开发", "algo": "算法"})
            + field("tier", "优先级", {"": "全部优先级", "P0": "P0 核心", "P1": "P1 进阶", "P2": "P2 选练"}))
    replace("#statusField", field("status", "学习状态", {
        "": "全部状态", "open": "未完成", "done": "已完成", "star": "已收藏",
        "weak": "薄弱", "reviewing": "复习中", "mastered": "已掌握", "due": "待复习",
    }))
    page.select_one("#sortOrder").insert(0, fragment('<option value="">学习顺序</option>'))
    page.select_one("#filterSummary").string = "学习顺序"
    page.select_one("#catalogProgress")["class"] = ["catalog-progress"]
    page.select_one("#catalogProgress p").string = (
        "按 P0 核心、P1 进阶、P2 选练的顺序学习。开发和算法方向均包含通用题。"
        "完成进度按自评记录，登录后同题同日计一轮。收藏、标记、笔记和草稿保存在本机。"
    )
    replace("footer", '<footer><a href="../../guide.html">完整使用指南</a> · '
                      '<a href="../../index.html">Hot 100 题库</a> · '
                      '<span id="connection" class="connection"></span></footer>')
    page.body.append(fragment(catalog_script(items)))
    page.body.append(fragment('<script defer src="../../assets/handwriting.js?v=2"></script>'))
    return page.decode(formatter=DashboardFormatter(entity_substitution=HTMLFormatter.substitute_xml)) + "\n"


def build(notes: Path, library: Path, definition: dict):
    from scripts.build.handwriting_reader import problem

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
        output = folder / p["filename"]
        output.write_text(problem(p, items, output), encoding="utf-8")
    (folder / "index.html").write_text(dashboard(items), encoding="utf-8")
    module = dict(**definition, chapters=chapters, chapter_count=len(chapters), url=f"{MODULE}/index.html")
    return module, routes, entries
