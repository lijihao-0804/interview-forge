"""Site-to-Coach protocol fixture. Uses the real site routes and isolated SQLite only."""
import json
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

from tests import test_coach_turns as turns
from interview_forge.ai.chat import coach_client, coach_teaching
from interview_forge.ai.chat.request_ledger import payload_hash


def view(kind="lru_cache"):
    return dict(v=1, kind=kind, example_id=kind + "-v1", problem_id=coach_teaching.CATALOG[kind])


class TeachingContract(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.hub = self.site.hub
        self.hub.complete_fields = {"teaching_view": view()}

    def history(self):
        return self.site.client.get(self.site.base + "/messages").json()["items"]

    def done(self, **payload):
        response = self.site.send(**payload)
        self.site.done(response)
        frames = turns.chat.parse_sse(response.text)
        self.assertTrue(all("teaching_view" not in data for _, data in frames[:-1]))
        return frames[-1][1]

    def test_view_appears_only_in_bound_final_history_and_original_receipt(self):
        done = self.done()
        self.assertEqual(done["teaching_view"], view())
        self.assertEqual(self.hub.sent[0]["presentation"], "teaching-v1")
        self.hub.complete_fields["teaching_view"] = view("tree")
        self.assertEqual(self.done(), done)
        self.assertEqual(self.site.send(message="另一个问题").status_code, 409)
        self.assertEqual((len(self.hub.sent), self.site.counts()), (1, (2, 1, 1)))
        user, reply = self.history()
        self.assertNotIn("teaching_offer", user["metadata"])
        self.assertNotIn("teaching_view", user["metadata"])
        self.assertEqual(reply["metadata"]["teaching_view"], view())
        self.assertEqual(reply["metadata"]["stream_message_id"], done["message_id"])
        with closing(sqlite3.connect(self.site.db)) as db:
            row = db.execute("SELECT payload_hash, result_json FROM chat_request_ledger").fetchone()
            self.assertEqual(row[0], payload_hash(self.site.body["message"], None))
            self.assertEqual(json.loads(row[1])["done"], done)

    def test_invalid_or_foreign_views_leave_text_and_one_debit_each(self):
        cases = [None, [], "", {**view(), "args": {"action": "sync_leetcode"}},
                 {**view(), "v": True}, {**view(), "example_id": "lru_cache-v2"}, view("tree")]
        for i, bad in enumerate(cases):
            self.hub.complete_fields["teaching_view"] = bad
            payload = dict(client_request_id="bad" + str(i))
            receipt = self.done(**payload)
            self.assertNotIn("teaching_view", receipt)
            self.assertEqual(self.done(**payload), receipt)
        self.assertEqual(self.site.counts(), (len(cases) * 2, len(cases), len(cases)))
        self.assertNotIn("teaching_view", str(self.history()))
        self.assertEqual(len(self.hub.runs), len(cases))

    def test_untrusted_overrides_and_ineligible_turns(self):
        page = dict(title="LRU", path="/146", page_type="problem", problem_id=146)
        for extra in [dict(presentation="teaching-v1"), dict(teaching_view=view()), dict(kind="tree"),
                      dict(page_context={**page, "presentation":"teaching-v1"})]:
            self.assertEqual(self.site.send(**extra).status_code, 400)
        self.assertEqual(self.hub.sent, [])
        for i, extra in enumerate([dict(study_mode="hint"), dict(study_mode="review"),
                                   dict(study_mode="code", practice_snapshot="print(1)"),
                                   dict(page_context={**page,"selected_text":"hello"}),
                                   dict(page_context={**page,"chapter_excerpt":"local"}),
                                   dict(page_context=page, message="请解释 #94"),
                                   dict(message="请比较第146题和第94题")]):
            response = self.site.send(client_request_id="skip" + str(i), **extra)
            self.assertIn("message.done", response.text)
            self.assertNotIn("teaching_view", response.text)
            self.assertNotIn("presentation", self.hub.sent[-1])
        self.assertEqual(self.done(client_request_id="page", page_context=page)["teaching_view"], view())

    def test_status_after_header_loss_validates_original_problem(self):
        self.hub.mode = "headers"
        self.assertIn("coach_recover", self.site.send().text)
        self.hub.resolution = 200
        self.hub.complete(next(iter(self.hub.runs)))
        self.assertEqual(self.site.client.get(self.site.status).json()["status"], "completed")
        self.assertEqual(self.history()[-1]["metadata"]["teaching_view"], view())
        self.assertEqual(self.done()["teaching_view"], view())
        self.assertEqual((len(self.hub.sent), self.site.counts()), (1, (2, 1, 1)))

    def test_pre_upgrade_pending_post_retains_old_wire_shape(self):
        self.hub.mode = "headers"
        with patch.object(coach_teaching, "offer", return_value=None):
            self.assertIn("coach_recover", self.site.send().text)
        self.assertNotIn("teaching_view", self.done())
        self.assertEqual(self.hub.sent[0], self.hub.sent[1])
        self.assertNotIn("presentation", self.hub.sent[1])
        self.assertEqual(self.site.counts(), (2, 1, 1))

    def test_no_view_on_learning_read_or_after_revocation(self):
        client = self.site.client
        self.assertEqual(client.post("/api/chat/learning-access", json={}).status_code, 200)
        self.assertEqual(self.done()["teaching_view"], view())
        self.assertNotIn("teaching_view", self.done(client_request_id="read", message="我的第146题进度如何？"))
        self.assertNotIn("presentation", self.hub.sent[-1])
        self.assertIn("learning_context", self.hub.sent[-1])
        self.assertEqual(client.delete("/api/chat/learning-access").status_code, 200)
        self.assertEqual(client.get(self.site.base + "/messages").status_code, 404)
        self.assertEqual(self.site.send().status_code, 404)

    def test_exact_catalog_and_bad_field_types(self):
        self.assertEqual(len(coach_teaching.CATALOG), 10)
        for kind in coach_teaching.CATALOG:
            self.assertEqual(coach_teaching.validated_view(view(kind)), view(kind))
        for bad in [dict(kind=[]), dict(v=1.0), dict(problem_id=True), dict(kind="__proto__"),
                    dict(problem_id=1.0), dict(example_id="<script>"), dict(code="alert()")]:
            self.assertIsNone(coach_teaching.validated_view({**view("code_trace"), **bad}))
        run = json.loads('{"final_output":"ok","teaching_view":{},"teaching_view":' + json.dumps(view()) + '}',
                         object_pairs_hook=coach_client._run_fields)
        self.assertIsNone(run["teaching_view"])
        self.assertEqual(run["final_output"], "ok")

    def test_ordinals_are_not_problem_labels(self):
        for i, (question, kind) in enumerate((
                ("每次能跨一级或两级台阶，能从第一阶开始带我数数每一阶有几种走法吗？", "dp"),
                ("反转整条链表的时候，我总在第二次改指针时丢掉后半段，能带我走一遍吗？", "linked_list"))):
            self.hub.complete_fields["teaching_view"] = view(kind)
            self.assertEqual(self.done(message=question, client_request_id=f"ordinal{i}")["teaching_view"], view(kind))
            self.assertEqual(self.hub.sent[-1]["presentation"], "teaching-v1")
        for label in ("第零题", "第零道题", "第-1题", "题号0", "LC0", "#0", "第0题", "第1.5题", "#1.2", "第999题"):
            self.assertIsNone(coach_teaching.offer("演示" + label, None, "auto", None, personal=False), label)
