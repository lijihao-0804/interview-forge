"""Regression tests for the foundation books and their opening experiments."""
import json
import re
import unittest
from pathlib import Path

from scripts.build import build_library as library
from scripts.build import transformer_labs as labs

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


CHAPTERS = {
    "operating-system": 10, "ai-math-review": 10, "mysql": 12,
    "java-concurrency": 18, "jvm": 13, "ai-infra": 26,
    "distributed-basics": 11, "message-queue": 12,
}


class FoundationBooks(unittest.TestCase):
    def test_case_studies_form_one_reading_path(self):
        order = sorted(labs.CASE_STUDIES, key=labs.CASE_STUDIES.get)
        self.assertEqual(set(order), set(CHAPTERS))
        for i, book in enumerate(order):
            with self.subTest(book=book):
                position, chapter, name = labs.CASE_STUDIES[book]
                self.assertEqual(position, i + 1)
                folder = library.OUTPUT_ROOT / book
                page = (folder / f"chapter-{chapter:02}.html").read_text("utf-8")
                self.assertEqual(page.count('id="case-417"'), 1)
                self.assertIn(name, page)
                self.assertNotIn(".md#case-417", page)
                for neighbor in (order[i - 1], order[(i + 1) % len(order)]):
                    _, target, _ = labs.CASE_STUDIES[neighbor]
                    self.assertIn(f'../{neighbor}/chapter-{target:02}.html#case-417', page)

    def test_shelf_search_and_reading_history(self):
        root = library.OUTPUT_ROOT
        manifest = json.loads((root / "manifest.json").read_text("utf-8"))
        shelf = (root / "index.html").read_text("utf-8")
        search = json.loads((root / "search-index.json").read_text("utf-8"))
        self.assertEqual(CHAPTERS.keys(), labs.FOUNDATIONS.keys())
        for book, count in CHAPTERS.items():
            with self.subTest(book=book):
                module, = (m for m in manifest["modules"] if m["id"] == book)
                self.assertIn(f'href="{book}/index.html"', shelf)
                self.assertEqual(len(module["chapters"]), count)
                matches = [e for e in search if e["module_id"] == book]
                self.assertEqual(len(matches), count)
                entries = {e["id"]: e for e in matches}
                for i, chapter in enumerate(module["chapters"], 1):
                    key = f"{book}:{i:02}"
                    url = f"{book}/chapter-{i:02}.html"
                    self.assertEqual(chapter["id"], key)
                    self.assertEqual(chapter["url"], url)
                    self.assertEqual(manifest["routes"]["/library/" + url],
                                     {"module_id": book, "content_id": key})
                    self.assertEqual(entries[key]["url"], url)
                    self.assertEqual(entries[key]["title"], chapter["title"])
                    self.assertNotIn("<!--lab:", entries[key]["text"])
                    self.assertNotIn("<!--lab:", chapter["intro"])

    def test_diagrams_and_legacy_embeds(self):
        definitions = {m["id"]: m for m in library.LIBRARY_MODULES}
        embeds = {("mysql", 7): "ReadView版本链可视化", ("java-concurrency", 6): "锁升级可视化"}
        for book in CHAPTERS:
            module = definitions[book]
            raw = (library.NOTES_ROOT / module["source"]).read_text("utf-8-sig")
            chapters = library.split_chapters(raw, module["title"])[1]
            for i, chapter in enumerate(chapters, 1):
                with self.subTest(book=book, chapter=i):
                    page = library.OUTPUT_ROOT / book / f"chapter-{i:02}.html"
                    html = page.read_text("utf-8")
                    diagrams = len(re.findall(r"^```mermaid\s*$", chapter["body"], re.M))
                    self.assertEqual(html.count('class="mermaid-diagram"'), diagrams)
                    for section in re.findall(r"^### (\d+)\.\d+\s", chapter["body"], re.M):
                        self.assertEqual(int(section), i)
                    if diagrams:
                        script = labs.asset_tag("foundation-diagrams.js")
                        self.assertIn(script, html)
                        self.assertLess(html.index(script), html.index("library-mermaid.js"))
                    if (book, i) in embeds:
                        self.assertIn(embeds[book, i], html)
                        self.assertIn("<iframe", html)


