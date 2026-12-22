"""Dynamic illustrations must come from a validated, authoritative Run."""
import unittest
from copy import deepcopy
from unittest.mock import patch

from interview_forge.ai.chat import coach_teaching as teaching
from tests import test_coach_turns as turns
from tests.test_coach_components import TABLE, SEQUENCE, ANIMATION, EXAMPLE, blocks

TRACE = {"type": "trace", "title": "插入排序 · 插入 2", "frames": [
    {"caption": "取出 2，准备插入有序前缀。", "cells": [1, 4, 2], "active": 2},
    {"caption": "4 比 2 大，向右移动一格。", "cells": [1, "空位", 4, "待插入 2"], "active": 1},
    {"caption": "1 不大于 2，把 2 放在它后面。", "cells": [1, 2, 4], "active": 1},
]}
GRAPH = {"type": "graph", "title": "从 A 出发的最短路", "nodes": list("ABCDE"), "start": 0,
         "edges": [[0, 1, 4], [0, 2, 1], [2, 1, 1], [2, 3, 5], [1, 3, 4], [3, 1, 0]],
         "steps": [
             {"node": 0, "distances": [0, 4, 1, None, None], "parents": [None, 0, 0, None, None]},
             {"node": 2, "distances": [0, 2, 1, 6, None], "parents": [None, 2, 0, 2, None]},
             {"node": 1, "distances": [0, 2, 1, 6, None], "parents": [None, 2, 0, 2, None]},
             {"node": 3, "distances": [0, 2, 1, 6, None], "parents": [None, 2, 0, 2, None]},
         ]}
ZERO = {"type": "graph", "title": "零权环", "nodes": ["甲", "乙", "起点"], "start": 2,
        "edges": [[2, 1, 0], [2, 0, 0], [0, 1, 0], [1, 0, 0]],
        "steps": [{"node": n, "distances": [0, 0, 0], "parents": [2, 2, None]} for n in (2, 0, 1)]}
ISOLATED = {"type": "graph", "title": "源点无出边", "nodes": ["这里", "远方"], "start": 0,
            "edges": [[1, 0, 999]], "steps": [{"node": 0, "distances": [0, None], "parents": [None, None]}]}


