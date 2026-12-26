"""Loopback contracts. The opt-in Chrome check injects generated PCM only."""
from __future__ import annotations

import sys
import unittest
from collections import Counter
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

from tools import voice_device_check as device

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    "/assets/coach-voice-vad.js": "application/javascript",
    "/assets/coach-voice-worklet.js": "application/javascript",
    "/assets/vendor/libfvad-2.0.7.wasm": "application/wasm",
}


@contextmanager
def running_page():
    with device.make_server() as server:
        stop = Event()

        def run():
            while not stop.is_set():
                server.handle_request()

        thread = Thread(target=run)
        thread.start()
        try:
            yield server
        finally:
            stop.set()
            thread.join(3)
            assert not thread.is_alive()


class DeviceCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = cls.enterClassContext(running_page())
        cls.origin = f"http://127.0.0.1:{cls.server.server_port}"

    def fetch(self, path="/", method="GET", headers=None):
        connection = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            connection.request(method, path, headers=headers or {})
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def test_only_ephemeral_loopback_static_assets(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertGreater(self.server.server_port, 0)
        self.assertEqual(set(self.server.resources), {"/", *ASSETS})
        for path, mime in ASSETS.items():
            status, headers, data = self.fetch(path, headers={"Origin": self.origin, "Sec-Fetch-Site": "same-origin"})
            self.assertEqual(status, 200)
            self.assertEqual(data, (ROOT / path[1:]).read_bytes())
            self.assertEqual(headers["Content-Type"], mime)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertNotIn("Access-Control-Allow-Origin", headers)
        for path in ("/api/chat/voice", "/api/me", "/assets/coach-voice.js", "/assets/", "/?input=forbidden",
                     "/assets/../README.md", "/assets/coach-voice-vad.js?x", "/%2e%2e/", "//"):
            status, _, data = self.fetch(path)
            self.assertEqual((status, data), (404, b""), path)

    def test_wrong_host_origin_frame_and_writes_do_not_get_content(self):
        for headers in ({"Host": "localhost"}, {"Origin": "null"}, {"Origin": "http://127.0.0.1:1"},
                        {"Referer": "http://127.0.0.1:1/"},
                        {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"},
                        {"Sec-Fetch-Dest": "iframe"}, {"Content-Length": "128"}):
            status, _, data = self.fetch(headers=headers)
            self.assertEqual((status, data), (403, b""))
        for method in ("POST", "PUT", "OPTIONS", "DELETE", "HEAD", "PATCH"):
            status, headers, data = self.fetch(method=method)
            self.assertGreaterEqual(status, 400)
            self.assertEqual(data, b"")
            self.assertNotIn("Access-Control-Allow-Origin", headers)

    def test_privacy_headers_and_no_app_or_storage(self):
        status, headers, data = self.fetch(headers={"Sec-Fetch-Site": "none"})
        self.assertEqual(status, 200)
        self.assertNotIn("Set-Cookie", headers)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertIn("microphone=(self)", headers["Permissions-Policy"])
        for policy in ("default-src 'none'", "frame-ancestors 'none'", "connect-src 'self'", "form-action 'none'"):
            self.assertIn(policy, headers["Content-Security-Policy"])
        for needle in (b"/api/", b"WebSocket", b"sendBeacon", b"MediaRecorder", b"localStorage",
                       b"sessionStorage", b"indexedDB", b"document.cookie", b"fetch(", b"serviceWorker"):
            self.assertNotIn(needle, data)

    def test_expired_window_closes_foreground_listener(self):
        with patch.object(device, "make_server") as factory, patch.object(sys, "argv", ["voice_device_check.py"]), \
                patch.object(device.time, "monotonic", side_effect=[100, 101, 701]), patch("builtins.print"):
            device.main()
            factory.return_value.__enter__.return_value.handle_request.assert_called_once()
            factory.return_value.__exit__.assert_called_once()


# Never call the native getUserMedia. Use a Web Audio destination in the same
# 48 kHz context, and feed a short amplitude-modulated chirp or silence.
_FAKE_MIC = """
(() => {
  const Original = window.AudioContext;
  const probe = window.probe = {tracks:[], contexts:[], calls:0, stops:0, hold:false};
  window.AudioContext = class extends Original {
    constructor(...args) { super(...args); probe.contexts.push(this); }
  };
  probe.open = async opts => {
    probe.calls++;
    if (opts.video !== false || opts.audio?.channelCount !== 1) throw new Error("Unexpected capture");
    if (probe.deny) throw new DOMException("Denied", "NotAllowedError");
    const ctx = probe.contexts.at(-1);
    const dest = probe.dest = ctx.createMediaStreamDestination();
    dest.channelCount = 1;
    for (const track of dest.stream.getTracks()) {
      const stop = track.stop.bind(track);
      track.stop = () => { probe.stops++; stop(); };
      probe.tracks.push(track);
    }
    if (probe.hold) await new Promise(resolve => {
      probe.grant = resolve;
      document.documentElement.dataset.permission = "pending";
    });
    return dest.stream;
  };
  Object.defineProperty(navigator.mediaDevices,"getUserMedia",{value:probe.open});
  probe.feed = (ms) => {
    const ctx = probe.dest.context;
    const audio = ctx.createBuffer(1,48*ms,48000), data = audio.getChannelData(0);
    for (let i=0; i<data.length; i++) {
      const t = i/48000;
      data[i] = .24*(.66+.34*Math.sin(2*Math.PI*6*t))*Math.sin(2*Math.PI*(185*t+91*t*t));
    }
    const source = ctx.createBufferSource();
    source.buffer = audio;
    source.connect(probe.dest);
    source.start();
  };
  const later = window.setTimeout.bind(window);
  window.setTimeout = (fn, ms, ...rest) => {
    if (ms === 45000) probe.expire = fn;
    return later(fn, ms, ...rest);
  };
})();
"""


def _check_width(browser, server, width):
    from playwright.sync_api import expect

    origin = f"http://127.0.0.1:{server.server_port}"
    context = browser.new_context(viewport={"width": width, "height": 800}, service_workers="block")
    requests, errors = [], []
    # Chrome's audioWorklet.addModule bypasses the page request interceptor.
    # Count the actual static GETs in this synthetic test server as well.
    reads = Counter()
    original = server.RequestHandlerClass

    class CountReads(original):
        def do_GET(self):
            reads[self.path] += 1
            super().do_GET()

    server.RequestHandlerClass = CountReads

    def route_request(route):
        req = route.request
        if req.url not in {origin + path for path in ("/", *ASSETS)} or req.method != "GET" or req.post_data:
            errors.append("unexpected request")
            return route.abort()
        requests.append(req.url)
        return route.continue_()

    try:
        context.route("**/*", route_request)
        context.add_init_script(_FAKE_MIC)
        page = context.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda exc: errors.append(type(exc).__name__))
        page.on("websocket", lambda _: errors.append("unexpected WebSocket"))
        page.goto(origin + "/")
        if not page.evaluate("!!window.probe && navigator.mediaDevices.getUserMedia === probe.open"):
            raise AssertionError("Synthetic microphone was not installed")
        consent, start, stop = (page.locator("#" + key) for key in ("consent", "start", "stop"))
        phase, play, mute = (page.locator("#" + key) for key in ("phase", "play", "mute"))
        endpoint, silence = page.locator("#endpoint"), page.locator("#silence")

        def begin():
            expect(consent).not_to_be_checked()
            expect(start).to_be_disabled()
            expect(play).to_be_disabled()
            consent.check()
            start.click()

        def released():
            expect(consent).not_to_be_checked()
            expect(stop).to_be_disabled()
            expect(play).to_be_disabled()
            assert page.evaluate("probe.stops === probe.tracks.length && probe.tracks.every(t=>t.readyState==='ended') && "
                                 "probe.contexts.every(c=>c.state==='closed')")

        assert page.evaluate("probe.calls === 0 && probe.contexts.length === 0")
        assert len(requests) == 2
        fast = width == 390
        if fast:
            page.locator("#pause").select_option("19")
        begin()
        expect(phase).to_have_text("等待开口")
        assert page.evaluate("probe.calls === 1 && probe.contexts[0].sampleRate === 48000")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.evaluate("probe.feed(420)")
        expect(phase).to_have_text("检测到讲话")
        expect(phase).to_have_text("等待开口")
        endpoint_ms = int(endpoint.inner_text().split()[0])
        expected = 760 if fast else 1800
        assert expected - 200 <= endpoint_ms <= expected + 600, endpoint_ms
        play.click()
        expect(mute).to_be_enabled()
        page.wait_for_timeout(350)
        page.evaluate("probe.feed(60)")
        page.wait_for_timeout(370)
        expect(mute).to_be_enabled()
        page.evaluate("probe.feed(360)")
        expect(page.locator("#interruption")).to_contain_text("检测到插话")
        expect(mute).to_be_disabled()
        expect(silence).to_contain_text(" ms")
        auto_ms = int(silence.inner_text().split()[0])
        expect(play).to_be_enabled()
        play.click()
        page.wait_for_timeout(350)
        mute.click()
        expect(silence).to_contain_text(" ms")
        manual_ms = int(silence.inner_text().split()[0])
        assert page.evaluate("probe.tracks[0].readyState === 'live'")
        stop.click()
        released()
        for event in ("blur", "hidden", "expire"):
            begin()
            expect(phase).to_have_text("等待开口")
            play.click()
            if event == "blur":
                page.evaluate("window.dispatchEvent(new Event('blur'))")
            elif event == "hidden":
                page.evaluate("""() => {
                    Object.defineProperty(document,'hidden',{value:true,configurable:true});
                    document.dispatchEvent(new Event('visibilitychange'));
                    delete document.hidden;
                }""")
            else:
                page.evaluate("probe.expire()")
                expect(phase).to_contain_text("45 秒")
            released()
        page.evaluate("probe.hold = true")
        begin()
        expect(page.locator("html")).to_have_attribute("data-permission", "pending")
        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
        page.evaluate("probe.grant()")
        released()
        page.evaluate("probe.deny = true")
        begin()
        expect(phase).to_contain_text("音频不可用")
        released()
        assert page.evaluate("probe.calls === 6 && probe.stops === 5 && localStorage.length===0 && sessionStorage.length===0")
        assert not context.cookies()
        assert reads == {"/": 1, "/assets/coach-voice-vad.js": 1, "/assets/coach-voice-worklet.js": 6,
                         "/assets/vendor/libfvad-2.0.7.wasm": 6}, reads
        assert not errors, errors
        print(f"{width}px synthetic: endpoint {endpoint_ms} ms, first silent reference after "
              f"interruption {auto_ms} ms / manual mute {manual_ms} ms. Release checks passed.")
    finally:
        context.close()
        server.RequestHandlerClass = original


def chrome_check():
    from playwright.sync_api import sync_playwright

    with running_page() as server, sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=[
            "--use-fake-device-for-media-stream", "--mute-audio", "--disable-background-networking",
            "--disable-component-update", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
        ])
        try:
            for width in (1280, 390):
                _check_width(browser, server, width)
        finally:
            browser.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--chrome"]:
        chrome_check()
    else:
        unittest.main()
