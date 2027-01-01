"""Engineering exercises rendered through the site's collection reader."""
from html import escape
from pathlib import Path
import re

from bs4 import BeautifulSoup


def _practice(p):
    sql = bool(p["schema"])
    schema = f'<details open><summary>样例数据</summary><pre id="schema">{escape(p["schema"])}</pre></details>' if sql else ""
    return f"""
{schema}
<details class="hand-hint"><summary>提示</summary><p>{escape(p["invariant"])}</p></details>
<details id="editor"><summary>动手练习 · {"SQL · SQLite" if sql else "Python 3"}</summary>
<div class="hand-buffer"><div id="lines" aria-hidden="true"></div>
<textarea id="code" spellcheck="false" wrap="off" aria-label="代码编辑器">{escape(p["initial"])}</textarea></div>
<div class="hand-tools"><button id="copyCode">复制</button><button id="reset">重置</button>
<button id="run">运行</button><button id="finish">完成练习</button>
<span role="status" id="finishStatus"></span></div>
<div class="hand-tools"><button data-console="examples" aria-pressed="true">{"预期输出" if sql else "样例测试"}</button>
<button data-console="input">自测输入</button><button data-console="result">运行结果</button>
<label><input id="check" type="checkbox" checked>运行样例</label></div>
<pre id="examples">{escape(p["examples"])}</pre>
<textarea hidden id="input" aria-label="标准输入" spellcheck="false" placeholder="按行输入 stdin。取消运行样例即可只执行编辑器中的代码。"></textarea>
<pre id="result" role="status" hidden></pre>
<small>Ctrl / ⌘ + Enter 运行。站内沙箱需登录，第三方库需环境支持。完成练习按自评记录。</small></details>
<details id="notes"><summary>复盘笔记</summary><textarea aria-label="复盘笔记" placeholder="记录边界条件、复杂度和下次要验证的输入。"></textarea></details>
<small id="saved" role="status">草稿和笔记保存在当前设备</small>"""


def problem(p: dict, items: list[dict], output: Path) -> str:
    from scripts.build.build_handwriting import MODULE, TRACKS, catalog_script
    from scripts.build.build_html_site import ROOT, SolutionCollectionPage, render_markdown_page

    number = p["number"]
    index = next(i for i, item in enumerate(items) if item["number"] == number)
    siblings = [(q["filename"], f'{q["number"]}. {q["title"]}', q["number"] == number)
                for q in items if q["category"] == p["category"]]
    languages = "java python" if "### Java 实现" in p["answer"] else p["lang"]
    collection = SolutionCollectionPage(MODULE, "AI 与工程手写题面板", p["category"], number,
                                        f"{MODULE}:{number}", languages, siblings, "")
    answer = re.sub(r"(?m)^### ", "## ", p["answer"])
    raw = f"""# {number}. {p["title"]}

[← {p["category"]}专题](index.html?category={p["category"]}) · [总目录](index.html) · [动手练习](#editor) · [题解](#answer) · [笔记](#notes)

| 题目信息 | 内容 |
| --- | --- |
| 难度 | {p["difficulty"]} |
| 方向 | {TRACKS[p["track"]]} |
| 优先级 | {p["priority"]} |

## 题目与约束 {{#question-title}}

{p["question"]}

{answer}
"""
    source = ROOT / "books" / MODULE / "source" / f'{number}-{p["title"]}.md'
    page = render_markdown_page(source, output=output, raw=raw, collection=collection)
    soup = BeautifulSoup(page, "html.parser")

    soup.body["data-problem"] = str(number)
    soup.main["class"].append("reader")
    article = soup.article
    article["class"].append("hot100-solution")
    breadcrumb = article.select_one(".page-breadcrumb")
    breadcrumb["class"].append("breadcrumb")
    article.insert_before(breadcrumb.extract())
    article.select_one(".reader-visual").decompose()
    article.select_one(".meta-badges").insert_after(BeautifulSoup(
        '<div class="meta-badges hand-method">' +
        ''.join(f'<span class="mb"><span class="mb-k">{key}</span><b>{escape(value)}</b></span>'
                for key, value in (("主方法", p["method"]), ("时间", p["time"]), ("空间", p["space"]))) +
        '</div>', "html.parser"))
    soup.select_one('script[src*="/solution-progress.js"]').decompose()
    for field, name in (("Summary", "chapterStatus"), ("Due", "chapterDue")):
        node = soup.find(id="solutionProgress" + field)
        node.string.wrap(soup.new_tag("span", id=name))
    soup.find(id="chapterDue")["data-url"] = f"/api/daily?module={MODULE}"
    soup.find(id="solutionProgressHistoryButton").string = "查看练习记录"

    # The native self-test scans direct h2 children of article and language panels.
    heading = article.find(id="question-title")
    question = soup.new_tag("section", id="question")
    solution = soup.new_tag("section", id="answer")
    for node in list(heading.next_siblings):
        if node.name == "h2" or solution.contents:
            solution.append(node.extract())
        else:
            question.append(node.extract())
    article.append(question)
    question.append(BeautifulSoup(_practice(p), "html.parser"))
    article.append(solution)
    # Keep each explanation and language panel independent. Otherwise the
    # self-test mask for complexity swallows the code panels that follow it.
    for head in solution.find_all("h2", recursive=False):
        lang = {"Java 实现": "java", "Python 实现": "python"}.get(head.get_text(strip=True))
        panel = soup.new_tag("section", attrs={"class": "legacy-solution-panel"})
        if lang:
            panel["class"] = "language-panel"
            panel["data-lang"] = lang
        link = soup.find("a", href="#" + head["id"])
        if link and lang:
            link.parent["data-lang-scope"] = "true"
            link.parent["data-lang"] = lang
        head.insert_before(panel)
        for node in [head, *head.next_siblings]:
            if node is not head and node.name == "h2":
                break
            panel.append(node.extract())
    for block in article.select(".codehilite[data-lang] code"):
        block["class"] = ["language-" + block.find_parent(class_="codehilite")["data-lang"]]

    nav = soup.new_tag("nav", attrs={"class": "problem-nav chapter-nav", "aria-label": "章节导航"})
    back = soup.new_tag("a", href="index.html", attrs={"class": "problem-nav-btn"})
    back.string = "返回题目面板"
    nav.append(back)
    for j, name, label in ((index - 1, "prev", "上一题"), (index + 1, "next", "下一题")):
        anchor = soup.new_tag("a", id=name, attrs={"class": "problem-nav-btn"})
        if 0 <= j < len(items):
            q = items[j]
            anchor["href"] = q["filename"]
            anchor.string = f'{label} · {q["number"]}. {q["title"]}'
        else:
            anchor["hidden"] = ""
        nav.append(anchor)
    article.append(nav)
    for slot, title in (("Account", "账号与协作"), ("Utilities", "页面工具")):
        soup.main.append(soup.new_tag("div", id="workspace" + slot, attrs={
            "class": "workspace-" + slot.lower(), "role": "group", "aria-label": title,
        }))
    soup.head.append(soup.new_tag("link", rel="stylesheet", href="../../assets/handwriting-reader.css?v=1"))
    scripts = "".join(f'<script defer src="../../assets/{src}"></script>\n'
                      for src in ("guest-auth.js?v=3", "handwriting.js?v=2", "handwriting-reader.js?v=20270101-hints"))
    return str(soup).replace("</body>", catalog_script(items) + "\n" + scripts + "</body>", 1)