@unittest.skipUnless(sync_playwright, "requires Playwright")
class OpeningExperiments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        options = {} if Path(pw.chromium.executable_path).exists() else {"channel": "chrome"}
        cls.browser = pw.chromium.launch(**options)
        cls.addClassCleanup(cls.browser.close)

    def test_narrow_reader_keeps_the_same_edges(self):
        long_chain = "flowchart LR\n  %% narrow: TD\n  A --> B --> C --> D --> E"
        short_flow = "flowchart LR\n  A --> B"
        sequence = "sequenceDiagram\n  A->>B: 下单"
        markup = "".join(library.mermaid_figure(s) for s in (long_chain, short_flow, sequence))
        for width in (390, 1200):
            page = self.browser.new_page(viewport={"width": width, "height": 800})
            self.addCleanup(page.close)
            page.set_content(f'<article class="reader-body">{markup}</article>')
            page.add_script_tag(path=labs.ASSETS / "foundation-diagrams.js")
            chain, flow, messages = page.locator(".mermaid").all_text_contents()
            self.assertEqual(chain, long_chain.replace("LR", "TD") if width == 390 else long_chain)
            self.assertEqual(flow, short_flow)
            self.assertTrue(messages.endswith(sequence))
            self.assertEqual(messages.startswith("%%{init:"), width == 390)

    def test_changing_glossary_density_preserves_the_live_exercise(self):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.set_default_timeout(3000)
        snippet, _ = labs.chapter("<!--lab:math-case-->", "ai-math-review")
        page.set_content(f'<article class="reader-body"><p>审核成本和审核成本</p>{snippet}</article>')
        for script in [labs.ASSETS / "reader.js", labs.ASSETS / "case-study.js",
                       library.OUTPUT_ROOT / "assets/term-tooltip.js"]:
            page.add_script_tag(path=script)
        page.evaluate("""GlossaryEngine.init({glossary:{entries:[],index:{"审核成本":{term:"审核成本"}}}})""")
        slider = page.locator(".tl-body input").first
        self.assertEqual(page.locator(".glossary-term").count(), 1)
        slider.fill("7")
        page.locator(".gc-btn").click()
        page.locator('.gc-opt[data-d="all"]').click()
        self.assertEqual(page.locator(".glossary-term").count(), 2)
        self.assertEqual(slider.input_value(), "7")
        slider.fill("50")
        self.assertIn("183 元", page.locator(".cs-stage").inner_text())
        page.locator(".tl-reset").click()
        self.assertIn("126 元", page.locator(".cs-stage").inner_text())

    def test_incident_exercises_against_worked_examples(self):
        page = self.browser.new_page(viewport={"width": 320, "height": 880}, color_scheme="dark")
        self.addCleanup(page.close)
        page.set_default_timeout(2500)
        examples = {
            # Default, change one decision, expected consequence.
            "os": ("104 ms", "input", 3, "44 ms"),
            "jc": ("1 次", "button", "检查取消信号", "0 次"),
            "vm": ("5 ms", "input", 0, "6 ms"),
            "my": ("缺口", "button", "提交剩余操作", "唯一键没有撤销"),
            "dist": ("发生改变", "button", "Q8 · 129 元", "返回原订单"),
            "mq": ("多建", "button", "包裹任务", "各建单一次"),
            "math": ("126 元", "input", 7, "39 元"),
            "infra": ("1 笔", "input", 10, "5 笔"),
        }
        for book in labs.CASE_STUDIES:
            prefix = labs.COURSES[book][0]
            initial, action, value, expected = examples[prefix]
            with self.subTest(book=book):
                snippet, _ = labs.chapter(f"<!--lab:{prefix}-case-->", book)
                page.set_content('<meta charset="utf-8">' + snippet)
                for name in ("reader", "case-study"):
                    page.add_style_tag(path=labs.ASSETS / f"{name}.css")
                    page.add_script_tag(path=labs.ASSETS / f"{name}.js")
                body = page.locator(".tl-body")
                if prefix == "my":
                    body.locator("input").press("End")
                before = body.inner_text()
                self.assertIn(initial, before)
                if action == "button":
                    body.get_by_role("button", name=value, exact=True).click()
                else:
                    slider = body.locator("input").nth(1 if prefix == "infra" else 0)
                    slider.fill(str(value))
                self.assertIn(expected, body.inner_text())
                self.assertNotEqual(before, body.inner_text())
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                page.locator(".tl-reset").click()
                if prefix == "my":
                    body.locator("input").press("End")
                self.assertEqual(before, body.inner_text())

    def test_adjustable_examples(self):
        extrema = {
            "os": ("第 5 ms", "第 9 ms"), "math": ("1.000", "-1.000"),
            "my": ("都能读到 7", "都读到 10"), "jc": ("初始值为 0", "丢失了一次更新"),
            "vm": ("全部三个对象", "三个对象都不可达"), "infra": ("2 TFLOP/s", "60 TFLOP/s"),
            "dist": ("再失联 3 个", "只有 1 个成员"), "mq": ("再积压 50 条", "12 秒"),
        }
        page = self.browser.new_page(viewport={"width": 320, "height": 860}, color_scheme="dark")
        self.addCleanup(page.close)
        page.set_default_timeout(2500)
        for prefix, (low, high) in extrema.items():
            with self.subTest(prefix=prefix):
                page.set_content('<meta charset="utf-8"><body style="margin:0"><section class="tl-directory">'
                                 f'<div class="tl-intro" data-foundation="{prefix}" hidden '
                                 'data-lesson="chapter.html"></div></section></body>')
                for file in (library.OUTPUT_ROOT / "assets/library.css", labs.ASSETS / "reader.css",
                             labs.ASSETS / "foundations.css"):
                    page.add_style_tag(path=file)
                page.add_script_tag(path=labs.ASSETS / "foundations.js")
                status, slider = page.locator(".fd-panel [role=status]"), page.locator("#fd-input")
                slider.press("Home")
                self.assertIn(low, status.inner_text())
                self.assertTrue(page.locator(".fd-controls button").first.is_disabled())
                slider.press("End")
                self.assertIn(high, status.inner_text())
                self.assertTrue(page.locator(".fd-controls button").last.is_disabled())
                if prefix == "mq":
                    slider.press("Home")
                    for _ in range(3):
                        slider.press("ArrowRight")
                    self.assertIn("120 秒", status.inner_text())
                self.assertEqual(page.locator(".tl-intro a").get_attribute("href"), "chapter.html")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
