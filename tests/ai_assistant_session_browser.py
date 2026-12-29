"""Offline browser check for the assistant's initial loading and New session flow.

The loopback server serves the real static assets and synthetic API responses.
No account, saved conversation, or user file is read outside the repository.
"""

import json
import mimetypes
import re
import threading
import time
from collections import Counter
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HISTORY_ID = "synthetic-history"
HISTORY_TITLE = "合成历史对话"
HISTORY_REPLY = "合成历史回复"
NEW_ID = "synthetic-new"
NEW_TITLE = "新对话"


class FixtureState:
    def __init__(self):
        self.list_gate = None
        self.messages_gate = None
        self.create_gate = None
        self.messages_started = threading.Event()
        self.create_started = threading.Event()
        self.create_status = 200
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
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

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
        if not path.startswith("/api/"):
            target = (ROOT / path.lstrip("/")).resolve()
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
            self.send_json({"username": "synthetic-user"})
            return
        if path == "/api/chat/sessions":
            if state.list_gate is not None and not state.list_gate.wait(8):
                self.send_json({"error": "synthetic list timeout"}, 503)
                return
            self.send_json({"items": [{
                "id": HISTORY_ID,
                "title": HISTORY_TITLE,
                "updated_at": "2026-01-01T00:00:00Z",
            }]})
            return
        match = re.fullmatch(r"/api/chat/sessions/([^/]+)/messages", path)
        if match:
            session = match.group(1)
            state.count("messages")
            state.messages_started.set()
            if state.messages_gate is not None and not state.messages_gate.wait(8):
                self.send_json({"error": "synthetic messages timeout"}, 503)
                return
            items = []
            if session == HISTORY_ID:
                items = [{
                    "role": "assistant",
                    "content": HISTORY_REPLY,
                    "session_id": session,
                    "created_at": "2026-01-01T00:00:00Z",
                    "metadata": {"stream_message_id": "synthetic-message"},
                }]
            self.send_json({
                "session": {
                    "id": session,
                    "title": HISTORY_TITLE if session == HISTORY_ID else NEW_TITLE,
                },
                "items": items,
            })
            return
        if re.fullmatch(r"/api/chat/sessions/[^/]+/actions", path):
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
        with state.lock:
            state.unexpected.append(path)
        self.send_json({"error": "unexpected endpoint " + path}, 500)

    def do_POST(self):
        state = self.server.state
        path = urlsplit(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        if path == "/api/chat/sessions":
            state.count("creates")
            state.create_started.set()
            gate = state.create_gate
            if gate is not None and not gate.wait(8):
                self.send_json({"error": "synthetic create timeout"}, 503)
                return
            if state.create_status != 200:
                self.send_json({"error": "合成创建失败"}, state.create_status)
                return
            self.send_json({"id": NEW_ID, "title": NEW_TITLE})
            return
        with state.lock:
            state.unexpected.append("POST " + path)
        self.send_json({"error": "unexpected endpoint " + path}, 500)


class FixtureServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


@contextmanager
def fixture():
    state = FixtureState()
    server = FixtureServer(("127.0.0.1", 0), FixtureHandler)
    server.state = state
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        state.list_gate = state.messages_gate = state.create_gate = None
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


def assert_fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (
        page.url, page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
    )


def hidden_display(page, selector):
    return page.locator(selector).evaluate("el => getComputedStyle(el).display === 'none'")


def visible_new_control(page, width):
    if width > 760:
        return page.locator("#newSession")
    if page.locator("#quickNew").is_visible():
        return page.locator("#quickNew")
    if page.locator("#sessionDrawer[open]").count():
        expect(page.locator("#newSession")).to_be_visible()
        return page.locator("#newSession")
    page.locator("#historyToggle").click()
    expect(page.locator("#newSession")).to_be_visible()
    return page.locator("#newSession")


def exercise(browser, width):
    with fixture() as (base, state):
        state.list_gate = threading.Event()
        state.messages_gate = threading.Event()
        context = browser.new_context(
            viewport={"width": width, "height": 864},
            locale="zh-CN",
            service_workers="block",
            is_mobile=width < 500,
            has_touch=width < 500,
        )
        try:
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(error.message))
            page.goto(base + "/pages/ai-assistant.html", wait_until="domcontentloaded")

            expect(page.locator("#messages .chat-loading")).to_be_visible()
            expect(page.locator("#messages .chat-loading")).to_contain_text("正在加载历史对话")
            expect(page.locator("#newSession")).to_be_disabled()
            expect(page.locator("#quickNew")).to_be_disabled()
            assert hidden_display(page, ".welcome"), "welcome must stay hidden while history loads"
            assert_fits(page)
            page.locator("#newSession").evaluate(
                "button => { button.click(); button.dispatchEvent(new MouseEvent('click', {bubbles: true})); }"
            )
            assert state.counts["creates"] == 0, "loading history must not create a session"

            state.list_gate.set()
            wait_until(state.messages_started.is_set)
            expect(page.locator("#messages .chat-loading")).to_contain_text("正在加载对话")
            expect(page.locator("#newSession")).to_be_disabled()
            expect(page.locator("#quickNew")).to_be_disabled()
            assert hidden_display(page, ".welcome"), "welcome must stay hidden while history loads"
            page.locator("#newSession").evaluate(
                "button => { button.click(); button.dispatchEvent(new MouseEvent('click', {bubbles: true})); }"
            )
            assert state.counts["creates"] == 0, "loading messages must not create a session"
            assert_fits(page)

            state.messages_gate.set()
            expect(page.locator("#messages")).to_contain_text(HISTORY_REPLY)
            expect(page.locator("#chatTitle")).to_have_text(HISTORY_TITLE)
            expect(page.locator("#messages .chat-loading")).to_have_count(0)
            expect(page.locator("#newSession")).to_be_enabled()
            expect(page.locator("#quickNew")).to_be_enabled()
            assert hidden_display(page, ".welcome"), "welcome must stay hidden for a loaded conversation"
            assert_fits(page)

            state.create_gate = threading.Event()
            state.create_started.clear()
            control = visible_new_control(page, width)
            control.evaluate(
                "button => { button.click(); button.click(); button.dispatchEvent(new MouseEvent('click', {bubbles: true})); }"
            )
            wait_until(state.create_started.is_set)
            expect(page.locator("#newSession")).to_be_disabled()
            expect(page.locator("#quickNew")).to_be_disabled()
            assert state.counts["creates"] == 1, "overlapping New clicks must issue one request"
            state.create_gate.set()
            expect(page.locator("#chatTitle")).to_have_text(NEW_TITLE)
            expect(page.locator("#messages")).to_be_empty()
            expect(page.locator(".welcome")).to_be_visible()
            expect(page.locator("#newSession")).to_be_enabled()
            expect(page.locator("#messages .chat-loading")).to_have_count(0)
            assert state.counts["creates"] == 1
            assert_fits(page)

            state.create_gate = threading.Event()
            state.create_status = 503
            state.create_started.clear()
            control = visible_new_control(page, width)
            control.click()
            wait_until(state.create_started.is_set)
            state.create_gate.set()
            expect(page.locator("#error")).to_contain_text("合成创建失败")
            expect(page.locator("#chatTitle")).to_have_text(NEW_TITLE)
            expect(page.locator("#newSession")).to_be_enabled()
            expect(page.locator("#quickNew")).to_be_enabled()
            expect(page.locator("#messages")).to_be_empty()
            expect(page.locator(".welcome")).to_be_visible()
            assert state.counts["creates"] == 2
            assert_fits(page)

            state.create_gate = threading.Event()
            state.create_status = 200
            state.create_started.clear()
            control = visible_new_control(page, width)
            control.click()
            wait_until(state.create_started.is_set)
            expect(page.locator("#newSession")).to_be_disabled()
            page.evaluate("""window.dispatchEvent(new StorageEvent('storage', {
                key: 'forge.auth.snapshot.v1', newValue: null
            }))""")
            expect(page.locator("#ai-auth-gate")).to_be_visible()
            expect(page.locator("#chatTitle")).to_have_text("学习助手")
            expect(page.locator("#messages .message")).to_have_count(0)
            assert hidden_display(page, ".welcome"), "welcome must stay hidden after account change"
            expect(page.locator("#newSession")).to_be_disabled()
            state.create_gate.set()
            page.wait_for_timeout(150)
            expect(page.locator("#chatTitle")).to_have_text("学习助手")
            expect(page.locator("#messages .message")).to_have_count(0)
            assert state.counts["creates"] == 3
            assert_fits(page)
            assert not errors, errors
            assert not state.unexpected, state.unexpected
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
            for width in (1536, 400, 320):
                exercise(browser, width)
        finally:
            browser.close()
    print("assistant loading, single New request, failure, account abort and 1536/400/320 layout passed")


if __name__ == "__main__":
    main()
