"""Exercise the real IF dispatcher, synthetic users and a network-free Coach transport."""
import asyncio
import json
import os
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

from interview_forge.ai.chat import coach_access, coach_bindings, coach_player, coach_teaching
from interview_forge.ai.chat.request_ledger import RequestAttempt, payload_hash
from interview_forge.services import study
from interview_forge.services.auth import connect_auth, create_session, create_user
from tests import test_coach_turns as turns

FIRST = "演示一下两数之和怎么做的"
NEXT = "使用动画演示"
EXPECTED = {"v":1,"blocks":[{"type":"animation","problem_id":1}]}


def old_receipt(site, sid, message, key):
    """Seed a historical answer with the original local ledger, without any generator."""
    attempt = RequestAttempt.new(sid,key)
    attempt.reserve(site.db,payload_hash(message,None),"user")
    service = site.site.service
    service._save_user_message(user_db=site.db,session_id=sid,content=message,attempt=attempt)
    return service._save_assistant_message(
        user_db=site.db,session_id=sid,content="本站历史回答",stream_message_id=attempt.turn_id,
        attempt=attempt,usage={"input_tokens":3,"output_tokens":2})


def pin_legacy(owner, sid):
    with closing(connect_auth()) as db:
        assert db.execute("SELECT 1 FROM coach_conversations WHERE user_id=? AND session_id=?", (owner,sid)).fetchone()
        db.execute("INSERT INTO coach_legacy_sessions VALUES (?)", (sid,))


