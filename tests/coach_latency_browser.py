"""Real Chrome + two loopback HTTP servers. No external model, credentials or production data.

Run python -m tests.coach_latency_browser. The fake producer deliberately fragments
a UTF-8 code point, withholds the rest of its answer and can delay the first status GET.
"""
import asyncio
import json
import os
import secrets
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

from fastapi import Request
from fastapi.responses import StreamingResponse
from playwright.sync_api import expect, sync_playwright

from tests.coach_voice_browser import Hub, app, open_browser_context, serve
from tests.test_ai_chat import AIChatContractTests

OUT = Path("output/playwright/coach-voice/v4")
LEAD = "最近访问"
TAIL = "会改变淘汰顺序。"


class DelayedCoach(Hub):
    def __init__(self, key):
        super().__init__(key)
        path = "/api/v1/coach/conversations/{cid}"
        self.details = {}
        self.sent = []
        self.questions = []
        self.scenario = ""
        self.clock = {}

        def validate(req, cid):
            assert not req.query_params and "cookie" not in req.headers and "origin" not in req.headers
            assert req.headers["authorization"] == "Bearer " + key
            return next(t for (s, c), t in self.threads.items()
                        if str(s) == req.headers["x-coach-subject"] and str(c) == cid)

        @self.app.post(path + "/turns/stream")
        async def stream(request: Request, cid: str):
            thread = validate(request, cid)
            body = await request.json()
            if self.scenario == "layer":
                assert set(body) == {"input_text", "client_token", "study_mode", "teaching_step"}
                assert body["study_mode"] == "hint" and body["teaching_step"] == self.expected_step
            else:
                assert set(body) <= {"input_text", "client_token", "presentation"}
            assert body["client_token"] not in self.sent
            self.sent.append(body["client_token"])
            self.questions.append(body["input_text"])
            case = self.scenario
            rid, tid, version = (str(uuid4()) for _ in range(3))
            run = {"id": rid, "thread_id": thread, "agent_version_id": version, "status": "RUNNING",
                       "final_output": None, "total_input_tokens": 8, "total_output_tokens": 7,
                       "model_step_count": 1, "tool_call_count": 0}
            self.details[rid] = run, case
            clock = self.clock
            clock["upstream_post"] = time.perf_counter()

            def frame(seq, kind, **payload):
                event = {"type": kind, "run_id": rid, "agent_version_id": version, "sequence": seq, "payload": payload}
                return ("event: " + kind + "\ndata: " + json.dumps(event, ensure_ascii=False) + "\n\n").encode()

            async def events():
                yield b": heartbeat\n\n"
                yield frame(1, "message.started", model_round=1)
                if case in {"failed-control", "escaped-control"}:
                    header = "[[ui:none]]\\n"
                    yield frame(2, "message.delta", delta=header)
                    yield frame(3, "reasoning.delta", delta="internal-only")
                    await asyncio.sleep(.09)
                    if case == "failed-control":
                        run.update(status="FAILED", error_code="AGENT_MODEL_EMPTY_RESPONSE")
                        yield frame(4, "run.failed", error="internal-only")
                    else:
                        run.update(status="SUCCEEDED", final_output=header)
                        yield frame(4, "run.completed", output=header)
                    return
                if case in {"control-only", "broken-view"}:
                    header = "[[ui:{internal-only}]]\n"
                    yield frame(2, "message.delta", delta="[")
                    yield frame(3, "message.delta", delta=header[1:])
                    yield frame(4, "reasoning.delta", delta="internal-only")
                    await asyncio.sleep(.08)
                    full = header + (LEAD + TAIL if case == "broken-view" else "\u200b\ufeff\u2060")
                    run.update(status="SUCCEEDED", final_output=full,
                               interactive_view={"v": 1, "blocks": [{"type": "not-a-component"}]})
                    yield frame(5, "run.completed", output=full)
                    return
                if case == "lost-final":
                    yield frame(2, "message.delta", delta=LEAD)
                    await asyncio.sleep(.12)
                    return
                if case in {"pause", "pause-visible"}:
                    if case == "pause-visible":
                        yield frame(2, "message.delta", delta=LEAD)
                    try:
                        clock["paused"] = time.perf_counter()
                        await asyncio.sleep(5)
                        raise AssertionError("test stream was not closed by the browser")
                    finally:
                        clock["closed"] = time.perf_counter()
                if case == "split":
                    # First bytes after the headers carry only Markdown syntax.
                    await asyncio.sleep(.06)
                    yield frame(2, "message.delta", delta="**")
                    await asyncio.sleep(.025)
                    clock["upstream_first"] = time.perf_counter()
                    yield frame(3, "message.delta", delta=LEAD)
                elif case != "final":
                    await asyncio.sleep(.065)
                    chunk = frame(2, "message.delta", delta=LEAD)
                    cut = chunk.index(LEAD.encode()) + 1
                    yield chunk[:cut]
                    await asyncio.sleep(.017)
                    clock["upstream_first"] = time.perf_counter()
                    yield chunk[cut:]
                await asyncio.sleep(.66)
                clock["upstream_final"] = time.perf_counter()
                full = ("**" + LEAD + "**" if case == "split" else LEAD) + TAIL
                if case == "corrected":
                    full = "不" + full
                run.update(status="SUCCEEDED", final_output=full)
                yield frame(4, "run.completed", output=full)

            headers = {"X-AgentHub-Run-Id": rid, "X-AgentHub-Turn-Id": tid}
            if case in {"bound", "split", "pause", "pause-visible", "control-only", "broken-view",
                        "lost-final", "corrected", "layer", "failed-control", "escaped-control"}:
                headers.update({"X-AgentHub-Thread-Id": thread, "X-AgentHub-Agent-Version-Id": version})
            return StreamingResponse(events(), media_type="text/event-stream", headers=headers)

        @self.app.post(path + "/runs/{rid}/cancel")
        async def cancel(request: Request, cid: str, rid: str):
            run, case = self.details[rid]
            assert case in {"pause", "pause-visible"} and run["thread_id"] == validate(request, cid)
            self.clock["cancel"] = time.perf_counter()
            run.update(status="CANCELLED")
            return run

        @self.app.get(path + "/runs/{rid}")
        async def detail(request: Request, cid: str, rid: str):
            run, case = self.details[rid]
            assert run["thread_id"] == validate(request, cid)
            now = time.perf_counter()
            if run["status"] == "RUNNING":
                self.clock["status_check"] = now
                if case == "lost-final":
                    previous = dict(run)
                    run.update(status="SUCCEEDED", final_output=None)
                    return previous
                if case in ("bound", "legacy"):
                    await asyncio.sleep(.46)
            else:
                self.clock["final_check"] = now
            return run

    async def site(self, scope, receive, send):
        if not scope.get("path", "").endswith("/stream"):
            return await app(scope, receive, send)
        clock = self.clock
        clock["if_post"] = time.perf_counter()
        self.site_events = bytearray()

        async def relay(event):
            if event["type"] == "http.response.start":
                headers = dict(event["headers"])
                if self.scenario == "forbidden":
                    assert event["status"] == 404 and b"application/json" in headers[b"content-type"]
                else:
                    assert event["status"] == 200
                    assert headers[b"x-accel-buffering"] == b"no"
                    assert b"no-transform" in headers[b"cache-control"]
                assert not any(key.startswith(b"x-agenthub") for key in headers)
            content = event.get("body", b"")
            self.site_events.extend(content)
            if b"event: message.start\n" in content:
                clock["if_start"] = time.perf_counter()
            if LEAD.encode() in content:
                clock.setdefault("if_first", time.perf_counter())
            if b"event: message.done\n" in content:
                clock["if_done"] = time.perf_counter()
            await send(event)

        return await app(scope, receive, relay)


