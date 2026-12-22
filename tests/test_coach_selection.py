"""Selected Coach state is scoped to a completed, authorized site message."""
from contextlib import closing
import json
import sqlite3
import unittest
from unittest.mock import patch

from interview_forge.ai.chat import coach_selection as selection
from interview_forge.services.auth import create_user, create_session
from tests import test_coach_turns as turns
from tests.test_coach_components import SEQUENCE, BARS, TABLE, ANIMATION, EXAMPLE, blocks
from tests.test_coach_motion import TRACE, GRAPH

BINARY = {"type":"example","kind":"binary_search","input":[1,2,4],"target":4}
WINDOW = {"type":"example","kind":"sliding_window","input":"abba"}
TOPIC = {"type":"example","kind":"linked_list"}


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.hub = self.site.hub
        self.client = self.site.client

    def start(self, *parts):
        self.hub.complete_fields = {"interactive_view":blocks(*parts)}
        mid = self.site.done(self.site.send(message="请图解"))
        return {"message_id":mid, "block":0, "frame":0}

    def send(self, event, key="next", **extra):
        return self.site.send(view_event=event, client_request_id=key,
                              **{"message":"为什么这一步这样做？", **extra})

    def test_same_thread_and_receipt_only(self):
        event = dict(self.start(TABLE, SEQUENCE, GRAPH), block=2, frame=1)
        rid = next(iter(self.hub.runs))
        self.hub.complete_fields = {"interactive_view":blocks(TRACE)}
        done = self.site.done(self.send(event))
        self.assertEqual(self.hub.sent[1]["view_event"], {"run_id":rid,"block":2,"frame":1})
        self.assertEqual(done, self.site.done(self.send(event)))
        self.assertEqual(self.send(dict(event, frame=0)).status_code,409)
        self.assertEqual(self.send(dict(event, block=1)).status_code,409)
        self.assertEqual(self.site.send(client_request_id="next",message="为什么这一步这样做？").status_code,409)
        history = self.client.get(self.site.base+"/messages").json()["items"]
        self.assertEqual(history[1]["metadata"]["interactive_view"],blocks(TABLE,SEQUENCE,GRAPH))
        self.assertEqual(history[-1]["metadata"]["interactive_view"],blocks(TRACE))
        self.assertNotIn(rid,str(history))
        self.assertEqual((len(self.hub.sent),self.site.counts()),(2,(4,2,2)))

    def test_reject_mixed_and_untrusted_before_dispatch(self):
        event = self.start(BARS, TRACE)
        with patch("interview_forge.ai.chat.coach_learning.project",side_effect=AssertionError("no learning")):
            for bad in (None, {}, dict(event,run_id=next(iter(self.hub.runs))),dict(event,block=True),
                        dict(event,frame=0.0),dict(event,frame=-1),dict(event,frame=4096),dict(event,block=4),
                        dict(event,frame=3),dict(event,block=2),dict(event,block=1,frame=3),
                        dict(event, cue=None),dict(event, cue="x"),dict(event,sample=EXAMPLE)):
                self.assertEqual(self.send(bad).status_code,422,bad)
            for mixed in (dict(study_mode="code"),dict(practice_snapshot="x"),dict(page_context=None),
                          dict(learning_context={}),dict(message="我的第146题进度如何？"),
                          dict(message="我的到期队列有哪些题？"),dict(message="请解读我的近7天学习画像，可用30分钟"),
                          dict(message="将第146题标记为薄弱"),dict(message="同步LeetCode")):
                self.assertIn(self.send(event,**mixed).status_code,(400,422))
        self.assertEqual((len(self.hub.sent),self.site.counts()),(1,(2,1,1)))

    def test_custom_sample_is_single_use_and_hashed_only(self):
        event = self.start(WINDOW)
        trial = dict(WINDOW,input="示例7Qabc")
        for sample in (None, EXAMPLE, BINARY, {"type":"example","kind":"sliding_window"},
                       dict(trial,script="x"), dict(trial,input="a"*13),dict(trial,input="x?")):
            self.assertEqual(self.send(dict(event,sample=sample)).status_code,422)
        self.assertEqual(self.send(dict(event,frame=5)).status_code,422)
        event.update(frame=6,sample=trial)
        self.hub.complete_fields = {}
        self.hub.mode = "headers"
        self.assertIn("coach_recover",self.send(event).text)
        self.assertEqual(self.send(dict(event,sample=WINDOW)).status_code,409)
        self.hub.resolution = 200
        self.site.done(self.send(event))
        self.assertEqual(len(self.hub.sent),2)
        self.assertEqual(self.hub.sent[1]["view_event"]["sample"],trial)
        self.assertEqual((len(self.hub.runs),self.site.counts()),(2,(4,2,2)))
        with closing(sqlite3.connect(self.site.db)) as conn:
            self.assertNotIn(trial["input"],"\n".join(conn.iterdump()))

    def test_animation_topic_cue_and_incompatible_optional_fields(self):
        event = self.start(ANIMATION)
        for bad in (dict(event,frame=1),dict(event,cue=""),dict(event,cue="x"*121),
                    dict(event,cue="a\nb"),dict(event,cue="https://example.org"),
                    dict(event,cue="a",sample=EXAMPLE)):
            self.assertEqual(self.send(bad).status_code,422)
        self.assertIn(self.send(dict(event,cue="password = abc")).status_code,(400,422))
        self.site.done(self.send(event))
        self.assertNotIn("cue",self.hub.sent[-1]["view_event"])
        self.site.done(self.send(dict(event,frame=4095,cue="先取出最近访问的键"),"cue"))
        self.assertEqual(self.hub.sent[-1]["view_event"]["frame"],4095)

    def test_cross_account_session_revocation_and_mismatched_metadata(self):
        event = self.start(SEQUENCE)
        other = self.client.post("/api/chat/sessions",json={}).json()["id"]
        body = {**self.site.body,"view_event":event}
        self.assertEqual(self.client.post(f"/api/chat/sessions/{other}/stream",json=body).status_code,404)
        self.assertEqual(self.send(dict(event,message_id="0"*32)).status_code,404)
        with closing(sqlite3.connect(self.site.db)) as db, db:
            meta = json.loads(db.execute("SELECT metadata_json FROM chat_messages WHERE role='assistant'").fetchone()[0])
            meta["interactive_view"] = blocks(BARS)
            db.execute("UPDATE chat_messages SET metadata_json=? WHERE role='assistant'",(json.dumps(meta),))
        self.assertEqual(self.send(event).status_code,404)
        self.client.post("/api/chat/learning-access",json={})
        self.site.done(self.site.send(client_request_id="p",message="我的第146题进度如何？"))
        self.assertEqual(self.client.delete("/api/chat/learning-access").status_code,200)
        self.assertEqual(self.send(event).status_code,404)
        bob = create_user("OtherStudent", "test-pass-2")
        self.client.cookies.set("forge_session",create_session(int(bob["id"])))
        self.assertEqual(self.client.post(f"/api/chat/sessions/{other}/stream",json=body).status_code,404)
        self.assertEqual(len(self.hub.sent),2)

    def test_all_block_bounds(self):
        for block, last in [(TRACE,2),(GRAPH,3),(TABLE,1),(SEQUENCE,2),(BARS,2),(TOPIC,0),
                            (EXAMPLE,4),(BINARY,2),(WINDOW,4),(dict(BINARY,input=[]),0)]:
            for frame in [last,last+1]:
                event = {"block":0,"frame":frame}
                self.assertEqual(selection.matches(blocks(block),event),frame==last,block)

    def test_followup_after_lost_headers_resolves_only_original_key(self):
        event = dict(self.start(TABLE), frame=1)
        self.hub.complete_fields = {"interactive_view":blocks(GRAPH)}
        self.hub.mode = "headers"
        self.assertIn("coach_recover", self.send(event).text)
        self.hub.resolution = 200
        self.hub.complete(list(self.hub.runs)[-1])
        status = self.client.get(self.site.base+"/requests/next").json()
        self.assertEqual(status["status"],"completed")
        response = self.send(event)
        self.site.done(response)
        self.assertEqual(turns.chat.parse_sse(response.text)[-1][1]["interactive_view"],blocks(GRAPH))
        self.assertEqual((len(self.hub.sent),self.site.counts()),(2,(4,2,2)))
