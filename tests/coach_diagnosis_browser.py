"""Local only: python -B -m tests.coach_diagnosis_browser (Chrome, IF and loopback Coach)."""
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from unittest.mock import patch

from interview_forge.services.auth import create_session, create_user
from tests.coach_gateway_browser import OUT, gateway, sync_playwright, usage
from tests.test_ai_chat import parse_sse


QUOTE = "> 请求耗时 90 ms。\n> 没有等待分布。\n不能证明是数据库慢。\n\n7. 核对队列。\n8. 检查采样。"
SAMPLE = "```text\n    x != 0 && n <= 4\n    $x^2$ < 12\n```"
DETAIL = "静态材料如下。\n\n````markdown\n" + SAMPLE + "\n````\n\n没有运行。"
COUNTER = "反例是 98 个 10 ms 和 2 个 510 ms。均值是 20 ms，不能推出 p99 不超过 40 ms。"
EXCERPT = "只观察到重试增加，不能判定重复扣款。"


def seed(db):
    # Put the cited message beyond typical 20/50/100-row history windows.
    with closing(sqlite3.connect(db)) as conn, conn:
        sid, = conn.execute("SELECT id FROM chat_sessions").fetchone()
        sql = "INSERT INTO chat_messages(session_id,role,content,metadata_json,created_at) VALUES(?,?,?,?,datetime('now'))"
        mid = conn.execute(sql, (sid, "user", "📌 " + EXCERPT, "{}")).lastrowid
        source = dict(message_id=mid, offset=2, length=len(EXCERPT), sha256=hashlib.sha256(EXCERPT.encode()).hexdigest())
        conn.execute(sql, (sid, "assistant", "待核实。", json.dumps({"history_sources": [source]})))
        conn.executemany(sql, [(sid, role, f"历史 {i}", "{}") for i in range(51) for role in ("user", "assistant")])


def check(browser, width, folder):
    with gateway(browser, width) as (page, hub, db):
        origin = page.evaluate("location.origin")
        seed(db)
        page.reload()
        page.locator("#send:enabled").wait_for()
        answers = page.locator(".message.assistant .bubble")
        assert answers.count() == 52
        with page.expect_response(lambda r: "/excerpt?" in r.url) as excerpt:
            page.locator(".history-source summary").click()
        assert excerpt.value.status == 200
        page.wait_for_function("s => document.querySelector('.history-source blockquote').textContent === s", arg=EXCERPT)
        page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
            value: {writeText: async text => {window.copied = text}}
        })""")

        def send(prompt, lead, tail="", *, step=None, conflict=False):
            hub.scenario = "corrected" if conflict else "layer" if step else "bound"
            hub.expected_step, hub.clock = step, {}
            page.locator("#messageInput").fill(prompt)
            if step:
                page.locator("#coachLevel").select_option(step)
            before = len(hub.sent)
            with patch.multiple("tests.coach_latency_browser", LEAD=lead, TAIL=tail):
                with page.expect_response(lambda r: r.url.endswith("/stream")) as stream:
                    page.locator("#send").click()
                assert stream.value.status == 200
                page.wait_for_function("s => Array.from(document.querySelectorAll('.bubble.streaming')).at(-1)?.textContent === s", arg=lead)
                if conflict:
                    page.locator("#retryTurn:visible").wait_for()
                else:
                    page.locator("#send:enabled").wait_for()
                    assert answers.last.evaluate("e => e._rawText") == lead + tail
            assert hub.questions[-1] == prompt and len(hub.sent) == before + 1
            return stream.value.request

        send("请详解这段静态材料的范围和限制。", DETAIL[:4], DETAIL[4:])
        assert answers.last.locator("pre code").text_content() == SAMPLE
        send("请给我一个提示。", "先看证据。", step="orient")
        send("请再给我一个提示。", "区分事实和推断。", step="key")
        send("只回答能否推出结论，不要扩展。", "不能。")
        assert answers.last.inner_text() == "不能。"
        send("请给出一个具体的数字反例。", COUNTER[:6], COUNTER[6:])
        req = send("请诊断项目延迟，分别标明现有证据和待核实项。", QUOTE[:5], QUOTE[5:])
        page.locator(".assistant .copy-reply").last.click()
        assert page.evaluate("window.copied") == QUOTE.replace("\n\n", "\n")
        replay = page.request.post(req.url, headers={"Origin": origin}, data=req.post_data_json)
        frames = parse_sse(replay.text())
        assert replay.status == 200 and frames[-1][0] == "message.done"
        assert "".join(p["delta"] for k, p in frames if k == "message.delta") == QUOTE
        assert len(hub.sent) == usage(db) == 6
        page.route("**/requests/*", lambda r: r.fulfill(status=503, json={"error": "offline"}))
        send("能否直接判定是锁竞争？", "能断定是锁竞争。", "请先对照等待时间。", conflict=True)
        assert answers.count() == 58 and not page.locator(".bubble.streaming").count()
        assert "能断定是锁竞争" not in page.locator("#messages").inner_text()
        page.screenshot(path=folder/f"checking-{width}.png")
        page.unroute("**/requests/*")
        page.locator("#retryTurn").click()
        for phase in ("recovered", "history"):
            if phase == "history":
                page.reload()
            page.locator("#send:enabled").wait_for()
            assert answers.count() == 59 and answers.first.inner_text() == "待核实。"
            assert answers.nth(-7).locator("pre code").text_content() == SAMPLE
            assert answers.nth(-7).inner_text().endswith("没有运行。")
            assert page.locator(".coach-level-tag").all_text_contents() == ["提示层级 · 方向", "提示层级 · 关键思路"]
            assert [answers.nth(i).inner_text() for i in (-6, -5, -4, -3)] == [
                "先看证据。", "区分事实和推断。", "不能。", COUNTER,
            ]
            assert answers.nth(-2).locator("blockquote").inner_text() == "请求耗时 90 ms。\n没有等待分布。"
            assert answers.last.inner_text() == "不能断定是锁竞争。请先对照等待时间。"
            assert len(hub.sent) == usage(db) == 7
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=folder/f"{phase}-{width}.png")
        other = create_user("OtherReader", "fixture-only")
        page.context.add_cookies([dict(url=origin, name="forge_session", value=create_session(int(other["id"])), httpOnly=True)])
        assert page.request.get(excerpt.value.url).status == 404
        assert page.request.get(req.url.removesuffix("/stream") + "/messages").status == 404
        hub.scenario = "forbidden"
        denied = page.request.post(req.url, headers={"Origin": origin}, data=req.post_data_json)
        assert denied.status == 404 and "监控" not in denied.text() and QUOTE[:5] not in denied.text()
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        page.locator(".message.assistant").last.wait_for(state="detached")
        page.locator("#send:enabled").wait_for()
        assert not answers.count() and len(hub.sent) == usage(db) == 7
        print(width, "7 turns, 1 replay, 118 messages, status recovery, 3 denials and account switch passed", flush=True)


def main():
    assert __debug__
    folder = OUT / time.strftime("diagnosis-%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    print(folder, flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True,
                                     args=["--disable-background-networking", "--no-proxy-server"])
        try:
            for width in (1280, 390):
                check(browser, width, folder)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
