"""Stage-one contract: two authenticated users, no model calls, no network."""
import asyncio
import json
import os
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx

from tests import test_ai_chat as chat
from interview_forge.ai.chat import agenthub_hint, coach_bindings, coach_client
from interview_forge.ai.chat.request_ledger import payload_hash
from interview_forge.ai.errors import AIServiceError
from interview_forge.services.auth import connect_auth, create_session, create_user


class CoachBindingTests(unittest.TestCase):
    def setUp(self):
        self.site = chat.AIChatContractTests()
        self.site.setUp()
        self.addCleanup(self.site.tearDown)
        self.client = self.site.client
        self.owner = int(self.site.user["id"])
        self.bob = create_user("CoachBob", "test-password")
        self.bob_cookie = create_session(int(self.bob["id"]))
        self.token = "synthetic-" + uuid4().hex
        os.environ.update(IF_CHAT_BACKEND="agenthub", IF_COACH_TOKEN=self.token)
        self.sent = []
        self.threads = {}
        real_client = httpx.AsyncClient

        def transport(**kwargs):
            self.assertFalse(kwargs["trust_env"])
            self.assertFalse(kwargs["follow_redirects"])
            return real_client(**kwargs, transport=httpx.MockTransport(self.receive))

        mock = patch.object(coach_client.httpx, "AsyncClient", side_effect=transport)
        mock.start()
        self.addCleanup(mock.stop)

        # Exercise the real identity boundary independently of paid dispatch.
        async def binding_only(*args, **kwargs):
            await coach_bindings.prepare_request(*args, **kwargs)
            raise AIServiceError("binding_verified", "Binding contract test")

        stop = patch.object(chat.chat_router, "prepare_request", binding_only)
        stop.start()
        self.addCleanup(stop.stop)

    def receive(self, request):
        self.assertEqual(request.method, "PUT")
        self.assertEqual(request.content, b"")
        self.assertEqual(request.headers["Authorization"], "Bearer " + self.token)
        self.assertNotIn("cookie", request.headers)
        subject = UUID(request.headers["X-Coach-Subject"])
        cid = UUID(request.url.path.split("/")[-1])
        self.assertEqual(str(request.url), "http://127.0.0.1:18084/api/v1/coach/conversations/" + str(cid))
        self.sent.append((subject, cid))
        owner, thread = self.threads.setdefault(cid, (subject, uuid4()))
        if owner != subject:
            return httpx.Response(404)
        return httpx.Response(200, json={"thread_id": str(thread), "conversation_id": str(cid)})

    def session(self):
        response = self.client.post("/api/chat/sessions", json={})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(set(response.json()), {"id", "title", "created_at", "updated_at"})
        return response.json()["id"]

    def send(self, sid, key="req", text="private synthetic text", **kwargs):
        return self.client.post(f"/api/chat/sessions/{sid}/stream",
                                json={"client_request_id": key, "message": text}, **kwargs)

    def test_two_accounts_and_untrusted_browser_identity(self):
        alice = self.session()
        path = f"/api/chat/sessions/{alice}"
        for key in ("subject", "user_id", "conversation_id", "thread_id", "client_token", "backend", "user_db"):
            forged = {key: str(uuid4())}
            self.assertEqual(self.client.post("/api/chat/sessions", json=forged).status_code, 400)
            self.assertEqual(self.client.post(path + "/stream", json={**forged, "message": "x"}).status_code, 400)
        self.assertEqual(self.client.post(path + "/stream", json={"message": "x"}).status_code, 400)
        self.assertFalse(self.sent)
        fake = str(uuid4())
        response = self.send(alice, headers={"X-Coach-Subject": fake, "Authorization": "Bearer forged"})
        self.assertEqual(response.json()["error_category"], "binding_verified")
        self.assertNotEqual(str(self.sent[0][0]), fake)
        for value in (self.token, *map(str, self.sent[0])):
            self.assertNotIn(value, response.text)
        self.client.cookies.set("forge_session", self.bob_cookie)
        self.assertEqual(self.client.get(path + "/messages").status_code, 404)
        self.assertEqual(self.client.get(path + "/requests/req").status_code, 404)
        self.assertEqual(self.send(alice).status_code, 404)
        with self.assertRaises(AIServiceError) as caught:
            asyncio.run(coach_bindings.prepare_request(self.bob["id"], alice, "req", payload_hash("x", None)))
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(len(self.sent), 1)
        bob = self.session()
        self.assertEqual(self.send(bob).status_code, 503)
        self.assertNotEqual(self.sent[0][0], self.sent[1][0])
        self.assertNotEqual(self.sent[0][1], self.sent[1][1])
        self.client.cookies.clear()
        self.assertEqual(self.send(bob).status_code, 401)
        self.assertEqual(len(self.sent), 2)

    def test_full_key_pinned_backend_and_no_charge_before_dispatch(self):
        sid = self.session()
        second = self.session()
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            self.assertEqual(self.send(sid).status_code,503)
            self.assertFalse(self.sent)
        key = "a" * 128
        for logical in (key, key, key[:-1] + "b"):
            self.assertEqual(self.send(sid, logical).json()["error_category"], "binding_verified")
        self.assertEqual(self.send(sid, key, "other").status_code, 409)
        for field in ({"study_mode": "hint"}, {"page_context": {"title": "page", "path": "/"}},
                      {"study_mode": "code", "practice_snapshot": "private code"}):
            body = {"message": "private synthetic text", "client_request_id": key, **field}
            self.assertEqual(self.client.post(f"/api/chat/sessions/{sid}/stream", json=body).status_code, 409)
        self.assertEqual(self.send(second, key).status_code, 503)
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.sent[0][0], self.sent[1][0])
        self.assertNotEqual(self.sent[0][1], self.sent[1][1])
        with closing(connect_auth()) as conn:
            rows = conn.execute("SELECT client_token, payload_hash FROM coach_requests").fetchall()
            self.assertEqual(len(rows), 3)
            self.assertEqual(len({r["client_token"] for r in rows}), 3)
            for row in rows:
                self.assertRegex(row["client_token"], "^[0-9a-f]{32}$")
                self.assertEqual(row["payload_hash"], payload_hash("private synthetic text", None))
        path = self.site.users_dir / "ChatAlice" / "hot100-study.db"
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT COALESCE(SUM(used),0) FROM ai_chat_daily_quota").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0], 0)
            self.assertFalse(db.execute("SELECT 1 FROM chat_request_ledger WHERE quota_state='charged'").fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'coach_%'").fetchone())
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            self.assertEqual(self.send(self.session()).status_code,503)

    def test_concurrent_same_key_and_late_conflicting_thread(self):
        sid = self.session()
        fingerprint = payload_hash("x", None)

        async def race():
            return await asyncio.gather(*(
                coach_bindings.prepare_request(self.owner, sid, "req", fingerprint) for _ in range(2)
            ))

        left, right = asyncio.run(race())
        self.assertEqual(left, right)
        self.assertEqual(len(self.threads), 1)
        with self.assertRaises(AIServiceError):
            coach_bindings._bind_thread(self.owner, sid, left, uuid4())
        with closing(connect_auth()) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM coach_requests").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT thread_id FROM coach_conversations").fetchone()[0],
                             str(left.thread_id))
            conn.execute("DELETE FROM coach_subjects WHERE user_id=?", (self.owner,))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM coach_requests").fetchone()[0], 0)
        os.environ["IF_CHAT_BACKEND"] = "legacy"
        self.assertEqual(self.send(sid).status_code, 404)

    def test_lost_response_stays_blocked_until_coach_is_reenabled(self):
        sid = self.session()
        original = self.receive

        def lost(request):
            original(request)
            raise httpx.ReadTimeout("private timeout details")

        with patch.object(self, "receive", lost):
            failure = self.send(sid)
            self.assertEqual(failure.json()["error_category"], "coach_unavailable")
            self.assertNotIn("private timeout", failure.text)
        with closing(connect_auth()) as conn:
            token = conn.execute("SELECT client_token FROM coach_requests").fetchone()[0]
            self.assertIsNone(conn.execute("SELECT thread_id FROM coach_conversations").fetchone()[0])
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            self.assertEqual(self.send(sid, text="changed").status_code, 409)
            blocked = self.send(sid)
            self.assertEqual(blocked.status_code, 503)
            self.assertEqual(blocked.json()["error_category"], "coach_unavailable")
            self.assertEqual(len(self.sent), 1)
            with closing(connect_auth()) as conn:
                row = conn.execute("SELECT client_token FROM coach_requests").fetchone()
                self.assertEqual(row[0], token)
                self.assertIsNone(conn.execute("SELECT thread_id FROM coach_conversations").fetchone()[0])
        self.assertEqual(self.send(sid).json()["error_category"], "binding_verified")
        self.assertEqual(self.sent, [self.sent[0]] * 2)
        result = asyncio.run(coach_bindings.prepare_request(self.owner, sid, "req", payload_hash("private synthetic text", None)))
        self.assertEqual(result.client_token, token)
        self.assertEqual(result.thread_id, self.threads[result.conversation_id][1])
        self.assertEqual(len(self.sent), 2)

    def test_fail_closed_on_bad_config_mismatch_redirect_and_inactive_account(self):
        with patch.dict(os.environ, IF_COACH_TOKEN="short"):
            self.assertEqual(self.client.post("/api/chat/sessions", json={}).status_code, 503)
        with patch.dict(os.environ, IF_CHAT_BACKEND="misspelled"):
            self.assertEqual(self.client.post("/api/chat/sessions", json={}).status_code, 503)
        sid = self.session()
        for code, expected in ((200, 503), (307, 503), (401, 503), (404, 404)):
            def bad(request):
                return httpx.Response(code, json={"thread_id": str(uuid4()), "conversation_id": str(uuid4()),
                                                  "error": self.token}, headers={"Location": "https://other.invalid/"})
            with patch.object(self, "receive", bad):
                resp = self.send(sid)
                self.assertEqual(resp.status_code, expected)
                self.assertNotIn(self.token, resp.text)
        with closing(connect_auth()) as conn:
            self.assertIsNone(conn.execute("SELECT thread_id FROM coach_conversations").fetchone()[0])
            conn.execute("UPDATE users SET is_active=0 WHERE id=?", (self.owner,))
        with self.assertRaises(AIServiceError) as caught:
            asyncio.run(coach_bindings.prepare_request(self.owner, sid, "req", payload_hash("x", None)))
        self.assertEqual(caught.exception.status, 404)
        self.assertFalse(self.sent)

    def test_legacy_hint_history_and_receipt_remain_private(self):
        with patch.dict(os.environ, IF_CHAT_BACKEND="legacy"):
            sid = self.session()
        path = f"/api/chat/sessions/{sid}"
        problem = agenthub_hint.public_hot100_problem(146)
        run_id = str(uuid4())
        output = {"ref": problem["ref"], "problem_id": 146, "hint": "怎样快速定位一个缓存键？"}
        result = {"id": run_id, "status": "SUCCEEDED", "tool_call_count": 1, "final_output": json.dumps(output)}
        body = dict(message="本题提示", client_request_id="same", study_mode="hint",
                    page_context=dict(path="/" + problem["local_url"], title="LRU", page_type="problem", problem_id=146))
        with patch.dict(os.environ, IF_AGENTHUB_HINT_ENABLED="1"), patch.object(agenthub_hint, "_run", return_value=result) as run:
            for _ in range(2):
                stream = self.client.post(path + "/stream", json=body)
                self.assertEqual(stream.status_code, 200)
                self.assertIn("message.done", stream.text)
                self.assertIn(output["hint"], stream.text)
                self.assertNotIn(run_id, stream.text)
            run.assert_awaited_once_with(146)
        self.assertFalse(self.sent)
        for suffix in ("/messages", "/requests/same"):
            own = self.client.get(path + suffix)
            self.assertEqual(own.status_code, 200)
            if suffix == "/messages":
                self.assertIn("get_problem", own.text)
            else:
                self.assertEqual(set(own.json()), {"status", "message_id"})
                self.assertEqual(own.json()["status"], "completed")
                self.assertIn(own.json()["message_id"], stream.text)
            self.assertNotIn(run_id, own.text)
        with closing(sqlite3.connect(self.site.users_dir / "ChatAlice" / "hot100-study.db")) as db:
            saved = db.execute("SELECT json_extract(metadata_json, '$.usage.hint_run_id') "
                               "FROM chat_messages WHERE session_id=? AND role='assistant'", (sid,)).fetchall()
            self.assertEqual(saved, [(run_id,)])
        self.client.cookies.set("forge_session", self.bob_cookie)
        for suffix in ("/messages", "/requests/same"):
            denied = self.client.get(path + suffix)
            self.assertEqual(denied.status_code, 404)
            self.assertNotIn(run_id, denied.text)
            self.assertNotIn("get_problem", denied.text)
        self.assertEqual(self.client.post(path + "/stream", json=body).status_code, 404)
