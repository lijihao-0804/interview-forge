"""Run python -B -m tests.coach_gateway_browser. Only synthetic users and loopback HTTP.

The standalone glyph probe also works with a separately authorized development
service. This command never loads its connection data or calls a model.
"""
import json
import os
import secrets
import sqlite3
import time
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.coach_latency_browser import LEAD, TAIL, DelayedCoach
from tests.coach_voice_browser import open_browser_context, serve, sync_playwright
from tests.test_ai_chat import AIChatContractTests
from tests.test_coach_takeover import old_receipt

OUT = Path("output/playwright/coach-voice/gw4")
PROBE = Path(__file__).with_name("coach_glyph_probe.js").read_text(encoding="utf8")
QUESTION = "LRU 缓存中读取已存在的键，为什么会影响淘汰顺序？请用一句话说明。"
FOLLOW = "沿用刚才的缓存例子，读取后哪一个键更晚被淘汰？只用文字。"


def one(page, hub, width, index, case, question):
    page.locator("#send:enabled").wait_for()
    page.evaluate("performance.clearResourceTimings()")
    page.evaluate(PROBE, {"index": index, "expected": LEAD[0]})
    hub.clock = {}
    hub.scenario = case
    field = page.locator("#messageInput")
    field.fill(question)
    with page.expect_response(lambda r: r.url.endswith("/stream")) as stream:
        if width == 390:
            page.locator("#send").click()
        else:
            field.press("Enter")
    response = stream.value
    assert response.status == 200 and response.headers["x-accel-buffering"] == "no"
    assert "content-encoding" not in response.headers
    assert not any(h.startswith("x-agenthub-") for h in response.headers)
    page.wait_for_function("window.coachPaint?.final != null")
    page.wait_for_function("performance.getEntriesByType('resource').some(e=>e.name.endsWith('/stream')&&e.responseEnd)")
    http = page.evaluate("""() => {
      const r=performance.getEntriesByType('resource').find(e=>e.name.endsWith('/stream'));
      return {ttfb_ms:Math.round(r.responseStart-r.requestStart), protocol:r.nextHopProtocol,
              plain:r.encodedBodySize===r.decodedBodySize};
    }""")
    seen = page.evaluate("coachPaint")
    dt = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
    assert http["plain"] and http["ttfb_ms"] >= 0
    assert dt["echoFrame"] <= dt["answerFrame"] <= dt["finalFrame"]
    assert seen["submit"] <= seen["echo"] <= seen["visible"] <= seen["final"]
    # Even the final-only path may deliver the authoritative delta and the
    # receipt on different animation frames. Verify its origin on the server.
    if case != "final":
        assert seen["streaming"]
    assert dt["dispatch"] <= dt["headers"] <= dt["start"] <= dt["firstDelta"] <= dt["firstContent"] <= dt["done"]
    assert dt["answerFrame"] >= dt["firstContent"]
    if case == "split":
        assert not seen.get("openerOnly") and dt["answerFrame"] < dt["done"]
    clock = hub.clock
    assert ("status_check" in clock) == (case in ("legacy", "final"))
    assert clock["final_check"] >= clock["upstream_final"]
    if case != "final":
        assert clock["if_first"] < clock["upstream_final"]
    else:
        assert "upstream_first" not in clock and clock["if_first"] >= clock["upstream_final"]
    bubble = page.locator(".message.assistant .bubble").nth(index)
    expected = ("**" + LEAD + "**" if case == "split" else LEAD) + TAIL
    assert bubble.evaluate("b=>b._rawText") == expected
    assert bubble.inner_text().strip() == LEAD + TAIL
    return {
        "width": width, "case": case, "http": http, "action_ms": seen, "site_ms": dt,
        "if_from_post_ms": {k: round(1000 * (v - clock["if_post"]), 2) for k, v in clock.items()},
    }