class MotionContract(unittest.TestCase):
    def test_explicit_visual_target_and_custom_data_ignore_incidental_page(self):
        site = turns.CoachTurnTests()
        site.setUp()
        self.addCleanup(site.doCleanups)
        page = dict(title="LRU 缓存", path="/146", page_type="problem", problem_id=146)
        message = "请在第912题用图解展示排序"
        site.hub.mode = "headers"
        site.hub.complete_fields = {"interactive_view": blocks(TRACE)}
        self.assertIn("coach_recover", site.send(message=message, page_context=page).text)
        site.hub.resolution = 200
        with patch.object(teaching, "offer", side_effect=AssertionError("must reuse original offer")):
            response = site.send(message=message, page_context=page)
        site.done(response)
        self.assertNotIn("page_context", site.hub.sent[0])
        self.assertEqual(len(site.hub.sent), 1)
        self.assertIn("interactive_view", response.text)
        self.assertEqual(site.send(message=message, page_context=dict(page, problem_id=912)).status_code, 409)
        self.assertEqual(site.counts(), (2, 1, 1))
        site.hub.complete_fields = {"interactive_view": blocks(EXAMPLE)}
        response = site.send(client_request_id="own", message="演示数组 [0,2,3,0] 的移零过程", page_context=page)
        self.assertIn("interactive_view", response.text)
        self.assertNotIn("page_context", site.hub.sent[-1])
        self.assertNotIn("omit_page", site.hub.sent[-1])
        self.assertNotIn("omit_page", site.client.get(site.base+"/messages").text)
        for i, msg in enumerate(("演示本题输入 [1,3,2]", "用这道题的数组 [1,2] 演示", "演示第146题 [2,3]")):
            response = site.send(client_request_id=f"here{i}", message=msg, page_context=page)
            self.assertNotIn("interactive_view", response.text)
            self.assertEqual(site.hub.sent[-1]["page_context"]["problem_id"], 146)
        response = site.send(client_request_id="selection", message=message,
                             page_context=dict(page, selected_text="这段文字"))
        self.assertNotIn("presentation", site.hub.sent[-1])
        self.assertIn("selected_text", site.hub.sent[-1]["page_context"])

    def test_trace_and_exclusion(self):
        frame = TRACE["frames"][0]
        full = dict(frame, caption="𠮷"*80, cells=["行"*24, -999999, 999999]*4, active=11)
        for demo in (TRACE, dict(TRACE, frames=[full]*12), GRAPH, ZERO, ISOLATED):
            view = blocks(TABLE, demo, SEQUENCE, TABLE)
            self.assertEqual(teaching.validated_interactive(view, 99999), view)
            for extra in (TRACE, GRAPH, EXAMPLE, ANIMATION):
                self.assertIsNone(teaching.validated_interactive(blocks(demo, TABLE, extra)))
        for bad in (None, {}, dict(frame, caption="a"*81), dict(frame, caption="www.example.com"),
                    dict(frame, active=True), dict(frame, active=-1), dict(frame, active=3),
                    dict(frame, code="print(1)"), dict(frame, cells=[1]*13), dict(frame, cells=[]),
                    dict(frame, cells=[1, 2, True]), dict(frame, cells=[1, 2, -1000000]),
                    dict(frame, cells=[1, 2, "a"*25]), dict(frame, cells=[1, 2, "<button>"])):
            self.assertIsNone(teaching.validated_interactive(blocks(TABLE, dict(TRACE, frames=[bad, frame]))))
        for bad in (dict(TRACE, frames=[frame]), dict(TRACE, frames=[frame]*13), dict(TRACE, title=""),
                    dict(TRACE, script="x")):
            self.assertIsNone(teaching.validated_interactive(blocks(bad, TABLE)))

    def test_graph_is_a_verified_projection(self):
        for bad in (dict(GRAPH, start=True), dict(GRAPH, start=5), dict(GRAPH, start=-1),
                    dict(GRAPH, nodes=["A"]*5), dict(GRAPH, nodes=["a"*13]+list("BCDE")),
                    dict(GRAPH, edges=[]), dict(GRAPH, edges=[[1, 2, 0]]*17),
                    dict(GRAPH, steps=None), dict(GRAPH, steps=GRAPH["steps"][:-1]),
                    dict(ZERO, steps=list(reversed(ZERO["steps"]))),
                    {k:v for k,v in GRAPH.items() if k != "steps"}):
            self.assertIsNone(teaching.validated_interactive(blocks(SEQUENCE, bad)))
        for edge in ([0, 1, 7], [2, 2, 0], [1, 0, True], [1, 0, -1], [1, 0, 1000],
                     [1, 5, 1], [1, 0, 1.0], [None, 0, 1], [False, 2, 0], [1, 2]):
            self.assertIsNone(teaching.validated_interactive(blocks(dict(GRAPH, edges=GRAPH["edges"]+[edge]))))
        for field, i, value in (("distances", 0, False), ("distances", 3, 7), ("distances", 4, 0),
                                ("parents", 2, False), ("parents", 3, 1), ("parents", 1, 2.0)):
            bad = deepcopy(GRAPH)
            bad["steps"][-1][field][i] = value
            self.assertIsNone(teaching.validated_interactive(blocks(TABLE, bad)))
        for patch in ({"node": True}, {"node": 2}, {"note": "x"}, {"parents": []}, {"distances": None}):
            bad = deepcopy(GRAPH)
            bad["steps"][0].update(patch)
            self.assertIsNone(teaching.validated_interactive(blocks(bad)))

    def test_unknown_exercise_reconnect_replay_and_revocation(self):
        site = turns.CoachTurnTests()
        site.setUp()
        self.addCleanup(site.doCleanups)
        site.client.post("/api/chat/learning-access", json={})
        view = blocks(SEQUENCE, GRAPH)
        site.hub.complete_fields = {"interactive_view": view}
        site.hub.mode = "headers"
        question = "请演示第99999题给出的有向图最短路"
        self.assertIn("coach_recover", site.send(message=question).text)
        self.assertEqual(site.hub.sent[0]["presentation"], "interactive-v1")
        site.hub.resolution = 200
        site.hub.complete(next(iter(site.hub.runs)))
        self.assertEqual(site.client.get(site.status).json()["status"], "completed")
        history = site.client.get(site.base+"/messages").json()["items"]
        self.assertEqual(history[-1]["metadata"]["interactive_view"], view)
        response = site.send(message=question)
        self.assertEqual(turns.chat.parse_sse(response.text)[-1][1]["interactive_view"], view)
        self.assertEqual((len(site.hub.sent), site.counts()), (1, (2, 1, 1)))
        for i, wrong in enumerate((ANIMATION, EXAMPLE, {"type":"animation", "problem_id":99999})):
            site.hub.complete_fields = {"interactive_view": blocks(TABLE, wrong)}
            response = site.send(client_request_id=f"wrong{i}", message=question)
            site.done(response)
            self.assertNotIn("interactive_view", response.text)
        site.hub.complete_fields = {"interactive_view": blocks(TRACE)}
        study = site.send(client_request_id="study", message="请查询我的第1题进度")
        site.done(study)
        self.assertIn("learning_context", site.hub.sent[-1])
        self.assertNotIn("interactive_view", study.text)
        self.assertEqual(site.client.delete("/api/chat/learning-access").status_code, 200)
        self.assertEqual(site.client.get(site.base+"/messages").status_code, 404)
        self.assertEqual(site.send(message=question).status_code, 404)
