"""Synthetic input only. Browser requests never leave Playwright."""
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from bs4 import BeautifulSoup

from scripts.build import build_interview_qa_study as qa


SOURCE = """## 甲章

### P2 延伸（99 题）

本组题号：[AD01](#custom) · [AD02](#ad02)

<a id="custom"></a>

#### AD01｜甲

正文甲

#### AD02｜P1｜乙

正文乙

## 乙章

#### ML01｜丙

正文丙

## 丙章

#### BE01｜丁

正文丁
"""

PLAN = {
    "AD01": {"track": "dev", "type": "简答", "priority": "P0", "order": 9},
    "AD02": {"track": "algo", "type": "推导", "priority": "P0", "order": 1},
    "ML01": {"track": "algo", "type": "简答", "priority": "P2", "order": 0},
    "BE01": {"track": "both", "type": "简答", "priority": "P0", "order": 10},
}


@pytest.fixture
def generate(tmp_path, monkeypatch):
    monkeypatch.setattr(qa, "load_title_map", lambda: {})
    source = tmp_path / "input.md"
    source.write_text(SOURCE, encoding="utf8")
    output = tmp_path / "site"

    def run(plan=None):
        path = None
        if plan is not None:
            path = tmp_path / "plan.json"
            path.write_text(json.dumps(plan), encoding="utf-8-sig")
        qa.build(source, output, path)
        return output, json.loads((output / "qa-index.json").read_text("utf8"))

    return run


def parse(path):
    return BeautifulSoup(path.read_text("utf8"), "html.parser")


def test_plan_index_cards_and_directory(generate):
    output, index = generate(PLAN)
    assert list(index) == ["AD02", "AD01", "BE01", "ML01"]
    assert index["AD01"] == dict(f="chapter-01.html", a="custom", t="甲", s="正文甲",
                                 p="P0", c="甲章", track="dev", type="简答", order=9)
    assert {p.name for p in output.iterdir()} == {
        "index.html", "mock.html", "qa-index.json",
        "chapter-01.html", "chapter-02.html", "chapter-03.html",
    }
    home = parse(output / "index.html")
    assert [s.text for s in home.select(".stat strong")] == ["3", "4"]
    assert home.select_one(".tier-p0").text == "P0 2"
    chapter = parse(output / "chapter-01.html")
    for selector in (".qa-card", ".toc li"):
        assert [c["data-qid"] for c in chapter.select(selector)] == ["AD02", "AD01"]
    assert chapter.select_one("#custom")["data-track"] == "dev"
    assert "99 题" not in chapter.text
    assert "本组题号" not in chapter.text
    for page in output.glob("*.html"):
        rows = json.loads(parse(page).select_one("#studyData").string)
        assert [q["id"] for q in rows] == list(index)
        assert all("s" not in q for q in rows)


@pytest.mark.parametrize("plan", [None, {"AD01": dict(track=" ", type="", priority=None, order=" ")}])
def test_defaults(generate, plan):
    _, index = generate(plan)
    assert [index[q]["p"] for q in ("AD01", "AD02", "ML01")] == ["P2", "P1", "P1"]
    assert index["AD01"]["order"] == 1 and index["BE01"]["order"] == 4
    assert index["AD01"]["track"] == "both"
    assert index["AD01"]["type"] == "综合题"


@pytest.mark.parametrize("plan", [[], {"AD01": True}, {"AD01": {"order": False}},
                                  {"AD01": {"priority": "P9"}}, {"AD01": {"track": "other"}}])
def test_invalid_plan(generate, plan):
    with pytest.raises(ValueError):
        generate(plan)


def test_type_escaped(generate):
    kind = '</script><script>alert("test")</script>'
    output, _ = generate({"AD01": {"type": kind}})
    page = parse(output / "chapter-01.html")
    assert page.select_one("#custom")["data-type"] == kind
    assert kind not in str(page)
    assert json.loads(page.select_one("#studyData").string)[-1]["type"] == kind


def test_priority_precedes_role_order_and_first_set_uses_matching_cards(generate):
    plan = {k: dict(v) for k, v in PLAN.items()}
    plan["BE01"].update(devOrder=1, algoOrder=2)
    plan["AD01"].update(devOrder=2)
    plan["AD02"].update(algoOrder=1)
    plan["ML01"].update(algoOrder=0)
    output, index = generate(plan)
    assert index["BE01"]["devOrder"] == 1
    assert index["BE01"]["algoOrder"] == 2
    page = parse(output / "index.html")
    assert page.select_one("#studyFirst")
    rows = json.loads(page.select_one("#studyData").string)
    assert next(q for q in rows if q["id"] == "BE01")["devOrder"] == 1


