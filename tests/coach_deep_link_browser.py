"""Local deep-link regression for the assistant's library and PDF entries.

The loopback server serves real static assets and synthetic API responses only.
No account, saved conversation, or user file is read or written outside memory.
"""

import json
import mimetypes
import threading
import time
from collections import Counter
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SESSION_ID = "synthetic-session"
SESSION_TITLE = "合成旧对话"
SESSION_REPLY = "合成历史回复"
SCOPE = json.dumps(["synthetic-user", SESSION_ID], separators=(",", ":"))
COCKPIT = f"""<!doctype html><html lang="zh-CN"><body>
<main id="synthetic-cockpit">合成 cockpit</main>
<a id="tool-library" href="/pages/ai-assistant.html#tool-library">资料空间</a>
<a id="tool-pdf" href="/pages/ai-assistant.html#tool-pdf">简历 PDF</a>
</body></html>"""


class FixtureState:
    def __init__(self):
        self.authorized = True
        self.session_gate = None
        self.session_started = threading.Event()
        self.session_failures = 0
        self.materials_gate = None
        self.materials_started = threading.Event()
        self.materials_status = 200
        self.counts = Counter()
        self.unexpected = []
        self.lock = threading.Lock()

    def count(self, name):
        with self.lock:
            self.counts[name] += 1
            return self.counts[name]


class FixtureHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        return

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload, status=200):
        self.send_bytes(status, json.dumps(payload).encode("utf-8"), "application/json")

    def do_GET(self):
        state = self.server.state
        path = urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/cockpit.html":
            self.send_bytes(200, COCKPIT.encode("utf-8"), "text/html; charset=utf-8")
            return
        if not path.startswith("/api/"):
            relative = "pages/ai-assistant.html" if path == "/pages/ai-assistant.html" else path.lstrip("/")
            target = (ROOT / relative).resolve()
            if ROOT not in target.parents or not target.is_file():
                with state.lock:
                    state.unexpected.append(path)
                self.send_json({"error": "not found"}, 404)
                return
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if target.suffix in (".html", ".css", ".js"):
                kind += "; charset=utf-8"
            self.send_bytes(200, target.read_bytes(), kind)
            return

        if path == "/api/me":
            if not state.authorized:
                self.send_json({"error": "authentication required"}, 401)
            else:
                self.send_json({"username": "synthetic-user", "nickname": "合成用户"})
            return
        if path == "/api/chat/sessions":
            state.count("sessions")
            self.send_json({"items": [{
                "id": SESSION_ID,
                "title": SESSION_TITLE,
                "updated_at": "2026-01-01T00:00:00Z",
            }]})
            return
        if path == f"/api/chat/sessions/{SESSION_ID}/messages":
            state.count("session_messages")
            state.session_started.set()
            gate = state.session_gate
            if gate is not None and not gate.wait(8):
                self.send_json({"error": "synthetic delay timeout"}, 503)
                return
            with state.lock:
                if state.session_failures:
                    state.session_failures -= 1
                    failed = True
                else:
                    failed = False
            if failed:
                self.send_json({"error": "synthetic session failure"}, 503)
                return
            self.send_json({
                "session": {"id": SESSION_ID, "title": SESSION_TITLE},
                "items": [{
                    "role": "assistant",
                    "content": SESSION_REPLY,
                    "created_at": "2026-01-01T00:00:00Z",
                    "metadata": {"stream_message_id": "synthetic-message"},
                }],
            })
            return
        if path == f"/api/chat/sessions/{SESSION_ID}/actions":
            self.send_json({"proposals": False, "items": [], "receipts": []})
            return
        if path == "/api/chat/voice":
            self.send_json({"available": False, "active": False})
            return
        if path == "/api/chat/memories":
            self.send_json({"items": []})
            return
        if path == "/api/chat/learning-access":
            self.send_json({"available": True, "enabled": False, "pending": 0})
            return
        if path == "/api/chat/materials":
            state.count("materials")
            state.materials_started.set()
            gate = state.materials_gate
            if gate is not None and not gate.wait(8):
                self.send_json({"error": "synthetic delay timeout"}, 503)
                return
            if state.materials_status != 200:
                self.send_json({"error": "synthetic materials failure"}, state.materials_status)
                return
            self.send_json({
                "scope": SCOPE,
                "github": False,
                "authorized": False,
                "can_remember": False,
                "remembered": False,
                "connection": "",
            })
            return
        if path == "/api/chat/documents":
            self.send_json({"scope": SCOPE, "documents": []})
            return
        if path == "/api/chat/space":
            self.send_json({
                "scope": SCOPE,
                "files": [],
                "quota": {
                    "used_bytes": 0,
                    "limit_bytes": 100 * 1024 * 1024,
                    "file_bytes": 0,
                    "text_bytes": 0,
                },
            })
            return
        with state.lock:
            state.unexpected.append(path)
        self.send_json({"error": "unexpected endpoint " + path}, 500)


