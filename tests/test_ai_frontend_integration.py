import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from interview_forge.api.routers.static import _WIDGET_SCRIPTS, _inject_html
from scripts.build.asset_version import DELIVERED_ASSET_VERSIONS

ROOT = Path(__file__).resolve().parents[1]


class AiFrontendIntegrationTests(unittest.TestCase):
    def test_hot200_demo_widgets_follow_navigation_destination(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from interview_forge.api.routers.static import router

        app = FastAPI()
        app.include_router(router)
        url = "/library/hot200-extra/demos/269.html?embed=1"
        with TestClient(app) as client:
            frame = client.get(url, headers={"Sec-Fetch-Dest": "iframe"})
            self.assertEqual(frame.status_code, 200)
            self.assertEqual(frame.headers["vary"], "Sec-Fetch-Dest")
            self.assertIn("navigation-policy.js", frame.text)
            widgets = ("auth-widget.js", "feedback-widget.js", "ai-launcher.js", "ai-launcher.css")
            for widget in widgets:
                self.assertNotIn(widget, frame.text)
            for headers in ({}, {"Sec-Fetch-Dest": "document"}):
                document = client.get(url, headers={**headers, "If-None-Match": frame.headers["etag"]})
                self.assertEqual(document.status_code, 200)
                self.assertNotEqual(document.headers["etag"], frame.headers["etag"])
                for widget in widgets:
                    self.assertIn(widget, document.text)

    def test_static_html_injects_launcher_assets(self):
        body = "<!doctype html><html><body><main>学习</main></body></html>".encode()
        rendered = _inject_html("/books/hot100/03-题解/0146-LRU.html", body).decode()
        for script in _WIDGET_SCRIPTS:
            self.assertIn(script, rendered)
        for current_asset in (
            f"/assets/ai-launcher.js?v={DELIVERED_ASSET_VERSIONS['ai-launcher.js']}",
            f"/assets/feedback-widget.js?v={DELIVERED_ASSET_VERSIONS['feedback-widget.js']}",
            f"/assets/auth-widget.js?v={DELIVERED_ASSET_VERSIONS['auth-widget.js']}",
        ):
            self.assertIn(current_asset, _WIDGET_SCRIPTS)
            self.assertIn(current_asset, rendered)

    def test_embedded_assistant_does_not_receive_auth_or_feedback_widgets(self):
        body = b"<html><body></body></html>"
        rendered = _inject_html("/pages/ai-assistant.html", body, embedded=True).decode()
        self.assertNotIn("auth-widget.js", rendered)
        self.assertNotIn("feedback-widget.js", rendered)
        self.assertIn("theme-toggle.js", rendered)

    def test_full_assistant_does_not_receive_bottom_overlays(self):
        rendered = _inject_html("/pages/ai-assistant.html", b"<html><body></body></html>").decode()
        self.assertNotIn("auth-widget.js", rendered)
        self.assertNotIn("feedback-widget.js", rendered)

    def test_launcher_is_not_injected_into_admin_or_full_page(self):
        body = b"<html><body></body></html>"
        for path in ("/pages/admin.html", "/pages/ai-assistant.html", "/pages/login.html"):
            with self.subTest(path=path):
                rendered = _inject_html(path, body).decode()
                self.assertNotIn("ai-launcher.js", rendered)
                self.assertNotIn("ai-page-context.js", rendered)

    def test_admin_does_not_receive_floating_auth_or_feedback_widgets(self):
        rendered = _inject_html("/pages/admin.html", b"<html><body></body></html>").decode()
        self.assertNotIn("auth-widget.js", rendered)
        self.assertNotIn("feedback-widget.js", rendered)

    def test_admin_ai_config_uses_tabbed_cards_and_modal_editors(self):
        page = (ROOT / "pages" / "admin.html").read_text(encoding="utf-8")
        script = (ROOT / "assets" / "admin-ai-config.js").read_text(encoding="utf-8")
        style = (ROOT / "assets" / "admin-ai-config.css").read_text(encoding="utf-8")
        for marker in (
            'data-ai-tab="providers"', 'data-ai-tab="models"', 'data-ai-tab="routes"',
            'id="admin-ai-provider-dialog"', 'id="admin-ai-model-dialog"',
            'id="admin-ai-route-dialog"', 'id="admin-ai-provider-count"',
            'id="admin-ai-capability-profile"', 'id="admin-ai-capability-profile-note"',
            'id="admin-ai-reasoning-note"',
        ):
            self.assertIn(marker, page)
        self.assertIn("showModal", script)
        self.assertIn("renderPresetSelect", script)
        self.assertIn('option(select, preset.key', script)
        self.assertIn("emptyOption(select", script)
        self.assertIn("暂无可用模型，请先同步或添加", script)
        self.assertIn("capabilityProfiles", script)
        self.assertIn("capabilitySourceLabel", script)
        self.assertIn('mode.textContent = ""', script)
        self.assertIn('effort.textContent = ""', script)
        self.assertIn("capability_profile", script)
        self.assertNotIn('if (item.model_id.indexOf("deepseek")', script)
        self.assertIn("status-partial", style)
        self.assertIn("position:fixed", style)
        self.assertIn("width:100%; max-width:none", style)
        self.assertNotIn("window.prompt", script)
        self.assertNotIn("innerHTML", script)

    def test_feedback_button_uses_dynamic_auth_reserve(self):
        auth = (ROOT / "assets" / "auth-widget.js").read_text(encoding="utf-8")
        feedback = (ROOT / "assets" / "feedback-widget.js").read_text(encoding="utf-8")
        self.assertIn("--forge-auth-reserve", auth)
        self.assertIn("ResizeObserver", auth)
        self.assertIn("var(--forge-auth-reserve", feedback)
        self.assertNotIn("bottom:calc(58px", feedback)

    def test_ai_drawer_owns_overlay_layer_and_hides_global_widgets(self):
        launcher = (ROOT / "assets" / "ai-launcher.js").read_text(encoding="utf-8")
        style = (ROOT / "assets" / "ai-launcher.css").read_text(encoding="utf-8")
        self.assertIn('document.documentElement.classList.add("if-ai-drawer-open")', launcher)
        self.assertIn('document.documentElement.classList.remove("if-ai-drawer-open")', launcher)
        self.assertIn('global.addEventListener("pagehide", clearDrawerOpenState', launcher)
        for selector in ("#forge-auth-pill", "#forge-fb-btn", "#forge-theme-btn", ".forge-panel"):
            self.assertIn("html.if-ai-drawer-open " + selector, style)
        self.assertIn("drawer.showModal()", launcher)
        self.assertIn(".if-ai-drawer-wrap::backdrop", style)
        self.assertIn("visibility: hidden !important", style)
        self.assertIn("pointer-events: none !important", style)

    def test_generated_library_page_does_not_receive_duplicate_launcher(self):
        page = ROOT / "library" / "agent-cli" / "chapter-01.html"
        # Generated chapters may be excluded in the UI-only sparse checkout.
        if page.is_file():
            body = page.read_bytes()
        else:
            relative = page.relative_to(ROOT).as_posix()
            env = dict(os.environ)
            flags = subprocess.check_output(["git", "ls-files", "-t", "--", relative], cwd=ROOT, env=env)
            self.assertTrue(flags.startswith(b"S "))
            body = subprocess.check_output(["git", "show", f"HEAD:{relative}"], cwd=ROOT, env=env)
        rendered = _inject_html("/library/agent-cli/chapter-01.html", body).decode()
        self.assertEqual(rendered.count("ai-launcher.js"), 1)
        self.assertEqual(rendered.count("ai-page-context.js"), 1)
        self.assertIn("ai-page-context.js?v=" + DELIVERED_ASSET_VERSIONS["ai-page-context.js"], rendered)
        collector = Path("assets") / "ai-page-context.js"
        # Git checkouts may use different line endings for the tracked copies.
        self.assertEqual((ROOT / "library" / collector).read_text(encoding="utf-8"),
                         (ROOT / collector).read_text(encoding="utf-8"))

    def test_generated_page_markup_uses_shared_launcher_contract(self):
        from scripts.build import build_html_site, build_library

        chapter = build_library.document("x", "", "assets/library.css")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "reader.html"
            with patch.object(build_html_site, "ROOT", root):
                build_html_site.render_markdown(root / "reader.md", output=output, raw="# 学习路线")
            reader = output.read_text(encoding="utf-8")
        for page in (chapter, reader):
            self.assertIn("data-interviewforge-ai", page)
            for asset in ("ai-launcher.css", "ai-launcher.js", "ai-page-context.js"):
                self.assertIn(asset + "?v=" + DELIVERED_ASSET_VERSIONS[asset], page)

    def test_mobile_ai_entry_keeps_the_auth_gate_until_session_settles(self):
        auth = (ROOT / "assets" / "auth-widget.js").read_text(encoding="utf-8")
        launcher = (ROOT / "assets" / "ai-launcher.js").read_text(encoding="utf-8")
        style = (ROOT / "assets" / "ai-launcher.css").read_text(encoding="utf-8")
        self.assertIn('className = "fap-ai"', auth)
        self.assertIn('dispatchEvent(new Event("interviewforge:open-ai"))', auth)
        self.assertIn('global.addEventListener("interviewforge:open-ai"', launcher)
        self.assertIn('return auth.requireUser("使用 AI 助手")', launcher)
        self.assertIn('error.code !== "AUTH_REQUIRED"', launcher)
        self.assertIn(".if-ai-launcher { display: none !important; }", style)

        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        result = subprocess.run(
            [node, str(ROOT / "tests" / "test_ai_launcher_guest_gate.js")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("ai-launcher: delayed auth", result.stdout)


if __name__ == "__main__":
    unittest.main()