def test_mobile_study_flow(generate):
    pw = pytest.importorskip("playwright.sync_api")
    output, _ = generate(PLAN)
    errors, actions = [], []

    def respond(route):
        path = urlsplit(route.request.url).path
        if path.startswith("/api/"):
            if route.request.method == "POST":
                actions.append(route.request.post_data_json["target_id"])
            return route.fulfill(json={"favorited": True})
        if path == "/library/assets/library.css":
            return route.fulfill(path=qa.ROOT / path[1:])
        file = output / Path(path).name
        if file.is_file():
            return route.fulfill(path=file)
        route.abort()

    with pw.sync_playwright() as playwright:
        chromium = playwright.chromium
        options = {}
        if not Path(chromium.executable_path).exists():
            if not Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists():
                pytest.skip("Chromium or Chrome required")
            options["channel"] = "chrome"
        browser = chromium.launch(**options)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.route("**/*", respond)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(4000)

        def check_width():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.goto("https://study.test/library/interview-qa-study/index.html")
        check_width()
        # BE01 in chapter 03 comes before ML01 in the study plan. The
        # directory must retain book order across filters and their removal.
        def visible_chapters():
            return page.locator(".chapter-card:visible .chapter-num").all_text_contents()

        assert visible_chapters() == ["01", "02", "03"]
        assert "AD02" in page.locator(".study-status a").inner_text()
        page.select_option("#studyTrack", "dev")
        assert visible_chapters() == ["01", "03"]
        page.select_option("#studyTrack", "algo")
        assert visible_chapters() == ["01", "02", "03"]
        page.select_option("#studyTrack", "")
        assert visible_chapters() == ["01", "02", "03"]
        page.check("#studyFirst")
        page.select_option("#studyTrack", "dev")
        page.click('[data-pri="P0"]')
        page.select_option("#studyType", "简答")
        assert page.locator(".stat strong").all_text_contents() == ["2", "2"]
        page.click(".study-status a")
        page.wait_for_url("**/chapter-01.html*#custom")
        assert page.is_checked("#studyFirst")
        check_width()
        assert page.locator(".qa-card:not([hidden])").count() == 1
        assert page.locator(".toc li:not([hidden])").count() == 1
        assert page.locator("#studyJump option").count() == 2
        assert "chapter-03" in page.get_attribute(".nav-next", "href")
        page.click("#custom .qa-fav")
        page.click('#custom [data-mark="mastered"]')
        page.wait_for_selector("#custom .qa-mark.active")
        assert actions == ["interview-qa-study:AD01"] * 2
        page.click("#custom .study-next")
        page.wait_for_url("**/chapter-03.html*")
        page.click('.nav-toc[href^="mock"]')
        page.wait_for_selector("#mkModules button")
        check_width()
        assert page.inner_text("#mkPool") == "可选 2 题"
        page.click("#mkModules button")
        assert page.inner_text("#mkPool") == "可选 1 题"
        page.click("#mkModules button")
        page.click("#mkStart")
        assert page.inner_text(".qid") == "AD01"
        page.click("#mkDone")
        assert page.inner_text(".qid") == "BE01"
        page.click("#mkDone")
        page.click("#mkAgain")
        page.select_option("#studyTrack", "algo")
        assert page.inner_text("#mkPool") == "可选 1 题"
        page.select_option("#studyType", "推导")
        page.select_option("#studyTrack", "dev")
        assert page.is_disabled("#mkStart")
        assert not errors
        browser.close()


def test_qa_preserves_real_lists_and_separates_the_following_paragraph(tmp_path):
    source = tmp_path / "sample.md"
    source.write_text("""## 第一章

<a id="chapter-guide"></a>

<a id="q01"></a>

### P0 · 必学主干

<a id="q02"></a>

#### Q01｜怎样安排审核？

有两步
1. 读取要求
   - 读规则
   - 查权限
2. 核对结果
**追问：没有凭证怎么办？** 先暂停。

有三个选择
- 甲
- 乙
- 丙
最后复核。

关联：`Q02`。

## 第二章

<a id="q01"></a>

#### Q02｜如何整理资料？

归档分三步。① 分类；② 编号；③ 入库。
**注意事项** 保留原件。

**延伸阅读：** [资料](https://example.org/guide)
""", encoding="utf8")
    site = tmp_path / "site"
    qa.build(source, site)
    first = parse(site / "chapter-01.html")
    second = parse(site / "chapter-02.html")
    assert first.select_one("#q01")["data-qid"] == "Q01"
    assert len(first.select("#q01")) == 1
    assert first.select_one("#chapter-guide") is not None
    assert second.select_one("#q02")["data-qid"] == "Q02"
    assert first.select_one(".qa-related a")["href"] == "chapter-02.html#q02"
    assert len(first.select(".qa-answer > ol > li")) == 2
    assert len(first.select(".qa-answer > ol > li > ul > li")) == 2
    assert [n.text for n in first.select(".qa-answer > ul > li")] == ["甲", "乙", "丙"]
    assert first.select_one("ol + p > strong.qa-followup").text == "追问：没有凭证怎么办？"
    assert first.select_one(".qa-answer > ul + p").text == "最后复核。"
    assert [n.text for n in second.select(".qa-answer > ol > li")] == ["分类", "编号", "入库。"]
    assert second.select_one(".qa-answer > ol + p").text == "注意事项 保留原件。"
    assert second.select_one(".qa-references a")["href"] == "https://example.org/guide"
    index = json.loads((site / "qa-index.json").read_text("utf8"))
    assert "读取要求\n读规则\n查权限\n核对结果" in index["Q01"]["s"]
    assert "甲\n乙\n丙\n最后复核。" in index["Q01"]["s"]


def test_qa_formatting_does_not_modify_examples():
    raw = """开头 `① 例一；② 例二`

```python
# 标题
1. 示例
- literal
print("① 甲；② 乙")
```

$$
- x + y
$$

| 方法 | 解释 |
| --- | --- |
| 示例 | ① 甲；② 乙 |
"""
    assert qa.prepare_answer_markdown(raw) == raw.rstrip()
