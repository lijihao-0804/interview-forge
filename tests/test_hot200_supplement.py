import json
import re
from pathlib import Path
from urllib.parse import unquote

from bs4 import BeautifulSoup

from scripts.build.build_hot200_extra import FENCE, sections

ROOT = Path(__file__).resolve().parents[1]
BIG_O = re.compile(r"O\((?:[^()\n]|\([^()\n]*\))*\)")


def _assert_lesson_matches_manuscript(panel, parts, number):
    """Check what readers see, independently of the site's Markdown extensions."""
    language = {"java": "Java", "python": "Python"}[panel["data-lang"]]
    implementation = FENCE.search(parts[language])
    blocks = panel.select("pre code")
    assert len(blocks) == 1 and implementation is not None, (number, language)
    assert blocks[0].get_text().rstrip("\n") == implementation[2].rstrip("\n"), (number, language)

    # A walkthrough is either shared in 思路 or specific to one language.
    # Compare visible cells: Markdown can silently turn a trailing {set} into attributes.
    expected_rows = []
    visible = panel.get_text()
    fields = ["解题直觉", "核心不变量", "关键步骤", "思路", language, "复杂度", "边界检查", "反例推演", "面试追问"]
    if language == "Python":
        fields.append("Python 提醒")
    for field in fields:
        for line in FENCE.sub("", parts[field]).splitlines():
            line = re.sub(r"\*\*(.+?)\*\*", r"\1", line.strip()).replace("`", "")
            if line.startswith("|"):
                if not re.fullmatch(r"[| :\-]+", line):
                    expected_rows.append([cell.strip() for cell in line.strip("|").split("|")])
            elif line:
                text = re.sub(r"^(?:#### |\d+\. )", "", line)
                assert text in visible, (number, language, field, text)
    rows = [[cell.get_text().strip() for cell in row.select("th, td")] for row in panel.select("table tr")]
    assert rows == expected_rows, (number, language)


def test_published_supplement_catalog_and_search_match_the_lessons():
    from scripts.build.build_hot200_dashboard import render_dashboard
    from scripts.build.build_hot200_extra import load_chapters
    from scripts.build.build_library import PROBLEMS, clean_search_text

    library = ROOT / "library"
    assert (library / "hot200-extra/index.html").read_text(encoding="utf-8") == render_dashboard(ROOT)
    lessons, _, _ = load_chapters(ROOT, (problem["id"] for problem in PROBLEMS))
    index = json.loads((library / "search-index.json").read_bytes())
    actual = {entry["id"]: entry["text"] for entry in index if entry["module_id"] == "hot200-extra"}
    assert actual == {
        lesson["content_id"]: clean_search_text(f'{lesson["category"]} {lesson["difficulty"]}\n{lesson["body"]}')
        for lesson in lessons
    }


def test_supplement_has_independent_question_ids_links_and_bilingual_solutions():
    library = ROOT / "library"
    rows = json.loads((ROOT / "data/hot200-extra.json").read_bytes())
    catalog = json.loads((library / "manifest.json").read_bytes())
    modules = {module["id"]: module for module in catalog["modules"]}
    hot100 = {int(c["id"].split(":")[1]) for c in modules["hot100"]["chapters"]}
    ids = {row["id"] for row in rows}
    assert len(ids) == len(rows) == 100 and ids.isdisjoint(hot100)
    assert [row["position"] for row in rows] == list(range(101, 201))
    chapters = modules["hot200-extra"]["chapters"]
    assert len(chapters) == len(rows)

    for chapter, row in zip(chapters, rows):
        assert chapter["id"] == f"hot200-extra:{row['id']:04d}"
        assert catalog["routes"]["/library/" + chapter["url"]]["content_id"] == chapter["id"]
        page = library / chapter["url"]
        document = BeautifulSoup(page.read_text(encoding="utf8"), "html.parser")
        reader = document.select_one(".site-shell-cols > main.reader-card")
        assert reader["data-content-id"] == chapter["id"]
        assert reader.select_one("#solutionProgress")["data-content-id"] == chapter["id"]
        assert reader.select_one("#selftestToggle")
        assert document.select_one(".sol-rail-left .sol-nav-item.current")["href"] == page.name
        directory = document.select(".sol-rail-right .toc a[href^='#']")
        assert directory and all(document.find(id=unquote(a["href"][1:])) for a in directory)
        panels = reader.select("section.language-panel")
        assert [panel["data-lang"] for panel in panels] == ["java", "python"]
        source = ROOT / f"books/hot200-extra/solutions/{row['id']}.md"
        parts = sections(source.read_text(encoding="utf-8-sig"))
        # The solution outline describes the chosen algorithm. Detailed notes can
        # still contrast it with a slower alternative (e.g. pop(0) in LC 1265).
        claims = set(BIG_O.findall(parts["解题直觉"] + "\n" + parts["关键步骤"]))
        supported = set(BIG_O.findall(parts["复杂度"])) | {"O(1)"}
        assert claims <= supported, (row["id"], claims - supported)
        for panel in panels:
            _assert_lesson_matches_manuscript(panel, parts, row["id"])
            assert panel.select_one("h4")
            assert panel.select_one(".aside-warn") and panel.select_one(".aside-note")
            assert panel.select_one("table tbody tr")
            outline = [h.get_text(strip=True) for h in panel.select("h3")]
            intro = panel.find("h3", string="解题直觉")
            assert intro and intro.find_next_sibling("p").get_text(strip=True)
            steps = panel.find("h3", string="关键步骤").find_next_sibling()
            assert steps.name == "ol" and 3 <= len(steps.find_all("li", recursive=False)) <= 5
            assert outline.index("解题直觉") < outline.index("关键步骤") < outline.index("思路推导")
            if panel["data-lang"] == "python":
                assert outline.count("Python 提醒") == 1
                assert outline.index("思路推导") < outline.index("Python 提醒") < outline.index("Python 实现")
                assert panel.find("h3", string="Python 提醒").find_next_sibling("p").get_text(strip=True)
            else:
                assert "Python 提醒" not in outline
            counterexample = panel.find("h3", string="反例推演")
            assert counterexample and counterexample.find_next_sibling("p").get_text(strip=True)
        iframe = reader.select_one("iframe.reader-visual-frame")
        assert iframe["loading"] == "lazy"
        demo = page.parent / (iframe["src"].split("?")[0])
        payload = json.loads(BeautifulSoup(demo.read_bytes(), "html.parser", from_encoding="utf-8").select_one("#problemExample").string)
        assert payload["no"] == str(row["id"]) and len(payload["frames"]) >= 3
        assert "`" not in payload["example"]
        if row["id"] == 269:
            assert "abzc" in payload["example"] and "abzc" in payload["frames"][-1]["state"]
        trace_file = ROOT / f"books/hot200-extra/traces/{row['id']}.json"
        assert payload["frames"] == json.loads(trace_file.read_bytes())
        assert all(f["cells"] and f["why"] and f["code"] for f in payload["frames"])
        assert reader.find("a", href=f"/books/ai-exam/acm-playground.html?id=hot200-{row['id']}")
        assert not reader.select('a[href*="leetcode.cn/problems/"]')
        for link in reader.select('a[href*="/company-solutions/"]'):
            assert (page.parent / unquote(link["href"])).is_file()