@contextmanager
def fixture():
    state = FixtureState()
    server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    server.daemon_threads = True
    server.state = state
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def wait_until(predicate, timeout=6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.03)
    raise AssertionError("condition timed out")


def assert_pending(page, destination):
    label = "资料空间" if destination == "library" else "简历 PDF"
    panel = page.locator("#appPending")
    expect(panel).to_be_visible()
    expect(panel).to_have_attribute("data-destination", destination)
    expect(page.locator("#appPendingTitle")).to_have_text(f"正在打开{label}…")
    expect(page.locator(".chat")).to_have_class("chat app-pending")
    assert page.locator(".chat").get_attribute("aria-busy") is None
    assert page.locator("#appPending").evaluate("el => !el.closest('[aria-busy=true]')")
    assert page.locator(".welcome").evaluate("el => getComputedStyle(el).display") == "none"
    assert page.locator("#messages").evaluate("el => getComputedStyle(el).display") == "none"
    box = panel.bounding_box()
    viewport = page.viewport_size
    assert box and box["x"] >= 0 and box["y"] >= 0
    assert box["x"] + box["width"] <= viewport["width"] + 1
    assert box["y"] + box["height"] <= viewport["height"] + 1
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def assert_no_pending(page):
    expect(page.locator("#appPending")).to_be_hidden()
    assert page.locator("#appPending").evaluate(
        "el => getComputedStyle(el).display === 'none' && !el.hasAttribute('data-destination')"
    )
    assert page.locator(".chat").get_attribute("aria-busy") is None
    assert page.evaluate("!document.documentElement.hasAttribute('data-app-pending')")


def assert_target_open(page, destination):
    panel = page.locator("#materialsPanel")
    expect(panel).to_be_visible()
    expect(panel.locator(f"[data-tab={destination}]")).to_have_attribute("aria-pressed", "true")
    if destination == "library":
        expect(page.locator("#projectLibrary")).to_be_visible()
    else:
        expect(page.locator("#projectPDF")).to_be_attached()


def assert_clean(state, errors=()):
    assert not state.unexpected, state.unexpected
    assert not list(errors), list(errors)


def delayed_success(browser, width, destination):
    with fixture() as (base, state):
        state.session_gate = threading.Event()
        state.materials_gate = threading.Event()
        context = browser.new_context(
            viewport={"width": width, "height": 900},
            locale="zh-CN",
            service_workers="block",
            is_mobile=width < 500,
            has_touch=width < 500,
        )
        try:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error.message))
            page.goto(base + "/cockpit.html", wait_until="domcontentloaded")
            page.locator("#tool-" + destination).click()
            page.wait_for_url("**/pages/ai-assistant.html")
            wait_until(lambda: state.session_started.is_set())
            assert_pending(page, destination)
            assert page.evaluate("location.hash === ''")
            assert state.counts["materials"] == 0

            state.session_gate.set()
            wait_until(lambda: state.materials_started.is_set())
            assert_pending(page, destination)
            assert SESSION_REPLY in page.locator("#messages").inner_text()
            assert state.counts["materials"] == 1

            state.materials_gate.set()
            assert_target_open(page, destination)
            assert_no_pending(page)
            page.locator("#materialsClose").click()
            expect(page.locator("#messages")).to_be_visible()
            expect(page.locator("#messages")).to_contain_text(SESSION_REPLY)

            page.go_back()
            page.wait_for_url("**/cockpit.html")
            expect(page.locator("#synthetic-cockpit")).to_be_visible()
            assert state.counts["materials"] == 1
            assert_clean(state, errors)
        finally:
            context.close()


