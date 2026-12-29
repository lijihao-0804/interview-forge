"""Run with FORGE_CODE_FOCUS_BROWSER_ACCEPTANCE=1 and Playwright with Chrome installed."""
import json
import os
import unittest
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
EDITOR = "http://localhost/pages/tools/code-focus.html"
PUBLIC = "/api/code-focus/publication"
PUBLISH = "/api/admin/code-focus/publish"


@unittest.skipUnless(os.getenv("FORGE_CODE_FOCUS_BROWSER_ACCEPTANCE") == "1", "optional Chrome acceptance")
class CodeFocusEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch(channel="chrome")
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context(service_workers="block")
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.page.clock.install(time="2026-01-01T09:00:00Z")
        self.page.clock.pause_at("2026-01-01T09:01:00Z")
        self.published = dict(version=0, code="", language="auto", answers="")
        self.writes = []
        self.hold_next = False
        self.held = None
        self.fail_get = False
        self.hold_get = False
        self.held_get = None
        self.get_missing = False
        self.reject_write = None
        self.context.route("**/*", self.serve)
        self.page.add_init_script("""sessionStorage.setItem('hot100.codeFocus.answers.standalone', 'SECRET');""")
        self.code = self.page.locator("#source-code")
        self.answers = self.page.locator("#answer-input")
        self.publish = self.page.get_by_role("button", name="发布", exact=True)
        self.status = self.page.locator("#save-status")

    def serve(self, route):
        path = urlsplit(route.request.url).path
        if route.request.method == "PUT":
            data = route.request.post_data_json
            self.writes.append(data)
            if path != PUBLISH:
                route.fulfill(status=404)
            elif self.reject_write:
                route.fulfill(status=self.reject_write)
            elif data["version"] != self.published["version"]:
                route.fulfill(status=409)
            else:
                self.published = {**data, "version": data["version"] + 1}
                if self.hold_next:
                    self.hold_next = False
                    self.held = route
                else:
                    route.fulfill(json=self.published)
        elif path == PUBLIC:
            if self.fail_get:
                route.abort()
            elif self.hold_get:
                self.hold_get = False
                self.held_get = route
            elif self.get_missing:
                route.fulfill(status=404, body="")
            else:
                route.fulfill(json=self.published)
        else:
            asset = (ROOT / path.lstrip("/")).resolve()
            if ROOT in asset.parents and asset.is_file():
                route.fulfill(path=asset)
            else:
                route.abort()

    def start(self):
        self.page.goto(EDITOR)
        self.page.get_by_text("尚未发布内容", exact=True).wait_for()
        self.assertTrue(self.publish.is_disabled())
        self.assertEqual(self.answers.input_value(), "")
        self.assertEqual(self.page.locator(".answer-box-input").count(), 1)
        self.assertEqual(self.writes, [])

    def answer_box(self, index=0):
        return self.page.locator(".answer-box-input").nth(index)

    def test_only_publish_click_sends_snapshot_and_later_edits_stay_private(self):
        self.start()
        self.hold_next = True
        self.page.locator("#language").select_option("python")
        self.code.fill("print(7)")
        self.page.clock.run_for(12000)
        self.assertEqual(self.writes, [])
        with self.page.expect_request(lambda req: req.method == "PUT") as first_request:
            self.publish.click()
        self.assertEqual(first_request.value.post_data_json, dict(version=0, code="print(7)", language="python", answers=""))
        self.assertTrue(self.publish.is_disabled())
        self.answer_box().fill("A")
        self.page.locator("#answer-add").click()
        self.answer_box(1).fill("BC")
        self.code.fill("print(8)")
        self.held.fulfill(json=self.published)
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.page.clock.run_for(9000)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.published["answers"], "")
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertTrue(self.publish.is_disabled())
        self.assertEqual(self.writes[-1], dict(version=1, code="print(8)", language="python", answers="A\nBC"))
        self.assertEqual(self.page.locator(".answer-box-input").evaluate_all("items => items.map(item => item.value)"), ["A", "BC"])

    def test_conflict_can_compare_rebase_or_discard_without_publishing(self):
        self.start()
        self.published.update(version=1, code="another admin", answers="D")
        self.code.fill("local draft")
        self.publish.click()
        self.page.locator("#conflict").wait_for()
        self.assertTrue(self.publish.is_disabled())
        self.page.locator("#remote-version").click()
        self.assertEqual(self.page.locator("#remote-code").inner_text(), "another admin")
        self.assertEqual(self.page.locator("#remote-answers").inner_text(), "D")
        self.assertEqual(self.code.input_value(), "local draft")
        self.code.fill("merged")
        self.answer_box().fill("D")
        self.page.locator("#use-local").click()
        self.assertEqual(len(self.writes), 1)
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertEqual(self.writes[-1], dict(version=1, code="merged", language="auto", answers="D"))
        self.published.update(version=3, code="newest")
        self.code.fill("discard")
        self.publish.click()
        self.page.locator("#use-remote").click()
        self.assertEqual(self.code.input_value(), "newest")
        self.assertTrue(self.publish.is_disabled())
        self.assertEqual(len(self.writes), 3)

    def test_lost_publish_response_preserves_a_later_revert(self):
        self.start()
        self.hold_next = True
        self.code.fill("clicked snapshot")
        self.publish.click()
        self.code.fill("")
        # The server committed the snapshot, but its acknowledgement never reached the editor.
        self.fail_get = True
        self.held.abort()
        retry = self.page.locator("#retry")
        retry.wait_for()
        self.assertTrue(self.publish.is_disabled())
        self.fail_get = False
        retry.click()
        self.page.locator("#conflict").wait_for()
        self.assertEqual(self.code.input_value(), "")
        self.assertEqual(self.published["code"], "clicked snapshot")
        self.page.locator("#use-local").click()
        self.assertEqual(len(self.writes), 1)
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertEqual(self.published["code"], "")

    def test_stale_draft_keeps_original_base_across_reloads(self):
        self.start()
        self.code.fill("private draft")
        self.answer_box().fill("ABC")
        self.page.locator("#language").select_option("go")
        self.page.reload()
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.assertFalse(self.publish.is_disabled())
        self.assertEqual(self.code.input_value(), "private draft")
        self.assertEqual(self.answers.input_value(), "ABC")
        self.assertEqual(self.page.locator("#language").input_value(), "go")
        self.published.update(version=2, code="a new public version")
        for _ in range(2):
            self.page.reload()
            self.page.locator("#conflict").wait_for()
            self.assertTrue(self.publish.is_disabled())
            self.assertEqual(self.code.input_value(), "private draft")
        self.page.locator("#use-remote").click()
        self.page.reload()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertEqual(self.code.input_value(), "a new public version")
        self.assertEqual(self.writes, [])

    def test_untouched_crlf_fields_are_preserved(self):
        self.published.update(version=1, code="a\r\nb", answers="A\r\nD")
        self.page.goto(EDITOR)
        self.page.get_by_text("已发布 · 版本 1", exact=True).wait_for()
        self.page.locator("#language").select_option("c")
        self.page.reload()
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.assertEqual(self.writes, [])
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertEqual(self.writes, [dict(version=1, code="a\r\nb", language="c", answers="A\r\nD")])

    def test_failed_load_and_oversize_publish_recover_with_explicit_click(self):
        self.fail_get = True
        self.page.goto(EDITOR)
        retry = self.page.locator("#retry")
        retry.wait_for()
        self.assertTrue(self.code.is_disabled())
        self.fail_get = False
        retry.click()
        self.page.get_by_text("尚未发布内容", exact=True).wait_for()
        self.reject_write = 413
        self.code.fill("oversize")
        self.publish.click()
        self.page.get_by_text("内容过大", exact=False).wait_for()
        self.code.fill("short")
        self.page.clock.run_for(9000)
        self.assertEqual(len(self.writes), 1)
        self.reject_write = None
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 1", exact=True).wait_for()
        self.assertEqual(self.published["code"], "short")

    def test_mobile_composition_background_and_close_never_publish(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.start()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.code.fill("print(1)")
        self.code.evaluate("""el => {
            el.dispatchEvent(new CompositionEvent('compositionstart'));
            el.value = 'print("ni")';
            el.dispatchEvent(new InputEvent('input', {isComposing: true}));
            Object.defineProperty(document, 'hidden', {value: true, configurable: true});
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        self.assertTrue(self.publish.is_disabled())
        self.page.clock.run_for(9000)
        self.assertEqual(self.writes, [])
        self.code.evaluate("""el => {
            el.value = 'print("你好")';
            el.dispatchEvent(new CompositionEvent('compositionend'));
        }""")
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.assertFalse(self.publish.is_disabled())
        self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        self.page.clock.run_for(9000)
        stored = json.loads(self.page.evaluate("sessionStorage.getItem('hot100.codeFocus.publisher.draft.v1')"))
        self.assertEqual(stored["code"], 'print("你好")')
        self.page.close(run_before_unload=True)
        self.assertEqual(self.writes, [])

    def test_initial_load_stays_locked_and_restores_local_draft_after_remote_arrives(self):
        self.published.update(version=1, code="remote code", language="python", answers="R")
        draft = dict(version=1, code="local draft", language="go", answers="L\nM")
        self.page.add_init_script(
            "sessionStorage.setItem('hot100.codeFocus.publisher.draft.v1', " + json.dumps(json.dumps(draft)) + ");"
        )
        self.hold_get = True
        self.page.goto(EDITOR)
        self.page.get_by_text("正在读取已发布内容…", exact=True).wait_for()
        self.assertEqual(self.page.locator("#editor").get_attribute("data-state"), "loading")
        self.assertTrue(self.code.is_disabled())
        self.assertTrue(self.page.locator("#language").is_disabled())
        self.assertTrue(self.page.locator("#answer-add").is_disabled())
        self.assertTrue(self.publish.is_disabled())
        self.assertTrue(self.page.locator("#retry").is_hidden())
        self.assertEqual(self.page.locator(".answer-box-input").count(), 0)
        self.assertEqual(
            self.code.get_attribute("placeholder"),
            "正在读取已发布内容…",
        )
        # Programmatic events must not edit, save or publish before the baseline is known.
        self.code.evaluate("""el => {
            el.value = 'tampered';
            el.dispatchEvent(new Event('input', {bubbles: true}));
        }""")
        self.page.locator("#answer-add").evaluate("el => el.click()")
        self.assertEqual(
            json.loads(self.page.evaluate("sessionStorage.getItem('hot100.codeFocus.publisher.draft.v1')")),
            draft,
        )
        self.assertEqual(self.writes, [])
        self.held_get.fulfill(json=self.published)
        self.held_get = None
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.assertEqual(self.page.locator("#editor").get_attribute("data-state"), "ready")
        self.assertFalse(self.code.is_disabled())
        self.assertFalse(self.publish.is_disabled())
        self.assertEqual(self.code.input_value(), "local draft")
        self.assertEqual(self.page.locator("#language").input_value(), "go")
        self.assertEqual(
            self.page.locator(".answer-box-input").evaluate_all("items => items.map(item => item.value)"),
            ["L", "M"],
        )
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 2", exact=True).wait_for()
        self.assertEqual(
            self.writes,
            [dict(version=1, code="local draft", language="go", answers="L\nM")],
        )

    def test_missing_publication_is_an_empty_editable_baseline(self):
        self.get_missing = True
        self.page.goto(EDITOR)
        self.page.get_by_text("尚未发布内容", exact=True).wait_for()
        self.assertEqual(self.page.locator("#editor").get_attribute("data-state"), "ready")
        self.assertFalse(self.code.is_disabled())
        self.assertFalse(self.page.locator("#answer-add").is_disabled())
        self.assertTrue(self.publish.is_disabled())
        self.assertTrue(self.page.locator("#retry").is_hidden())
        self.assertEqual(self.code.get_attribute("placeholder"), "输入或粘贴要公开的代码")
        self.code.fill("first publication")
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 1", exact=True).wait_for()
        self.assertEqual(
            self.writes,
            [dict(version=0, code="first publication", language="auto", answers="")],
        )

    def test_load_error_locks_editor_keeps_draft_and_recovers_on_retry(self):
        self.published.update(version=3, code="remote code", language="python", answers="R")
        draft = dict(version=3, code="local draft", language="go", answers="L")
        self.page.add_init_script(
            "sessionStorage.setItem('hot100.codeFocus.publisher.draft.v1', " + json.dumps(json.dumps(draft)) + ");"
        )
        self.fail_get = True
        self.page.goto(EDITOR)
        self.page.get_by_text("无法读取已发布内容。请检查网络连接后重试。", exact=True).wait_for()
        self.assertEqual(self.page.locator("#editor").get_attribute("data-state"), "error")
        self.assertTrue(self.code.is_disabled())
        self.assertTrue(self.page.locator("#answer-add").is_disabled())
        self.assertTrue(self.publish.is_disabled())
        self.assertTrue(self.page.locator("#retry").is_visible())
        self.assertEqual(self.code.get_attribute("placeholder"), "无法读取已发布内容，请重试后再编辑")
        self.assertEqual(self.page.locator(".answer-box-input").count(), 0)
        self.code.evaluate("el => { el.value = 'tampered'; el.dispatchEvent(new Event('input', {bubbles: true})); }")
        self.assertEqual(self.writes, [])
        self.assertEqual(
            json.loads(self.page.evaluate("sessionStorage.getItem('hot100.codeFocus.publisher.draft.v1')")),
            draft,
        )
        self.fail_get = False
        self.page.locator("#retry").click()
        self.page.get_by_text("有未发布的修改", exact=True).wait_for()
        self.assertEqual(self.page.locator("#editor").get_attribute("data-state"), "ready")
        self.assertEqual(self.code.input_value(), "local draft")
        self.assertFalse(self.code.is_disabled())
        self.assertFalse(self.publish.is_disabled())
        self.assertEqual(self.writes, [])

    def test_permission_failure_keeps_editable_draft_until_authorized(self):
        self.start()
        self.code.fill("draft before permission error")
        self.reject_write = 403
        self.publish.click()
        self.page.get_by_text("发布未确认。请在另一标签页登录管理员账号后重试。", exact=True).wait_for()
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.code.input_value(), "draft before permission error")
        stored = json.loads(self.page.evaluate("sessionStorage.getItem('hot100.codeFocus.publisher.draft.v1')"))
        self.assertEqual(stored["code"], "draft before permission error")
        self.assertFalse(self.publish.is_disabled())
        self.reject_write = None
        self.publish.click()
        self.page.get_by_text("已发布 · 版本 1", exact=True).wait_for()
        self.assertEqual(self.published["code"], "draft before permission error")

    def test_loaded_editor_fits_desktop_400_and_320_viewports(self):
        self.published.update(version=1, code="def solve():\n    return 1\n" * 8, language="python", answers="A\nB")
        for width in (1536, 400, 320):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 864})
                self.page.goto(EDITOR)
                self.page.get_by_text("已发布 · 版本 1", exact=True).wait_for()
                self.assertFalse(self.code.is_disabled())
                self.assertEqual(
                    self.page.locator(".answer-box-input").evaluate_all("items => items.map(item => item.value)"),
                    ["A", "B"],
                )
                self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
                self.assertTrue(self.publish.is_disabled())