# Observe actual visible DOM text, not an SSE start, caret or waiting status.
WATCH = """([index,lead,full]) => {
 const q = s => document.querySelectorAll(s)[index];
 document.querySelector('#composer').addEventListener('submit', () => {
   const at=performance.now(), seen=window.seen={};
   function visible(n) {
     if(!n?.firstChild) return false;
     const r=document.createRange();r.selectNodeContents(n);
     const a=r.getBoundingClientRect(),m=document.querySelector('#messages').getBoundingClientRect();
     return a.width>0 && a.height>0 && a.bottom>m.top && a.top<m.bottom;
   }
   function paint() {
     const now=Math.round(performance.now()-at);
     const user=q('.message.user .bubble'), bubble=q('.message.assistant .bubble');
     if(visible(user)) seen.echo ??= now;
     if(visible(bubble)) {
       const raw=bubble.textContent.trim();
       if(raw) {
         if(!full.startsWith(raw)) seen.unexpected=true;
         if(raw.startsWith(lead)) seen.visible ??= now;
         if(raw===lead) seen.prefix=true;
         if(raw===full && !bubble.classList.contains('streaming')) {
            seen.final=now;return;
         }
       }
     }
     if(now<8000) requestAnimationFrame(paint);
   }
   requestAnimationFrame(paint);
 }, {once:true,capture:true});
}"""