class TakeoverTests(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.client = self.site.client
        self.hub = self.site.hub
        with closing(connect_auth()) as db:
            self.owner = db.execute("SELECT user_id FROM coach_conversations WHERE session_id=?", (self.site.sid,)).fetchone()[0]

    def old(self):
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            sid = self.client.post("/api/chat/sessions",json={}).json()["id"]
            self.assertFalse(sid.startswith("coach_"))
            return "/api/chat/sessions/" + sid

    def post(self, path, msg, key, **kw):
        return self.client.post(path+"/stream", json=dict(message=msg,client_request_id=key,**kw))

    def done(self, r):
        self.assertEqual(r.status_code, 200, r.text)
        frames = turns.chat.parse_sse(r.text)
        self.assertEqual(frames[-1][0], "message.done", r.text)
        return frames[-1][1]

    def test_same_commands_unpinned_pinned_and_existing_ids(self):
        other = self.old()
        pinned = self.site.base
        pin_legacy(self.owner,self.site.sid)
        fresh = "/api/chat/sessions/"+self.client.post("/api/chat/sessions",json={}).json()["id"]
        page = dict(page_type="problem",problem_id=146,path="/books/lru.html",title="LRU")
        with patch.object(self.site.site.service,"model_factory",side_effect=AssertionError):
            for path in (fresh, pinned, other):
                for key, msg in enumerate((FIRST,NEXT)):
                    post = lambda: self.post(path,msg,f"view{key}",page_context=page)
                    result = self.done(post())
                    self.assertEqual(result["usage"]["backend"],"site_animation")
                    self.assertEqual(result["interactive_view"],EXPECTED)
                    self.assertEqual(result,self.done(post()))
                    self.assertEqual(self.post(path,msg+"！",f"view{key}").status_code,409)
                history = self.client.get(path+"/messages").json()["items"]
                self.assertEqual([m["metadata"]["interactive_view"] for m in history[1::2]],[EXPECTED]*2)
                forged = dict(message_id=result["message_id"],frame=0,block=0)
                self.assertEqual(self.post(path,"解释这步","fake",view_event=forged).status_code,404)
        self.assertEqual(self.site.counts(),(12,0,6))
        self.assertFalse(self.hub.calls)

    def test_previous_plain_legacy_reply_and_original_key_are_retained(self):
        path = self.old()
        first = old_receipt(self.site,path.split("/")[-1],"两数之和怎么做的","old")
        self.assertEqual(first,self.done(self.post(path,"两数之和怎么做的","old")))
        self.assertEqual(self.done(self.post(path,NEXT,"now"))["interactive_view"],EXPECTED)
        self.assertFalse(self.hub.sent)
        self.assertEqual(first,self.done(self.post(path,"两数之和怎么做的","old")))
        for i, msg in enumerate(("第146题为什么错？不要读取我的数据，只解释算法。","你好，继续",
                                 "帮我复习第146题的哈希表原理","今天学什么","上次聊到哪里了")):
            self.site.done(self.post(path,msg,f"p{i}"))
            self.assertEqual(self.hub.sent[-1]["input_text"],msg)
            self.assertNotIn("learning_context",self.hub.sent[-1])
            self.assertNotIn("两数之和", json.dumps(self.hub.sent[-1],ensure_ascii=False))
        self.assertEqual(len(self.hub.sent),5)
        self.assertEqual(len(self.hub.threads),1)

    def test_repeated_playback_in_an_old_drawer_requires_adjacent_matching_turns(self):
        path = self.old()
        page = dict(path="/146",title="LRU",page_type="problem",problem_id=146)
        for i,text in enumerate((FIRST,NEXT)):
            old_receipt(self.site,path.split("/")[-1],text,"old"+str(i))
        self.assertTrue(self.client.get(path+"/messages").json()["session"]["local_history"])
        for i in range(3):
            result = self.done(self.post(path,NEXT,"now"+str(i),page_context=page))
            self.assertEqual(result["interactive_view"],EXPECTED)
        self.assertFalse(self.hub.sent)
        self.site.done(self.post(path,NEXT,"far",page_context=page))
        self.site.done(self.post(path,"其他问题","different"))
        self.site.done(self.post(path,NEXT,"after",page_context=page))
        self.assertEqual(len(self.hub.sent),3)
        for text in ("来个两数之和的动画","我想让你用动画演示两数之和"):
            self.assertEqual(coach_player.target(None,None,text,None),1)

    def test_short_replay_requires_the_latest_own_local_player(self):
        path = self.site.base
        page = dict(path="/146",title="LRU",page_type="problem",problem_id=146)
        for i, text in enumerate((FIRST, "再演示一下", "请再播放一遍。", NEXT)):
            key = f"free{i}"
            result = self.done(self.post(path, text, key, page_context=page))
            self.assertEqual(result["interactive_view"], EXPECTED)
            self.assertEqual(result["usage"]["backend"], "site_animation")
            self.assertEqual(result, self.done(self.post(path, text, key, page_context=page)))
        self.assertEqual(self.site.counts(), (8, 0, 4))
        self.assertFalse(self.hub.sent)
        self.site.done(self.post(self.old(), "再演示一下", "empty", page_context=page))
        self.site.done(self.post(path, "再演示一下，并分析复杂度", "more"))
        self.site.done(self.post(path, "再演示一下", "other", page_context=page))
        self.assertEqual(len(self.hub.sent), 3)

    def test_short_replay_ignores_mismatched_or_unfinished_receipts(self):
        self.done(self.post(self.site.base, FIRST, "direct"))
        sid = self.site.sid
        with closing(sqlite3.connect(self.site.db)) as db:
            db.execute("""UPDATE chat_messages SET metadata_json=json_set(metadata_json,
                       '$.interactive_view.blocks[0].problem_id',15)
                       WHERE session_id=? AND role='assistant'""", (sid,))
            db.commit()
            self.assertIsNone(coach_player.target(self.site.db, sid, "再演示一下", None))
            db.execute("""UPDATE chat_messages SET metadata_json=json_set(metadata_json,
                       '$.interactive_view.blocks[0].problem_id',1)
                       WHERE session_id=? AND role='assistant'""", (sid,))
            db.execute("UPDATE chat_request_ledger SET status='interrupted' WHERE session_id=?", (sid,))
            db.commit()
        self.assertIsNone(coach_player.target(self.site.db, sid, "再演示一下", None))

    def test_ordinary_id_wrong_account_single_sided_restore_and_export(self):
        path = self.old()
        sid = path.split("/")[-1]
        self.site.done(self.post(path,"unique-private-evidence","sent"))
        bob = create_user("OtherStudent","test-pass-2")
        self.client.cookies.set("forge_session", create_session(int(bob["id"])))
        for url in ("/messages","/actions","/requests/sent"):
            self.assertEqual(self.client.get(path+url).status_code,404)
        self.assertEqual(self.client.post(path+"/requests/sent/cancel",json={}).status_code,404)
        self.assertEqual(self.post(path,FIRST,"other").status_code,404)
        self.client.cookies.set("forge_session",self.site.site.token)
        self.assertIn(b"unique-private-evidence",study.export_database_snapshot(self.site.db))
        with closing(sqlite3.connect(self.site.db)) as db,db:
            db.execute("DELETE FROM chat_coach_migrations WHERE session_id=?", (sid,))
        for stage in range(2):
            self.assertNotIn(sid,self.client.get("/api/chat/sessions").text)
            self.assertNotIn(b"unique-private-evidence",study.export_database_snapshot(self.site.db))
            self.assertEqual(self.client.get(path+"/messages").status_code,404)
            self.assertEqual(self.post(path,FIRST,"new").status_code,404)
            with closing(connect_auth()) as db:
                db.execute("DELETE FROM coach_conversations WHERE session_id=?", (sid,))
        self.assertEqual(len(self.hub.sent),1)

    def test_delete_subject_queues_ordinary_thread_and_retries_without_account(self):
        path = self.old()
        self.site.done(self.post(path,"普通问题","sent"))
        with closing(connect_auth()) as db:
            db.execute("DELETE FROM users WHERE id=?", (self.owner,))
        self.assertEqual(len(coach_access._outbox(None)),1)
        with patch.object(coach_access.coach_client,"revoke",side_effect=OSError):
            asyncio.run(coach_access.retry_revocations())
        self.assertEqual(len(coach_access._outbox(None)),1)
        asyncio.run(coach_access.retry_revocations())
        self.assertFalse(coach_access._outbox(None))
        self.assertFalse(self.hub.threads)

    def test_concurrent_activation_and_failure_between_databases(self):
        from concurrent.futures import ThreadPoolExecutor
        sid = self.old().split("/")[-1]
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(coach_bindings.activate,self.owner,self.site.db,sid) for _ in range(2)]
            for f in futures:
                f.result(timeout=5)
        self.assertIn(sid,coach_access.visible_sessions(self.owner))
        with closing(connect_auth()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM coach_conversations WHERE session_id=?", (sid,)).fetchone()[0],1)
        path = self.old()
        with closing(sqlite3.connect(self.site.db)) as db,db:
            db.execute("INSERT INTO chat_coach_migrations VALUES(?,?)",(path.split("/")[-1],"orphan"))
        self.assertEqual(self.post(path,FIRST,"new").status_code,404)
        self.assertFalse(self.hub.sent)

    def test_old_conversation_permissions_and_binding_loss(self):
        path = self.old()
        self.assertEqual(self.post(path,"我的第146题进度如何？","q").status_code,403)
        self.assertFalse(self.hub.sent)
        self.client.post("/api/chat/learning-access",json={})
        self.site.done(self.post(path,"我的第146题进度如何？","p"))
        self.assertIn("learning_context",self.hub.sent[-1])
        self.assertEqual(self.client.delete("/api/chat/learning-access").status_code,200)
        for url in (path+"/messages",path+"/requests/p",path+"/actions"):
            self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.post(path,FIRST,"late").status_code,404)
        self.assertEqual(self.post(path,"我的第146题进度如何？","p").status_code,404)
        self.assertNotIn(path.split("/")[-1],{m["id"] for m in self.client.get("/api/chat/sessions").json()["items"]})
        with closing(connect_auth()) as db,db:
            db.execute("DELETE FROM coach_conversations WHERE session_id=?", (path.split("/")[-1],))
        self.assertEqual(self.post(path,"你好","late").status_code,404)
        self.assertEqual(self.client.get(path+"/messages").status_code,404)
        self.assertEqual(len(self.hub.sent),1)

    def test_old_and_pinned_do_not_use_legacy_models_or_personal_tools(self):
        pin_legacy(self.owner,self.site.sid)
        for path in (self.old(),self.site.base):
            with (patch.object(self.site.site.service,"model_factory",side_effect=AssertionError),
                  patch.object(self.site.site.service,"preflight",side_effect=AssertionError),
                  patch.object(self.site.site.service,"stream_reply",side_effect=AssertionError),
                  patch.object(self.site.site.service,"_process_memory",side_effect=AssertionError),
                  patch.object(self.site.site.service,"_schedule_inferred_memory",side_effect=AssertionError),
                  patch.dict(os.environ,AI_API_KEY="",AI_MODEL="")):
                self.site.done(self.post(path,"第146题为什么错？不要读取我的数据，只解释算法。","denied"))
                self.assertNotIn("learning_context",self.hub.sent[-1])
                body = dict(study_mode="code",practice_snapshot="print(2)")
                self.done(self.post(path,"第146题为什么错？","attachment",**body))
                self.assertIn("practice_snapshot",self.hub.sent[-1])
                self.assertNotIn("learning_context",self.hub.sent[-1])
                self.assertEqual(self.post(path,"我的进度如何？","read").status_code,400)
            self.assertEqual(self.client.get(path+"/actions?status=pending&receipts=1").json()["proposals"],True)
        self.assertEqual(len(self.hub.sent),4)

    def test_non_playback_and_other_session_history_are_not_shortcut(self):
        self.done(self.post(self.site.base,FIRST,"first"))
        path = self.old()
        for i, msg in enumerate((NEXT,"请只用文字解释两数之和","不要默认动画，改用 [5,0,9] 演示移动零",
                                 "演示一下两数之和并画个表格","请给我演示一下两数之和的原理","演示第9999题")):
            self.site.done(self.post(path,msg,str(i)))
        self.assertEqual(len(self.hub.sent),6)

    def test_partial_configuration_and_disabled_chat_fail_closed(self):
        path = self.old()
        with patch.dict(os.environ),patch.object(self.site.site.service,"stream_reply",side_effect=AssertionError):
            del os.environ["IF_CHAT_BACKEND"]
            self.assertEqual(self.post(path,"普通提问","bad").status_code,503)
            os.environ["IF_CHAT_BACKEND"]="agenthub"
            os.environ["AI_ENABLED"]="0"
            with patch("interview_forge.ai.chat.coach_turns.AIConfigStore") as store:
                store.return_value.get_profile.return_value=None
                self.assertEqual(self.post(path,"普通提问","off").status_code,503)
            os.environ["AI_ENABLED"]="1"
            del os.environ["IF_COACH_TOKEN"]
            self.assertEqual(self.post(path,"普通提问","off2").status_code,503)
        self.assertFalse(self.hub.sent)
        self.assertEqual(self.site.counts()[:2],(0,0))

    def test_removed_and_legacy_settings_cannot_generate_or_dispatch_but_receipts_survive(self):
        old = self.old()
        text = "旧版文字记录"
        done = old_receipt(self.site,old.split("/")[-1],text,"existing")
        current = self.site.base
        first = self.done(self.post(current,"普通问题","ready"))
        before = self.site.counts(),len(self.hub.calls)
        with (patch.object(self.site.site.service,"preflight",side_effect=AssertionError),
              patch.object(self.site.site.service,"stream_reply",side_effect=AssertionError),
              patch.object(self.site.site.service,"model_factory",side_effect=AssertionError),
              patch.object(self.site.site.service,"_process_memory",side_effect=AssertionError),
              patch.object(self.site.site.service,"_schedule_inferred_memory",side_effect=AssertionError)):
            for backend,token in [(None,None),("legacy",None),("legacy","t"*40),("agenthub",None),("other","t"*40)]:
                with patch.dict(os.environ):
                    os.environ.pop("IF_CHAT_BACKEND",None)
                    os.environ.pop("IF_COACH_TOKEN",None)
                    if backend:
                        os.environ["IF_CHAT_BACKEND"]=backend
                    if token:
                        os.environ["IF_COACH_TOKEN"]=token
                    for path in (old,current):
                        for msg in ("本题提示","看看我的进度","记住我今天的目标","把每日学习目标设置为3轮","普通问题"):
                            failure=self.post(path,msg,"offline")
                            self.assertEqual(failure.status_code,503)
                            self.assertEqual(failure.json()["error_category"],"coach_unavailable")
                        self.assertEqual(self.client.post(path+"/stream",json={"message":"普通问题"}).status_code,503)
                    self.assertEqual(self.done(self.post(old,text,"existing")),done)
                    self.assertEqual(self.done(self.post(current,"普通问题","ready")),first)
                    self.assertEqual(self.client.get(old+"/requests/existing").json()["status"],"completed")
        self.assertEqual((self.site.counts(),len(self.hub.calls)),before)

    def test_scoped_negation_and_normalized_labels(self):
        def offer(text):
            return coach_teaching.offer(text,None,"auto",None,personal=False)
        for text in ("不要默认动画，改用 [5,0,9] 演示移动零","不用原题动画，请用我给的数组 [3,2,1] 动态演示排序",
                     "别只给文字，画出步骤图","用一句话解释，再画一个柱状图，甲7乙3","我有一道题，给我演示下二分查找"):
            self.assertIsNotNone(offer(text),text)
        self.assertEqual(offer("LC3. 用 abba 演示滑窗")["problem_id"],3)
        for kind in ("柱图","柱状图","表格","流程图"):
            self.assertIsNotNone(offer(f"请用{kind}展示西岸14、南岛0、北林-5，用一句话解释。"))
        self.assertIsNone(offer("请用一句话解释动画中的状态"))
        self.assertEqual(offer("从第1题切到第15题，放原题动画")["problem_id"],15)
        self.assertIsNone(offer("比较第1题与第15题"))
        done = self.done(self.post(self.site.base,"从第1题切到第15题，放原题动画","switch"))
        self.assertEqual(done["interactive_view"]["blocks"][0]["problem_id"],15)
        for text in ("请只用文字说明，别再画图","不需要动画","一句话回答","LC3.5 演示","第零题","第零道题"):
            self.assertIsNone(offer(text),text)
        for b in (dict(type="table",columns=["é","e\u0301"],rows=[[1,2]]),
                  dict(type="bars",labels=["é","e\u0301"],values=[1,2]),
                  dict(type="graph",nodes=["é","e\u0301"],edges=[[0,1,3]],start=0,
                       steps=[dict(node=0,distances=[0,3],parents=[None,0]),dict(node=1,distances=[0,3],parents=[None,0])])):
            self.assertIsNone(coach_teaching.validated_interactive({"v":1,"blocks":[dict(b,title="测试")]}))