def usage(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        return conn.execute("SELECT COALESCE(SUM(used), 0) FROM ai_chat_daily_quota").fetchone()[0]


def stop_waiting(page, hub, db, *, visible=False):
    """Stop before or after a visible delta. No pending card or additional request."""
    hub.clock = {}
    hub.scenario = "pause-visible" if visible else "pause"
    before = page.locator(".message.assistant").count()
    prior_used = usage(db)
    count = len(hub.sent)
    page.locator("#messageInput").fill("请再说明一次。")
    page.locator("#send").click()
    page.wait_for_function("window.__interviewForgeStreamDiagnostics.timings?.start != null")
    for _ in range(60):
        if "paused" in hub.clock:
            break
        page.wait_for_timeout(20)
    assert "paused" in hub.clock
    page.wait_for_timeout(100)
    assert usage(db) == prior_used + 1
    if visible:
        page.wait_for_function("'answerFrame' in window.__interviewForgeStreamDiagnostics.timings")
    else:
        assert not page.evaluate("'answerFrame' in window.__interviewForgeStreamDiagnostics.timings")
    assert page.locator(".message.assistant .bubble").last.text_content() == (LEAD if visible else "")
    page.locator("#stop").click()
    page.wait_for_function("document.querySelector('#error').textContent.includes('已停止生成，额度已退回')")
    page.locator("#send:enabled").wait_for()
    assert page.locator(".message.assistant").count() == before and len(hub.sent) == count+1
    assert "closed" in hub.clock and "cancel" in hub.clock
    assert usage(db) == prior_used
    return {"ended": True, "no_body": not visible, "refunded": True, "extra_posts": len(hub.sent) - count - 1}


def empty_boundary(page, hub, db, width, folder):
    cases = []
    before = page.locator(".message.assistant").count()
    prior_used = usage(db)
    for case in ("control-only", "lost-final", "broken-view"):
        count = len(hub.sent)
        hub.scenario, hub.clock = case, {}
        page.locator("#messageInput").fill(QUESTION)
        with page.expect_response(lambda r: r.url.endswith("/stream")) as stream:
            page.locator("#send").click()
        assert stream.value.status == 200
        if case != "broken-view":
            page.wait_for_function("document.querySelector('#error').textContent.includes('未收到有效正文，额度已退回')")
            if case == "lost-final":
                assert "status_check" in hub.clock and "final_check" in hub.clock
        else:
            before += 1
            prior_used += 1
            page.wait_for_function("text => Array.from(document.querySelectorAll('.assistant .bubble')).at(-1)?._rawText === text",
                                   arg=LEAD + TAIL)
        page.locator("#send:enabled").wait_for()
        # Chrome can discard a streaming response once the reader cancels
        # at the terminal event. Check the same bytes at the ASGI boundary.
        raw = hub.site_events.decode("utf8")
        assert not any(unsafe in raw for unsafe in ("internal-only", "[[ui:", "not-a-component"))
        assert ("event: message.done" in raw) == (case == "broken-view")
        assert ("event: message.delta" in raw) == (case != "control-only")
        assert page.locator("#retryTurn").is_hidden() and len(hub.sent) == count + 1
        assert page.locator(".message.assistant").count() == before and usage(db) == prior_used
        page.screenshot(path=folder/f"{width}-{case}.png")
        cases.append(case)
    return {"cases": cases, "stop_visible": stop_waiting(page, hub, db, visible=True)}


def fact_boundary(page, hub, width, folder):
    equations = ("2 * 3 * 4 = 24", "2*3*4 = 24", "2**3 + 4**2 = 24", ">= 12 ms",
                 "> 5 毫秒", "- 0.5 °C", "+ 2.5 μs", "不能推出 p99 <= 20 ms。")
    body = "\n".join(equations) + "\n\n## C#\n42. 条件\n\n> 引用\n\n**结论**：*否*。"
    long = "前提是 x != 0 且 n <= 4。\n" * 500 + "末项仍是 -3.25 °C，不是 3.25 °C。"
    start = len(hub.sent)
    # GET reversed the tentative condition. The stale prefix must not be
    # concatenated with the official reply or trigger another model call.
    hub.scenario, hub.clock = "corrected", {}
    page.locator("#messageInput").fill("仅知道均值，能推出最坏耗时吗？")
    with patch.multiple("tests.coach_latency_browser", LEAD="能推出", TAIL="最坏耗时。"):
        page.locator("#send").click()
        page.wait_for_function("() => Array.from(document.querySelectorAll('.assistant .bubble.streaming')).at(-1)?.textContent === '能推出'")
        page.locator("#send:enabled").wait_for()
    assert page.locator(".message.assistant .bubble").last.inner_text() == "不能推出最坏耗时。"
    page.wait_for_function("window.__interviewForgeStreamDiagnostics.timings.recoveredFrame != null")
    timing = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
    assert timing["recoveredFrame"] >= timing["recovered"] >= timing["answerFrame"]
    assert "done" not in timing and "finalFrame" not in timing
    assert len(hub.sent) == start + 1
    for count, answer in enumerate(("0", "否", long, body), 1):
        hub.scenario, hub.clock = "bound", {}
        page.locator("#messageInput").fill("请按原单位核对条件。")
        with patch.multiple("tests.coach_latency_browser", LEAD=answer[:4], TAIL=answer[4:]):
            with page.expect_response(lambda r: r.url.endswith("/stream")) as stream:
                page.locator("#send").click()
            assert stream.value.status == 200
            page.locator("#send:enabled").wait_for()
        bubble = page.locator(".message.assistant .bubble").last
        assert bubble.evaluate("el => el._rawText") == answer
        assert len(hub.sent) == start + 1 + count

    for phase in ("final", "history"):
        if phase == "history":
            page.reload()
            page.locator("#send:enabled").wait_for()
        bubbles = page.locator(".message.assistant .bubble")
        assert bubbles.nth(-5).inner_text() == "不能推出最坏耗时。"
        assert [bubbles.nth(i).inner_text() for i in (-4, -3, -2)] == ["0", "否", long]
        last = bubbles.last
        assert last.inner_text().splitlines()[:len(equations)] == list(equations)
        assert last.locator("h2").inner_text() == "C#"
        assert last.locator("li").get_attribute("value") == "42"
        assert last.locator("blockquote").inner_text() == "引用"
        assert last.locator("strong").inner_text() == "结论" and last.locator("em").inner_text() == "否"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        last.scroll_into_view_if_needed()
        page.screenshot(path=folder/f"{width}-conditions-{phase}.png")
    # Exercise the actual selection collector on a public route without
    # reading a learner's own pages or sending the selection over the network.
    assert page.evaluate(r"""() => {
        const path = location.href, pre = document.createElement("pre");
        const read = window.InterviewForgeAI.getPageContext, range = getSelection();
        function select(text) {
          pre.textContent = text;
          range.selectAllChildren(pre);
          return read()?.selected_text;
        }
        document.body.append(pre);
        try {
          const snippet = "    if n != 0:\n        return 1\n    return -1";
          if (select(snippet) !== undefined) return false;
          history.replaceState(null, "", "/guide.html");
          const edge = "🌐".repeat(2000);
          const head = "a".repeat(989) + "🌐".repeat(8), tail = "🌐".repeat(995) + "不成立";
          return select(snippet) === snippet && select(edge) === edge &&
                 select(head + "b".repeat(10) + tail) === head + " […] " + tail;
        } finally {
          range.removeAllRanges();
          pre.remove();
          history.replaceState(null, "", path);
        }
    }""")
    assert len(hub.sent) == start + 5
    return {"answers": 5, "long_chars": len(long), "history": True, "selection": True, "corrected": True}


@contextmanager
def gateway(browser, width, historical=False):
    with ExitStack() as stack:
        test = AIChatContractTests()
        test.setUp()
        stack.callback(test.tearDown)
        if historical:
            # Seed a local receipt without starting a model or migrating personal history.
            with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
                sid = test.client.post("/api/chat/sessions", json={}).json()["id"]
            assert not sid.startswith("coach_")
            seed = SimpleNamespace(site=test, db=test.users_dir/"ChatAlice"/"hot100-study.db")
            old_receipt(seed, sid, "仅保留在旧历史中的合成占位", "local-fixture")
        key = secrets.token_hex(32)
        hub = DelayedCoach(key)
        port = stack.enter_context(serve(hub.app))
        assert port not in (18084, 18184)
        stack.enter_context(patch.dict(os.environ, IF_CHAT_BACKEND="agenthub", IF_VOICE_ENABLED="0",
                                       IF_COACH_TOKEN=key, IF_COACH_LOOPBACK_PORT=str(port)))

        async def local(scope, receive, send):
            await hub.site(scope, receive, send)

        origin = f"http://127.0.0.1:{stack.enter_context(serve(local))}"
        ctx = open_browser_context(browser, origin, test, width)
        stack.callback(ctx.close)
        ctx.add_init_script("window.__INTERVIEW_FORGE_STREAM_DIAGNOSTICS__=true")
        page = ctx.new_page()
        page.set_default_timeout(9000)
        errors = []
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        page.goto(origin+"/pages/ai-assistant.html", wait_until="domcontentloaded")
        page.locator("#send:enabled").wait_for()
        assert not hub.binds
        assert page.locator(".message.assistant").count() == int(historical)
        yield page, hub, test.users_dir/"ChatAlice"/"hot100-study.db"
        assert not errors
    assert not test.auth_db.exists()


def exercise(browser, width, historical, folder):
    with gateway(browser, width, historical) as (page, hub, db):
        rows = []
        cases = ("bound", "bound") if historical else ("bound", "split", "legacy", "final")
        cancel_check = None
        for i, case in enumerate(cases):
            if historical and i == 1:
                cancel_check = stop_waiting(page, hub, db)
            r = one(page, hub, width, i+int(historical), case, FOLLOW if i else QUESTION)
            r.update(migrated_history=historical, first_turn=i == 0)
            if cancel_check:
                r["prior_cancel"] = cancel_check
            assert len(hub.sent) == i+1+int(bool(cancel_check)) and len(hub.binds) == 1
            assert hub.questions[-1] == (FOLLOW if i else QUESTION)
            rows.append(r)
            print(width, historical, case, r["http"]["ttfb_ms"], r["action_ms"]["visible"],
                  r["site_ms"].get("answerFrame"), flush=True)
        if not historical:
            rows[-1]["empty_boundary"] = empty_boundary(page, hub, db, width, folder)
            rows[-1]["fact_boundary"] = fact_boundary(page, hub, width, folder)
        page.screenshot(path=folder/f"{width}-{'history' if historical else 'new'}.png")
    return rows


def wrapped(browser, width):
    # Deliberately deliver an entire tall paragraph as one chunk. The first
    # character must be above the viewport while the last one really is visible.
    result = []
    with gateway(browser, width) as (page, hub, _):
        long = "记录各个工位的每日工作进度。" * 156
        for scenario in ("bound", "final"):
            hub.scenario, hub.clock = scenario, {}
            with patch.multiple("tests.coach_latency_browser", LEAD=long, TAIL="完成。"):
                page.locator("#messageInput").fill("请提供一份分区例行核查说明。")
                with page.expect_response(lambda r: r.url.endswith("/stream")) as response:
                    page.locator("#send").click()
                assert response.value.status == 200
                page.locator("#send:enabled").wait_for()
                page.wait_for_function("window.__interviewForgeStreamDiagnostics.timings.finalFrame != null")
            bubble = page.locator(".message.assistant .bubble").last
            assert bubble.inner_text() == long + "完成。"
            visible = bubble.evaluate("""el => {
              const n=el.querySelector('p').firstChild, a=document.querySelector('#messages').getBoundingClientRect();
              function check(i){
                const r=new Range(); r.setStart(n,i); r.setEnd(n,i+1);
                const q=r.getBoundingClientRect(), x=q.x+q.width/2, y=q.y+q.height/2;
                return y>a.top && y<a.bottom && el.contains(document.elementFromPoint(x,y));
              }
              return [check(0),check(n.length-2)];
            }""")
            assert visible == [False, True]
            t = page.evaluate("window.__interviewForgeStreamDiagnostics.timings")
            assert t["firstContent"] <= t["answerFrame"] <= t["finalFrame"]
            if scenario == "bound":
                assert t["answerFrame"] < t["done"]
            result.append({"width": width, "case": scenario, "site_ms": t})
        assert len(hub.sent) == 2
    return result


def main():
    assert __debug__
    folder = OUT/time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    print(folder, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--disable-background-networking", "--no-proxy-server"])
        try:
            rows = []
            for width in (1280, 390):
                for historical in (False, True):
                    rows.extend(exercise(browser, width, historical, folder))
            paragraphs = [r for w in (1280, 390) for r in wrapped(browser, w)]
            result = {"chrome": browser.version, "upstream": "local stub", "rows": rows, "wrapped": paragraphs}
            (folder/"timing.json").write_text(json.dumps(result, indent=2), encoding="utf8")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
