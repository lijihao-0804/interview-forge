"""Combined teaching blocks share one authoritative receipt and one charge."""
import json
import unittest
from contextlib import closing
import sqlite3
from unittest.mock import patch

from interview_forge.ai.chat import coach_teaching
from tests import test_coach_turns

SEQUENCE = {"type":"sequence", "title":"复习安排", "items":["读题","手推","复盘"], "active":1}
BARS = {"type":"bars", "title":"清晨气温", "labels":["甲","乙","丙"], "values":[-8,-2,-5]}
TABLE = {"type":"table", "title":"图书清单", "columns":["书名","册数","书架"],
         "rows":[["春雨",3,"东架"],["山风",1,"西架"]]}
ANIMATION = {"type":"animation", "problem_id":146}
EXAMPLE = {"type":"example", "kind":"array", "input":[0,2,3,0]}
COMPOSE = "请先展示第146题 LRU 缓存的原题动画，再用独立的步骤序列展示我的复习安排：读题、手推、复盘。突出当前的手推。"


def blocks(*data):
    return {"v":1,"blocks":list(data)}


class ComponentContract(unittest.TestCase):
    def test_shapes_ranges_and_whole_view_rejection(self):
        validate = coach_teaching.validated_interactive
        for valid in [blocks(SEQUENCE),blocks(BARS,BARS),blocks(TABLE,EXAMPLE,BARS,SEQUENCE),
                      blocks(dict(TABLE,columns=["A","B","C","D","E"],rows=[["𠮷"*64,-999999,0,1,999999]]*8)),
                      blocks(dict(BARS,values=[0]*3)),blocks(dict(SEQUENCE,title="𠮷"*48,items=["𠮷"*32]*12,active=11)),
                      blocks(dict(BARS,labels=list("abcdefghij"),values=list(range(10))))]:
            self.assertEqual(validate(valid),valid)
        for invalid in [blocks(SEQUENCE,TABLE,ANIMATION,BARS,BARS),blocks(ANIMATION,EXAMPLE),
                        blocks(EXAMPLE,EXAMPLE),blocks(ANIMATION,ANIMATION),blocks(),blocks(None),blocks([])]:
            self.assertIsNone(validate(invalid), invalid)
        for bad in [dict(SEQUENCE,active=True),dict(SEQUENCE,active=3),dict(SEQUENCE,active=-1),
                    dict(SEQUENCE,items=["a"]*13),dict(SEQUENCE,items=["a","x"*33]),
                    dict(SEQUENCE,action="sync"),dict(SEQUENCE,title="𠮷"*49),
                    dict(BARS,labels=["a","a","b"]),dict(BARS,labels=["a"]),
                    dict(BARS,values=[1,-1000000,0]),dict(BARS,values=[1,2,False]),
                    dict(BARS,values=[2,3,1.0]),dict(BARS,values=None),
                    dict(TABLE,rows=[]),dict(TABLE,rows=[["x",1]]),dict(TABLE,rows=TABLE["rows"]*5),
                    dict(TABLE,columns=["a","b","a"]),dict(TABLE,rows=[["x",None,"y"]]),
                    dict(TABLE,rows=[["𠮷"*65,3,"书"]]),dict(TABLE,rows=[["x",True,"a"]])]:
            self.assertIsNone(validate(blocks(TABLE,bad,BARS)), bad)
        self.assertIsNone(validate(blocks(ANIMATION,TABLE),94))

    def test_untrusted_text(self):
        for text in ["", "a ", "\u3000a", "a\r", "a\nb", "a\u2028b", "a\u200db", "a\x00",
                     "a\ufeff", "\u034f", "a\u3164b", "a\ufe0f", "a\U000e0100", "\ud800",
                     "［［ui:］］", "x]]", "＜b＞", "&lt;img&gt;", "\x60a\x60", "javascript:alert(1)",
                     "file:/local", "https://example.org", "www.example.org", "example.org", "//abc",
                     "[演示](a)", "[演示][a]", "[x]: /p", "onclick = fn", "eval(1)", "alert(1)",
                     "例子.com", "example。org", "实测．net", "javascript：foo", "[x]：文本"]:
            for bad in [dict(BARS,title=text),dict(SEQUENCE,items=["y",text]),dict(TABLE,rows=[[1,text,"a"]])]:
                self.assertIsNone(coach_teaching.validated_interactive(blocks(TABLE,bad)),repr(text))
        for text in ("DP：A 到 B", "LRU：淘汰", "dp[i][j]", "🧮", "x + 2", "滑动窗口", "温度 -5 °C"):
            self.assertTrue(coach_teaching._label(text), text)

    def test_compact_budget_counts_codepoints_and_escaped_characters(self):
        def compact(v):
            return json.dumps(v,ensure_ascii=False,separators=(",",":"))
        value = blocks(*(dict(TABLE,columns=list("abcde"), rows=[["𠮷"*64]*5 for i in range(8)])
                         for _ in range(4)))
        needed = 12280-len(compact(value))
        self.assertGreater(needed,0)
        for block in value["blocks"]:
            for row in block["rows"]:
                for i in range(5):
                    size = min(needed,64)
                    row[i] = '"'*size + "𠮷"*(64-size)
                    needed -= size
        self.assertEqual(len(compact(value)),12280)
        self.assertIsNotNone(coach_teaching.validated_interactive(value))
        value["blocks"][-1]["title"] += "题"
        self.assertIsNone(coach_teaching.validated_interactive(value))

    def test_mixed_public_first_message_order_history_invalid_replay(self):
        site = test_coach_turns.CoachTurnTests()
        site.setUp()
        self.addCleanup(site.doCleanups)
        view = blocks(ANIMATION,SEQUENCE)
        site.hub.complete_fields = {"interactive_view":view}
        with patch("interview_forge.ai.chat.coach_learning.project") as read:
            first = site.send(message=COMPOSE)
            site.done(first)
            read.assert_not_called()
        self.assertEqual(site.hub.sent[0]["presentation"],"interactive-v1")
        self.assertNotIn("learning_context",site.hub.sent[0])
        self.assertEqual(site.client.get(site.base+"/messages").json()["items"][-1]["metadata"]["interactive_view"],view)
        site.hub.complete_fields = {"interactive_view":blocks(BARS,dict(TABLE,title="x\u200b"))}
        bad = site.send(client_request_id="mixed",message="做一个表格和一张图")
        site.done(bad)
        self.assertNotIn("interactive_view",bad.text)
        site.done(site.send(message=COMPOSE))
        with closing(sqlite3.connect(site.db)) as db:
            rows = [json.loads(row[0])["done"] for row in db.execute("SELECT result_json FROM chat_request_ledger ORDER BY rowid")]
        self.assertEqual(rows[0]["interactive_view"],view)
        self.assertNotIn("interactive_view",rows[1])
        self.assertEqual((len(site.hub.sent),site.counts()),(2,(4,2,2)))