def check(browser, origin, test, hub, width):
    ctx = open_browser_context(browser, origin, test, width)
    ctx.add_init_script("window.__INTERVIEW_FORGE_STREAM_DIAGNOSTICS__=true")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(type(e).__name__))
    page.goto(origin + "/pages/ai-assistant.html")
    rows = []
    for index, case in enumerate(["live", "legacy", "bound", "final"]):
        hub.clock = {}
        hub.scenario = case
        page.locator("#send:enabled").wait_for(timeout=7000)
        page.evaluate(WATCH, [index, LEAD, LEAD + TAIL])
        page.locator("#messageInput").fill("用一句话说明 LRU 为什么要更新读取顺序，不要图。")
        if width == 390:
            page.locator("#send").click()
        else:
            page.locator("#messageInput").press("Enter")
        page.wait_for_function("window.seen?.final != null", timeout=8200)
        seen = page.evaluate("seen")
        page.wait_for_function("window.__interviewForgeStreamDiagnostics.timings?.finalFrame != null")
        diagnostics = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
        assert diagnostics["contextReady"] <= diagnostics["authStart"] <= diagnostics["authReady"] <= diagnostics["dispatch"]
        assert diagnostics["dispatch"] <= diagnostics["headers"] <= diagnostics["start"]
        assert diagnostics["start"] <= diagnostics["firstDelta"] <= diagnostics["answerFrame"]
        assert diagnostics["answerFrame"] <= diagnostics["finalFrame"]
        assert not seen.get("unexpected") and seen["echo"] <= seen["visible"] <= seen["final"]
        assert len(hub.sent) == index + 1
        clock = hub.clock
        spans = {k: round((v-clock["if_post"])*1000) for k, v in clock.items()}
        spans["first_relay_ms"] = spans["if_first"] - spans.get("upstream_first", spans["upstream_final"])
        row = {"width": width, "case": case, "chrome_ms": seen, "browser_ms": diagnostics, "server_ms": spans}
        print(row, flush=True)
        rows.append(row)
        if case != "final":
            assert seen.get("prefix") and spans["if_first"] < spans["upstream_final"]
            assert ("status_check" not in spans) == (case == "bound")
            assert spans["final_check"] >= spans["upstream_final"]
        else:
            assert not seen.get("prefix") and spans["if_first"] >= spans["upstream_final"]
    expect(page.locator(".message.assistant")).to_have_count(4)
    assert not errors, errors
    page.screenshot(path=OUT/f"stream-{width}.png")
    ctx.close()
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    result = []
    with ExitStack() as stack:
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(channel="chrome", headless=True)
        stack.callback(browser.close)
        for width in (390, 1280):
            with ExitStack() as run:
                test = AIChatContractTests()
                test.setUp()
                run.callback(test.tearDown)
                key = secrets.token_hex(32)
                hub = DelayedCoach(key)
                port = run.enter_context(serve(hub.app))
                os.environ.update(IF_CHAT_BACKEND="agenthub", IF_COACH_TOKEN=key,
                                  IF_COACH_LOOPBACK_PORT=str(port))
                # Uvicorn's auto-detection treats a bound method as ASGI 2.
                async def observe(scope, receive, send, target=hub):
                    await target.site(scope, receive, send)

                origin = f"http://127.0.0.1:{run.enter_context(serve(observe))}"
                result.extend(check(browser, origin, test, hub, width))
    (OUT/"stream.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
