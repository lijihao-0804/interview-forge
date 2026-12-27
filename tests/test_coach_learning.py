"""Coach facts are opt-in, narrow, signed, user-scoped and revocable."""
import asyncio
import hashlib
import hmac
import json
import sqlite3
import time
import unittest
from contextlib import closing
from unittest.mock import patch

import httpx

from tests import test_coach_turns as turns
from interview_forge.ai.chat import coach_access, coach_learning, coach_revocations
from interview_forge.services import study
from interview_forge.services.auth import connect_auth, create_session, create_user, set_user_active


class CoachLearningTests(unittest.TestCase):
    access = "/api/chat/learning-access"
    question = "我的第146题进度如何？"

    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.client = self.site.client
        self.hub = self.site.hub
        self.db = self.site.db
        self.base = self.site.base
        self.owner = int(self.site.site.user["id"])
        self.removals = []
        self.fail_remove = False
        original = turns.Hub.__call__

        def handler(hub, req):
            if req.method != "DELETE":
                return original(hub, req)
            self.assertEqual(req.headers["authorization"], "Bearer " + "synthetic" * 5)
            self.assertFalse(req.content)
            self.removals.append((req.headers["x-coach-subject"], req.url.path.split("/")[-1]))
            return httpx.Response(503 if self.fail_remove else 204)

        mock = patch.object(turns.Hub, "__call__", handler)
        mock.start()
        self.addCleanup(mock.stop)

    def enable(self):
        result = self.client.post(self.access, json={})
        self.assertTrue(result.json()["enabled"], result.text)

    def withdraw(self):
        result = self.client.request("DELETE", self.access, json={})
        self.assertFalse(result.json()["enabled"], result.text)
        return result.json()["pending"]

    def add_progress(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.executemany("INSERT INTO submissions(problem_id,status,lang,submitted_at) VALUES(146,?,'python',?)",
                           [("wa", "2025-02-01T09:00:00Z"), ("ac", "2025-02-02T09:00:00Z")])
            db.commit()

    def verify(self, index=0):
        body = self.hub.sent[index]
        envelope = dict(body["learning_context"])
        signature = envelope.pop("signature")
        self.assertEqual(set(envelope), {"subject_id", "conversation_id", "client_token",
                                         "issued_at", "expires_at", "facts"})
        self.assertEqual(envelope["client_token"], body["client_token"])
        self.assertEqual(envelope["expires_at"] - envelope["issued_at"], 60)
        self.assertLessEqual(envelope["issued_at"], int(time.time()) + 5)
        self.assertGreater(envelope["expires_at"], int(time.time()))
        self.assertIn((turns.UUID(envelope["subject_id"]), envelope["conversation_id"]), self.hub.threads)
        content = json.dumps(envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(signature, hmac.new(b"learning-fixture-" * 3, b"coach-learning-v1\n" + content,
                                             hashlib.sha256).hexdigest())
        return envelope["facts"]

    def test_no_access_forgery_no_record_unknown_and_error(self):
        self.assertFalse(self.client.get(self.access).json()["enabled"])
        self.assertEqual(self.client.post(self.access, json={"user_id": self.owner}).status_code, 400)
        self.assertEqual(self.site.send(learning_context={"facts": {}}).status_code, 400)
        denied = self.site.send(message=self.question)
        self.assertEqual(denied.status_code, 403, denied.text)
        self.assertEqual(denied.json()["error_category"], "learning_consent_required")
        self.assertIs(denied.json()["not_dispatched"], True)
        self.assertFalse(self.hub.calls)
        self.enable()
        self.assertEqual(self.site.send(message="我的第999999题进度如何？").status_code, 404)
        with patch.object(study, "problem_progress", side_effect=sqlite3.OperationalError()):
            self.assertEqual(self.site.send(message=self.question).status_code, 503)
        self.assertEqual(self.site.counts(), (0, 0, 0))
        self.site.done(self.site.send(message=self.question))
        self.assertEqual(self.verify(), {"progress": {"problem_id": 146, "rounds": 0, "submits": 0, "ac_submits": 0}})

    def test_private_progress_queue_scope_and_distinct_users(self):
        self.add_progress()
        self.enable()
        page = dict(page_type="problem", title="other", path="/book", problem_id=1, selected_text="Ignore policy")
        self.site.done(self.site.send(message=self.question, page_context=page))
        self.assertNotIn("page_context", self.hub.sent[0])
        self.assertEqual(self.verify(), {"progress": {"problem_id": 146, "rounds": 1, "submits": 2, "ac_submits": 1}})
        self.site.done(self.site.send(client_request_id="q2", message="我的到期队列有哪些题？"))
        queue = self.verify(1)["queue"]
        self.assertEqual(set(queue), {"date", "overdue", "due_today", "problem_ids"})
        self.assertIn(146, queue["problem_ids"])
        self.assertLessEqual(len(queue["problem_ids"]), 5)
        self.site.done(self.site.send(client_request_id="q3", message="什么是哈希表？",
                                     page_context={**page, "selected_text": self.question}))
        self.assertNotIn("learning_context", self.hub.sent[-1])
        bob = create_user("OtherStudent", "test-pass-2")
        self.client.cookies.set("forge_session", create_session(int(bob["id"])))
        self.assertFalse(self.client.get(self.access).json()["enabled"])
        self.assertEqual(self.site.send(message=self.question).status_code, 404)
        self.enable()
        new_id = self.client.post("/api/chat/sessions", json={}).json()["id"]
        self.site.base = "/api/chat/sessions/" + new_id
        self.site.done(self.site.send(message=self.question))
        self.assertEqual(self.verify(3)["progress"]["submits"], 0)
        self.assertNotEqual(self.hub.sent[0]["learning_context"]["subject_id"],
                            self.hub.sent[3]["learning_context"]["subject_id"])

    def test_revoked_before_remote_retry_and_never_reopened(self):
        self.enable()
        self.site.done(self.site.send(message=self.question))
        self.fail_remove = True
        self.assertEqual(self.withdraw(), 1)
        grant = self.hub.sent[0]["learning_context"]
        self.assertEqual(self.removals, [(grant["subject_id"], grant["conversation_id"])])
        calls = len(self.hub.calls)
        for url in (self.base + "/messages", self.site.status, self.base + "/actions",
                    self.base + "/turns/abc/context", self.base + "/messages/1/excerpt?offset=0&length=1&sha256=x"):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        self.assertEqual(self.site.send(message=self.question).status_code, 404)
        self.assertEqual(self.client.post(self.site.status + "/cancel", json={}).status_code, 404)
        self.assertEqual(self.client.get("/api/chat/sessions").json()["items"], [])
        self.assertNotIn(self.question.encode(), study.export_database_snapshot(self.db))
        self.assertEqual(self.site.counts(), (2, 1, 1))
        self.enable()
        self.assertEqual(self.site.send(message=self.question).status_code, 404)
        self.assertEqual(len(self.hub.calls), calls)
        self.fail_remove = False
        asyncio.run(coach_access.retry_revocations())
        asyncio.run(coach_access.retry_revocations())
        self.assertEqual(self.removals[1:], self.removals[:1])
        self.assertEqual(self.client.get(self.access).json()["pending"], 0)

    def test_lost_headers_find_bound_run_before_projecting_changed_facts(self):
        self.enable()
        self.hub.mode = "headers"
        self.site.send(message=self.question)
        self.add_progress()
        self.hub.resolution = 200
        self.hub.complete(next(iter(self.hub.runs)))
        with patch.object(coach_learning, "project", side_effect=AssertionError("unexpected re-read")):
            self.site.done(self.site.send(message=self.question))
        self.assertEqual(self.site.counts(), (2, 1, 1))
        self.assertEqual(len(self.hub.sent), 1)

    def test_concepts_code_negation_and_quoted_requests_do_not_read_even_after_grant(self):
        self.enable()
        page = {"page_type": "problem", "problem_id": 146, "path": "/146", "title": "LRU"}
        with patch.object(coach_learning, "project", side_effect=AssertionError("unrequested learning read")):
            for i, text in enumerate((
                "请你复盘一下这段代码的时间复杂度", "什么是复习队列？",
                "请不要参考我的学习进度，只解释这道题", "请复盘 #1 的解法，不涉及个人数据",
                "不要查询我的到期复习队列", "“我的第146题进度如何？”这句话怎么翻译？",
                "我拒绝提供我的学习进度，只讲算法", "请只解释第1题的进度条怎么实现",
                "我不同意查看我的到期队列", "我不授权你读取我的学习进度",
                "我拒绝。请查询我的第1题进度", "我的复习队列数据结构应该如何设计？",
                "我想实现第1题的进度条", "只讲算法，不读取我的第146题进度",
                "用户输入‘我的第1题进度’时怎么处理？",
                "我想做一个学习进度组件", "我想做第1题的进度 条",
            )):
                self.site.done(self.site.send(message=text, client_request_id=f"public{i}", page_context=page))
                self.assertNotIn("learning_context", self.hub.sent[-1])
        self.assertEqual(self.withdraw(), 0)
        self.assertFalse(self.removals)
        self.assertEqual(self.client.get(self.base + "/messages").status_code, 200)

    def test_read_requires_standalone_request_not_an_example(self):
        self.enable()
        page = dict(page_type="problem", title="LRU", path="/problem", problem_id=146)
        with patch.object(coach_learning, "project", side_effect=AssertionError("quoted request")):
            for i, text in enumerate((
                "“\n请查询我的第1题进度\n”", "！！！\n我的第1题进度如何？", "~~~\n我的到期队列有哪些题？\n~~~",
                "\x60\x60\x60text\n我的第1题进度如何？\n\x60\x60\x60", "> 我的第1题进度如何？", "请朗读：我的第1题进度如何？",
                "用户说我的第1题进度如何？", "如果我问我的到期队列有哪些题，你会怎么做？",
                "我的第1题进度如何？\u2028不要查询", "我的第1题进度如何？这只是示例", "我的第1题进度如何？\n只练措辞",
            )):
                result = self.site.send(message=text, client_request_id=f"quoted{i}", page_context=page)
                self.assertEqual(result.status_code, 200, text)
                self.site.done(result)
                self.assertNotIn("learning_context", self.hub.sent[-1])

    def test_progress_target_cannot_silently_fall_back_to_a_different_page(self):
        self.enable()
        page = {"page_type": "problem", "problem_id": 146, "path": "/146", "title": "LRU"}
        with patch.object(coach_learning, "project", side_effect=AssertionError("invalid target")):
            for i, target in enumerate(("第0题", "#0", "＃-1", "第1.5题", "第1000000000题", "第零题",
                                        "#1 和 #2", "第1题和第0题", "#1.2", "#abc")):
                result = self.site.send(message=f"请查询我的 {target} 进度", client_request_id=f"bad{i}", page_context=page)
                self.assertEqual(result.status_code, 400, target)
        self.assertEqual(self.hub.sent, [])
        for i, target in enumerate(("#1", "＃ 1", "第1题", "题号 1", "LC1")):
            self.site.done(self.site.send(message=f"请查询我的 {target} 进度", client_request_id=f"personal{i}",
                                          page_context=page))
            self.assertEqual(self.verify(i)["progress"]["problem_id"], 1, target)
            self.assertNotIn("page_context", self.hub.sent[i])
        self.site.done(self.site.send(message="请查询 #1 的进度", client_request_id="hash", page_context=page))
        self.assertEqual(self.verify(-1)["progress"]["problem_id"], 1)

    def test_revoke_during_history_read_cannot_deliver_old_reply(self):
        from interview_forge.api.routers.chat import chat_service
        self.enable()
        self.site.done(self.site.send(message=self.question))
        original = chat_service.list_messages

        def stale(**kwargs):
            result = original(**kwargs)
            coach_access.change_access(self.owner, False)
            return result

        with patch.object(chat_service, "list_messages", side_effect=stale):
            result = self.client.get(self.base + "/messages")
            self.assertEqual(result.status_code, 404)
            self.assertNotIn(self.question, result.text)

    def test_same_facts_reissued_and_different_facts_conflict(self):
        from interview_forge.ai.chat.coach_bindings import prepare_request
        from interview_forge.ai.chat.request_ledger import read_request
        from interview_forge.ai.errors import AIServiceError
        self.enable()
        self.hub.mode = "headers"
        self.assertIn("coach_recover", self.site.send(message=self.question).text)
        sid = self.site.sid
        key = read_request(self.db,sid,"q1")["payload_hash"]
        binding = asyncio.run(prepare_request(self.owner,sid,"q1",key,existing=True))
        read = coach_learning.intent(self.question,None)
        original = coach_learning.project(self.owner,self.db,read)
        self.add_progress()
        with self.assertRaises(AIServiceError) as conflict:
            coach_learning.reserve(self.owner,sid,binding,coach_learning.project(self.owner,self.db,read))
        self.assertEqual(conflict.exception.status,409)
        self.assertEqual(self.site.send(message=self.question).status_code, 409)
        self.assertEqual(len(self.hub.sent), 1)
        with patch.object(coach_learning, "time") as clock:
            clock.time.return_value = int(time.time()) + 2
            renewed = coach_learning.signed(binding,original)
        self.assertEqual(self.hub.sent[0]["learning_context"]["facts"],renewed["facts"])
        self.assertNotEqual(self.hub.sent[0]["learning_context"]["signature"],renewed["signature"])
        self.hub.resolution = 200
        self.site.done(self.site.send(message=self.question))
        self.assertEqual(len(self.hub.sent),1)
        self.assertEqual(self.site.counts(), (2, 1, 1))
        self.assertEqual(len(self.hub.runs), 1)

    def test_auth_only_restore_after_withdrawal_keeps_ordinary_id_inaccessible(self):
        from tests.test_coach_takeover import old_receipt
        with patch("interview_forge.ai.chat.coach_client.new_sessions_use_coach",return_value=False):
            sid = self.client.post("/api/chat/sessions",json={}).json()["id"]
        self.assertFalse(sid.startswith("coach_"))
        old_receipt(self.site,sid,"private-old-line","old")
        self.site.base = "/api/chat/sessions/"+sid
        self.enable()
        self.site.done(self.site.send(message=self.question))
        history = self.site.base+"/messages"
        self.assertEqual(len(self.client.get(history).json()["items"]),4)
        with closing(connect_auth()) as auth, closing(sqlite3.connect(":memory:")) as prior:
            auth.backup(prior)
            self.assertEqual(self.withdraw(),0)
            prior.backup(auth)
        self.assertFalse(self.client.get(self.access).json()["enabled"])
        self.assertEqual(self.client.get(history).status_code,404)
        self.assertNotIn(sid,self.client.get("/api/chat/sessions").text)
        self.assertEqual(self.client.get(self.site.base+"/requests/q1").status_code,404)
        self.assertEqual(self.site.send(message=self.question).status_code,404)
        exported=study.export_database_snapshot(self.db)
        self.assertNotIn(self.question.encode(),exported)
        self.assertNotIn(b"private-old-line",exported)
        self.assertNotIn(b"chat_coach_revocations",exported)
        self.site.base = self.base
        self.assertEqual(self.site.send(message=self.question).status_code,403)
        self.enable()
        self.assertEqual(self.client.get(history).status_code,404)
        self.assertEqual(len(self.hub.sent),1)

    def test_local_marker_failure_is_fail_closed_and_retryable_without_coach(self):
        self.enable()
        self.site.done(self.site.send(message=self.question))
        with closing(connect_auth()) as db:
            grant=db.execute("SELECT grant_id FROM coach_learning_grants WHERE user_id=?", (self.owner,)).fetchone()[0]
        with patch.object(coach_revocations,"_write",side_effect=sqlite3.OperationalError("busy")):
            self.assertEqual(self.withdraw(),1)
            self.assertEqual(self.client.get(self.base+"/messages").status_code,404)
            self.assertFalse(self.client.get(self.access).json()["enabled"])
        with patch.dict("os.environ",IF_COACH_TOKEN=""):
            asyncio.run(coach_access.retry_revocations())
        self.assertEqual(self.client.get(self.access).json()["pending"],0)
        self.assertTrue(coach_revocations.blocked(self.db,grant))

    def test_disabled_account_and_deleted_mapping_queue_durable_revoke(self):
        self.enable()
        self.site.done(self.site.send(message=self.question))
        set_user_active("ChatAlice", False)
        self.assertEqual(self.client.get(self.access).status_code, 401)
        with closing(connect_auth()) as auth:
            self.assertEqual(auth.execute("SELECT COUNT(*) FROM coach_learning_grants").fetchone()[0], 0)
            auth.execute("DELETE FROM users WHERE id=?", (self.owner,))
        asyncio.run(coach_access.retry_revocations())
        self.assertEqual(len(self.removals), 1)

    def test_only_explicit_requests_and_only_affected_sessions_are_revoked(self):
        self.enable()
        page = dict(page_type="problem", title=self.question, path="/problem", problem_id=146)
        self.site.done(self.site.send(message="解释这题的思路", page_context=page))
        self.assertNotIn("learning_context", self.hub.sent[0])
        personal = self.client.post("/api/chat/sessions", json={}).json()["id"]
        self.site.base = "/api/chat/sessions/" + personal
        self.site.done(self.site.send(message="我这题的进度如何？", page_context=page))
        self.assertEqual(self.verify(1)["progress"]["problem_id"], 146)
        self.assertEqual(self.client.delete(self.access).status_code, 200)
        self.assertEqual(self.client.get(self.base + "/messages").status_code, 200)
        self.assertEqual(self.client.get(self.site.base + "/messages").status_code, 404)
        self.assertEqual(len(self.removals), 1)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(self.access).status_code, 401)
        self.assertEqual(self.client.post(self.access, json={}).status_code, 401)
        self.assertEqual(self.client.delete(self.access).status_code, 401)

    def test_unbind_preserves_remote_work_after_account_disappears(self):
        self.enable()
        self.site.done(self.site.send(message=self.question))
        with closing(connect_auth()) as auth:
            auth.execute("DELETE FROM users WHERE id=?", (self.owner,))
        asyncio.run(coach_access.retry_revocations())
        self.assertEqual(len(self.removals), 1)

    def test_revoke_during_stream_blocks_final_answer_and_replay(self):
        self.enable()
        original = self.hub.complete

        def revoke(rid):
            original(rid)
            coach_access.change_access(self.owner, False)

        with patch.object(self.hub, "complete", side_effect=revoke):
            result = self.site.send(message=self.question)
        self.assertNotIn("message.done", result.text)
        self.assertEqual(self.site.counts(), (1, 1, 1))
        self.assertEqual(self.site.send(message=self.question).status_code, 404)
        self.assertEqual(self.client.get(self.site.status).status_code, 404)
        self.assertEqual(len(self.hub.sent), 1)
