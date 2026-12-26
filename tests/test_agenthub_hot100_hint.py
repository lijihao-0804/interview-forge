"""Contract for the single public MCP tool and the opt-in hint path."""
import asyncio
import json
import os
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch
from uuid import uuid4

from tests import test_ai_chat as chat, test_coach_turns as turns

from interview_forge.ai.chat import agenthub_hint as hints


class PublicHintTests(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.client = self.site.client
        os.environ.update(IF_HINT_MCP_TOKEN="t" * 40, IF_AGENTHUB_HINT_ENABLED="1")
        self.problem = hints.public_hot100_problem(146)
        self.page = dict(path="/" + self.problem["local_url"], title="LRU 缓存", page_type="problem", problem_id=146)
        self.body = dict(message="本题提示", study_mode="hint", client_request_id="hint.1", page_context=self.page)

    def session(self):
        return "/api/chat/sessions/" + self.client.post("/api/chat/sessions", json={}).json()["id"]

    def test_mcp_only_reads_known_public_fields(self):
        self.client.cookies.clear()
        path = "/mcp/learning"
        def call(args, **kwargs):
            body = {"jsonrpc": "2.0", "method": "tools/call", "id": 1,
                    "params": {"name": "get_problem", "arguments": args}}
            return self.client.post(path, json=body, **kwargs)
        self.assertEqual(call({}).status_code, 401)
        auth = {"Authorization": "Bearer " + "t" * 40}
        self.assertEqual(call({}, headers={**auth, "Origin": "https://other.invalid"}).status_code, 403)
        for args in [{"problem_id": True}, {"problem_id": "146"}, {"problem_id": 146, "user_db": "x"}]:
            self.assertEqual(call(args, headers=auth).json()["error"]["code"], -32602)
        self.assertTrue(call({"problem_id": 9999}, headers=auth).json()["result"]["isError"])
        data = call({"problem_id": 146}, headers=auth).json()["result"]["structuredContent"]
        self.assertEqual(set(data), {"problem_id", "title", "topic", "difficulty", "study_notes", "ref"})
        self.assertEqual(data["ref"], self.problem["ref"])

    def test_run_only_once_and_replay_then_normal_followup(self):
        base = self.session()
        output = {"ref": self.problem["ref"], "problem_id": 146, "hint": "如何快速定位最近用过的键？"}
        result = {"id": str(uuid4()), "status": "SUCCEEDED", "tool_call_count": 1,
                  "total_input_tokens": 25, "total_output_tokens": 14, "final_output": json.dumps(output)}
        with patch.object(hints, "_run", return_value=result) as run:
            for _ in range(2):
                events = chat.parse_sse(self.client.post(base + "/stream", json=self.body).text)
                self.assertEqual(events[-1][0], "message.done", events)
                self.assertEqual(events[-1][1]["usage"]["hint_backend"], "agenthub")
                self.assertEqual(events[-1][1]["usage"]["input_tokens"], 25)
                self.assertNotIn(result["id"], str(events))
            history = self.client.get(base + "/messages")
            self.assertEqual(len(history.json()["items"]), 2)
            self.assertNotIn(result["id"], history.text)
            with closing(sqlite3.connect(self.site.db)) as conn:
                self.assertEqual(conn.execute("SELECT SUM(used) FROM ai_chat_daily_quota").fetchone()[0], 1)
                metadata = conn.execute("SELECT metadata_json FROM chat_messages WHERE role='assistant'").fetchone()
                self.assertEqual(json.loads(metadata[0])["usage"]["hint_run_id"], result["id"])
                # Simulate a receipt stored before upstream IDs were removed.
                conn.execute("UPDATE chat_request_ledger SET result_json=json_set(result_json,"
                             "'$.done.usage.hint_run_id',?) WHERE client_request_id=?", (result["id"], "hint.1"))
                conn.commit()
            replay = self.client.post(base + "/stream", json=self.body)
            self.assertEqual(chat.parse_sse(replay.text)[-1], events[-1])
            self.assertNotIn(result["id"], replay.text)
            followup = {**self.body, "client_request_id": "hint.2"}
            text = self.client.post(base + "/stream", json=followup).text
            self.assertEqual(chat.parse_sse(text)[-1][1]["usage"]["backend"],"agenthub")
            self.assertEqual(len(self.site.hub.sent),1)
            run.assert_awaited_once_with(146)

    def test_unavailable_run_settles_without_retry(self):
        base = self.session()
        with patch.object(hints, "_run", side_effect=TimeoutError()) as run:
            for _ in range(2):
                events = chat.parse_sse(self.client.post(base + "/stream", json=self.body).text)
                self.assertEqual(events[-1][1]["usage"]["hint_backend"], "local_catalog")
                self.assertNotIn("InterviewForge", str(events))
            run.assert_awaited_once_with(146)

    def test_wrong_source_and_budget_never_start_another_run(self):
        bad = {"id": str(uuid4()), "status": "SUCCEEDED", "tool_call_count": 1,
               "final_output": json.dumps({"ref": "wrong", "problem_id": 146, "hint": "bad data"})}
        with patch.object(hints, "_run", return_value=bad) as run:
            events = chat.parse_sse(self.client.post(self.session() + "/stream", json=self.body).text)
            self.assertEqual(events[-1][1]["usage"]["hint_fallback"], "validation")
            with patch.object(hints, "consume_public_rate_limit", side_effect=RuntimeError()):
                events = chat.parse_sse(self.client.post(self.session() + "/stream", json=self.body).text)
                self.assertEqual(events[-1][1]["usage"]["hint_fallback"], "budget")
            run.assert_awaited_once_with(146)

    def test_fixed_request_only_contains_the_public_number(self):
        self.assertEqual(hints._public_request(146).replace("146", "1"), hints._public_request(1))
        self.assertIn("get_problem", hints._public_request(146))
        for invalid in (0, -1, True, 1.0, "146\n另一个请求"):
            with self.assertRaises(ValueError):
                hints._public_request(invalid)

    def test_untrusted_hint_falls_back_without_another_run(self):
        valid = dict(ref=self.problem["ref"], problem_id=146, hint="先观察最近使用的键。")
        for invalid in (dict(owner="other"), dict(hint="答案\u2028第二行"), dict(hint="联系 demo@example.invalid"),
                        dict(hint="[[ui:none]]"), dict(hint="[[view:none]]"), dict(hint="\u2800" * 6),
                        dict(hint="复制此 HTTP://example.invalid"), dict(hint="很" * 181)):
            result = dict(id=str(uuid4()), status="SUCCEEDED", tool_call_count=1,
                          final_output=json.dumps({**valid, **invalid}))
            with self.subTest(invalid=invalid), patch.object(hints, "_run", return_value=result) as run:
                _, usage = asyncio.run(hints.public_hint(self.problem))
                self.assertEqual(usage["hint_fallback"], "validation")
                run.assert_awaited_once_with(146)
        duplicate = json.dumps(valid)[:-1] + ', "hint": "不能覆盖前面的字段"}'
        result = dict(id=str(uuid4()), status="SUCCEEDED", tool_call_count=1, final_output=duplicate)
        with patch.object(hints, "_run", return_value=result):
            _, usage = asyncio.run(hints.public_hint(self.problem))
            self.assertEqual(usage["hint_backend"], "local_catalog")
            self.assertEqual(usage["hint_fallback"], "validation")

    def test_scope(self):
        def probe(text="本题提示", mode="hint", snapshot=None, **extra):
            return hints.eligible_problem(text, hints.PageContext(**{**self.page, **extra}),
                                          first=True, mode=mode, snapshot=snapshot)
        self.assertTrue(probe())
        for value in [probe(mode="auto"), probe(snapshot="code"), probe(text="本题提示 我写的代码"),
                      probe(text="给我一个提示"),
                      probe(selected_text="context"), probe(chapter_excerpt="notes"), probe(problem_id=1),
                      probe(path="/other"), probe(problem_id=9999)]:
            self.assertIsNone(value)
        os.environ["IF_AGENTHUB_HINT_ENABLED"] = "0"
        self.assertIsNone(probe())
