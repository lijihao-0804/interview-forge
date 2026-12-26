"""Exercise the real HTTP boundary with temporary accounts and learning databases."""
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from fastapi.testclient import TestClient

from interview_forge.ai.chat import coach_retrain
from interview_forge.api import support
from interview_forge.api.app import app
from interview_forge.core import default_runtime
from interview_forge.core.runtime import server_runtime
from interview_forge.services.auth import (
    connect_auth,
    create_session,
    create_user,
    destroy_session,
    set_user_active,
    user_db_path,
)

ORIGIN = "http://127.0.0.1:8765"
URL = "/api/chat/retrain"


class RetrainTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.clock = datetime.now(default_runtime.BUSINESS_TZ).replace(hour=10)
        self.enterContext(patch.dict(os.environ, IF_SHARED_RUNTIME="0"))
        self.enterContext(patch.object(server_runtime, "_provider", lambda: default_runtime))
        self.enterContext(patch.object(server_runtime, "_values", {}))
        self.enterContext(patch.multiple(
            default_runtime, AUTH_DB_PATH=root / "auth.db", USERS_DIR=root / "users",
            _AUTH_READY=False, _LAST_SESSION_PURGE=0.0, business_now=lambda: self.clock,
        ))
        self.enterContext(patch("interview_forge.api.app.log_event"))
        self.enterContext(patch("interview_forge.api.app.enqueue_request"))
        self.owner = create_user("RetrainA", "synthetic-pass")
        self.path = user_db_path(self.owner["username"])
        self.token = create_session(self.owner["id"])
        self.client = self.browser(self.token)

    def browser(self, token):
        # Do not start background jobs or external clients from app lifespan.
        client = TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})
        self.addCleanup(client.close)
        if token:
            client.cookies.set("forge_session", token, domain="127.0.0.1", path="/")
        return client

    def advance(self, days):
        self.clock += timedelta(days=days)

    def date(self, offset=0):
        return (self.clock.date() + timedelta(days=offset)).isoformat()

    def snapshot(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def post(self, snapshot, op, topic="pool", status=200, **fields):
        response = self.client.post(URL, json={"scope": snapshot["scope"], "op": op, "topic": topic, **fields})
        self.assertEqual(response.status_code, status, response.text)
        self.assertIn("no-store", response.headers["cache-control"])
        return response.json()

    def save(self, **fields):
        return self.post(self.snapshot(), "save", source="lab", consent=True, **fields)

    def test_origin_session_and_input_boundaries(self):
        guest = self.browser(None)
        self.assertEqual(guest.get(URL).status_code, 401)
        self.assertEqual(guest.post(URL, json={}).status_code, 401)
        empty = self.snapshot()
        self.assertEqual(empty["cards"], [])
        payload = {"scope": empty["scope"], "op": "save", "topic": "pool", "source": "voice", "consent": True}
        no_origin = self.browser(self.token)
        del no_origin.headers["origin"]
        self.assertEqual(no_origin.get(URL).status_code, 200)
        self.assertEqual(no_origin.post(URL, json=payload).status_code, 403)
        for headers in ({"Origin": "https://foreign.invalid"}, {"Origin": "http://127.0.0.1:8766"},
                        {"Sec-Fetch-Site": "cross-site"}, {"Origin": "null"}):
            self.assertEqual(self.client.get(URL, headers=headers).status_code, 403)
            self.assertEqual(self.client.post(URL, headers=headers, json=payload).status_code, 403)
        self.assertEqual(self.client.get(URL+"?owner=other").status_code, 400)
        self.assertEqual(self.client.post(URL+"?day=7", json=payload).status_code, 400)
        self.assertEqual(self.client.post(URL, content="{}", headers={"Content-Type": "text/plain"}).status_code, 400)
        self.assertEqual(self.client.post(URL, json={**payload, "raw": "x"*1100}).status_code, 400)
        self.assertEqual(self.client.post(URL, json=[]).status_code, 400)
        for value in (False, None, "true", 1):
            self.post(empty, "save", consent=value, source="lab", status=403)
        self.post(empty, "save", source="lab", status=403)
        for change in ({"topic": "unknown"}, {"topic": []}, {"source": "resume"}, {"op": "skip"},
                       {"day": 7}, {"due": self.date()}, {"username": "RetrainA"}, {"answer": "raw"},
                       {"recording": "secret"}, {"days": 0}, {"days": 8}, {"days": True}, {"days": 1.0}):
            response = self.client.post(URL, json={**payload, **change})
            self.assertEqual(response.status_code, 400, change)
            self.assertNotIn("secret", response.text)
        self.assertEqual(self.snapshot(), empty)
        for path in (self.path, default_runtime.AUTH_DB_PATH):
            with closing(sqlite3.connect(path)) as db:
                self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'coach_retrain%'").fetchone())

    def test_variants_are_released_only_when_due_and_scored_on_server(self):
        topics = {"pool": ("lab", 1, 2), "delivery": ("chat", 0, 2),
                  "evidence": ("voice", 1, 0), "isolation": ("lab", 0, 2)}
        state = self.snapshot()
        for topic, (source, _, _) in topics.items():
            state = self.post(state, "save", topic, consent=True, source=source)
        self.assertEqual(len(state["cards"]), 4)
        for card in state["cards"]:
            self.assertEqual(card, {"topic": card["topic"], "source": topics[card["topic"]][0],
                                    "day": 1, "due": self.date(1), "ready": False, "hinted": False,
                                    "done": False, "results": []})
        self.post(state, "answer", choice=0, status=409)
        self.post(state, "hint", status=409)
        self.advance(1)
        self.post(state, "answer", choice=1, status=409)  # yesterday's snapshot
        prompts = set()
        for stage in (1, 7):
            state = self.snapshot()
            for topic, keys in topics.items():
                card = next(c for c in state["cards"] if c["topic"] == topic)
                self.assertTrue(card["ready"])
                self.assertEqual(card["day"], stage)
                self.assertEqual(len(set(card["options"])), 3)
                self.assertTrue(all(isinstance(opt, str) and opt for opt in card["options"]))
                self.assertFalse({"hint", "answer", "correct", "explanation"} & card.keys())
                prompts.add(card["question"])
                choice = keys[1 if stage == 1 else 2]
                state = self.post(state, "answer", topic, choice=choice)
                result = next(c for c in state["cards"] if c["topic"] == topic)
                last = result["results"][-1]
                self.assertEqual((last["day"], last["date"], last["choice"], last["hinted"], last["correct"]),
                                 (stage, self.date(), choice, False, True))
                self.assertTrue(last["explanation"])
                self.assertFalse({"question", "options", "hint"} & result.keys())
                self.assertFalse(result["ready"])
                self.assertEqual(result["done"], stage == 7)
                self.assertEqual(result["due"], self.date(6) if stage == 1 else None)
            self.assertEqual(state, self.snapshot())
            if stage == 1:
                self.advance(6)
        self.assertEqual(len(prompts), 8)
        for op, fields in (("reschedule", {"days": 1}), ("hint", {}), ("answer", {"choice": 1}),
                           ("save", {"source": "lab", "consent": True})):
            self.post(state, op, status=409, **fields)
        self.assertEqual(self.snapshot(), state)

    def test_upgrade_keeps_prior_answers_when_saving_fourth_topic(self):
        create = coach_retrain._create_cards

        class PreviousSchema:
            def __init__(self, db):
                self.db = db

            def execute(self, sql):
                return self.db.execute(sql.replace(",'isolation'", ""))

        with patch.object(coach_retrain, "_create_cards", lambda db: create(PreviousSchema(db))):
            self.post(self.snapshot(), "save", source="lab", consent=True)
        self.advance(1)
        old = self.post(self.snapshot(), "answer", choice=1)
        new = self.post(old, "save", "isolation", source="lab", consent=True)
        self.assertIn(old["cards"][0], new["cards"])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        after = self.post(new, "drop", "isolation")
        self.assertEqual(after["cards"], old["cards"])

    def test_hint_reschedule_wrong_first_answer_and_no_early_second_stage(self):
        state = self.save(days=5)
        self.assertEqual(state["cards"][0]["due"], self.date(5))
        self.post(state, "reschedule", days=0, status=400)
        self.post(state, "reschedule", days=True, status=400)
        state = self.post(state, "reschedule", days=1)
        self.assertEqual(state["cards"][0]["due"], self.date(1))
        self.advance(1)
        before = self.snapshot()
        for value in (True, -1, 3, 1.0, "1", None):
            self.post(before, "answer", choice=value, status=400)
        self.post(before, "answer", choice=1, hinted=False, status=400)
        self.post(before, "answer", choice=1, correct=True, status=400)
        hinted = self.post(before, "hint")
        self.assertTrue(hinted["cards"][0]["hint"])
        self.assertTrue(hinted["cards"][0]["hinted"])
        self.assertNotIn("explanation", hinted["cards"][0])
        self.post(before, "answer", choice=1, status=409)
        moved = self.post(hinted, "reschedule", days=1)
        self.assertTrue(moved["cards"][0]["hinted"])
        self.assertFalse({"hint", "options", "question"} & moved["cards"][0].keys())
        self.advance(1)
        ready = self.snapshot()
        self.assertEqual(ready["cards"][0]["hint"], hinted["cards"][0]["hint"])
        scored = self.post(ready, "answer", choice=0)
        first = scored["cards"][0]["results"][0]
        self.assertEqual((first["choice"], first["hinted"], first["correct"]), (0, True, False))
        self.assertFalse(scored["cards"][0]["hinted"])
        self.post(ready, "answer", choice=1, status=409)
        self.post(scored, "answer", choice=1, status=409)
        self.post(scored, "save", source="voice", consent=True, status=409)
        later = self.post(scored, "reschedule", days=7)
        self.assertEqual(later["cards"][0]["due"], self.date(7))
        earliest = self.post(later, "reschedule", days=1)
        self.assertEqual(earliest["cards"][0]["due"], self.date(5))
        self.advance(4)
        self.assertFalse(self.snapshot()["cards"][0]["ready"])
        self.advance(1)
        done = self.post(self.snapshot(), "answer", choice=2)
        self.assertEqual(done["cards"][0]["results"][0], first)
        self.assertFalse(done["cards"][0]["results"][1]["hinted"])

    def test_late_first_answer_cannot_skip_or_complete_both_stages_today(self):
        self.save(days=7)
        self.advance(9)
        state = self.snapshot()
        self.assertEqual(state["cards"][0]["day"], 1)
        self.post(state, "answer", day=7, choice=2, status=400)
        result = self.post(state, "answer", choice=1)
        self.assertEqual(result["cards"][0]["due"], self.date(1))
        self.assertFalse(result["cards"][0]["ready"])
        self.post(result, "answer", choice=2, status=409)
        self.advance(1)
        self.assertEqual(self.snapshot()["cards"][0]["day"], 7)
        self.assertTrue(self.snapshot()["cards"][0]["ready"])

    def test_read_mixed_deck_across_due_dates_and_removal(self):
        state = self.snapshot()
        for topic in ("pool", "delivery", "evidence", "isolation"):
            state = self.post(state, "save", topic, source="lab", consent=True)
        self.advance(1)
        state = self.post(self.snapshot(), "answer", "pool", choice=1)
        state = self.post(state, "answer", "evidence", choice=1)
        state = self.post(state, "hint", "delivery")
        hinted = next(c for c in state["cards"] if c["topic"] == "delivery")
        self.assertTrue(hinted["hint"])
        self.post(state, "reschedule", "delivery", days=7)
        self.advance(6)
        finished = self.post(self.snapshot(), "answer", "evidence", choice=0)

        # Keep one observer connection open to detect commits by any of the GETs.
        with closing(sqlite3.connect(self.path)) as observer:
            version = observer.execute("PRAGMA data_version").fetchone()
            today = self.snapshot()
            self.assertEqual(today, finished)
            self.assertEqual(
                [(c["topic"], c["day"], c["due"], c["ready"], c["hinted"], c["done"], len(c["results"]))
                 for c in today["cards"]],
                [("isolation", 1, self.date(-6), True, False, False, 0),
                 ("pool", 7, self.date(), True, False, False, 1),
                 ("delivery", 1, self.date(1), False, True, False, 0),
                 ("evidence", 7, None, False, False, True, 2)],
            )
            overdue, second, deferred, done = today["cards"]
            for card in (overdue, second):
                self.assertTrue(card["question"] and card["options"])
                self.assertNotIn("hint", card)
            for card in (deferred, done):
                self.assertFalse({"question", "options", "hint"} & card.keys())
            self.advance(2)
            later = self.snapshot()
            self.assertNotEqual(today["scope"], later["scope"])
            self.assertEqual(later["cards"], [overdue, second, {**hinted, "due": self.date(-1)}, done])
            self.assertEqual(self.snapshot(), later)
            self.assertEqual(observer.execute("PRAGMA data_version").fetchone(), version)

        removed = self.post(later, "drop", "delivery")
        self.assertEqual(removed["cards"], [overdue, second, done])
        self.advance(1)
        self.assertEqual(self.snapshot()["cards"], removed["cards"])

    def test_drop_revokes_one_card_and_erases_derived_data_without_replay(self):
        empty = self.snapshot()
        first = self.post(empty, "save", source="voice", consent=True)
        removed = self.post(first, "drop")
        self.assertEqual(removed["cards"], [])
        self.post(empty, "save", source="voice", consent=True, status=409)
        state = self.post(removed, "save", consent=True, source="lab")
        self.post(first, "drop", status=409)
        self.post(state, "save", topic="evidence", consent=True, source="voice")
        self.advance(1)
        ready = self.snapshot()
        hinted = self.post(ready, "hint")
        scored = self.post(hinted, "answer", choice=1)
        with closing(sqlite3.connect(self.path)) as db:
            rows = list(db.execute("SELECT * FROM coach_retrain_answers"))
            self.assertEqual(rows, [("pool", 1, self.date(), 1, 1, 1)])
            card = db.execute("SELECT * FROM coach_retrain_cards WHERE topic='pool'").fetchone()
            self.assertEqual(card, ("pool", "lab", self.date(-1), self.date(6), 0))
        state = self.post(scored, "drop")
        self.assertEqual([c["topic"] for c in state["cards"]], ["evidence"])
        self.post(hinted, "answer", choice=2, status=409)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(db.execute("SELECT * FROM coach_retrain_answers").fetchall())
            self.assertFalse(db.execute("SELECT * FROM coach_retrain_cards WHERE topic='pool'").fetchall())
        new = self.post(state, "save", consent=True, source="chat")
        reset = next(c for c in new["cards"] if c["topic"] == "pool")
        self.assertEqual((reset["day"], reset["results"], reset["hinted"], reset["ready"]), (1, [], False, False))

    def test_foreign_session_relogin_and_wrong_learning_db_fail_closed(self):
        state = self.save()
        other = create_user("RetrainB", "synthetic-pass")
        other_client = self.browser(create_session(other["id"]))
        fresh_login = self.browser(create_session(self.owner["id"]))
        for client in (other_client, fresh_login):
            for op, fields in (("drop", {}), ("hint", {}), ("answer", {"choice": 0}),
                               ("save", {"consent": True, "source": "chat"}), ("reschedule", {"days": 1})):
                response = client.post(URL, json={"scope": state["scope"], "topic": "pool", "op": op, **fields})
                self.assertEqual(response.status_code, 403)
                self.assertNotIn("cards", response.json())
        self.assertFalse(user_db_path(other["username"]).exists())
        self.assertEqual(self.snapshot(), state)
        self.assertEqual(fresh_login.get(URL).json()["cards"], state["cards"])
        foreign = other_client.get(URL).json()
        self.assertEqual(foreign["cards"], [])
        with closing(sqlite3.connect(self.path)) as source, closing(sqlite3.connect(user_db_path(other["username"]))) as wrong:
            source.backup(wrong)
        self.assertEqual(other_client.get(URL).status_code, 403)
        self.assertEqual(other_client.post(URL, json={"scope": foreign["scope"], "topic": "pool", "op": "drop"}).status_code, 403)
        set_user_active(self.owner["username"], False)
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(fresh_login.get(URL).status_code, 401)

    def test_read_nonempty_decks_after_account_switch_and_login_revocation(self):
        def switch(token):
            self.client.cookies.set("forge_session", token, domain="127.0.0.1", path="/")

        self.post(self.save(), "save", "delivery", source="chat", consent=True)
        self.advance(1)
        state = self.post(self.snapshot(), "hint", "pool")
        owner = self.post(state, "answer", "delivery", choice=0)
        pool, delivery = owner["cards"]
        self.assertEqual((pool["topic"], delivery["topic"]), ("pool", "delivery"))
        self.assertTrue(pool["hint"])
        self.assertTrue(delivery["results"][0]["correct"])

        other = create_user("RetrainB", "synthetic-pass")
        other_token = create_session(other["id"])
        switch(other_token)
        foreign = self.post(self.save(days=3), "save", "isolation", source="voice", consent=True)
        self.assertEqual([c["topic"] for c in foreign["cards"]], ["isolation", "pool"])
        for card in foreign["cards"]:
            self.assertFalse(card["hinted"] or card["results"] or card["ready"])
            self.assertFalse({"question", "options", "hint"} & card.keys())
        self.assertNotEqual(owner["scope"], foreign["scope"])
        self.assertEqual(self.snapshot(), foreign)
        switch(self.token)
        self.assertEqual(self.snapshot(), owner)

        # Revoke just after the HTTP layer identified A, before the deck is read.
        require_user = support.async_require_user

        async def revoke(request):
            user, denied = await require_user(request)
            self.assertIsNone(denied)
            destroy_session(self.token)
            return user, denied

        with patch.object(support, "async_require_user", side_effect=revoke):
            interrupted = self.client.get(URL)
        for response in (interrupted, self.client.get(URL)):
            self.assertEqual(response.status_code, 401)
            self.assertFalse({"cards", "scope"} & response.json().keys())
        switch(create_session(self.owner["id"]))
        fresh = self.snapshot()
        self.assertNotEqual(fresh["scope"], owner["scope"])
        self.assertEqual(fresh["cards"], owner["cards"])
        switch(other_token)
        self.assertEqual(self.snapshot(), foreign)
        self.advance(default_runtime.SESSION_TTL.days + 1)
        expired = self.client.get(URL)
        self.assertEqual(expired.status_code, 401)
        self.assertFalse({"cards", "scope"} & expired.json().keys())

    def test_login_revoked_after_middleware_before_write(self):
        state = self.save()
        read_json = support.read_json

        async def revoke(*args, **kwargs):
            payload = await read_json(*args, **kwargs)
            destroy_session(self.token)
            return payload

        with patch.object(support, "read_json", side_effect=revoke):
            self.post(state, "drop", status=401)
        self.assertEqual(self.client.get(URL).status_code, 401)
        with closing(connect_auth()) as auth:
            self.assertEqual(auth.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM coach_retrain_cards").fetchone()[0], 1)

    def test_racing_first_choices_only_one_commits(self):
        self.save()
        self.advance(1)
        state = self.snapshot()
        start = Barrier(2)
        tabs = [self.client, self.browser(self.token)]

        def answer(choice):
            start.wait(timeout=5)
            response = tabs[choice].post(URL, json={
                "scope": state["scope"], "op": "answer", "topic": "pool", "choice": choice,
            })
            return response.status_code

        with ThreadPoolExecutor(max_workers=2) as threads:
            status = list(threads.map(answer, (0, 1)))
        self.assertCountEqual(status, [200, 409])
        results = self.snapshot()["cards"][0]["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["choice"], status.index(200))
        self.assertEqual(results[0]["correct"], status.index(200) == 1)
