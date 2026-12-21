"""Offline browser checks for representative authored scenes and Python snapshots."""
import json
import re
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.build import hot200_execution_traces as traces

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "books/hot100/05-可视化/assets/demo-kit.js"
CHECK = (ROOT / "scripts/check/check_hot200_animation_browser.js").read_text("utf8")


class ExecutionSampling(unittest.TestCase):
    def test_long_trace_only_copies_selected_positions(self):
        scope = {}
        code = "def compute():\n    x = 0\n    for _ in range(1200):\n        x += 1\n    return x"
        exec(compile(code, "<sample>", "exec"), scope)
        sample = {"name": "计数", "input": ""}
        full = traces.capture("<sample>", sample, scope["compute"])
        with patch.object(traces, "snapshot", wraps=traces.snapshot) as snapshot:
            sampled = traces.capture("<sample>", sample, scope["compute"], replayable=True)
            self.assertLessEqual(snapshot.call_count, 41)
        self.assertEqual(len(sampled["steps"]), 20)
        self.assertEqual(sampled, full)


@unittest.skipUnless(sync_playwright, "requires Playwright")
class AlgorithmFocus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        options = {} if Path(pw.chromium.executable_path).exists() else {"channel": "chrome"}
        cls.browser = pw.chromium.launch(**options)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 375, "height": 800},
                                          color_scheme="dark", reduced_motion="reduce")
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))

    def load(self, number, extra=False):
        folder = ROOT / "books" / ("hot200-extra" if extra else "hot100")
        self.page.goto("about:blank")
        self.page.set_content('<div id="app"></div>')
        self.graph = None
        if extra:
            frames = json.loads((folder / f"traces/{number}.json").read_text("utf8"))
            demo = (ROOT / f"library/hot200-extra/demos/{number}.html").read_text("utf8")
            payload = re.search(r'id="problemExample">(.+?)</script>', demo).group(1)
            self.graph = json.loads(payload)
            self.assertEqual(self.graph["frames"], frames)
            self.page.evaluate("""data => {
                const s = document.createElement("script");
                s.id = "problemExample";
                s.type = "application/json";
                s.textContent = JSON.stringify(data);
                document.body.appendChild(s);
            }""", self.graph)
        for script in (KIT, folder / f"executions/{number}.js", ROOT / "assets/hot200-example.js"):
            self.page.add_script_tag(path=script)
        self.assertFalse(self.errors)

    def check_sequence(self, graph=False):
        data = self.page.evaluate("Hot200Execution")
        source = dict(data["lines"])
        if graph:
            for frame in self.graph["frames"]:
                for line in frame["code"]:
                    n, code = line.split(maxsplit=1)
                    source[n] = code
        elif self.graph:
            self.page.locator(".dk-select").select_option(index=1)
        lines = [source.get(str(n), "") for n in range(1, max(map(int, source)) + 1)]
        result = self.page.evaluate(CHECK, {"graph": self.graph if graph else None,
                                    "source": lines, "statements": data.get("statements", {}),
                                    "sample": data["cases"][0]})
        self.assertFalse(self.errors)
        self.assertEqual([], result["issues"])
        if not graph:
            self.assertEqual(data["cases"][0]["output"], result["actual"])

    def test_scenes(self):
        for number, selector in [(252, ".af-track"), (280, "[data-pin]"), (348, ".af-matrix"),
                                 (711, ".af-matrix"), (755, ".af-height"), (269, ".af-link"),
                                 (186, ".af-fold"), (772, ".af-stack"), (259, ".af-flow"),
                                 (353, ".af-row"), (244, ".af-row"), (708, ".af-flow"),
                                 (253, ".af-room"), (256, ".af-source"), (727, ".af-source"),
                                 (716, ".af-stack"), (1176, ".af-source"), (774, ".af-stations")]:
            with self.subTest(number=number):
                self.load(number, extra=True)
                self.assertGreater(self.page.locator(".dk-stage " + selector).count(), 0)
                self.check_sequence(graph=True)

    def test_python(self):
        for number, extra in [(1, False), (48, False), (206, False), (200, False),
                              (186, True), (772, True)]:
            with self.subTest(number=number):
                self.load(number, extra)
                self.check_sequence()

    def test_matrix_access_and_changes(self):
        self.load(48)
        found = self.page.evaluate("""() => {
            const next = [...document.querySelectorAll('.dk-btn')].find(n=>n.textContent.includes('下一步'));
            let access = false, diff = false;
            for (const _ of Hot200Execution.cases[0].steps) {
                next.click();
                const grid = document.querySelector('.dk-trace-grid');
                access ||= !!grid?.querySelector('td[data-pin="row,col"]');
                diff ||= !!grid?.querySelector('td[data-before]');
            }
            return {access,diff};
        }""")
        self.assertEqual({"access": True, "diff": True}, found)
        self.assertFalse(self.errors)

    def test_hot100_controls_and_values(self):
        self.page.set_viewport_size({"width": 760, "height": 850})
        self.page.emulate_media(color_scheme="light", reduced_motion="no-preference")
        self.load(42)
        stage = self.page.locator(".dk-stage")
        sample = self.page.evaluate("Hot200Execution.cases[0]")
        self.assertEqual(sample["input"], stage.locator("pre").inner_text())
        self.page.locator(".dk-btn", has_text="下一步").click()
        self.assertGreater(stage.locator(".dk-trace-vars dt").count(), 0)
        self.assertGreater(stage.locator(".af-bars li").count(), 0)
        self.page.locator(".dk-btn", has_text="上一步").press("Enter")
        self.assertEqual(sample["input"], stage.locator("pre").inner_text())
        self.page.locator(".dk-btn", has_text="末尾").click()
        self.assertEqual(sample["output"], json.loads(stage.locator("pre").inner_text()))
        self.assertFalse(self.errors)


if __name__ == "__main__":
    unittest.main()
