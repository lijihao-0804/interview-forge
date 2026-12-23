"""Offline real-Chrome coverage for truncation, formatting, history and original-key replay."""

import json
import os
import secrets
from contextlib import ExitStack
from unittest.mock import patch

from tests import coach_latency_browser as latency
from tests.coach_voice_browser import SHOTS
from tests.test_ai_chat import parse_sse

OUT = SHOTS / "v6"
# Exercise column separators in inline code, escaped pipes and a malformed wide row.
LEAD = "    示例开头\u0085甲\u2028乙\u2029丙"
TAIL = (
    "\n\n| 条件 | 结论 |\n| --- | --- |\n"
    "| `a || b` | 条件末列 |\n| 左\\|右 | 转义末列 |\n| 非规范 | 中间 | 额外末列 |\n\n"
    + "检查边界，保留解释和反例。\n" * 1000
    + "\n```python\nif valid:\n    return result\n```\n\n末尾校验标记。\n"
)


def exercise(browser, origin, test, hub, width):
    ctx = latency.open_browser_context(browser, origin, test, width)
    page = ctx.new_page()
    page.set_default_timeout(8500)
    page.goto(origin + "/pages/ai-assistant.html")
    page.locator("#send:enabled").wait_for()
    if hub.sent:
        page.locator("#quickNew").click()
        page.locator("#messages:empty").wait_for(state="attached")
    page.locator("#send:enabled").wait_for()
    field = page.locator("#messageInput")
    latency.expect(field).to_be_enabled()
    field.focus()
    probe = "测" * 12000 + "完"
    page.keyboard.insert_text(probe)
    kept = field.input_value() == probe
    assert kept
    count = len(hub.sent)
    page.locator("#send").click()
    latency.expect(page.locator("#error")).to_contain_text("12000")
    assert field.input_value() == probe and len(hub.sent) == count
    field.fill("")
    page.keyboard.insert_text("测" * 11999 + "🌱")
    astral = field.input_value().endswith("🌱")
    question = "为什么浏览器会提示连接超时？请从原理到实现逐步解释并给出反例。"
    field.fill(question)
    hub.scenario = "bound"
    sent = len(hub.sent)
    with page.expect_request(lambda req: req.url.endswith("/stream")) as req:
        field.press("Enter")
    bubble = page.locator(".message.assistant .bubble")
    # The first literal UTF-8 delta must arrive before the delayed final GET.
    page.wait_for_function("""lead => {
        const el = document.querySelector('.message.assistant .bubble');
        return el?.classList.contains('streaming') && el._rawText === lead && el.textContent.includes('丙');
    }""", arg=LEAD)
    latency.expect(bubble).to_contain_text("末尾校验标记")
    page.wait_for_function("document.querySelector('#status').dataset.phase==='ready'")
    assert bubble.evaluate("el=>el._rawText") == LEAD + TAIL
    assert bubble.locator("pre code").text_content() == "if valid:\n    return result"
    content = bubble.text_content()
    tokens = ["条件末列", "转义末列", "额外末列", "a || b", "左|右"]
    present = [t in content for t in tokens]
    request = req.value
    assert request.post_data_json["message"] == question
    assert request.post_data_json.get("study_mode", "auto") == "auto"
    history = ctx.request.get(request.url.removesuffix("/stream") + "/messages").json()["items"]
    assert len(history) == 2 and history[0]["content"] == question
    saved = history[1]["content"] == LEAD + TAIL
    replay = ctx.request.post(request.url, data=request.post_data_json, headers={"Origin": origin})
    events = parse_sse(replay.text())
    assert events[-1][0] == "message.done"
    assert "".join(p["delta"] for k, p in events if k == "message.delta") == LEAD + TAIL
    assert len(hub.sent) == sent + 1
    page.reload()
    latency.expect(bubble).to_contain_text("末尾校验标记")
    assert all((t in bubble.text_content()) == yes for t, yes in zip(tokens, present))
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    ctx.close()
    assert astral and saved and all(present)
    return {
        "width": width, "overlong_preserved": kept, "astral_preserved": astral, "cells": present,
        "history_exact": saved, "replay_exact": True, "unicode_streamed": True,
        "output_chars": len(LEAD + TAIL), "generated_once": True,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        stack.enter_context(patch.multiple(latency, LEAD=LEAD, TAIL=TAIL))
        test = latency.AIChatContractTests()
        test.setUp()
        stack.callback(test.tearDown)
        key = secrets.token_hex(32)
        hub = latency.DelayedCoach(key)
        port = stack.enter_context(latency.serve(hub.app))
        os.environ.update(IF_CHAT_BACKEND="agenthub", IF_COACH_TOKEN=key, IF_COACH_LOOPBACK_PORT=str(port))
        origin = f"http://127.0.0.1:{stack.enter_context(latency.serve(latency.app))}"
        browser = stack.enter_context(latency.sync_playwright()).chromium.launch(channel="chrome", headless=True)
        stack.callback(browser.close)
        rows = [exercise(browser, origin, test, hub, width) for width in (1280, 390)]
        print(rows)
        (OUT / "text-after.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
