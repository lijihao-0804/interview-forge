"""Local-only site contracts for progressive hints, editor annotations and explicit runs."""
import os
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

from interview_forge.ai.chat import agenthub_hint, coach_learning, coach_teaching
from interview_forge.api.routers import practice
from interview_forge.services.auth import connect_auth
from tests import test_coach_turns as turns


class CoachStudyTests(unittest.TestCase):
    source = "print('synthetic_editor_only')  \r\n\r\nprint(2) \r\n"
    marker = {"v": 1, "line": 3, "category": "boundary"}
    visual = {"v": 1, "blocks": [{"type": "animation", "problem_id": 146}]}

    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.hub = self.site.hub
        self.hub.complete_fields = {"code_annotation": self.marker, "interactive_view": self.visual}
        self.client = self.site.client
        self.editor = dict(study_mode="code", practice_source="editor", practice_snapshot=self.source)

    def done(self, **payload):
        result = self.site.send(**payload)
        self.assertEqual(result.status_code, 200, result.text)
        frames = turns.chat.parse_sse(result.text)
        self.assertEqual(frames[-1][0], "message.done", result.text)
        self.assertTrue(all("code_annotation" not in data for _, data in frames[:-1]))
        return frames[-1][1]

    def test_private_readers_and_transcripts_do_not_become_implicit_attachments(self):
        for i, path in enumerate(("/pages/ai-assistant.html", "/cockpit.html", "/api/private-archive/data",
                                  "/library/%69nterview-qa-study/chapter-11.html", "/library/agenthub-study/index.html",
                                  "/library/voltedu-study/chapter-02.html", "/pages/history.html",
                                  "//library/%2569nterview-qa-study/index.html", "/pages/admin.html")):
            page = dict(path=path, title="private_title", selected_text="private_selection",
                        heading="private_heading", chapter_excerpt="private_excerpt", page_type="other")
            data = dict(client_request_id=f"reader.{i}", message="请解释这一页", page_context=page)
            self.done(**data)
            self.assertNotIn("page_context", self.hub.sent[-1])
            self.assertNotIn("private_", str(self.hub.sent[-1]))
            before = self.site.counts()
            self.done(**data)
            self.assertEqual(self.site.counts(), before)
        page = dict(path="/library/algorithms/chapter-02.html", title="公开示例",
                    selected_text="哈希冲突", page_type="library/chapter")
        self.done(client_request_id="public", message="解释这段话", page_context=page)
        self.assertEqual(self.hub.sent[-1]["page_context"]["selected_text"], "哈希冲突")

    def test_inferred_mode_alone_is_not_a_page_reference(self):
        page = dict(page_type="problem", problem_id=146, title="LRU 缓存", path="/146")
        for index, (mode, message) in enumerate((
            ("review", "项目回顾和故障复盘有什么共同点？"),
            ("code", "代码走查的目标是什么？"),
            ("hint", "关于事务隔离给我一个提示"),
            ("review", "复盘第1题为什么做错了"),
            ("auto", "为什么部署后数据库连接会变慢？"),
        )):
            self.done(client_request_id=f"concept{index}", message=message, study_mode=mode, page_context=page)
            self.assertEqual(self.hub.sent[-1]["input_text"], message)
            self.assertNotIn("page_context", self.hub.sent[-1])
            self.assertNotIn("learning_context", self.hub.sent[-1])
        for index, (mode, message, extra) in enumerate((
            ("review", "请帮我复盘本题", {}),
            ("code", "这道题的代码边界错在哪？", {}),
            ("hint", "给我一点提示，不要直接说答案", {}),
            ("auto", "请讲讲 LRU 的实现", {}),
            ("hint", "下一步", {"teaching_step":"key"}),
        )):
            self.done(client_request_id=f"anchored{index}", message=message, study_mode=mode,
                      page_context=page, **extra)
            self.assertEqual(self.hub.sent[-1].get("page_context", {}).get("problem_id"), 146, message)
        self.done(client_request_id="editoronly", message="检查这个实现", page_context=page, **self.editor)
        self.assertNotIn("page_context", self.hub.sent[-1])

    def test_public_page_drops_sensitive_fields_before_projection(self):
        page = dict(path="/library/algorithms/chapter-02.html", title="公开示例", page_type="library/chapter",
                    selected_text="手机号 １３８００００００００", chapter_excerpt="家庭住址\n合成示例")
        self.done(client_request_id="sensitive", message="解释这段话", page_context=page)
        self.assertEqual(self.hub.sent[-1]["page_context"], {"title": "公开示例"})

    def test_seven_explicit_levels_replay_identity_and_auto_compatibility(self):
        for level in ("orient", "key", "demo", "attempt", "feedback", "transfer", "solution"):
            body = dict(client_request_id=level, study_mode="hint", teaching_step=level)
            done = self.done(**body)
            self.assertEqual(done, self.done(**body))
            self.assertEqual(self.hub.sent[-1]["teaching_step"], level)
            self.assertEqual(self.hub.sent[-1].get("presentation"), "interactive-v1" if level == "demo" else None)
            self.assertEqual(done.get("interactive_view"), self.visual if level == "demo" else None)
            self.assertNotIn("code_annotation", done)
            self.assertEqual(self.site.send(**{**body, "teaching_step":"demo" if level != "demo" else "solution"}).status_code, 409)
        history = self.client.get(self.site.base + "/messages").json()["items"]
        self.assertEqual([row["metadata"]["teaching_step"] for row in history if row["role"] == "user"],
                         list(coach_teaching.STEPS))
        self.assertEqual(self.site.counts(), (14, 7, 7))
        self.done(study_mode="hint", client_request_id="plain")
        self.assertNotIn("teaching_step", self.hub.sent[-1])
        self.assertNotIn("presentation", self.hub.sent[-1])

    def test_default_hint_is_one_shot_and_extensions_continue_on_coach(self):
        problem = agenthub_hint.public_hot100_problem(146)
        page = dict(path="/" + problem["local_url"], title="LRU", page_type="problem", problem_id=146)
        with patch.dict(os.environ, IF_AGENTHUB_HINT_ENABLED="1"), patch.object(
                agenthub_hint, "_run", side_effect=TimeoutError()) as run:
            receipt = self.done(study_mode="hint", message="本题提示", page_context=page)
            self.assertEqual(receipt["usage"]["hint_backend"], "local_catalog")
            run.assert_awaited_once_with(146)
        self.assertTrue(self.client.get(self.site.base + "/actions?status=pending&receipts=1").json()["proposals"])
        for i, extension in enumerate([self.editor, dict(study_mode="hint", teaching_step="solution")]):
            response = self.site.send(**extension, client_request_id=f"later{i}")
            self.assertEqual(response.status_code, 200)
            self.assertIn("agenthub", response.text)
        self.assertEqual(len(self.hub.sent), 2)
        self.assertEqual(self.site.counts(), (6, 3, 3))

    def test_explicit_demo_and_editor_do_not_activate_other_contexts(self):
        page = dict(path="/example", title="LRU", page_type="problem", problem_id=146)
        with patch.object(coach_learning, "project") as project:
            demo = self.done(study_mode="hint", teaching_step="demo", message="本题提示", page_context=page)
            self.assertEqual(demo.get("interactive_view"), self.visual)
            page.update(selected_text="private_selection", chapter_excerpt="private_excerpt")
            self.done(**self.editor, message="请查询我的第146题进度", page_context=page, client_request_id="editor")
            project.assert_not_called()
        self.assertNotIn("learning_context", self.hub.sent[-1])
        self.assertNotIn("private_", str(self.hub.sent[-1]))
        self.assertEqual(self.site.send(**self.editor, message="同步LeetCode", client_request_id="action").status_code, 422)
        self.assertEqual(self.site.counts(), (4, 2, 2))

    def test_selection_editor_and_next_plain_turn_stay_separate(self):
        selected = "    if a != 0:\n        return 12  # 单位 μs\n    return -1"
        page = dict(path="/guide.html", page_type="guide", title="延时练习", selected_text=selected)
        self.done(message="请说明选中条件", page_context=page)
        wire = self.hub.sent[-1]
        self.assertEqual(wire["page_context"]["selected_text"], selected)
        self.assertTrue({"practice_snapshot", "learning_context", "presentation"}.isdisjoint(wire))
        self.done(**self.editor, message="请静态检查边界", page_context=page, client_request_id="check")
        wire = self.hub.sent[-1]
        self.assertEqual(wire["practice_snapshot"], self.source)
        self.assertNotIn("selected_text", wire.get("page_context", {}))
        plain = "如果总量不变，为什么不能推出每次耗时都低于均值？"
        self.done(message=plain, client_request_id="plain")
        wire = self.hub.sent[-1]
        self.assertEqual(wire["input_text"], plain)
        self.assertTrue({"practice_snapshot", "learning_context", "page_context", "study_mode"}.isdisjoint(wire))
        with closing(sqlite3.connect(self.site.db)) as db, closing(connect_auth()) as auth:
            for conn in (db, auth):
                stored = "\n".join(conn.iterdump())
                self.assertNotIn("if a != 0", stored)
                self.assertNotIn("synthetic_editor_only", stored)

    def test_editor_is_transient_and_byte_exact(self):
        with patch.object(practice, "_call_runner") as runner:
            done = self.done(**self.editor)
            runner.assert_not_called()
        self.assertEqual(done["code_annotation"], self.marker)
        self.assertNotIn("interactive_view", done)
        wire = self.hub.sent[-1]
        self.assertEqual(wire["practice_snapshot"], self.source)
        self.assertEqual(wire["presentation"], "code-v1")
        self.assertNotIn("practice_source", wire)
        self.assertNotIn("learning_context", wire)
        self.assertNotIn("code_annotation", self.done(**self.editor))
        for payload in [dict(study_mode="code", practice_snapshot=self.source),
                        {**self.editor, "practice_snapshot":self.source.rstrip()}]:
            self.assertEqual(self.site.send(**payload).status_code, 409)
        self.assertEqual(self.site.counts(), (2, 1, 1))
        self.assertEqual(len(self.hub.runs), 1)
        with closing(sqlite3.connect(self.site.db)) as db, closing(connect_auth()) as auth:
            for conn in (db,auth):
                stored = "\n".join(conn.iterdump())
                self.assertNotIn("synthetic_editor_only", stored)
                self.assertNotIn("code_annotation", stored)
        self.assertNotIn("code_annotation", self.client.get(self.site.base + "/messages").text)
        legacy = self.done(study_mode="code", practice_snapshot=self.source, client_request_id="acm")
        self.assertNotIn("code_annotation", legacy)
        self.assertNotIn("presentation", self.hub.sent[-1])

    def test_lost_final_recovers_text_but_never_stale_line(self):
        self.hub.mode = "headers"
        self.assertIn("coach_recover", self.site.send(**self.editor).text)
        self.hub.resolution = 200
        self.hub.complete(next(iter(self.hub.runs)))
        self.assertEqual(self.client.get(self.site.status).json()["status"], "completed")
        self.assertNotIn("code_annotation", self.done(**self.editor))
        self.assertEqual(self.site.counts(), (2,1,1))
        self.assertEqual(len(self.hub.sent), 1)

    def test_bad_marker_never_hides_text(self):
        receipt = {"code_annotation": self.marker, "message_id": "sample"}
        coach_teaching.sanitize_receipt(receipt, "sample")
        self.assertEqual(receipt, {"message_id": "sample"})
        for i, extra in enumerate([{"line":2}, {"line":4}, {"line":True}, {"category":"eval"},
                                   {"v":1.0}, {"args":{"action":"execute"}}]):
            mark = {**self.marker, **extra}
            self.hub.complete_fields["code_annotation"] = mark
            self.assertNotIn("code_annotation", self.done(client_request_id=f"bad{i}", **self.editor))
        self.assertEqual(self.site.counts(), (12,6,6))
        for category in ("boundary","logic","implementation","complexity","syntax"):
            mark = {**self.marker, "category":category}
            self.assertEqual(coach_teaching.annotation(mark, self.source), mark)

    def test_invalid_requests_do_not_reserve_or_dispatch(self):
        invalid = [{"teaching_step":"demo"}, {"study_mode":"hint","teaching_step":"answer"},
                   {"study_mode":"hint","teaching_step":None}, {"study_mode":"hint","teaching_step":["key"]},
                   {"study_mode":"hint","practice_source":"editor"}, {"practice_source":"editor"},
                   {**self.editor,"teaching_step":"feedback"}, {**self.editor,"presentation":"code-v1"},
                   {**self.editor,"practice_source":"browser"}, {**self.editor,"code_annotation":self.marker}]
        for code in ["x"*8001, "x\n"*201, " ", 'pwd="synthetic"'] + [
                "x" + ch + "y" for ch in "\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"]:
            invalid.append({**self.editor, "practice_snapshot":code})
        for payload in invalid:
            self.assertEqual(self.site.send(**payload).status_code, 400, list(payload))
        self.assertEqual(self.hub.sent, [])
        self.assertEqual(self.site.counts(), (0,0,0))
        self.done(**{**self.editor, "practice_snapshot":"a"*7603+"\r\nx"*132+"\n"})
        self.done(**{**self.editor, "practice_snapshot":"x\r\n"*200,"client_request_id":"max"})

    def test_practice_result_is_separate_from_chat_and_quota(self):
        with patch.object(practice, "_call_runner", return_value=(200, {"status":"ok","stdout":"2\n"})) as run:
            for lang, code in (("python","print(2)"), ("java","class Main { public static void main(String[] a) {} }")):
                payload = {"language":lang,"code":code,"stdin":"1\n"}
                response = self.client.post("/api/practice/run", json=payload)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["stdout"], "2\n")
                run.assert_called_with(payload)
            self.assertEqual(self.client.post("/api/practice/run", json={"language":"js","code":"example"}).status_code,400)
            self.client.cookies.clear()
            self.assertEqual(self.client.post("/api/practice/run", json=payload).status_code,401)
            self.assertEqual(run.call_count, 2)
        self.assertEqual(self.hub.sent, [])
        self.assertEqual(self.site.counts(), (0,0,0))
