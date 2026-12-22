"""Network-free contracts for coach proposals and site-only execution."""
import asyncio
import json
import os
import sqlite3
import unittest
from threading import Event
from types import SimpleNamespace
from contextlib import closing
from unittest.mock import patch
from uuid import UUID, uuid4, uuid5

import httpx

from tests import test_coach_turns as turns
from interview_forge.ai.actions.store import ActionRequestStore
from interview_forge.ai.chat import coach_actions
from interview_forge.ai.tools.builtins import actions
from interview_forge.services import study
from interview_forge.services.auth import connect_auth, create_session, create_user

PIN = "把第146题加入明日学习计划"
MARK = "将第146题标记为薄弱"
GOAL = "把每日学习目标设置为3轮"
SYNC = "同步LeetCode"
FULL = "完整同步LeetCode"
COMMANDS = {
    PIN: ("pin_problem_for_tomorrow", {"problem_id": 146}),
    GOAL: ("set_daily_goal", {"rounds": 3}),
    SYNC: ("sync_leetcode", {"full": False}),
    FULL: ("sync_leetcode", {"full": True}),
    **{"将第146题标记为" + k: ("mark_problem", {"problem_id": 146, "mark": v}) for k, v in
       [("已掌握", "mastered"), ("复习中", "reviewing"), ("薄弱", "weak"), ("清除标记", "clear")]},
}


