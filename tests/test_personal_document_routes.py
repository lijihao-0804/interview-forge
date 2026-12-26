"""Temporary learning DB, real document and chat routes, synthetic HTTP upstream."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from interview_forge.ai.chat.project_context import PROMPT
from interview_forge.services import auth, study
from tests import test_coach_turns as turns
from tests.test_project_materials import ORIGIN

API = "/api/chat/documents"
TAG = "合成文件独有甲乙丙"
TEXT = "岗位笔记\n团队以独立记录测试消息重投。\n" + TAG


class LibraryBoundary(unittest.TestCase):
    def setUp(self):
        self.t = turns.CoachTurnTests()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.http = self.t.client
        self.http.headers.update(ORIGIN)
        self.scope = self.http.get("/api/chat/materials").json()["scope"]

    def call(self, op, expected=200, **values):
        r = self.http.post(API, json={"op": op, "scope": self.scope, **values})
        self.assertEqual(r.status_code, expected, (r.status_code, list(r.json())))
        self.assertIn("no-store", r.headers["cache-control"])
        return r.json()

    def save(self, **fields):
        fresh = self.call(
            "save",
            title="合成笔记",
            kind="md",
            consent=True,
            pages=[{"page": 1, "text": TEXT}],
            **fields,
        )
        return self.reference(fresh["documents"][0])

    @staticmethod
    def reference(row):
        return {k: row[k] for k in ("id", "revision")}

    def allow(self):
        doc = self.save()
        return self.reference(self.call("grant", consent=True, **doc)["documents"][0])

    def test_authorized_citations_replay_and_revoke(self):
        ref = self.allow()
        hits = self.call("search", query="重投", allow=[ref])["hits"]
        self.assertTrue(hits)
        r = {k: hits[0][k] for k in ("id", "revision", "page", "start", "end")}
        self.assertTrue(self.call("verify", refs=[r])["valid"])
        self.assertIn("重投", hits[0]["text"])
        body = {
            "project": {
                "scope": self.scope,
                "material": "【S1】团队：以独立记录测试消息重投。",
                "consent": True,
                "document_refs": [r],
            },
            "message": PROMPT,
            "client_request_id": "first",
        }
        for _ in range(2):
            result = self.http.post(self.t.base + "/stream", json=body)
            self.assertEqual(result.status_code, 200)
            self.assertIn("message.done", result.text)
        self.assertEqual(len(self.t.hub.sent), 1)
        for private in ("document_refs", ref["id"], ref["revision"], "合成笔记", TAG):
            self.assertNotIn(private, str(self.t.hub.sent))
            self.assertNotIn(private, result.text)
        self.call("revoke", **ref)
        for name in ("first", "other"):
            res = self.http.post(
                self.t.base + "/stream", json={**body, "client_request_id": name}
            )
            self.assertIn(res.status_code, (400, 403, 404, 409))
        self.assertEqual(len(self.t.hub.sent), 1)

    def test_export_and_other_owner_have_no_source_access(self):
        ref = self.allow()
        with tempfile.TemporaryDirectory() as d:
            local = Path(d) / "export.db"
            local.write_bytes(study.export_database_snapshot(self.t.db))
            with closing(sqlite3.connect(local)) as db:
                self.assertNotIn(TAG, "\n".join(db.iterdump()))
            self.assertNotIn(TAG.encode(), local.read_bytes())
        other = auth.create_user("OtherDocs", "password-2")
        self.http.cookies.set("forge_session", auth.create_session(other["id"]))
        self.assertEqual(self.http.get(API).json()["documents"], [])
        for scope in (self.scope, self.http.get("/api/chat/materials").json()["scope"]):
            res = self.http.post(
                API,
                json={"scope": scope, "op": "search", "allow": [ref], "query": "重投"},
            )
            self.assertIn(res.status_code, (400, 403, 404, 409))
            self.assertNotIn(TAG, res.text)

    def test_only_origin_checked_json_and_separate_consent(self):
        self.assertEqual(self.http.get(API + "?id=1").status_code, 403)
        self.assertEqual(
            self.http.get(API, headers={"Sec-Fetch-Site": "cross-site"}).status_code,
            403,
        )
        self.assertEqual(self.http.post(API, content="not-json").status_code, 400)
        for param in (
            {"consent": False},
            {"consent": 1},
            {"consent": True, "user_id": 1},
        ):
            result = self.http.post(
                API,
                json={
                    "op": "save",
                    "scope": self.scope,
                    "pages": [{"page": 1, "text": TEXT}],
                    "title": "合成文本",
                    "kind": "txt",
                    **param,
                },
            )
            self.assertIn(result.status_code, (400, 403))
        self.assertEqual(self.http.get(API).json()["documents"], [])
