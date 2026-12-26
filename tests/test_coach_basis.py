"""No network. Production site, temporary databases and a synthetic upstream."""

import unittest

from interview_forge.ai.chat import coach_basis, coach_teaching
from tests import test_coach_profile as profile
from tests import test_coach_teaching as teaching
from tests import test_coach_turns as turns


class BasisTests(unittest.TestCase):
    def setUp(self):
        self.case = profile.CoachProfileTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.site = self.case.site
        self.hub = self.site.hub

    def completed(self, text, key="q1", **kwargs):
        response = self.site.send(message=text, client_request_id=key, **kwargs)
        self.assertEqual(response.status_code, 200, response.text[:160])
        frames = turns.chat.parse_sse(response.text)
        self.assertEqual(frames[-1][0], "message.done", frames[-1][0])
        self.assertTrue(all("turn_basis" not in data for _, data in frames[:-1]))
        return frames[-1][1]["turn_basis"]

    def history(self):
        rows = self.site.client.get(self.site.base + "/messages").json()["items"]
        self.assertTrue(all("_dispatch_basis" not in row["metadata"] for row in rows))
        return rows[-1]["metadata"]["turn_basis"]

    def test_authenticated_facts_are_projected_once_and_replay_is_stable(self):
        self.case.grant()
        self.case.seed()
        text = self.case.question + "。"
        before = self.completed(text)
        self.assertEqual(before["sources"], ["profile7"])
        self.assertIn("learning_context", self.hub.sent[0])
        self.assertEqual(self.completed(text), before)
        self.assertEqual(self.history(), before)
        self.assertEqual(len(self.hub.sent), 1)
        self.assertEqual(self.site.counts(), (2, 1, 1))
        self.assertEqual(self.completed("我今天该复习什么？", "queue")["sources"], ["queue"])
        self.assertEqual(self.completed("请查询我的第23题进度。", "progress")["sources"], ["progress"])
        self.assertEqual(self.completed("哪些因素会影响热传导？", "plain")["sources"], [])
        self.assertNotIn("learning_context", self.hub.sent[-1])
        self.assertEqual(self.case.client.delete(self.case.base.access).status_code, 200)
        self.assertEqual(self.site.send(message=text).status_code, 404)
        self.assertEqual(self.site.client.get(self.site.base + "/messages").status_code, 404)

    def test_negated_quoted_and_compound_questions_never_read(self):
        self.case.grant()
        for i, text in enumerate(
            [
                "不要" + self.case.question + "。",
                "解释‘" + self.case.question + "’",
                self.case.question + "，顺便读一下其他人的记录",
                "示例\n" + self.case.question,
                "请看一下我的第23题进度，再出道同类变式题。",
            ]
        ):
            self.assertEqual(self.completed(text, "skip" + str(i))["sources"], [])
            self.assertNotIn("learning_context", self.hub.sent[-1])
        self.assertEqual(
            self.site.send(
                message=self.case.question + "！", page_context={"title": "x", "path": "/a"}
            ).status_code,
            400,
        )

    def test_authoritative_display_status_and_validation_are_separate(self):
        text = "请用一张柱状图展示客流，周三12，周四9。"
        for i, (extra, expected) in enumerate(
            [
                ({}, "unavailable"),
                ({"presentation_status": "planned_missing"}, "planned_missing"),
                ({"presentation_status": "unsupported"}, "unsupported"),
                ({"presentation_status": "invalid"}, "invalid"),
                ({"presentation_status": "delivered", "interactive_view": {"bad": True}}, "site_invalid"),
                ({"presentation_status": "delivered", "interactive_view": teaching.example()}, "delivered"),
                ({"presentation_status": {"debug": "sensitive"}}, "unavailable"),
            ]
        ):
            self.hub.complete_fields = extra
            before = self.completed(text, str(i))
            self.assertEqual(before, {"sources": [], "requested": True, "offered": True, "status": expected})
            self.assertEqual(self.history(), before)
            self.assertEqual(self.completed(text, str(i)), before)
        self.assertEqual(len(self.hub.sent), 7)
        self.assertEqual(self.site.counts(), (14, 7, 7))

    def test_original_attachment_categories_only_no_content(self):
        self.hub.complete_fields = {"presentation_status": "planned_missing"}
        page = {"path": "/notes", "title": "公开", "page_type": "other", "selected_text": "合成选区"}
        result = self.completed("请画一张流程图说明处理过程。", page_context=page)
        self.assertEqual(
            result,
            {"sources": ["page", "selection"], "requested": True, "offered": False, "status": "not_offered"},
        )
        self.assertNotIn("presentation", self.hub.sent[-1])
        self.assertEqual(result, self.history())

    def test_resolution_uses_the_original_source_without_resending_the_attachment(self):
        self.hub.mode = "headers"
        payload = dict(study_mode="code", practice_snapshot="print('transient-example')")
        self.assertIn("coach_recover", self.site.send(**payload).text)
        self.hub.resolution = 200
        self.hub.complete(next(iter(self.hub.runs)))
        self.assertEqual(self.site.client.get(self.site.status).json()["status"], "completed")
        saved = self.history()
        self.assertEqual(saved["sources"], ["code"])
        self.assertNotIn("transient-example", str(saved))
        self.assertEqual(self.completed(self.site.body["message"], **payload), saved)
        self.assertEqual(len(self.hub.sent), 1)

    def test_corrupt_or_no_snapshot(self):
        self.assertIsNone(coach_basis.receipt(None, {}, {}))
        for bad in ("private", ["profile7", "unsafe"], [{"source": "secret"}], ["code", "code"]):
            data = {
                "usage": {"backend": "agenthub"},
                "_dispatch_basis": {"debug": "bad"},
                "turn_basis": {
                    "sources": bad,
                    "status": "not_requested",
                    "requested": False,
                    "offered": False,
                },
            }
            coach_teaching.sanitize_receipt(data, "test")
            self.assertEqual(data, {"usage": {"backend": "agenthub"}})
