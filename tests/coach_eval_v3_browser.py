"""Local operator smoke test. Requires a supplied 16 kHz synthetic speech clip.

python -m tests.coach_eval_v3_browser --wav <clip.wav>
--connection is only for an approved loopback synthetic AgentHub.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import sqlite3
import tempfile
import traceback
from contextlib import ExitStack, closing
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from playwright.sync_api import sync_playwright

from interview_forge.services.auth import create_user
from tests.coach_latency_browser import DelayedCoach
from tests.coach_voice_browser import AIChatContractTests, app, serve
from tools.if_eval_v3.batch import Refused, digest, persist, protect_new, require, run
from tools.if_eval_v3.browser import execute
from tools.if_eval_v3.receipts import Roster

GRAPH = "本机联调，请用柱状图展示布14、纸负6的库存增减"


# Local relay fixtures only. The mock checks the exact opt-in before accepting any PCM.
PROJECTS = (
    ("水务工程师", "模拟管网分区计量，按小时排查异常流量。", "怎样验证夜间异常？"),
    ("前端开发", "为模拟展柜制作触屏导览，断网时读取缓存。", "缓存过期如何处理？"),
    ("物流调度", "维护虚拟货场的装载顺序，处理临时插单。", "插单时如何保证优先级？"),
    ("测试工程师", "设计虚拟计价器的跨日场景。", "怎样验证跨日边界？"),
    ("数据分析", "分析虚拟温室内的湿度传感器偏差。", "如何排除传感器漂移？"),
    ("音频工程师", "模拟多教室播报系统，处理重复排程。", "如何处理重复播报？"),
)


def fake(key, wav):
    from tests.test_coach_components import EXAMPLE, SEQUENCE, TABLE
    from tests.test_coach_motion import GRAPH as NETWORK
    from tests.test_coach_motion import TRACE

    hub = DelayedCoach(key)
    hub.views = {
        GRAPH: [{"type": "bars", "title": "库存", "labels": ["布", "纸"], "values": [14, -6]}],
        "请用表格和步骤条展示阅读安排。": [TABLE, SEQUENCE],
        "请用图展示最短路径的变化。": [NETWORK],
        "请用动态数组演示移动零。": [EXAMPLE],
        "请逐步演示插入排序。": [TRACE],
        "请演示第146题并解释原理。": [{"type": "animation", "problem_id": 146}],
    }
    hub.scenario = "bound"

    async def audio(ws, result):
        await ws.send_json({"type": "transcript", "text": "开发录音"})
        reply = PROJECTS[len(hub.turns) - 1][2] if hub.practice_brief else "本机回复"
        await ws.send_json({"type": "answer", "text": reply})
        # Reuse an existing synthetic clip for playback. No TTS or physical microphone.
        from tools.if_eval_v3.batch import audio as source

        pcm = source(wav, digest(wav.read_bytes()))
        for i in range(0, min(len(pcm), 48000), 2400):
            await ws.send_bytes(pcm[i : i + 2400])
            await asyncio.sleep(0.025)
        done = {"type": "done", "intent": "tech", "text": reply}
        if hub.practice_brief:
            done["practice"] = {
                "round": 1,
                "focus": "scope",
                "evidence": 0,
                "finished": False,
                "advice": "continue",
            }
        await ws.send_json(done)

    hub.on_commit = audio

    @hub.app.middleware("http")
    async def view(request, call_next):
        if request.method == "GET" and hub.questions and hub.questions[-1] in hub.views:
            rid = request.url.path.split("/")[-1]
            if rid in hub.details:
                hub.details[rid][0]["interactive_view"] = {"v": 1, "blocks": hub.views[hub.questions[-1]]}
        return await call_next(request)

    return hub


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--connection", type=Path)
    parser.add_argument("--v4-output", action="store_true", help="Keep V4 loopback proofs separate from V3")
    parser.add_argument("--v5-output", action="store_true", help="Keep V5 loopback proofs in a separate directory")
    parser.add_argument("--terminal", action="store_true", help="Local failures and genuine streamed text")
    parser.add_argument("--wav", type=Path)
    parser.add_argument("--visibility", action="store_true", help="Local graphs after two text-only UI replies")
    parser.add_argument("--delivery", action="store_true", help="Local long compositions, playback and history")
    parser.add_argument("--spoken", action="store_true", help="Local transcript revisions and partial playback")
    parser.add_argument(
        "--controls", action="store_true", help="Only local mock upstream, exercise all widgets"
    )
    parser.add_argument(
        "--projects", action="store_true", help="Only local mock, six independent project interviews"
    )
    args = parser.parse_args()
    modes = (args.controls, args.projects, args.connection, args.visibility, args.delivery, args.spoken, args.terminal)
    require(sum(map(bool, modes)) <= 1, "mode")
    no_audio = args.visibility or args.controls or args.delivery or args.terminal
    require(no_audio or args.wav is not None, "wav")
    require(__debug__, "assertions")
    base = Path("output/if-eval-v4" if no_audio or args.spoken or args.v4_output else "output/if-eval-v3")
    if args.v5_output or args.terminal:
        base = Path("output/if-eval-v5")
    base.mkdir(exist_ok=True, parents=True)
    root = Path(tempfile.mkdtemp(prefix="local-", dir=base))
    protect_new(root)
    print(root.as_posix(), flush=True)
    with ExitStack() as stack:
        test = AIChatContractTests()
        test.setUp()
        stack.callback(test.tearDown)
        hub = None
        if args.connection:
            require(not (base / "dev-links.json").exists(), "proof_exists")
            info = json.loads(args.connection.read_text("utf-8-sig"))
            require(info["base_url"] == "http://127.0.0.1:18184", "origin")
            key, port = info["token"], 18184
            stack.enter_context(patch.dict(os.environ, IF_COACH_LEARNING_KEY=info["learning_key"],
                                           IF_VOICE_SOURCE_KEY=info["voice_source_key"]))
            del info
        else:
            key = secrets.token_hex(32)
            hub = fake(key, args.wav)
            port = stack.enter_context(serve(hub.app))
        stack.enter_context(
            patch.dict(
                os.environ,
                IF_CHAT_BACKEND="agenthub",
                IF_VOICE_ENABLED="1",
                IF_COACH_TOKEN=key,
                IF_COACH_LOOPBACK_PORT=str(port),
            )
        )
        accounts = [("ifev3_" + secrets.token_hex(9), secrets.token_hex(16)) for _ in range(2)]
        roster = Roster(
            test.auth_db,
            test.users_dir,
            tuple((create_user(name, password)["id"], name) for name, password in accounts),
        )
        url = "http://127.0.0.1:" + str(stack.enter_context(serve(app)))
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-background-networking", "--no-proxy-server", "--mute-audio"],
        )
        stack.callback(browser.close)
        if not no_audio:
            raw = args.wav.read_bytes()
            persist(root / "clip.wav", raw)
        prompts = [("text", "本机联调，解释一下数据库的事务。"), ("ui", GRAPH), ("voice", ""), ("voice", "")]
        if args.visibility:
            from tests import coach_latency_browser
            from tests.test_coach_motion import GRAPH as network

            prompt = "请用有向图演示从站点 A 出发的最短路。"
            hub.views = {prompt: [network]}
            prompts = [("ui", "请用图展示仓库库存。")] * 2 + [("ui", prompt)] * 2
            # One long paragraph pushes its first glyph above the graph.
            stack.enter_context(patch.object(coach_latency_browser, "LEAD", "先检查每条路的方向。"))
            stack.enter_context(patch.object(
                coach_latency_browser, "TAIL",
                "先检查各站能否抵达，再用最短的候选距离更新相邻站点，已确定的距离不需要重新处理。" * 32,
            ))
        if args.controls:
            prompts = [("ui", prompt) for prompt in hub.views] + [("ui", "演示一下两数之和怎么做的")]
        if args.delivery:
            from tests.coach_delivery_browser import prepare

            prompts = prepare(stack, hub)
        if args.projects:
            prompts = [("voice", "")] * len(PROJECTS)
        if args.spoken:
            from tests.coach_spoken_browser import prepare_spoken

            prepare_spoken(stack, hub, raw)
            prompts = [("voice", "")] * 4
        if args.terminal:
            from tests import coach_latency_browser

            stack.enter_context(patch.object(coach_latency_browser, "LEAD", "不一定。"))
            stack.enter_context(patch.object(coach_latency_browser, "TAIL",
                "若两个批次共用一台设备且每件耗时五分钟，十二件仍需六十分钟。分批还可能增加切换时间。"))
            scenarios = ["failed-control"] * 2 + ["escaped-control"] * 2 + ["split"] * 2
            prompts = [("ui", "请用表格展示两个班次的交接步骤。")] * 4
            prompts += [("text", "每小时处理十二件，分两批并行是否一定能缩短总时间？请给出反例和推导。")] * 2
        plan = []
        for i, (kind, prompt) in enumerate(prompts):
            spec = {"wav": "clip.wav", "sha256": digest(raw)} if kind == "voice" else {"prompt": prompt}
            if args.projects:
                role, material, _ = PROJECTS[i]
                spec["brief"] = {"role": role, "material": material, "style": "project"}
            plan.append({"case_key": str(uuid4()), "kind": kind, "width": (1280, 390)[i % 2], **spec})
        sha = persist(root / "plan.json", {"v": 3, "run_key": "joint", "cases": plan})

        def operate(case, dest, evidence):
            try:
                if args.terminal:
                    hub.scenario = scenarios[len(hub.sent)]
                if args.projects:
                    role, material, reply = PROJECTS[len(hub.turns)]
                    hub.practice_brief = {
                        "type": "interview",
                        "consent": True,
                        "role": role,
                        "material": material,
                        "style": "project",
                    }
                execute(browser, url, accounts, roster.read, case, dest, evidence)
                if args.projects:
                    canonical = json.dumps(
                        {"style": "project", "role": role, "material": material},
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode()
                    require(
                        evidence["brief_sha256"] == digest(canonical)
                        and evidence["brief_consent"] is True
                        and evidence["answer"] == reply
                        and hub.turns[-1]["opt_in"] == 1,
                        "scope",
                    )
            except Exception as exc:
                if isinstance(exc, Refused) and (
                    (args.visibility and str(exc) == "no_component")
                    or (args.spoken and str(exc) == "playback_incomplete")
                    or (args.terminal and str(exc) == "no_terminal")
                ):
                    raise
                print(
                    case.kind,
                    type(exc).__name__,
                    [
                        (Path(f.filename).name, f.lineno)
                        for f in traceback.extract_tb(exc.__traceback__)
                        if "playwright" not in f.filename
                    ],
                    flush=True,
                )
                raise

        rows = run(root, root / "plan.json", sha, operate)
        print([(r["kind"], r["status"], r.get("error")) for r in rows], flush=True)
        proof = json.loads((root / "batch-joint" / "proof.json").read_text("utf8"))
        persist(root / "proof.json", proof)
        with closing(sqlite3.connect(test.auth_db)) as db:
            for uid, _ in roster.accounts:
                for table in ("sessions", "coach_voice_panels"):
                    require(
                        not db.execute(f"SELECT 1 FROM {table} WHERE user_id=?", (uid,)).fetchone(), "revoke"
                    )
        if args.terminal:
            from tests.coach_terminal_browser import verify_terminal

            verify_terminal(root / "batch-joint", rows, proof, hub, roster)
            return
        if args.spoken:
            from tests.coach_spoken_browser import verify_spoken

            verify_spoken(root / "batch-joint", rows, proof, hub)
            return
        if args.visibility:
            require(len(rows) == len(proof) == len(hub.sent) == 4, "count")
            require([r.get("error") for r in rows] == ["no_component", "no_component", None, None], "outcomes")
            for idx, r in enumerate(rows):
                data = json.loads((root / "batch-joint" / r["case_key"] / "evidence.json").read_text("utf8"))
                require(data["peer_receipt_denied"] and data["replay_identical"], "isolation")
                if idx >= 2:
                    timings = data["timings_ms"]
                    require(data["status"] == "ok" and "finalFrame" not in timings, "fixture")
                    require(timings["renderFrame"] == data["first_component"]["ms"], "clock")
                    step = data["components"][0]
                    require(step["type"] == "graph" and step["after"] == step["before"] + 1, "step")
            return
        require(
            len(rows) == len(plan) == len(proof) + int(args.controls)
            and all(x["status"] == "ok" for x in rows),
            "incomplete",
        )
        require(
            len({x["conversation_id"] for x in proof}) == len(proof)
            and len({x["subject_id"] for x in proof}) == 2,
            "isolation",
        )
        if args.connection:
            os.link(root / "proof.json", base / "dev-links.json")
        if hub:
            expected = (0, 6) if args.projects else ((6, 0) if args.controls else (2, 2))
            if args.delivery:
                expected = (len(plan), 0)
            require((len(hub.sent), len(hub.requests)) == expected, "duplicate")


if __name__ == "__main__":
    main()
