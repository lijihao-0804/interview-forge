"""Offline site integration with synthetic accounts and a deterministic Coach."""

from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch

from interview_forge.ai.chat import session_titles
from tests import test_coach_turns as turns


class SessionTitleTests(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.question = "请你详细解释一下为什么 TCP 需要三次握手？"
        self.answer = "## TCP 三次握手的作用\n\n通信双方都要确认收发能力。"
        complete = self.site.hub.complete

        def finish(rid):
            complete(rid)
            self.site.hub.runs[rid]["final_output"] = self.answer

        self.site.hub.complete = finish

    def title(self):
        data = self.site.client.get(self.site.base + "/messages").json()
        title = data["session"]["title"]
        rows = self.site.client.get("/api/chat/sessions").json()
        self.assertEqual(next(x["title"] for x in rows["items"] if x["id"] == self.site.sid), title)
        return title

    def test_once_per_conversation_and_replay(self):
        site = self.site
        self.assertEqual(site.send(message=self.question).status_code, 200)
        self.assertEqual(self.title(), "TCP 三次握手的作用")
        self.assertEqual(site.send(message=self.question).status_code, 200)
        self.assertEqual((len(site.hub.sent), site.counts()), (1, (2, 1, 1)))
        self.answer = "## TCP 四次挥手\n\n关闭连接。"
        site.send(message="那断开连接呢", client_request_id="q2")
        self.assertEqual(self.title(), "TCP 三次握手的作用")

    def test_failed_commit_recovers_and_respects_renames(self):
        site = self.site
        with patch.object(site.site.service, "_save_assistant_message", side_effect=sqlite3.OperationalError()):
            self.assertIn("coach_recover", site.send(message=self.question).text)
        self.assertNotEqual(self.title(), "TCP 三次握手的作用")
        with closing(sqlite3.connect(site.db)) as db, db:
            db.execute("UPDATE chat_sessions SET title=? WHERE id=?", ("我的手动标题", site.sid))
        self.assertEqual(site.client.get(site.status).json()["status"], "completed")
        self.assertEqual(self.title(), "我的手动标题")
        self.assertEqual(len(site.hub.sent), 1)

    def test_status_only_recovery_applies_topic(self):
        site = self.site
        with patch.object(site.site.service, "_save_assistant_message", side_effect=sqlite3.OperationalError()):
            self.assertIn("coach_recover", site.send(message=self.question).text)
        self.assertEqual(site.client.get(site.status).json()["status"], "completed")
        self.assertEqual(self.title(), "TCP 三次握手的作用")
        self.assertEqual(len(site.hub.sent), 1)

    def test_player_uses_public_catalog(self):
        self.site.send(message="演示一下两数之和怎么做的")
        self.assertEqual(self.title(), "两数之和 · 动画")
        self.assertFalse(self.site.hub.sent)

    def test_code_rejects_generated_title(self):
        self.site.send(message="请走查这段程序", study_mode="code", practice_snapshot="print(42)")
        self.assertEqual(self.title(), "代码走查")

    def test_no_heading_keeps_compact_local_title(self):
        self.answer = "服务器也要确认客户端能收到回复。"
        self.site.send(message=self.question)
        self.assertEqual(self.title(), "为什么 TCP 需要三次握手")

    def test_private_drafts_and_untrusted_headings(self):
        for text in ("## A\n解释", "## 总结\n内容", "## 13500001111的计划\n内容",
                     "## <img src='x'>\n内容", "## 看我\u200b的记录\n内容", "## 不能只有标题",
                     "## " + "题" * 25 + "\n内容", "正文\n## 不是首行\n内容"):
            self.assertIsNone(session_titles.topic(text))
        for question, private, attachment in (("本人学情", True, False), ("选区", False, True),
                                               ("user@example.org", False, False)):
            title, eligible = session_titles.draft(question, "auto", personal=private, attachment=attachment)
            self.assertFalse(eligible)
            self.assertNotIn(question, title)
