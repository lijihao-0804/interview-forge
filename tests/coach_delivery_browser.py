"""Local-only fixtures for python -m tests.coach_eval_v3_browser --delivery."""

from unittest.mock import patch

from playwright.sync_api import expect

from tests import coach_latency_browser
from tools.if_eval_v3 import browser
from tools.if_eval_v3.batch import require


def network():
    # Chain with reverse zero-cost edges and two expensive shortcuts.
    edges = (
        [[i, i + 1, 1] for i in range(7)]
        + [[i + 1, i, 0] for i in range(7)]
        + [[0, 7, 55], [0, 6, 32]]
    )
    steps = []
    for i in range(8):
        distances = [j if j <= i + 1 else {6: 32, 7: 55}.get(j) for j in range(8)]
        parents = [
            None if not d else j - 1 if j <= i + 1 else 0
            for j, d in enumerate(distances)
        ]
        steps.append({"node": i, "distances": distances, "parents": parents})
    return {
        "type": "graph",
        "title": "联络图",
        "nodes": [f"第{i}区联络中心轮值小组" for i in range(8)],
        "start": 0,
        "edges": edges,
        "steps": steps,
    }


def prepare(stack, hub):
    table = {
        "type": "table",
        "title": "巡检批次",
        "columns": ["环节", "备注", "计划时刻", "数量", "结束条件"],
        "rows": [
            [f"第{i}组" + "分区资料校核" * 7, "备注" * 32, "周一上午", i, "交付" * 30]
            for i in range(8)
        ],
    }
    sequence = {
        "type": "sequence",
        "title": "交付节点",
        "items": [str(i) + "复查待处理登记资料" * 3 for i in range(12)],
        "active": 11,
    }
    trace = {
        "type": "trace",
        "title": "分配",
        "frames": [
            {
                "caption": f"检查第{i}个分区",
                "cells": [f"分区{j}" + "工序" * 9 for j in range(12)],
                "active": i,
            }
            for i in [11, 0, 8]
        ],
    }
    bars = {
        "type": "bars",
        "title": "月结",
        "labels": [f"西侧{i}号" + "盘点" * 10 for i in range(10)],
        "values": [-999999, 0, 999999, 5, -3, 2, 14, -8, 45, 23],
    }
    hub.views = {
        "请将巡检批次列成可以逐行点击的表格，并附步骤条和联络图。正文一句话。": [
            table,
            sequence,
            network(),
        ],
        "不需要过多说明；请绘制柱状图并逐步演示分配过程。": [bars, trace],
        "分区路线的有向图请按通行代价画出来，按最短路逐步播放。另附一句话。": [network()],
        "复查次序分成十二项，希望能逐个点选。分配状态也能逐帧前进和后退。配文只写一句话。": [sequence, trace],
    }
    stack.enter_context(
        patch.object(coach_latency_browser, "TAIL", "检查每个分区的交付记录。" * 80)
    )
    original = browser.text_round

    def exercise(page, peer, origin, name, lookup, case, dest, evidence, sent):
        cards = page.locator(".teach-reply > .coach-unit-card")
        original(page, peer, origin, name, lookup, case, dest, evidence, sent)
        require(evidence["peer_history_denied"] and evidence["peer_receipt_denied"], "isolation")
        require(evidence["replay_identical"], "duplicate")
        require(evidence["timings_ms"]["renderFrame"] == evidence["first_component"]["ms"], "clock")
        require(not evidence["first_component"]["revealed"], "not_visible_on_delivery")
        # Only the live stream has _rawText. Compare the user-facing Markdown
        # projection across refresh after the original ledger check above.
        bubble = page.locator(".message.assistant .bubble")
        visible = bubble.inner_text()
        require(visible.strip(), "empty")
        for i, state in enumerate(evidence["components"]):
            for phase in ("before", "after"):
                require(state[phase + "_visible"]["full"], "clipped")
                if state["type"] == "table":
                    row = evidence["interactive_view"]["blocks"][i]["rows"][state[phase]]
                    require(state[phase + "_visible"]["row"] == list(map(str, row)), "wrong_row")
                require((dest / f"block-{i}-{phase}.png").exists(), "screenshot")
            require(
                state["before_visible"]["selected"]
                != state["after_visible"]["selected"],
                "stale",
            )
        require(
            page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
            "overflow",
        )
        if cards.first.get_attribute("data-kind") == "table":
            verify_playback(page, cards)
        page.reload(wait_until="domcontentloaded")
        page.locator("#send:enabled").wait_for()
        expect(cards).to_have_count(len(evidence["components"]))
        for i, state in enumerate(evidence["components"]):
            card = cards.nth(i)
            if state["type"] in browser.PICKS:
                expect(
                    card.locator("button[aria-pressed]").nth(state["before"])
                ).to_have_attribute("aria-pressed", "true")
            else:
                expect(card.locator(".coach-seek")).to_have_value("0")
        require(bubble.inner_text() == visible, "history")

    stack.enter_context(patch.object(browser, "text_round", exercise))
    return [("ui", prompt) for prompt in hub.views for _ in range(2)]


def verify_playback(page, cards):
    grid = cards.first
    grid.locator("button[aria-pressed=true]").press("End")
    last = grid.locator("button[aria-pressed]").last
    expect(last).to_have_attribute("aria-pressed", "true")
    require(
        last.evaluate(
            "e=>e.getBoundingClientRect().bottom<=e.closest('.coach-scroll').getBoundingClientRect().bottom"
        ),
        "row",
    )
    body = grid.locator(".coach-scroll")
    require(body.evaluate("e=>e.scrollWidth>e.clientWidth && e.scrollTop>0"), "scroll")
    body.evaluate("e=>e.scrollLeft=e.scrollWidth")
    grid.get_by_role("button", name="重放").click()
    expect(grid.locator("button[aria-pressed]").first).to_have_attribute(
        "aria-pressed", "true"
    )
    require(body.evaluate("e=>e.scrollTop===0 && e.scrollLeft>0"), "rewind")
    grid.get_by_role("button", name="暂停").click()
    sequence = cards.nth(1)
    sequence.get_by_role("button", name="复位").click()
    expect(sequence.locator("button[aria-pressed]").last).to_have_attribute(
        "aria-pressed", "true"
    )
    graph = cards.nth(2)
    graph.locator(".coach-seek").press("End")
    expect(graph.locator("tr[aria-current] td").first).to_have_text("7")
    graph.get_by_role("button", name="重放").click()
    expect(graph.locator(".coach-seek")).to_have_value("0")
    expect(graph.locator(".coach-seek")).to_have_value("1")
    graph.get_by_role("button", name="暂停").click()
    graph.get_by_role("button", name="重置").click()
    expect(graph.locator(".coach-seek")).to_have_value("0")
    expect(page.locator(".teach-reply")).to_have_count(1)