def delayed_failure(browser, width, destination):
    with fixture() as (base, state):
        state.materials_gate = threading.Event()
        state.materials_status = 503
        context = browser.new_context(
            viewport={"width": width, "height": 900},
            locale="zh-CN",
            service_workers="block",
            is_mobile=width < 500,
            has_touch=width < 500,
        )
        try:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error.message))
            page.goto(f"{base}/pages/ai-assistant.html#tool-{destination}", wait_until="domcontentloaded")
            wait_until(lambda: state.materials_started.is_set())
            assert_pending(page, destination)
            state.materials_gate.set()
            wait_until(lambda: state.counts["materials"] == 1 and page.locator("#appPending").is_hidden())
            assert_no_pending(page)
            expect(page.locator("#materialsPanel")).not_to_be_visible()
            expect(page.locator("#messages")).to_be_visible()
            expect(page.locator("#messages")).to_contain_text(SESSION_REPLY)
            expect(page.locator("#error")).not_to_be_empty()
            expect(page.locator("#messageInput")).to_be_enabled()

            sessions = state.counts["sessions"]
            page.evaluate("window.dispatchEvent(new Event('focus'))")
            wait_until(lambda: state.counts["sessions"] > sessions)
            page.evaluate(
                "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
            )
            wait_until(lambda: state.counts["sessions"] > sessions + 1)
            assert state.counts["materials"] == 1
            assert_no_pending(page)
            assert_clean(state, errors)
        finally:
            context.close()


def boot_retry_and_restoration(browser, width):
    with fixture() as (base, state):
        state.session_failures = 1
        context = browser.new_context(
            viewport={"width": width, "height": 900},
            locale="zh-CN",
            service_workers="block",
            is_mobile=width < 500,
            has_touch=width < 500,
        )
        try:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error.message))
            page.goto(base + "/pages/ai-assistant.html#tool-library", wait_until="domcontentloaded")
            expect(page.locator("#retryConnection")).to_be_visible()
            assert_pending(page, "library")
            page.locator("#retryConnection").click()
            assert_target_open(page, "library")
            assert_no_pending(page)
            assert state.counts["materials"] == 1
            assert state.counts["session_messages"] == 2

            sessions = state.counts["sessions"]
            page.evaluate(
                "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"
            )
            wait_until(lambda: state.counts["sessions"] > sessions)
            assert state.counts["materials"] == 1
            assert_no_pending(page)
            expect(page.locator("#materialsPanel")).not_to_be_visible()
            sessions = state.counts["sessions"]
            page.evaluate("window.dispatchEvent(new Event('focus'))")
            wait_until(lambda: state.counts["sessions"] > sessions)
            assert state.counts["materials"] == 1
            assert_clean(state, errors)
        finally:
            context.close()


def unrelated_dialog_is_not_success(browser):
    with fixture() as (base, state):
        state.session_gate = threading.Event()
        context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-CN", service_workers="block")
        try:
            page = context.new_page()
            page.goto(base + "/pages/ai-assistant.html#tool-pdf", wait_until="domcontentloaded")
            wait_until(lambda: state.session_started.is_set())
            assert_pending(page, "pdf")
            page.locator("#memoryDialog").evaluate("dialog => dialog.showModal()")
            state.session_gate.set()
            expect(page.locator("#memoryDialog")).to_be_visible()
            wait_until(lambda: page.locator("#appPending").is_hidden())
            assert_no_pending(page)
            assert state.counts["materials"] == 0
            expect(page.locator("#materialsPanel")).not_to_be_visible()
            page.locator("#memoryClose").click()
            assert_clean(state)
        finally:
            context.close()


def authorization_and_default_flow(browser):
    with fixture() as (base, state):
        state.authorized = False
        context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-CN", service_workers="block")
        try:
            page = context.new_page()
            page.goto(base + "/pages/ai-assistant.html#tool-library", wait_until="domcontentloaded")
            expect(page.locator("#ai-auth-gate")).to_be_visible()
            assert_no_pending(page)
            assert state.counts["materials"] == 0
            assert_clean(state)
        finally:
            context.close()

    with fixture() as (base, state):
        context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-CN", service_workers="block")
        try:
            page = context.new_page()
            page.goto(base + "/pages/ai-assistant.html", wait_until="domcontentloaded")
            expect(page.locator("#messages")).to_contain_text(SESSION_REPLY)
            assert_no_pending(page)
            expect(page.locator("#messageInput")).to_be_enabled()
            assert state.counts["materials"] == 0
            assert_clean(state)
        finally:
            context.close()


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--no-proxy-server", "--disable-background-networking"],
        )
        try:
            for width in (1280, 390):
                for destination in ("library", "pdf"):
                    delayed_success(browser, width, destination)
                    delayed_failure(browser, width, destination)
                boot_retry_and_restoration(browser, width)
            unrelated_dialog_is_not_success(browser)
            authorization_and_default_flow(browser)
        finally:
            browser.close()
    print("deep-link pending, delayed success/failure, retry, restoration, auth, back and layout passed")


if __name__ == "__main__":
    main()