class CoachActionTests(unittest.TestCase):
    def setUp(self):
        self.site = turns.CoachTurnTests()
        self.site.setUp()
        self.addCleanup(self.site.doCleanups)
        self.client, self.base, self.db = self.site.client, self.site.base, self.site.db
        self.sent = []
        self.rewrite = {}
        self.status = 200
        original = turns.Hub.__call__

        def handler(hub, req):
            if req.method == "DELETE":
                return httpx.Response(204)
            if not req.url.path.endswith("/proposals"):
                return original(hub, req)
            self.assertEqual((req.url.host, req.url.port, req.method), ("127.0.0.1", 18084, "POST"))
            self.assertEqual(req.headers["authorization"], "Bearer " + "synthetic" * 5)
            self.assertNotIn("cookie", req.headers)
            cid = req.url.path.split("/")[-2]
            thread = hub.threads[UUID(req.headers["x-coach-subject"]), cid]
            body = json.loads(req.content)
            self.assertEqual(set(body), {"input_text", "client_token"})
            self.assertRegex(body["client_token"], r"^[0-9a-f]{32}$")
            self.sent.append(body)
            if self.status == 0:
                raise httpx.ReadTimeout("synthetic lost receipt")
            tool, args = COMMANDS[body["input_text"]]
            uid = uuid5(UUID(thread), "coach-proposal-v1/" + body["client_token"])
            return httpx.Response(self.status, json=dict(
                thread_id=thread, proposal_id=str(uid), tool_name=tool, arguments=args,
            ) | self.rewrite)

        fake = patch.object(turns.Hub, "__call__", handler)
        fake.start()
        self.addCleanup(fake.stop)
        no_sync = patch.object(actions, "start_leetcode_sync_task", side_effect=AssertionError("external sync"))
        self.sync = no_sync.start()
        self.addCleanup(no_sync.stop)

    def card(self, command, key="q1", *, receipt=False, **kwargs):
        result = self.site.send(message=command, client_request_id=key, **kwargs)
        self.assertEqual(result.status_code, 200, result.text[:180])
        events = turns.chat.parse_sse(result.text)
        event = "tool.receipt" if receipt else "tool.confirmation_required"
        self.assertEqual([e[0] for e in events], ["message.start", event, "message.done"])
        self.assertNotIn(self.sent[-1]["client_token"], result.text)
        self.assertNotIn("proposal_id", result.text)
        return events[1][1]

    @staticmethod
    def url(card):
        return "/api/chat/actions/" + card["action_id"]

    def decide(self, card, decision="confirm"):
        return self.client.post(self.url(card) + "/" + decision, json={})

    def test_durable_proposal_replay_and_single_dispatch(self):
        page = {"path": "/p", "title": "合成题", "problem_id": 42}
        card = self.card(MARK, page_context=page)
        self.assertIn("146", card["message"])
        self.assertEqual(self.site.counts(), (1, 0, 1))
        self.assertEqual(self.card(MARK, page_context=page), card)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.site.send(message=GOAL).status_code, 409)
        self.assertEqual(self.site.send().status_code, 409)
        self.assertEqual(self.client.get(self.url(card)).json()["status"], "pending")
        with closing(connect_auth()) as db:
            row = db.execute("""SELECT p.*,c.thread_id FROM coach_proposals p JOIN coach_requests r
                USING(client_token) JOIN coach_conversations c USING(session_id)""").fetchone()
            self.assertEqual(row["action_id"], card["action_id"])
            self.assertEqual(UUID(row["proposal_id"]), uuid5(UUID(row["thread_id"]),
                             "coach-proposal-v1/" + self.sent[0]["client_token"]))
            self.assertNotEqual(UUID(row["action_id"]), UUID(row["proposal_id"]))
        with patch.object(study, "set_mark", wraps=study.set_mark) as execute:
            for _ in range(2):
                response = self.decide(card)
                self.assertEqual(response.json()["status"], "succeeded", response.text)
            execute.assert_called_once_with("problem", "146", "weak", self.db)
        replay = self.card(MARK, page_context=page, receipt=True)
        self.assertEqual((replay["action_id"], replay["status"]), (card["action_id"], "succeeded"))
        self.assertEqual(self.sent, [self.sent[0]] * 2)
        self.assertEqual(self.site.counts(), (1, 0, 1))
        self.assertFalse(self.site.hub.sent)
        self.assertEqual(self.client.get(self.url(card)).json()["status"], "succeeded")
        self.site.done(self.site.send(client_request_id="talk"))
        self.assertNotEqual(self.site.hub.sent[0]["client_token"], self.sent[0]["client_token"])
        self.assertEqual(self.site.counts(), (3, 1, 2))

    def test_all_commands_and_cancel(self):
        for i, (text, expected) in enumerate(COMMANDS.items()):
            self.assertEqual(coach_actions.parse(text), expected)
            card = self.card(text, "c" + str(i))
            self.assertEqual(card["name"], expected[0])
            if text == FULL:
                self.assertIn("全部历史", card["message"])
            if text in (GOAL, PIN):
                response = self.decide(card)
                self.assertTrue(response.json().get("ok"), response.text)
            else:
                self.assertEqual(self.decide(card, "cancel").json()["status"], "cancelled")
                self.assertEqual(self.decide(card).status_code, 409)
        self.assertEqual(study.get_settings(self.db)["daily_goal_rounds"], "3")
        self.sync.assert_not_called()
        self.assertEqual(self.site.counts()[1], 0)
        self.assertFalse(self.site.hub.runs)

    def test_invalid_quoted_compound_and_attached_commands(self):
        for message in [" " + MARK, PIN + "\n", "“" + GOAL + "”", SYNC + "并" + PIN, "你之前说" + MARK,
                        PIN.replace("146", "100000001"), MARK.replace("146", "0"), GOAL.replace("3", "51"),
                        SYNC.lower(), GOAL.replace("3", "０３"), MARK + "。"]:
            self.assertEqual(self.site.send(message=message).status_code, 422, message)
        page = {"path": "/p", "title": "合成"}
        for addition in ({"study_mode": "code", "practice_snapshot": PIN},
                         {"page_context": dict(page, selected_text=GOAL)},
                         {"page_context": dict(page, chapter_excerpt=MARK)}):
            self.assertEqual(self.site.send(message=SYNC, **addition).status_code, 422)
        self.assertFalse(self.sent)
        self.assertFalse(self.site.hub.calls)
        self.assertEqual(self.site.counts(), (0, 0, 0))
        self.site.done(self.site.send(message="这段话什么意思？", page_context=dict(page, selected_text=GOAL)))
        self.assertFalse(self.sent)
        self.assertEqual(self.client.get(self.base + "/actions").json()["items"], [])

    def test_mismatched_and_lost_responses_stable_retry(self):
        for i, update in enumerate([
                {"proposal_id": str(uuid4())}, {"thread_id": str(uuid4())},
                {"arguments": {"full": True}}, {"arguments": {"full": 0}},
                {"arguments": {"full": False, "other": True}}, {"action_id": str(uuid4())},
                {"tool_name": "mark_problem"}, {"arguments": {"full": None}}]):
            self.rewrite = update
            self.assertEqual(self.site.send(message=SYNC, client_request_id=f"bad{i}").status_code, 503)
        self.rewrite = {}
        for status in (404, 409, 422, 0):
            self.status = status
            self.assertEqual(self.site.send(message=GOAL).status_code, status or 503)
        self.assertEqual(self.client.get(self.base + "/actions").json()["items"], [])
        self.assertEqual(self.site.counts()[:2], (0, 0))
        self.status = 200
        self.card(GOAL)
        self.assertTrue(all(body == self.sent[-1] for body in self.sent[-5:]))
        self.assertFalse(self.site.hub.runs)

    def test_migrated_site_id_old_action_cancels_but_only_new_proposal_can_execute(self):
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            sid = self.client.post("/api/chat/sessions", json={}).json()["id"]
            self.site.base = "/api/chat/sessions/" + sid
            from tests.test_coach_takeover import old_receipt
            old_receipt(self.site,sid,"学习目标是什么","previous")
        with closing(sqlite3.connect(self.db)) as db:
            turn, mid = db.execute("SELECT turn_id,user_message_id FROM chat_request_ledger WHERE session_id=?",
                                   (sid,)).fetchone()
        old = ActionRequestStore().create(user_db=self.db, session_id=sid, turn_id=turn, user_message_id=mid,
                                          tool_name="set_daily_goal", arguments={"rounds": 5},
                                          confirmation_text="旧目标")
        self.assertEqual(self.decide(old).status_code,409)
        current = self.card(GOAL)
        self.assertFalse(sid.startswith("coach_"))
        self.assertEqual(self.decide(old).status_code,409)
        self.assertEqual(self.decide(old,"cancel").json()["status"],"cancelled")
        alice = self.site.site.token
        other = create_user("CoachNewStudent", "password-x")
        self.client.cookies.set("forge_session",create_session(int(other["id"])))
        self.assertEqual(self.decide(current).status_code,404)
        self.assertEqual(self.decide(current,"cancel").status_code,404)
        self.client.cookies.set("forge_session",alice)
        self.assertTrue(self.decide(current).json()["ok"])
        self.assertEqual(self.client.get(self.url(current)).json()["status"],"succeeded")

    def test_wrong_owner_tamper_and_remote_revoke(self):
        card = self.card(GOAL)
        path = self.url(card)
        bob = create_user("CoachBob", "password-x")
        self.client.cookies.set("forge_session", create_session(int(bob["id"])))
        self.assertEqual(self.client.get(path).status_code, 404)
        for decision in ("confirm", "cancel"):
            self.assertEqual(self.decide(card, decision).status_code, 404)
        self.assertEqual(self.site.send(message=GOAL).status_code, 404)
        self.client.cookies.set("forge_session", self.site.site.token)
        self.assertEqual(self.client.post(path + "/confirm", json={"rounds": 4}).status_code, 400)
        self.assertEqual(self.client.post(path + "/confirm?rounds=4", json={}).status_code, 400)
        self.assertEqual(len(self.sent), 1)
        self.status = 404
        with patch.object(study, "set_setting") as execute:
            self.assertEqual(self.decide(card).status_code, 404)
            self.status = 200
            with closing(sqlite3.connect(self.db)) as db:
                db.execute("UPDATE chat_action_requests SET arguments_json=?", ('{"rounds":4}',))
                db.commit()
            self.assertEqual(self.decide(card).status_code, 404)
            self.assertEqual(self.client.get(path).status_code, 404)
            execute.assert_not_called()

    def test_local_revocation_blocks_pending_and_replay(self):
        access = "/api/chat/learning-access"
        self.assertTrue(self.client.post(access, json={}).json()["enabled"])
        self.site.done(self.site.send(message="我的到期复习队列是什么？", client_request_id="learn"))
        card = self.card(GOAL)
        self.assertFalse(self.client.request("DELETE", access, json={}).json()["enabled"])
        self.assertEqual(self.client.get(self.url(card)).status_code, 404)
        self.assertEqual(self.site.send(message=GOAL).status_code, 404)
        with patch.object(study, "set_setting") as execute:
            self.assertEqual(self.decide(card).status_code, 404)
            self.assertEqual(self.decide(card, "cancel").status_code, 404)
            execute.assert_not_called()
        self.assertEqual(len(self.sent), 1)

    def test_uncertain_timeout_and_interrupted_receipt_never_redispatch(self):
        for i, broken in enumerate((False, True)):
            key = f"unknown{i}"
            card = self.card(GOAL, key)
            failure = patch.object(ActionRequestStore, "complete", side_effect=sqlite3.OperationalError())
            if broken:
                failure.start()
            try:
                with patch.object(study, "set_setting", side_effect=None if broken else asyncio.TimeoutError(),
                                  return_value={}) as execute:
                    for _ in range(2):
                        result = self.decide(card)
                        self.assertEqual(result.json().get("status"), "unknown", result.text)
                    receipt = self.card(GOAL, key, receipt=True)
                    self.assertEqual(receipt["action_id"], card["action_id"])
                    self.assertEqual(receipt["status"], "unknown")
                    self.assertEqual(receipt["error_code"], "UNKNOWN_OUTCOME")
                    execute.assert_called_once()
            finally:
                if broken:
                    failure.stop()
            status = self.client.get(self.url(card)).json()
            self.assertEqual(status["error_code"], "UNKNOWN_OUTCOME")
            self.assertTrue(status["decided_at"])
            self.assertEqual(self.decide(card, "cancel").status_code, 409)
            self.assertIn("UNKNOWN_OUTCOME", self.client.get(self.base + "/actions?receipts=1").text)

    def test_revoked_session_export_drops_detached_action_audit_only_in_copy(self):
        self.client.post("/api/chat/learning-access", json={})
        self.site.done(self.site.send(message="我的第146题进度如何？", client_request_id="learn"))
        card = self.card(GOAL)
        decided = self.card(MARK, "other-action")
        self.assertTrue(self.decide(decided).json()["ok"])
        with closing(sqlite3.connect(self.db)) as db:
            audit = db.execute("SELECT id FROM chat_tool_runs WHERE session_id=? AND tool_name='mark_problem'",
                               (self.site.sid,)).fetchone()[0]
            db.execute("""INSERT INTO ai_trace_events(trace_id,session_id,event_type,name,status)
                          VALUES ('private-trace-canary',?,'action','mark_problem','succeeded')""", (self.site.sid,))
            db.commit()
        self.assertTrue(card["action_id"].encode() in study.export_database_snapshot(self.db))
        self.client.request("DELETE", "/api/chat/learning-access", json={})
        exported = study.export_database_snapshot(self.db)
        self.assertFalse(card["action_id"].encode() in exported)
        self.assertFalse(audit.encode() in exported)
        self.assertFalse(b"private-trace-canary" in exported)
        self.assertFalse(self.site.sid.encode() in exported)
        self.assertEqual(ActionRequestStore().get(user_db=self.db, action_id=card["action_id"])["status"], "pending")
        with closing(sqlite3.connect(self.db)) as db:
            self.assertIsNotNone(db.execute("SELECT 1 FROM chat_tool_runs WHERE id=?", (audit,)).fetchone())
            self.assertIsNotNone(db.execute("SELECT 1 FROM ai_trace_events WHERE trace_id='private-trace-canary'").fetchone())

    def test_crash_before_action_commit_reuses_private_link(self):
        with patch.object(ActionRequestStore, "create", side_effect=sqlite3.OperationalError()):
            self.assertGreaterEqual(self.site.send(message=GOAL).status_code, 500)
        self.assertEqual(self.site.counts()[:2], (0, 0))
        with closing(connect_auth()) as db:
            aid = db.execute("SELECT action_id FROM coach_proposals").fetchone()[0]
        self.assertEqual(self.card(GOAL)["action_id"], aid)
        self.assertEqual(self.sent[0], self.sent[1])
        self.assertEqual(self.site.counts()[:2], (1, 0))

    def test_expired_action_is_read_only_and_does_not_contact_hub(self):
        card = self.card(GOAL)
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("UPDATE chat_action_requests SET expires_at='2000-01-01T00:00:00+00:00'")
            db.commit()
        self.assertEqual(self.client.get(self.url(card)).json()["status"], "expired")
        self.assertEqual(self.decide(card).status_code, 410)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.site.counts(), (1, 0, 1))

    def test_parallel_confirm_one_dispatch_and_cancel_cannot_undo(self):
        from interview_forge.ai.tools.runtime import ToolRuntime
        from interview_forge.api.routers.chat import action_service
        card = self.card(GOAL)
        owner = int(self.site.site.user["id"])

        async def race():
            entered, release = asyncio.Event(), asyncio.Event()
            original = ToolRuntime._invoke

            async def slow(runtime, spec, context, args):
                entered.set()
                await release.wait()
                return await original(runtime, spec, context, args)

            async def confirm():
                return await coach_actions.decide(action_service, owner, self.db, card["action_id"], confirm=True)

            with patch.object(ToolRuntime, "_invoke", slow), patch.object(
                    study, "set_setting", wraps=study.set_setting) as execute:
                first = asyncio.create_task(confirm())
                try:
                    await asyncio.wait_for(entered.wait(), 4)
                    self.assertEqual((await asyncio.wait_for(confirm(), 3))["status"], "unknown")
                finally:
                    release.set()
                self.assertTrue((await first)["ok"])
                execute.assert_called_once()

        asyncio.run(race())
        self.assertEqual(self.decide(card, "cancel").status_code, 409)
        self.assertEqual(self.client.get(self.url(card)).json()["status"], "succeeded")

    def test_revocation_during_remote_confirmation_is_checked_again_at_claim(self):
        from interview_forge.ai.chat import coach_access, coach_client
        owner = int(self.site.site.user["id"])
        coach_access.change_access(owner, True)
        self.site.done(self.site.send(message="我的到期复习队列是什么？", client_request_id="learn"))
        card = self.card(MARK)
        original = coach_client.propose

        async def revoke(*args):
            response = await original(*args)
            coach_access.change_access(owner, False)
            return response

        with patch.object(coach_client, "propose", revoke), patch.object(study, "set_mark") as execute:
            self.assertEqual(self.decide(card).status_code, 404)
            execute.assert_not_called()

    def test_synthetic_sync_is_scoped_and_explicit(self):
        with patch.object(actions, "get_credentials", return_value={"leetcode_session": "synthetic"}):
            self.sync.side_effect = None
            self.sync.return_value = "local-test-task"
            for index, text in enumerate((SYNC, FULL)):
                card = self.card(text, "sync" + str(index))
                for _ in range(2):
                    self.assertTrue(self.decide(card).json()["ok"])
                self.assertEqual(self.sync.call_count, index + 1)
                self.assertIs(self.sync.call_args.args[1], text == FULL)
                self.assertEqual(self.sync.call_args.kwargs, dict(
                    owner="ChatAlice", db_path=self.db, action_id=card["action_id"]))

    def test_worker_failure_during_confirmation_and_after_task_reuse(self):
        from interview_forge.services import leetcode as lc
        from interview_forge.ai.actions import store
        self.sync.side_effect = lc.start_leetcode_sync_task
        for race in (True, False):
            ready, release, finished = Event(), Event(), Event()

            def fake(*args, **kwargs):
                ready.set()
                release.wait(4)
                raise RuntimeError("synthetic worker failure")

            def finish(**kwargs):
                lc_record(**kwargs)
                finished.set()

            def pause(meta):
                if race and "result" in meta and "background" not in meta:
                    release.set()
                    self.assertTrue(finished.wait(3))
                return bound(meta)

            lc_record, bound = lc._record_sync_action_background_result, store._bounded_result_meta
            runtime = SimpleNamespace(leetcode_sync=fake, now_iso=lc.server_runtime.now_iso,
                                      _invalidate_learning_caches=lambda path: None)
            with patch.object(lc, "server_runtime", runtime), patch.object(
                lc, "_record_sync_action_background_result", finish
            ), patch.object(store, "_bounded_result_meta", pause), patch.object(
                actions, "get_credentials", return_value={"leetcode_session": "synthetic"}
            ):
                cards = [self.card(SYNC, k) for k in (["first"] if race else ["second", "third"])]
                try:
                    for card in cards:
                        result = self.decide(card).json()
                        if race:
                            self.assertFalse(result["ok"])
                        self.assertTrue(ready.wait(2))
                finally:
                    release.set()
                self.assertTrue(finished.wait(3))
                dispatched = self.sync.call_count
                for card in cards:
                    self.assertEqual(self.client.get(self.url(card)).json()["status"], "failed")
                    self.assertFalse(self.decide(card).json()["ok"])
                self.assertEqual(self.sync.call_count, dispatched)

    def test_sync_replay_reports_worker_failure_without_another_confirmation(self):
        with patch.object(actions, "get_credentials", return_value={"leetcode_session": "synthetic"}):
            self.sync.side_effect = None
            self.sync.return_value = "test-only"
            card = self.card(SYNC)
            self.assertTrue(self.decide(card).json()["ok"])
            self.assertEqual(self.card(SYNC, receipt=True)["status"], "accepted")
            for stage in ("running", "partial", "failed"):
                ActionRequestStore().update_background_result(
                    user_db=self.db, action_id=card["action_id"],
                    background={"task_id": "private-id", "status": stage, "error_category": "synthetic"})
                replay = self.card(SYNC, receipt=True)
                self.assertEqual(replay["background_status"], stage)
                self.assertNotIn("private-id", str(replay))
                self.assertNotIn("synthetic", str(replay))
                self.assertEqual(self.client.get(self.url(card)).json(), replay)
            self.assertIn("失败", replay["display"])
            self.assertFalse(self.decide(card).json()["ok"])
            self.sync.assert_called_once()

    def test_ordinary_discussion_model_output_and_history_never_propose(self):
        hub = self.site.hub
        hub.mode = "lost"
        self.assertIn("coach_recover", self.site.send(message="为什么同步LeetCode会失败？").text)
        run = next(iter(hub.runs.values()))
        run.update(status="SUCCEEDED", final_output=FULL)
        self.assertEqual(self.client.get(self.site.status).json()["status"], "completed")
        self.assertIn(FULL, self.client.get(self.base + "/messages").text)
        hub.mode = "normal"
        self.site.done(self.site.send(message="继续", client_request_id="more"))
        self.assertEqual(self.client.get(self.base + "/actions").json()["items"], [])
        self.assertFalse(self.sent)
        self.sync.assert_not_called()
